#!/usr/bin/env python3
"""
Arricchisce data/rifugi_base.json con i dati del sito ufficiale
rifugi.lombardia.it:

  - coordinate GPS (google.maps.LatLng nella pagina del rifugio)
  - descrizione, foto (og:image), comune/località/valle
  - contatti (telefoni, email)
  - accessi dettagliati (da, tempo, dislivello, sentiero)
  - calendario di apertura (celle con classe "day-open")

Se un rifugio non ha pagina nel sito, ripiega sul geocoding Nominatim.

Output: data/rifugi.json  e  js/data.js  (const RIFUGI_DATA = ...)
"""

import html as htmllib
import json
import re
import time
import unicodedata
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASE = ROOT / "data" / "rifugi_base.json"
OUT_JSON = ROOT / "data" / "rifugi.json"
OUT_JS = ROOT / "js" / "data.js"

UA = {'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (rifugi-bs-personale)'}
PAUSE = 0.4

MESI = ['GEN', 'FEB', 'MAR', 'APR', 'MAG', 'GIU', 'LUG', 'AGO', 'SET', 'OTT', 'NOV', 'DIC']

# Coordinate verificate manualmente (sito ufficiale assente o con GPS 0,0).
# Fonte: OpenStreetMap/Nominatim.
MANUAL_COORDS = {
    'loa': (46.102835, 10.337392),                    # loc. Loa, Berzo Demo
    'dosso-rotondo': (45.815863, 10.216608),          # Dosso Rotondo, Montecampione
    'stella-alpina-fabrezza': (46.094432, 10.436935), # Albergo Rifugio Stella Alpina, Fabrezza
    'valdaione': (45.895374, 10.351125),              # Malga Valdaione, Bienno
}


def fetch(url: str) -> str:
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode('utf-8', errors='replace')


def strip_tags(s: str) -> str:
    return re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', '', s)).strip()


def norm(s: str) -> str:
    s = unicodedata.normalize('NFD', s.lower())
    s = ''.join(c for c in s if unicodedata.category(c) != 'Mn')
    return re.sub(r'[^a-z0-9]', '', s)


# ---------------------------------------------------------------------------
def elenco_urls() -> dict:
    """Dall'elenco ufficiale: {nome_normalizzato: url} per i rifugi di Brescia."""
    page = fetch("https://www.rifugi.lombardia.it/rifugi/elenco-rifugi")
    urls = {}
    for href, nome in re.findall(r'<a href="((?:https://www\.rifugi\.lombardia\.it)?/brescia/[^"]+\.html)"[^>]*>([^<]+)</a>', page):
        if not href.startswith('http'):
            href = 'https://www.rifugi.lombardia.it' + href
        urls[norm(nome)] = href
    print(f"Elenco ufficiale: {len(urls)} rifugi di Brescia trovati")
    return urls


def parse_rifugio_page(page: str) -> dict:
    out = {}

    m = re.search(r'LatLng\(\s*([\d.]+)\s*,\s*([\d.]+)\s*\)', page)
    if m:
        out['lat'], out['lng'] = float(m.group(1)), float(m.group(2))

    m = re.search(r'og:description"\s+content="([^"]+)"', page) or \
        re.search(r'<meta name="description" content="([^"]+)"', page)
    if m:
        out['descrizione'] = htmllib.unescape(m.group(1)).strip()

    m = re.search(r'og:image"\s+content="([^"]+)"', page)
    if m:
        out['foto'] = m.group(1).strip()

    for label, key in [('LOCALITÀ', 'localita'), ('COMUNE', 'comune'), ('VALLE', 'valle')]:
        m = re.search(label + r':\s*<strong>(.*?)</strong>', page, re.S)
        if m:
            out[key] = strip_tags(m.group(1)).title()

    tel = {}
    for m in re.finditer(r'(TEL\. [A-ZÀ-Ú ]+|PRENOTAZIONE?):\s*<strong>\s*([^<]+?)\s*</strong>', page):
        tel[m.group(1).strip()] = m.group(2).strip()
    if tel:
        out['telefoni'] = tel
    m = re.search(r'mailto:\s*([^"<>\s]+)', page)
    if m:
        out['email'] = m.group(1).strip()

    # accessi: "Da <strong>X</strong><br />Tempo: <strong>hh:mm</strong> Dislivello: <strong>Nmt</strong> Tipo: ... Sentiero: <strong>n</strong>"
    accessi = []
    for block in re.findall(r'<div class="approach-data">(.*?)</div>', page, re.S):
        da = re.search(r'Da\s*<strong>(.*?)</strong>', block, re.S)
        tempo = re.search(r'Tempo:\s*<strong>(.*?)</strong>', block, re.S)
        disl = re.search(r'Dislivello:\s*<strong>(.*?)</strong>', block, re.S)
        sent = re.search(r'Sentiero:\s*<strong>(.*?)</strong>', block, re.S)
        if da and '---' not in da.group(1):
            accessi.append({
                'da': strip_tags(da.group(1)),
                'tempo': strip_tags(tempo.group(1)) if tempo else None,
                'dislivello': strip_tags(disl.group(1)) if disl else None,
                'sentiero': strip_tags(sent.group(1)) if sent else None,
            })
    if accessi:
        out['accessi'] = accessi

    # calendario apertura: <li><a data-month="N">GEN</a><ol>...<li class="day-xxx day-open">...<span class="day-number">D</span>
    apertura = {}
    for month_block in re.findall(r'<li>\s*<a href="#" data-month="(\d+)">[A-Z]+</a>\s*<ol>(.*?)</ol>', page, re.S):
        mnum, body = month_block
        giorni = []
        for cell in re.findall(r'<li class="(day-[a-zà-ù]+(?:\s+day-open)?)"[^>]*>\s*<span class="day-label">.</span>\s*<span class="day-number">(\d+)</span>', body):
            cls, day = cell
            if 'day-open' in cls:
                giorni.append(int(day))
        if giorni:
            apertura[int(mnum)] = sorted(giorni)
    if apertura:
        out['apertura'] = apertura

    return out


def geocode_nominatim(query: str):
    url = ("https://nominatim.openstreetmap.org/search?format=json&limit=1&countrycodes=it&q="
           + urllib.parse.quote(query))
    try:
        data = json.loads(fetch(url))
        if data:
            return float(data[0]['lat']), float(data[0]['lon'])
    except Exception as e:
        print("   geocoding fallito:", e)
    return None, None


def riepilogo_apertura(apertura: dict) -> str:
    """Sintesi testuale: 'Giu–Set (weekend), Ago (ogni giorno)' ecc."""
    if not apertura:
        return None
    parti = []
    for m in sorted(apertura):
        giorni = apertura[m]
        nome = MESI[m - 1].title()
        if len(giorni) >= 20:
            parti.append(f"{nome} (ogni giorno)")
        elif len(giorni) >= 8:
            parti.append(f"{nome} (quasi tutti i giorni)")
        else:
            parti.append(f"{nome} (weekend)")
    return ', '.join(parti)


def main():
    rifugi = json.loads(BASE.read_text())
    urls = elenco_urls()
    time.sleep(PAUSE)

    for i, r in enumerate(rifugi, 1):
        url = None
        # match per nome contro l'elenco ufficiale
        candidati = {norm(r['nome']), norm(r['nome'].replace('Rifugio ', ''))}
        for alias in [r['nome'], r['id'], r['nome'].split(' - ')[0], r['nome'].split(' al ')[0], r['nome'].split(' all')[0]]:
            n = norm(alias)
            if n in urls:
                url = urls[n]
                break
        # match parziale: nome elenco contenuto nel nostro nome o viceversa
        if not url:
            for n_elenco, u in urls.items():
                for c in candidati:
                    if c and (c in n_elenco or n_elenco in c) and len(n_elenco) > 4:
                        url = u
                        break
                if url:
                    break
        if not url:
            url = f"https://www.rifugi.lombardia.it/{r['id']}"

        print(f"[{i:2d}/{len(rifugi)}] {r['nome']} -> {url}")
        try:
            page = fetch(url)
            info = parse_rifugio_page(page)
            r['url'] = url
        except Exception as e:
            print(f"   ERRORE fetch: {e}")
            info = {}
        time.sleep(PAUSE)

        # merge: i dati del PDF restano prioritari su quota/letti/tempi
        for k in ('descrizione', 'foto', 'localita', 'comune', 'valle', 'email', 'telefoni', 'accessi'):
            if info.get(k):
                r[k] = info[k]
        if info.get('apertura'):
            r['aperturaMesi'] = info['apertura']
            r['apertura'] = riepilogo_apertura(info['apertura'])

        lat, lng = info.get('lat'), info.get('lng')
        # sanity check: provincia di Brescia (e scarta 0,0)
        if lat is not None and not (45.2 < lat < 46.5 and 9.8 < lng < 11.0):
            if lat != 0:
                print(f"   coordinate fuori bbox ({lat},{lng}), scartate")
            lat = lng = None
        if not lat and r['id'] in MANUAL_COORDS:
            lat, lng = MANUAL_COORDS[r['id']]
            print(f"   coordinate manuali: {lat},{lng}")
        if not lat:
            q = f"Rifugio {r['nome']}, {r.get('accesso') or r.get('comune') or 'Brescia'}"
            print(f"   fallback geocoding: {q}")
            lat, lng = geocode_nominatim(q)
            time.sleep(1.0)
        r['lat'], r['lng'] = lat, lng
        if not lat:
            print(f"   *** SENZA COORDINATE: {r['nome']}")

    OUT_JSON.write_text(json.dumps(rifugi, ensure_ascii=False, indent=2))
    OUT_JS.write_text(
        "// Dati estratti da 'Sentieri Bresciani 2024' (Provincia di Brescia)\n"
        "// e arricchiti da rifugi.lombardia.it - generato da tools/arricchisci_web.py\n"
        "const RIFUGI_DATA = " + json.dumps(rifugi, ensure_ascii=False) + ";\n"
    )
    ok = sum(1 for r in rifugi if r.get('lat'))
    print(f"\nFatto: {ok}/{len(rifugi)} rifugi con coordinate. Output: {OUT_JSON}, {OUT_JS}")


if __name__ == '__main__':
    main()
