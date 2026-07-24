#!/usr/bin/env python3
"""
Scarica dati OpenStreetMap per la mappa (licenza ODbL, © OpenStreetMap):

  1. Sentieri CAI (relation route=hiking) della Provincia di Brescia
     -> data/sentieri.geojson

  2. Bivacchi (tourism=wilderness_hut, alpine_hut con bivouac=yes, shelter)
     -> data/bivacchi.json  e  js/bivacchi.js  (const BIVACCHI_DATA = ...)

  3. Coordinate precise dei rifugi: abbina ogni rifugio della guida agli
     edifici OSM (tourism=alpine_hut) per nome + vicinanza e ne aggiorna
     lat/lng in data/rifugi.json e js/data.js. Stampa un report con le
     correzioni (prima/dopo, distanza in metri). MANUAL_COORDS ha sempre
     la precedenza.

Uso:
    python3 tools/fetch_osm.py                    # tutto
    python3 tools/fetch_osm.py --skip-sentieri    # solo bivacchi + coordinate

Le istanze Overpass sono spesso sovraccariche: lo script fa failover
tra 3 server con retry. Non lanciarlo troppo spesso (dati semi-statici).
"""

import argparse
import difflib
import json
import math
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from arricchisci_web import MANUAL_COORDS, norm  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
OUT_SENTIERI = DATA / "sentieri.geojson"
OUT_BIVACCHI_JSON = DATA / "bivacchi.json"
OUT_BIVACCHI_JS = ROOT / "js" / "bivacchi.js"
RIFUGI_JSON = DATA / "rifugi.json"
OUT_RIFUGI_JS = ROOT / "js" / "data.js"
REPORT = DATA / "report_coordinate.txt"
CACHE_STRUTTURE = DATA / "osm_strutture_cache.json"

UA = {'User-Agent': 'rifugi-bs-dev/1.0 (mappa rifugi Provincia di Brescia, progetto personale)'}

OVERPASS = [
    'https://overpass-api.de/api/interpreter',
    'https://overpass.kumi.systems/api/interpreter',
    'https://overpass.private.coffee/api/interpreter',
]

AREA_FALLBACK = 3600044882  # relation 44882 = Provincia di Brescia
MAX_DIST_MATCH_M = 3000     # oltre questa distanza il match per nome non è affidabile
MAX_GEOJSON_MB = 4.5        # oltre, le coordinate dei sentieri vengono ri-quantizzate


# ---------------------------------------------------------------------------
def fetch(url: str, data: dict = None, timeout: int = 60) -> bytes:
    body = urllib.parse.urlencode(data).encode() if data else None
    req = urllib.request.Request(url, data=body, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def overpass(query: str, giri: int = 2) -> dict:
    """Esegue la query provando più istanze Overpass, con retry.

    Attenzione: in caso di timeout/errore lato server Overpass può rispondere
    HTTP 200 con un campo "remark" ed elements vuoto: va trattato come fallimento.
    """
    err = None
    for giro in range(1, giri + 1):
        for base in OVERPASS:
            host = urllib.parse.urlparse(base).netloc
            try:
                print(f"  -> {host} (giro {giro}) ...", flush=True)
                res = json.loads(fetch(base, {'data': query}, timeout=340))
                if res.get('remark'):
                    raise RuntimeError(f"remark Overpass: {res['remark'][:120]}")
                return res
            except Exception as e:  # noqa: BLE001
                print(f"     fallita: {e}")
                err = e
                time.sleep(4)
        if giro < giri:
            print("  pausa 20s prima del giro successivo...")
            time.sleep(20)
    raise SystemExit(f"\nOverpass irraggiungibile su tutte le istanze: {err}\n"
                     "Riprova più tardi (i server sono spesso sovraccarichi).")


def area_provincia() -> int:
    """Risolve l'area Overpass della Provincia di Brescia via Nominatim."""
    q = urllib.parse.quote('Provincia di Brescia, Italia')
    try:
        data = json.loads(fetch(f'https://nominatim.openstreetmap.org/search?format=json&limit=1&countrycodes=it&q={q}'))
        if data and data[0]['osm_type'] == 'relation':
            area = 3600000000 + int(data[0]['osm_id'])
            print(f"Area Provincia di Brescia: relation {data[0]['osm_id']} -> area {area}")
            return area
    except Exception as e:  # noqa: BLE001
        print(f"Nominatim fallito ({e}), uso area nota {AREA_FALLBACK}")
    return AREA_FALLBACK


def latlng(el: dict):
    if el['type'] == 'node':
        return el.get('lat'), el.get('lon')
    c = el.get('center') or {}
    return c.get('lat'), c.get('lon')


def dist_m(a, b) -> float:
    """Distanza haversine in metri tra (lat, lng)."""
    R = 6371000
    p1, p2 = math.radians(a[0]), math.radians(b[0])
    dp = math.radians(b[0] - a[0])
    dl = math.radians(b[1] - a[1])
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * R * math.asin(math.sqrt(h))


# ---------------------------------------------------------------------------
# 1. Sentieri
# ---------------------------------------------------------------------------
def refs_guida() -> list:
    """Numeri di sentiero citati negli accessi dei rifugi della guida."""
    rifugi = json.loads(RIFUGI_JSON.read_text())
    refs = set()
    for r in rifugi:
        for a in (r.get('accessi') or []):
            for tok in re.split(r'[,/\s]+', a.get('sentiero') or ''):
                tok = tok.strip().strip('.')
                if tok and re.match(r'^\d+[A-Za-z]?$', tok):
                    refs.add(tok.upper())
    return sorted(refs, key=lambda x: (int(re.match(r'\d+', x).group()), x))


def scarica_sentieri():
    print("\n=== Sentieri della guida (relation route=hiking con ref noto) ===")
    refs = refs_guida()
    print(f"  {len(refs)} segnavia: {', '.join(refs)}")
    pattern = '|'.join(re.escape(x) for x in refs)
    q = ('[out:json][timeout:300];'
         f'relation["route"="hiking"]["ref"~"^({pattern})$",i]'
         '(45.05,9.90,46.45,10.85);out geom;')
    rels = {el['id']: el for el in overpass(q).get('elements', []) if el['type'] == 'relation'}
    trovati = sorted({el.get('tags', {}).get('ref', '?') for el in rels.values()})
    print(f"  {len(rels)} relazioni trovate, ref: {', '.join(trovati)}")

    def build(precision: int):
        feats = []
        for el in rels.values():
            lines = []
            for m in el.get('members', []):
                if m.get('type') == 'way' and m.get('geometry'):
                    lines.append([[round(p['lon'], precision), round(p['lat'], precision)]
                                  for p in m['geometry']])
            if not lines:
                continue
            t = el.get('tags', {})
            props = {'osm': f"https://www.openstreetmap.org/relation/{el['id']}"}
            for k in ('ref', 'name', 'network', 'osmc:symbol', 'from', 'to', 'distance', 'duration'):
                if t.get(k):
                    props[k] = t[k]
            feats.append({'type': 'Feature',
                          'geometry': {'type': 'MultiLineString', 'coordinates': lines},
                          'properties': props})
        return {'type': 'FeatureCollection', 'features': feats}

    gj = build(5)
    payload = json.dumps(gj, ensure_ascii=False, separators=(',', ':'))
    if len(payload) > MAX_GEOJSON_MB * 1e6:
        print(f"  file troppo grande ({len(payload) / 1e6:.1f} MB), ri-quantizzo a 4 decimali")
        gj = build(4)
        payload = json.dumps(gj, ensure_ascii=False, separators=(',', ':'))
    OUT_SENTIERI.write_text(payload)
    punti = sum(len(l) for f in gj['features'] for l in f['geometry']['coordinates'])
    print(f"  {len(gj['features'])} relazioni, {punti} punti, "
          f"{len(payload) / 1e6:.2f} MB -> {OUT_SENTIERI}")


# ---------------------------------------------------------------------------
# 2/3. Strutture (bivacchi + rifugi OSM per le coordinate)
# ---------------------------------------------------------------------------
def scarica_strutture(area: int, usa_cache: bool = False) -> list:
    print("\n=== Strutture (alpine_hut / wilderness_hut / shelter) ===")
    if usa_cache and CACHE_STRUTTURE.exists():
        elementi = json.loads(CACHE_STRUTTURE.read_text())
        print(f"  {len(elementi)} elementi dalla cache {CACHE_STRUTTURE}")
        return elementi
    q = (f'[out:json][timeout:300];area({area})->.a;('
         f'nwr["tourism"~"^(alpine_hut|wilderness_hut)$"](area.a);'
         f'nwr["amenity"="shelter"](area.a);'
         f');out center tags;')
    elementi = overpass(q).get('elements', [])
    CACHE_STRUTTURE.write_text(json.dumps(elementi))
    print(f"  {len(elementi)} elementi (cache: {CACHE_STRUTTURE})")
    return elementi


def is_bivacco(tags: dict) -> bool:
    if tags.get('tourism') == 'wilderness_hut':
        return True
    if tags.get('bivouac') == 'yes':
        return True
    if tags.get('amenity') == 'shelter' \
            and tags.get('shelter_type') not in ('public_transport', 'picnic_shelter'):
        return True
    return False


def nome_bivacco(tags: dict) -> str:
    if tags.get('name'):
        return tags['name']
    if tags.get('tourism') == 'wilderness_hut' or tags.get('bivouac') == 'yes':
        return 'Bivacco senza nome'
    return 'Ricovero senza nome'


def to_int(v):
    try:
        return int(float(str(v).replace(',', '.').strip()))
    except (TypeError, ValueError):
        return None


def match_nome(rif: dict, nome_osm: str) -> bool:
    """True se il nome OSM corrisponde (normalizzato) a una variante del rifugio."""
    parti = re.split(r"\s+(?:al|allo|alla|all'|ai|di|de|del|dei)\s+", rif['nome'], flags=re.I)
    cand = {norm(rif['nome']), norm(rif['nome'].split(' - ')[0])}
    cand |= {norm(p) for p in parti}
    n_osm = norm(nome_osm)
    n_osm_short = norm(re.sub(r'^(rifugio|bivacco|capanna|malga|baita|casera|albergo)\s+', '', nome_osm, flags=re.I))
    for c in cand:
        if not c or len(c) < 4:
            continue
        if c in n_osm or n_osm in c or (n_osm_short and (c in n_osm_short or n_osm_short in c)):
            return True
        if difflib.SequenceMatcher(None, c, n_osm).ratio() > 0.78:
            return True
    return False


def estrai_bivacchi(elementi: list, rifugi: list):
    print("\n=== Bivacchi ===")
    bivacchi, visti = [], set()
    for el in elementi:
        tags = el.get('tags', {})
        if not is_bivacco(tags):
            continue
        nome = tags.get('name')
        if nome and any(match_nome(r, nome) for r in rifugi):
            continue  # è un rifugio già presente nella guida, non un bivacco
        lat, lng = latlng(el)
        if lat is None:
            continue
        key = (norm(nome or ''), round(lat, 2), round(lng, 2))
        if key in visti:
            continue
        visti.add(key)
        bivacchi.append({
            'id': f"osm-{el['type'][0]}{el['id']}",
            'nome': nome_bivacco(tags),
            'tipo': 'bivacco',
            'lat': round(lat, 6),
            'lng': round(lng, 6),
            'altitudine': to_int(tags.get('ele')),
            'postiLetto': to_int(tags.get('capacity') or tags.get('beds')),
            'comune': tags.get('addr:city') or tags.get('is_in:municipality'),
            'url': f"https://www.openstreetmap.org/{el['type']}/{el['id']}",
        })
    bivacchi.sort(key=lambda b: b['nome'].lower())
    OUT_BIVACCHI_JSON.write_text(json.dumps(bivacchi, ensure_ascii=False, indent=2))
    OUT_BIVACCHI_JS.write_text(
        "// Bivacchi della Provincia di Brescia - dati OpenStreetMap (ODbL)\n"
        "// generato da tools/fetch_osm.py\n"
        "const BIVACCHI_DATA = " + json.dumps(bivacchi, ensure_ascii=False) + ";\n"
    )
    print(f"  {len(bivacchi)} bivacchi -> {OUT_BIVACCHI_JSON}, {OUT_BIVACCHI_JS}")


# ---------------------------------------------------------------------------
def sistema_coordinate(elementi: list):
    print("\n=== Coordinate rifugi da OSM ===")
    rifugi = json.loads(RIFUGI_JSON.read_text())

    huts = []
    for el in elementi:
        tags = el.get('tags', {})
        if tags.get('tourism') not in ('alpine_hut', 'wilderness_hut') or not tags.get('name'):
            continue
        lat, lng = latlng(el)
        if lat is None:
            continue
        huts.append({'nome': tags['name'], 'lat': lat, 'lng': lng,
                     'osm': f"{el['type']}/{el['id']}"})
    print(f"  {len(huts)} capanne/rifugi OSM con nome disponibili per il match")

    righe = []
    n_ok = n_man = n_no = 0
    for r in rifugi:
        old = (r.get('lat'), r.get('lng'))
        old_s = f"{old[0]},{old[1]}" if old[0] else "—"

        if r['id'] in MANUAL_COORDS:
            n_man += 1
            righe.append((r['nome'], 'MANUALE', '', old_s, f"{r['lat']},{r['lng']}", ''))
            continue

        cand = [h for h in huts if match_nome(r, h['nome'])]
        scelto = None
        if cand and old[0]:
            cand.sort(key=lambda h: dist_m(old, (h['lat'], h['lng'])))
            if dist_m(old, (cand[0]['lat'], cand[0]['lng'])) <= MAX_DIST_MATCH_M:
                scelto = cand[0]
        elif cand:
            scelto = cand[0]

        if scelto:
            d = dist_m(old, (scelto['lat'], scelto['lng'])) if old[0] else None
            r['lat'], r['lng'] = round(scelto['lat'], 6), round(scelto['lng'], 6)
            n_ok += 1
            righe.append((r['nome'], 'OSM', scelto['nome'], old_s,
                          f"{r['lat']},{r['lng']}", f"{d:.0f} m" if d is not None else 'nuova'))
        else:
            n_no += 1
            righe.append((r['nome'], 'NESSUN MATCH', '', old_s, old_s, ''))

    # report
    w = max(len(x[0]) for x in righe)
    out = ["REPORT COORDINATE RIFUGI — fonte OpenStreetMap (tools/fetch_osm.py)", '']
    for nome, stato, osm_nome, old_s, new_s, d in righe:
        out.append(f"{nome:<{w}}  {stato:<13} {old_s:>22} -> {new_s:<22} {d:>8}  {osm_nome}")
    out.append('')
    out.append(f"Aggiornati da OSM: {n_ok} · manuali: {n_man} · senza match (invariati): {n_no}")
    testo = '\n'.join(out)
    print('\n' + testo)
    REPORT.write_text(testo + '\n')

    RIFUGI_JSON.write_text(json.dumps(rifugi, ensure_ascii=False, indent=2))
    OUT_RIFUGI_JS.write_text(
        "// Dati estratti da 'Sentieri Bresciani 2024' (Provincia di Brescia)\n"
        "// e arricchiti da rifugi.lombardia.it - generato da tools/arricchisci_web.py\n"
        "// Coordinate verificate su OpenStreetMap (ODbL) - tools/fetch_osm.py\n"
        "const RIFUGI_DATA = " + json.dumps(rifugi, ensure_ascii=False) + ";\n"
    )
    print(f"\n  Aggiornati {RIFUGI_JSON}, {OUT_RIFUGI_JS} · report: {REPORT}")


# ---------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--skip-sentieri', action='store_true')
    ap.add_argument('--skip-bivacchi', action='store_true')
    ap.add_argument('--skip-coords', action='store_true')
    ap.add_argument('--cache', action='store_true',
                    help='riusa la cache OSM delle strutture senza riscaricarla')
    args = ap.parse_args()

    area = area_provincia()

    if not args.skip_sentieri:
        scarica_sentieri()

    if not (args.skip_bivacchi and args.skip_coords):
        elementi = scarica_strutture(area, usa_cache=args.cache)
        rifugi = json.loads(RIFUGI_JSON.read_text())
        if not args.skip_bivacchi:
            estrai_bivacchi(elementi, rifugi)
        if not args.skip_coords:
            sistema_coordinate(elementi)

    print("\nFatto.")


if __name__ == '__main__':
    main()
