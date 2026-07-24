#!/usr/bin/env python3
"""
Estrae le schede dei rifugi dal PDF "Sentieri Bresciani 2024"
(Sentieri-Brescia-2024_ITA.pdf) e produce data/rifugi_base.json.

Il PDF usa font con encoding custom: le stringhe contengono escape ottali
(es. \\222 = apostrofo, \\350 = è, \\037 = legatura "fi"). Il parser le
decodifica correttamente in cp1252.

I dati estratti (quota, posti letto, tempi, telefoni...) vengono abbinati
alla tabella curata RIFUGI (nomi puliti, zona, tipo) tramite quota+accesso.
"""

import json
import re
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PDF = ROOT / "Sentieri-Brescia-2024_ITA.pdf"
OUT = ROOT / "data" / "rifugi_base.json"

# ---------------------------------------------------------------------------
# Tabella curata: nome visualizzato, slug sito ufficiale, tipo, zona.
# La zona segue le sezioni del libro. "alt" serve per l'abbinamento con le
# schede numeriche estratte dal PDF.
# ---------------------------------------------------------------------------
RIFUGI = [
    # nome, slug, tipo, zona, alt
    ("Laeng", "laeng", "rifugio", "Valle Camonica", 1760),
    ("San Fermo", "san-fermo", "rifugio", "Valle Camonica", 1868),
    ("Baita Iseo", "baita-iseo", "rifugio", "Valle Camonica", 1335),
    ("Campione", "campione", "rifugio", "Valle Camonica", 1946),
    ("Torsoleto", "torsoleto", "rifugio", "Valle Camonica", 2390),
    ("Alpini di Campovecchio", "alpini-di-campovecchio", "rifugio", "Valle Camonica", 1310),
    ("Val Brandet", "val-brandet", "rifugio", "Valle Camonica", 1305),
    ("Al Lago del Mortirolo", "al-lago-del-mortirolo", "rifugio", "Valle Camonica", 1785),
    ("Mola", "mola", "rifugio", "Valle Camonica", 1702),
    ("Valmalza", "valmalza", "rifugio", "Valle Camonica", 1998),
    ("Bozzi", "bozzi-a", "rifugio", "Valle Camonica", 2478),
    ("Petitpierre al Corno d'Aola", "petitpierre", "rifugio", "Valle Camonica", 1980),
    ("Garibaldi", "garibaldi", "rifugio", "Valle Camonica", 2550),
    ("Malga di Mezzo", "malga-di-mezzo", "ristoro", "Valle Camonica", 1950),
    ("Sandro Occhi all'Aviolo", "aviolo-sandro-occhi", "rifugio", "Valle Camonica", 1930),
    ("Malga Stain", "malga-stain", "rifugio", "Valle Camonica", 1832),
    ("Val Malga", "val-malga", "rifugio", "Valle Camonica", 1130),
    ("Premassone", "premassone", "rifugio", "Valle Camonica", 1590),
    ("Baitone", "baitone", "rifugio", "Valle Camonica", 2281),
    ("Tonolini", "tonolini", "rifugio", "Valle Camonica", 2450),
    ("Gnutti Serafino", "gnutti-serafino", "rifugio", "Valle Camonica", 2166),
    ("Loa - Ai Caduti di Tutte le Guerre", "loa", "rifugio", "Valle Camonica", 1200),
    ("Prudenzini", "prudenzini", "rifugio", "Valle Camonica", 2235),
    ("Stella Alpina", "stella-alpina-fabrezza", "rifugio", "Valle Camonica", 1435),
    ("Città di Lissone", "citta-di-lissone", "rifugio", "Valle Camonica", 2020),
    ("Baita Adamè", "baita-adame", "rifugio", "Valle Camonica", 2150),
    ("De Marie", "de-marie", "rifugio", "Valle Camonica", 1430),
    ("Colombè", "colombe", "rifugio", "Valle Camonica", 1710),
    ("Maria e Franco", "maria-e-franco", "rifugio", "Valle Camonica", 2574),
    ("Tita Secchi", "tita-secchi", "rifugio", "Valle Camonica", 2367),
    ("Passo di Crocedomini", "passo-crocedomini", "rifugio", "Valle Camonica", 1892),
    ("Tassara - Bazena", "tassara", "rifugio", "Valle Camonica", 1804),
    ("Alpini Monte Cimosco", "alpini-monte-cimosco", "rifugio", "Valle Camonica", 1805),
    ("Elena Tironi a Rosello", "elena-tironi-a-rosello", "rifugio", "Valle Camonica", 1720),
    ("Baita Fontaneto", "baita-fontaneto", "rifugio", "Valle Camonica", 1380),
    ("Valdaione", "valdaione", "rifugio", "Valle Camonica", 1615),
    ("Il Bait", "al-bait", "rifugio", "Valle Camonica", 1300),
    ("Dosso Rotondo", "dosso-rotondo", "ristoro", "Valle Camonica", 1777),
    ("Medelet", "medelet", "rifugio", "Lago d'Iseo", 1566),
    ("Almici", "almici", "rifugio", "Lago d'Iseo", 1865),
    ("Piardi", "piardi", "rifugio", "Val Trompia", 1418),
    ("Valtrompia", "valtrompia", "rifugio", "Val Trompia", 1260),
    ("Monte Stino", "monte-stino", "ristoro", "Val Sabbia", 1416),
    ("Campei de Sima - Granata", "campei-de-sima", "rifugio", "Lago di Garda", 1017),
    ("Pirlo Giorgio allo Spino", "pirlo-giorgio-allo-spino", "rifugio", "Lago di Garda", 1165),
]


def parse_pdf_strings(d: bytes) -> bytes:
    """Estrae il testo dalle stringhe ( ) di un content stream PDF,
    gestendo escape ottali (\\222), escape semplici e parentesi annidate."""
    out = []
    i, n = 0, len(d)
    while i < n:
        if d[i:i + 1] != b'(':
            i += 1
            continue
        j, depth, buf = i + 1, 1, bytearray()
        while j < n and depth > 0:
            ch = d[j:j + 1]
            if ch == b'\\':
                nxt = d[j + 1:j + 2]
                if nxt and nxt in b'01234567':  # escape ottale: fino a 3 cifre
                    k = j + 1
                    oct_digits = b''
                    while k < n and len(oct_digits) < 3 and d[k:k + 1] in b'01234567':
                        oct_digits += d[k:k + 1]
                        k += 1
                    buf.append(int(oct_digits, 8))
                    j = k
                    continue
                mapping = {b'n': b'\n', b'r': b'\r', b't': b'\t',
                           b'(': b'(', b')': b')', b'\\': b'\\'}
                buf += mapping.get(nxt, nxt)
                j += 2
                continue
            if ch == b'(':
                depth += 1
            elif ch == b')':
                depth -= 1
                if depth == 0:
                    j += 1
                    break
            buf += ch
            j += 1
        out.append(bytes(buf))
        i = j
    return b''.join(out)


def extract_full_text() -> str:
    data = PDF.read_bytes()
    streams = re.findall(rb'stream\r?\n(.*?)\r?\nendstream', data, re.S)
    pages = []
    for s in streams:
        try:
            d = zlib.decompress(s)
        except Exception:
            continue
        if d[:3] == b'\xff\xd8\xff' or b'begincmap' in d or b'beginbfchar' in d:
            continue
        if b'BT' not in d:
            continue
        raw = parse_pdf_strings(d)
        t = raw.decode('cp1252', errors='replace')
        if len(t.strip()) > 5:
            pages.append(t)
    text = '\n'.join(pages)
    text = text.replace('\x1f', 'fi')          # legatura custom "fi"
    text = re.sub(r'\s+', ' ', text)
    return text


# Scheda: "1760 m 15 2 h NO 54 SI Rifugio Laeng Accesso: Borno Telefono: 338.2381283"
CARD_RE = re.compile(
    r'(\d{3,4})\s*m\s+'            # quota
    r'(\d{1,3})\s+'                # posti letto
    r'([\d:]+)\s*h\s+'             # tempo di accesso
    r'(SI|NO)\s+'                  # MTB
    r'(\d{1,3})\s+'                # posti a tavola
    r'(SI|NO)\s*'                  # locale invernale
    r'(?:Rifugio|Ristoro)?\s*(.*?)'  # nome (può mancare)
    r'\s*Accesso:\s*'
    r'(.*?)'                       # località di accesso
    r'(?=\s*Telefono:|\s*La scheda|\s*Strada|\s*Cartina|\s*Rif\.|\s*Sentieri|\s*\d{1,3}[A-ZÈ]|$)'
    r'(?:\s*Telefono:\s*([\d\./ ]+))?'
)


def norm(s: str) -> str:
    return re.sub(r'[^a-z0-9]', '', s.lower())


def main():
    text = extract_full_text()
    cards = []
    for m in CARD_RE.finditer(text):
        alt = int(m.group(1))
        if not 900 <= alt <= 3000:
            continue
        cards.append({
            'alt': alt,
            'letti': int(m.group(2)),
            'tempo': m.group(3),
            'mtb': m.group(4) == 'SI',
            'tavola': int(m.group(5)),
            'invernale': m.group(6) == 'SI',
            'nome_grezzo': ' '.join(m.group(7).split()).strip(' -'),
            'accesso': ' '.join(m.group(8).split()).strip(' -'),
            'telefono': (m.group(9) or '').strip(),
        })
    print(f"Schede numeriche trovate nel PDF: {len(cards)}")

    by_alt = {}
    for c in cards:
        by_alt.setdefault(c['alt'], []).append(c)

    rifugi, mancanti = [], []
    used = set()
    for nome, slug, tipo, zona, alt in RIFUGI:
        cand = [c for c in by_alt.get(alt, []) if id(c) not in used]
        card = cand[0] if cand else None
        if card:
            used.add(id(card))
        else:
            mancanti.append(nome)
        rifugi.append({
            'id': slug,
            'nome': nome,
            'tipo': tipo,
            'zona': zona,
            'altitudine': alt,
            'postiLetto': card['letti'] if card else None,
            'postiTavola': card['tavola'] if card else None,
            'tempoCammino': card['tempo'] if card else None,
            'mtb': card['mtb'] if card else None,
            'localeInvernale': card['invernale'] if card else None,
            'accesso': card['accesso'] if card else None,
            'telefono': card['telefono'] if card else None,
        })

    if mancanti:
        print("ATTENZIONE - nessuna scheda abbinata per:", mancanti)
    extra = [c for c in cards if id(c) not in used]
    if extra:
        print("Schede PDF non abbinate:")
        for c in extra:
            print("  ", c)

    OUT.write_text(json.dumps(rifugi, ensure_ascii=False, indent=2))
    print(f"Scritti {len(rifugi)} rifugi in {OUT}")


if __name__ == '__main__':
    main()
