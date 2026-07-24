/* Rifugi Bresciani — app
   Dati: js/data.js (RIFUGI_DATA) — guida "Sentieri Bresciani 2024"
   Mappa: Leaflet + OpenTopoMap/OSM/Esri, cluster. */
'use strict';

/* ---------------- Costanti ---------------- */
const ZONE_COLORS = {
  'Valle Camonica': '#2e6b4e',
  "Lago d'Iseo": '#2e7fb8',
  'Val Trompia': '#7a5ea8',
  'Val Sabbia': '#c26a3d',
  'Lago di Garda': '#3d9aa0',
};

const MESI_BREVI = ['gen', 'feb', 'mar', 'apr', 'mag', 'giu', 'lug', 'ago', 'set', 'ott', 'nov', 'dic'];

const ICONS = {
  quota: '<svg viewBox="0 0 24 24"><path d="M3 20 L10 6 L14 13 L17 8 L21 20 Z" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round"/></svg>',
  letti: '<svg viewBox="0 0 24 24"><path d="M3 18v-6a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2v6M3 18h18M3 18v2M21 18v2M6 10V7a2 2 0 0 1 2-2h8a2 2 0 0 1 2 2v3" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>',
  tavola: '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="9" fill="none" stroke="currentColor" stroke-width="2"/><circle cx="12" cy="12" r="4" fill="none" stroke="currentColor" stroke-width="2"/></svg>',
  cammino: '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="9" fill="none" stroke="currentColor" stroke-width="2"/><path d="M12 7v5l3 3" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>',
  auto: '<svg viewBox="0 0 24 24"><path d="M5 16l1.5-5A2 2 0 0 1 8.4 9.5h7.2a2 2 0 0 1 1.9 1.5L19 16M5 16h14M5 16v3M19 16v3" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"/><circle cx="8" cy="16" r="1.4" fill="currentColor"/><circle cx="16" cy="16" r="1.4" fill="currentColor"/></svg>',
  mtb: '<svg viewBox="0 0 24 24"><circle cx="6" cy="17" r="3.4" fill="none" stroke="currentColor" stroke-width="2"/><circle cx="18" cy="17" r="3.4" fill="none" stroke="currentColor" stroke-width="2"/><path d="M6 17l3.5-8h3L15 17M9.5 9L8 5.5h2.5M13 6l2 5.5" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>',
  neve: '<svg viewBox="0 0 24 24"><path d="M12 3v18M5 6l14 12M19 6L5 18M12 3l-2 2M12 3l2 2M12 21l-2-2M12 21l2-2" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" fill="none"/></svg>',
  tel: '<svg viewBox="0 0 24 24"><path d="M5 4h4l2 5-2.5 1.5a11 11 0 0 0 5 5L15 13l5 2v4a2 2 0 0 1-2 2A16 16 0 0 1 3 6a2 2 0 0 1 2-2" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round"/></svg>',
  mail: '<svg viewBox="0 0 24 24"><rect x="3" y="5" width="18" height="14" rx="2" fill="none" stroke="currentColor" stroke-width="2"/><path d="M3 7l9 6 9-6" fill="none" stroke="currentColor" stroke-width="2"/></svg>',
  pin: '<svg viewBox="0 0 24 24"><path d="M12 21s-7-6.2-7-11a7 7 0 0 1 14 0c0 4.8-7 11-7 11z" fill="none" stroke="currentColor" stroke-width="2"/><circle cx="12" cy="10" r="2.6" fill="none" stroke="currentColor" stroke-width="2"/></svg>',
  ext: '<svg viewBox="0 0 24 24"><path d="M14 4h6v6M20 4L11 13M9 5H6a2 2 0 0 0-2 2v11a2 2 0 0 0 2 2h11a2 2 0 0 0 2-2v-3" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>',
  sentiero: '<svg viewBox="0 0 24 24"><path d="M4 20c3-1 2-4 5-5s3 2 6 0 1-5 5-6" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-dasharray="1 3.5"/></svg>',
  aperto: '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="4" fill="currentColor"/><path d="M12 2v3M12 19v3M2 12h3M19 12h3M4.9 4.9l2.2 2.2M16.9 16.9l2.2 2.2M19.1 4.9l-2.2 2.2M7.1 16.9l-2.2 2.2" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>',
};

/* ---------------- Utility ---------------- */
const $ = (sel) => document.querySelector(sel);

function minutiDi(tempo) {
  if (tempo == null) return null;
  const [h, m] = String(tempo).split(':');
  return parseInt(h || '0', 10) * 60 + parseInt(m || '0', 10);
}

function fmtTempo(tempo) {
  const min = minutiDi(tempo);
  if (min == null) return 'n.d.';
  if (min === 0) return 'in auto';
  const h = Math.floor(min / 60), m = min % 60;
  return m ? `${h}:${String(m).padStart(2, '0')} h` : `${h} h`;
}

function fmtLetti(v) {
  return v ? String(v) : '—';
}

function oggiAperto(r) {
  if (!r.aperturaMesi) return false;
  const now = new Date();
  const giorni = r.aperturaMesi[String(now.getMonth() + 1)];
  return Array.isArray(giorni) && giorni.includes(now.getDate());
}

function normTxt(s) {
  return (s || '').toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '');
}

function telefonoPrincipale(r) {
  if (r.telefono) return r.telefono;
  if (r.telefoni) {
    const vals = Object.values(r.telefoni);
    if (vals.length) return vals[0];
  }
  return null;
}

function telHref(t) {
  return 'tel:' + String(t).replace(/[^\d+]/g, '');
}

function esc(s) {
  return String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
}

/* ---------------- Dataset ---------------- */
/* Rifugi e ristori della guida + bivacchi OpenStreetMap.
   Ai bivacchi viene assegnata la zona in base al comune, quando noto. */
const ZONA_BY_COMUNE = {};
for (const r of RIFUGI_DATA) {
  if (r.comune) ZONA_BY_COMUNE[normTxt(r.comune)] = r.zona;
}
const BIVACCHI = (typeof BIVACCHI_DATA !== 'undefined' ? BIVACCHI_DATA : []).map((b) => ({
  ...b,
  zona: ZONA_BY_COMUNE[normTxt(b.comune)] || null,
}));
const ALL_DATA = RIFUGI_DATA.concat(BIVACCHI);

const BIVACCO_COLOR = '#8a5a2e';

/* ---------------- Stato ---------------- */
const state = {
  q: '',
  zone: new Set(),
  tipo: 'tutti',
  altMin: 1000,
  altMax: 2600,
  lettiMin: 0,
  tempoMax: 240,
  auto: false,
  mtb: false,
  invernale: false,
  aperto: false,
  sort: 'nome',
  selectedId: null,
};

/* ---------------- Mappa ---------------- */
const map = L.map('map', { zoomControl: false }).setView([45.95, 10.35], 10);
L.control.zoom({ position: 'topright' }).addTo(map);

const layers = {
  'Rilievi (OpenTopoMap)': L.tileLayer('https://{s}.tile.opentopomap.org/{z}/{x}/{y}.png', {
    maxZoom: 17,
    attribution: '© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> · © <a href="https://opentopomap.org">OpenTopoMap</a> (CC-BY-SA)',
  }),
  'Mappa (OSM)': L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
    maxZoom: 19,
    attribution: '© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
  }),
  'Satellite': L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}', {
    maxZoom: 18,
    attribution: '© Esri, Maxar, Earthstar Geographics',
  }),
};
layers['Rilievi (OpenTopoMap)'].addTo(map);

/* sentieri: layer vettoriale CAI della guida (cliccabile) + overlay raster con la rete completa */
const sentieriGroup = L.layerGroup().addTo(map);
const waymarked = L.tileLayer('https://tile.waymarkedtrails.org/hiking/{z}/{x}/{y}.png', {
  maxZoom: 18,
  opacity: 0.8,
  attribution: '© <a href="https://www.waymarkedtrails.org">Waymarked Trails</a> (CC-BY-SA)',
});
const layerControl = L.control.layers(layers, {
  'Rete sentieristica completa': waymarked,
}, { position: 'topright', collapsed: true }).addTo(map);

fetch('data/sentieri.geojson')
  .then((r) => (r.ok ? r.json() : Promise.reject(new Error('HTTP ' + r.status))))
  .then((gj) => {
    if (!gj.features || !gj.features.length) return;
    L.geoJSON(gj, {
      style: { color: '#c0392b', weight: 2.2, opacity: 0.85, dashArray: '5 4' },
      onEachFeature: (f, layer) => {
        const p = f.properties || {};
        const titolo = p.ref ? `Sentiero ${esc(p.ref)}` : esc(p.name || 'Sentiero');
        const sotto = p.ref && p.name ? `<div class="popup-meta">${esc(p.name)}</div>` : '';
        layer.bindPopup(
          `<div class="popup-name">${titolo}</div>${sotto}` +
          `<div class="popup-meta"><a href="${p.osm}" target="_blank" rel="noopener">Dettagli su OpenStreetMap</a></div>`,
          { closeButton: false }
        );
      },
    }).addTo(sentieriGroup);
    layerControl.addOverlay(sentieriGroup, 'Sentieri della guida');
  })
  .catch(() => { /* sentieri non disponibili: la mappa resta usabile */ });

const cluster = L.markerClusterGroup({
  maxClusterRadius: 42,
  spiderfyOnMaxZoom: true,
  iconCreateFunction: (c) => L.divIcon({
    html: `<div class="marker-cluster-custom" style="width:38px;height:38px">${c.getChildCount()}</div>`,
    className: '',
    iconSize: [38, 38],
  }),
});
map.addLayer(cluster);

const markersById = new Map();

function popupMeta(r) {
  if (r.tipo === 'bivacco') {
    return `${r.altitudine ? r.altitudine + ' m · ' : ''}Bivacco non custodito${r.postiLetto ? ` · ${r.postiLetto} posti` : ''}`;
  }
  return `${r.altitudine} m · ${esc(r.zona)}${r.postiLetto ? ` · ${r.postiLetto} letti` : ''}`;
}

function makeMarker(r) {
  const isBiv = r.tipo === 'bivacco';
  const color = ZONE_COLORS[r.zona] || (isBiv ? BIVACCO_COLOR : '#2e6b4e');
  const icon = L.divIcon({
    className: '',
    html: isBiv
      ? `<div class="biv-marker" data-id="${r.id}" style="--m-color:${color}"></div>`
      : `<div class="rif-marker ${r.tipo === 'ristoro' ? 'ristoro' : ''}" data-id="${r.id}" style="--m-color:${color}"></div>`,
    iconSize: [15, 15],
    iconAnchor: [7.5, 7.5],
  });
  const m = L.marker([r.lat, r.lng], { icon, title: r.nome, riseOnHover: true });
  m.bindPopup(`
    <div class="popup-name">${esc(r.nome)}</div>
    <div class="popup-meta">${popupMeta(r)}</div>
    <button class="popup-btn" data-open="${r.id}">Apri la scheda</button>
  `, { closeButton: false, offset: [0, -6] });
  return m;
}

map.on('popupopen', (e) => {
  const btn = e.popup.getElement().querySelector('[data-open]');
  if (btn) btn.addEventListener('click', () => {
    map.closePopup();
    select(btn.dataset.open, { fromMap: true, pan: false });
  });
});

/* ---------------- Filtri ---------------- */
function matches(r) {
  if (state.q) {
    const hay = normTxt([r.nome, r.accesso, r.comune, r.localita, r.valle, r.zona].filter(Boolean).join(' '));
    if (!hay.includes(normTxt(state.q))) return false;
  }
  if (state.tipo !== 'tutti' && r.tipo !== state.tipo) return false;
  // bivacchi: solo filtri zona e quota (gli altri riguardano strutture custodite)
  if (r.tipo === 'bivacco') {
    if (state.zone.size && (!r.zona || !state.zone.has(r.zona))) return false;
    if (r.altitudine != null && (r.altitudine < state.altMin || r.altitudine > state.altMax)) return false;
    return true;
  }
  if (state.zone.size && !state.zone.has(r.zona)) return false;
  if (r.altitudine < state.altMin || r.altitudine > state.altMax) return false;
  if (state.lettiMin > 0 && (r.postiLetto || 0) < state.lettiMin) return false;
  const min = minutiDi(r.tempoCammino);
  if (min != null && min > state.tempoMax) return false;
  if (state.auto && !(min != null && min <= 10)) return false;
  if (state.mtb && !r.mtb) return false;
  if (state.invernale && !r.localeInvernale) return false;
  if (state.aperto && !oggiAperto(r)) return false;
  return true;
}

function sortRifugi(list) {
  const by = {
    nome: (a, b) => a.nome.localeCompare(b.nome, 'it'),
    altitudine: (a, b) => (b.altitudine || 0) - (a.altitudine || 0),
    letti: (a, b) => (b.postiLetto || 0) - (a.postiLetto || 0),
    cammino: (a, b) => (minutiDi(a.tempoCammino) ?? 999) - (minutiDi(b.tempoCammino) ?? 999),
  };
  return [...list].sort(by[state.sort] || by.nome);
}

/* ---------------- Render ---------------- */
function cardBivacco(r) {
  const color = ZONE_COLORS[r.zona] || BIVACCO_COLOR;
  return `
  <li class="card ${state.selectedId === r.id ? 'selected' : ''}" data-id="${r.id}" style="--chip-color:${color}">
    <div class="card-top">
      <div>
        <div class="card-name"><span class="tipo-bivacco">Bivacco</span> ${esc(r.nome)}</div>
        <div class="card-place">${esc(r.comune || 'Non custodito')}</div>
      </div>
      <span class="card-zone">${esc(r.zona || 'Bivacco')}</span>
    </div>
    <div class="card-stats">
      <span class="stat">${ICONS.quota}<b>${r.altitudine ?? '—'}</b>&nbsp;m</span>
      <span class="stat">${ICONS.letti}<b>${fmtLetti(r.postiLetto)}</b>&nbsp;posti</span>
    </div>
  </li>`;
}

function render() {
  const filtered = sortRifugi(ALL_DATA.filter(matches));

  // markers
  cluster.clearLayers();
  const ms = [];
  for (const r of filtered) {
    if (!markersById.has(r.id)) markersById.set(r.id, makeMarker(r));
    ms.push(markersById.get(r.id));
  }
  cluster.addLayers(ms);

  // count
  $('#count').textContent = filtered.length === ALL_DATA.length
    ? `${ALL_DATA.length} strutture`
    : `${filtered.length} di ${ALL_DATA.length} strutture`;

  // list
  const ul = $('#list');
  ul.innerHTML = filtered.map((r) => {
    if (r.tipo === 'bivacco') return cardBivacco(r);
    const color = ZONE_COLORS[r.zona] || '#2e6b4e';
    const flags = [];
    if (oggiAperto(r)) flags.push('<span class="flag open">Aperto oggi</span>');
    if (minutiDi(r.tempoCammino) != null && minutiDi(r.tempoCammino) <= 10) flags.push('<span class="flag on">Auto</span>');
    if (r.mtb) flags.push('<span class="flag on">MTB</span>');
    if (r.localeInvernale) flags.push('<span class="flag on">Loc. invernale</span>');
    return `
    <li class="card ${state.selectedId === r.id ? 'selected' : ''}" data-id="${r.id}" style="--chip-color:${color}">
      <div class="card-top">
        <div>
          <div class="card-name">${r.tipo === 'ristoro' ? '<span class="tipo-ristoro">Ristoro</span> ' : ''}${esc(r.nome)}</div>
          <div class="card-place">${esc(r.accesso || r.comune || '')}</div>
        </div>
        <span class="card-zone">${esc(r.zona)}</span>
      </div>
      <div class="card-stats">
        <span class="stat">${ICONS.quota}<b>${r.altitudine}</b>&nbsp;m</span>
        <span class="stat">${ICONS.letti}<b>${fmtLetti(r.postiLetto)}</b>&nbsp;letti</span>
        <span class="stat">${ICONS.cammino}<b>${fmtTempo(r.tempoCammino)}</b></span>
      </div>
      ${flags.length ? `<div class="card-flags">${flags.join('')}</div>` : ''}
    </li>`;
  }).join('');

  $('#listEmpty').hidden = filtered.length > 0;

  // keep selection visible
  if (state.selectedId) {
    const el = ul.querySelector(`[data-id="${state.selectedId}"]`);
    if (el) el.scrollIntoView({ block: 'nearest' });
  }
}

/* ---------------- Selezione e dettaglio ---------------- */
function select(id, { fromMap = false, pan = true } = {}) {
  const r = ALL_DATA.find((x) => x.id === id);
  if (!r) return;
  state.selectedId = id;
  history.replaceState(null, '', '#' + id);

  document.querySelectorAll('.card.selected').forEach((c) => c.classList.remove('selected'));
  const card = document.querySelector(`.card[data-id="${id}"]`);
  if (card) {
    card.classList.add('selected');
    card.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
  }

  markersById.forEach((m, k) => {
    const el = m.getElement()?.querySelector('.rif-marker, .biv-marker');
    if (el) el.classList.toggle('selected', k === id);
  });

  if (pan || !fromMap) {
    map.flyTo([r.lat, r.lng], Math.max(map.getZoom(), 12), { duration: 0.8 });
  }
  openDetail(r);
}

function flagHtml(cond, icon, label, cls = '') {
  return `<span class="d-flag ${cond ? 'on' : ''} ${cls}" title="${esc(label)}">${icon}${esc(label)}</span>`;
}

function openDetailBivacco(r) {
  $('#detail').innerHTML = `
    <div class="detail-hero">
      <button class="detail-close" id="detailClose" aria-label="Chiudi">✕</button>
      <div class="detail-hero-text">
        <div class="d-zone">Bivacco non custodito${r.zona ? ' · ' + esc(r.zona) : ''}</div>
        <h2>${esc(r.nome)}</h2>
      </div>
    </div>
    <div class="detail-body">
      <div class="d-stats">
        <div class="d-stat"><div class="v">${r.altitudine ?? '—'}</div><div class="k">quota m</div></div>
        <div class="d-stat"><div class="v">${fmtLetti(r.postiLetto)}</div><div class="k">posti</div></div>
      </div>

      <div class="d-section">
        <h3>Il bivacco</h3>
        <div class="d-desc">Struttura non custodita: i posti sono liberi fino a esaurimento. Porta sacco a pelo, acqua, cibo e tutto il necessario per la notte, e lascia il posto in ordine.</div>
      </div>

      <div class="d-actions">
        <a class="btn btn-primary" href="https://www.google.com/maps/dir/?api=1&destination=${r.lat},${r.lng}" target="_blank" rel="noopener">${ICONS.pin}Indicazioni</a>
        <a class="btn btn-ghost" href="${esc(r.url)}" target="_blank" rel="noopener">${ICONS.ext}Scheda OSM</a>
      </div>

      <p class="d-note">Posizione e dati da OpenStreetMap (© contributor, ODbL): verifica sempre le condizioni del bivacco e del meteo prima di partire.</p>
    </div>
  `;

  $('#detail').hidden = false;
  $('#detailOverlay').hidden = false;
  $('#detailClose').addEventListener('click', closeDetail);
}

function openDetail(r) {
  if (r.tipo === 'bivacco') return openDetailBivacco(r);
  const color = ZONE_COLORS[r.zona] || '#2e6b4e';
  const tel = telefonoPrincipale(r);
  const aperto = oggiAperto(r);
  const min = minutiDi(r.tempoCammino);

  const accessi = (r.accessi || []).map((a) => `
    <div class="d-accesso">
      ${ICONS.sentiero}
      <span class="da">da ${esc(a.da)}</span>
      <span class="meta">${a.tempo ? esc(a.tempo) + ' h' : ''}${a.dislivello ? ' · ' + esc(a.dislivello) : ''}${a.sentiero ? ' · sent. ' + esc(a.sentiero) : ''}</span>
    </div>`).join('');

  const telefoni = r.telefoni
    ? Object.entries(r.telefoni).map(([k, v]) => `
      <a class="d-contact" href="${telHref(v)}">${ICONS.tel}<span>${esc(v)} <small style="color:var(--ink-faint)">· ${esc(k.replace('TEL. ', '').toLowerCase())}</small></span></a>`).join('')
    : (tel ? `<a class="d-contact" href="${telHref(tel)}">${ICONS.tel}<span>${esc(tel)}</span></a>` : '');

  $('#detail').innerHTML = `
    <div class="detail-hero">
      ${r.foto ? `<img src="${esc(r.foto)}" alt="Foto del rifugio ${esc(r.nome)}" loading="lazy" onerror="this.remove()">` : ''}
      <button class="detail-close" id="detailClose" aria-label="Chiudi">✕</button>
      <div class="detail-hero-text">
        <div class="d-zone">${esc(r.zona)}${r.tipo === 'ristoro' ? ' · ristoro' : ''}</div>
        <h2>${esc(r.nome)}</h2>
      </div>
    </div>
    <div class="detail-body">
      <div class="d-stats">
        <div class="d-stat"><div class="v">${r.altitudine}</div><div class="k">quota m</div></div>
        <div class="d-stat"><div class="v">${fmtLetti(r.postiLetto)}</div><div class="k">posti letto</div></div>
        <div class="d-stat"><div class="v">${r.postiTavola ?? '—'}</div><div class="k">posti tavola</div></div>
        <div class="d-stat"><div class="v">${fmtTempo(r.tempoCammino)}</div><div class="k">cammino</div></div>
      </div>

      <div class="d-flags">
        ${aperto ? `<span class="d-flag open">${ICONS.aperto}Aperto oggi</span>` : ''}
        ${flagHtml(min != null && min <= 10, ICONS.auto, 'Raggiungibile in auto')}
        ${flagHtml(!!r.mtb, ICONS.mtb, 'Adatto in MTB')}
        ${flagHtml(!!r.localeInvernale, ICONS.neve, 'Locale invernale')}
      </div>

      ${r.apertura ? `
      <div class="d-section">
        <h3>Periodi di apertura</h3>
        <div class="d-desc">${esc(r.apertura)} <span style="color:var(--ink-faint)">(indicativi, verifica telefonica)</span></div>
      </div>` : ''}

      ${r.descrizione ? `
      <div class="d-section">
        <h3>Il rifugio</h3>
        <div class="d-desc">${esc(r.descrizione)}</div>
      </div>` : ''}

      <div class="d-section">
        <h3>Accesso</h3>
        ${accessi || `<div class="d-accesso">${ICONS.sentiero}<span class="da">${esc(r.accesso || '—')}</span><span class="meta">${fmtTempo(r.tempoCammino)}</span></div>`}
      </div>

      ${(telefoni || r.email) ? `
      <div class="d-section">
        <h3>Contatti e prenotazioni</h3>
        <div class="d-contacts">
          ${telefoni}
          ${r.email ? `<a class="d-contact" href="mailto:${esc(r.email)}">${ICONS.mail}<span>${esc(r.email)}</span></a>` : ''}
        </div>
      </div>` : ''}

      <div class="d-actions">
        <a class="btn btn-primary" href="https://www.google.com/maps/dir/?api=1&destination=${r.lat},${r.lng}" target="_blank" rel="noopener">${ICONS.pin}Indicazioni</a>
        ${r.url ? `<a class="btn btn-ghost" href="${esc(r.url)}" target="_blank" rel="noopener">${ICONS.ext}Scheda ufficiale</a>` : ''}
      </div>

      <p class="d-note">Dati dalla guida “Sentieri Bresciani 2024” (Provincia di Brescia) e da rifugi.lombardia.it. Prenota sempre in anticipo e segnala il tuo orario di arrivo.</p>
    </div>
  `;

  $('#detail').hidden = false;
  $('#detailOverlay').hidden = false;
  $('#detailClose').addEventListener('click', closeDetail);
}

function closeDetail() {
  $('#detail').hidden = true;
  $('#detailOverlay').hidden = true;
  state.selectedId = null;
  history.replaceState(null, '', location.pathname);
  document.querySelectorAll('.card.selected').forEach((c) => c.classList.remove('selected'));
  markersById.forEach((m) => m.getElement()?.querySelector('.rif-marker, .biv-marker')?.classList.remove('selected'));
}

/* ---------------- Init UI ---------------- */
function initZoneChips() {
  const zone = [...new Set(RIFUGI_DATA.map((r) => r.zona))].sort();
  $('#zoneChips').innerHTML = zone.map((z) =>
    `<button class="chip" data-zona="${esc(z)}" style="--chip-color:${ZONE_COLORS[z] || '#2e6b4e'}">${esc(z)}</button>`).join('');
  $('#zoneChips').addEventListener('click', (e) => {
    const b = e.target.closest('.chip');
    if (!b) return;
    b.classList.toggle('active');
    const z = b.dataset.zona;
    state.zone.has(z) ? state.zone.delete(z) : state.zone.add(z);
    render();
  });
}

function initLegend() {
  const rows = Object.entries(ZONE_COLORS).map(([z, c]) =>
    `<div class="legend-row"><span class="legend-dot" style="background:${c}"></span>${esc(z)}</div>`).join('');
  $('#legend').innerHTML = `
    <div class="legend-title">Zone</div>${rows}
    <div class="legend-row" style="margin-top:6px"><span class="legend-dot sq" style="background:#8a968e"></span>quadrato = ristoro</div>
    <div class="legend-row"><span class="legend-tri" style="background:${BIVACCO_COLOR}"></span>triangolo = bivacco</div>
    <div class="legend-row"><span class="legend-line"></span>sentiero CAI (cliccabile)</div>`;
}

function fmtMinutiLabel(min) {
  if (min >= 240) return 'qualsiasi';
  if (min === 0) return 'in auto';
  const h = Math.floor(min / 60), m = min % 60;
  return '≤ ' + (m ? `${h}:${String(m).padStart(2, '0')} h` : `${h} h`);
}

function paintRange(input) {
  const pct = ((input.value - input.min) / (input.max - input.min)) * 100;
  input.style.setProperty('--pct', pct + '%');
}

function initFilters() {
  // tipo
  $('#tipoSeg').addEventListener('click', (e) => {
    const b = e.target.closest('button');
    if (!b) return;
    $('#tipoSeg').querySelectorAll('button').forEach((x) => x.classList.toggle('active', x === b));
    state.tipo = b.dataset.tipo;
    render();
  });

  // quota (dual)
  const altMin = $('#altMin'), altMax = $('#altMax'), altFill = $('#altFill'), altLabel = $('#altLabel');
  function syncAlt(from) {
    let a = +altMin.value, b = +altMax.value;
    if (a > b) {
      if (from === altMin) { b = a; altMax.value = b; } else { a = b; altMin.value = a; }
    }
    state.altMin = a; state.altMax = b;
    const p1 = ((a - 1000) / 1600) * 100, p2 = ((b - 1000) / 1600) * 100;
    altFill.style.left = p1 + '%';
    altFill.style.width = (p2 - p1) + '%';
    altLabel.textContent = `${a}–${b} m`;
    render();
  }
  altMin.addEventListener('input', () => syncAlt(altMin));
  altMax.addEventListener('input', () => syncAlt(altMax));

  // letti
  const letti = $('#lettiMin'), lettiLabel = $('#lettiLabel');
  letti.addEventListener('input', () => {
    state.lettiMin = +letti.value;
    lettiLabel.textContent = state.lettiMin ? `almeno ${state.lettiMin}` : 'qualsiasi';
    paintRange(letti);
    render();
  });

  // tempo
  const tempo = $('#tempoMax'), tempoLabel = $('#tempoLabel');
  tempo.addEventListener('input', () => {
    state.tempoMax = +tempo.value;
    tempoLabel.textContent = fmtMinutiLabel(state.tempoMax);
    paintRange(tempo);
    render();
  });

  // toggle
  [['tglAuto', 'auto'], ['tglMtb', 'mtb'], ['tglInvernale', 'invernale'], ['tglAperto', 'aperto']].forEach(([id, key]) => {
    $('#' + id).addEventListener('click', (e) => {
      state[key] = !state[key];
      e.currentTarget.classList.toggle('active', state[key]);
      render();
    });
  });

  // ricerca
  $('#search').addEventListener('input', (e) => {
    state.q = e.target.value.trim();
    render();
  });

  // sort
  $('#sort').addEventListener('change', (e) => {
    state.sort = e.target.value;
    render();
  });

  // reset
  $('#resetFilters').addEventListener('click', () => {
    Object.assign(state, {
      q: '', tipo: 'tutti', altMin: 1000, altMax: 2600, lettiMin: 0, tempoMax: 240,
      auto: false, mtb: false, invernale: false, aperto: false,
    });
    state.zone.clear();
    $('#search').value = '';
    $('#tipoSeg').querySelectorAll('button').forEach((x) => x.classList.toggle('active', x.dataset.tipo === 'tutti'));
    document.querySelectorAll('#zoneChips .chip').forEach((c) => c.classList.remove('active'));
    document.querySelectorAll('.toggle').forEach((t) => t.classList.remove('active'));
    altMin.value = 1000; altMax.value = 2600;
    letti.value = 0; tempo.value = 240;
    lettiLabel.textContent = 'qualsiasi';
    tempoLabel.textContent = fmtMinutiLabel(240);
    paintRange(letti); paintRange(tempo);
    syncAlt();
  });

  // mobile
  $('#btnFilters').addEventListener('click', () => $('#filtersPanel').classList.toggle('open'));

  // init labels
  syncAlt();
  lettiLabel.textContent = 'qualsiasi';
  tempoLabel.textContent = fmtMinutiLabel(240);
  paintRange(letti); paintRange(tempo);
}

/* ---------------- Avvio ---------------- */
function init() {
  initZoneChips();
  initLegend();
  initFilters();

  $('#list').addEventListener('click', (e) => {
    const card = e.target.closest('.card');
    if (card) select(card.dataset.id);
  });

  $('#detailOverlay').addEventListener('click', closeDetail);
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && !$('#detail').hidden) closeDetail();
  });

  render();

  const bounds = L.latLngBounds(ALL_DATA.filter((r) => r.lat).map((r) => [r.lat, r.lng]));
  map.fitBounds(bounds.pad(0.08));

  // deep link #id
  if (location.hash.length > 1) {
    const id = location.hash.slice(1);
    if (ALL_DATA.some((r) => r.id === id)) select(id);
  }
}

init();
