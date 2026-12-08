/* ---------- Langue de l'appareil ---------- */
const el = id => document.getElementById(id);
const deux = n => String(n).padStart(2, "0");
const esc = t => String(t).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const LOCALE = new URLSearchParams(location.search).get("lang") || (navigator.languages && navigator.languages[0]) || navigator.language || "en";
const LANG = LOCALE.toLowerCase().split("-")[0];
const ord_en = p => p + (p === 1 ? "st" : p === 2 ? "nd" : p === 3 ? "rd" : "th");
const TEXTES = {
  fr: { hc: "heure à confirmer", err: "Calendrier indisponible", classement: "Classement", lead: y => `Leader du championnat ${y}`, suite: "Ensuite", tba: "Lieu à confirmer", live: "En direct", fin: "Saison terminée", manche: (n, t) => `Manche ${n} sur ${t}`, u: ["jours", "heures", "minutes", "secondes"],
        moi: "Chez vous", ici: "heure locale", now: "Maintenant", start: "Début des courses", n: "N°", pts: "points",
        rang: (p, y) => `${p}e du championnat ${y}` },
  en: { hc: "time TBC", err: "Schedule unavailable", classement: "Standings", lead: y => `${y} points leader`, suite: "Next", tba: "Venue TBA", live: "Live", fin: "Season over", manche: (n, t) => `Round ${n} of ${t}`, u: ["days", "hours", "minutes", "seconds"],
        moi: "Your time", ici: "local time", now: "Now", start: "Race start", n: "No.", pts: "points",
        rang: (p, y) => `${ord_en(p)} in the ${y} championship` },
  es: { hc: "hora por confirmar", err: "Calendario no disponible", classement: "Clasificación", lead: y => `Líder del campeonato ${y}`, suite: "Después", tba: "Sede por confirmar", live: "En directo", fin: "Temporada terminada", manche: (n, t) => `Ronda ${n} de ${t}`, u: ["días", "horas", "minutos", "segundos"],
        moi: "Tu hora", ici: "hora local", now: "Ahora", start: "Inicio de las carreras", n: "N.º", pts: "puntos",
        rang: (p, y) => `${p}.º del campeonato ${y}` },
  de: { hc: "Uhrzeit folgt", err: "Zeitplan nicht verfügbar", classement: "Wertung", lead: y => `Tabellenführer ${y}`, suite: "Danach", tba: "Ort folgt", live: "Live", fin: "Saison beendet", manche: (n, t) => `Lauf ${n} von ${t}`, u: ["Tage", "Stunden", "Minuten", "Sekunden"],
        moi: "Deine Zeit", ici: "Ortszeit", now: "Jetzt", start: "Rennstart", n: "Nr.", pts: "Punkte",
        rang: (p, y) => `${p}. der Meisterschaft ${y}` },
  it: { hc: "orario da confermare", err: "Calendario non disponibile", classement: "Classifica", lead: y => `Leader del campionato ${y}`, suite: "Poi", tba: "Sede da definire", live: "In diretta", fin: "Stagione conclusa", manche: (n, t) => `Gara ${n} di ${t}`, u: ["giorni", "ore", "minuti", "secondi"],
        moi: "Il tuo orario", ici: "ora locale", now: "Adesso", start: "Inizio delle gare", n: "N.", pts: "punti",
        rang: (p, y) => `${p}º nel campionato ${y}` },
  pt: { hc: "horário a confirmar", err: "Calendário indisponível", classement: "Classificação", lead: y => `Líder do campeonato ${y}`, suite: "Depois", tba: "Local a definir", live: "Ao vivo", fin: "Temporada encerrada", manche: (n, t) => `Etapa ${n} de ${t}`, u: ["dias", "horas", "minutos", "segundos"],
        moi: "Seu horário", ici: "hora local", now: "Agora", start: "Início das corridas", n: "N.º", pts: "pontos",
        rang: (p, y) => `${p}.º no campeonato ${y}` },
  nl: { hc: "tijd volgt", err: "Kalender niet beschikbaar", classement: "Klassement", lead: y => `Leider van het kampioenschap ${y}`, suite: "Daarna", tba: "Locatie volgt", live: "Live", fin: "Seizoen voorbij", manche: (n, t) => `Ronde ${n} van ${t}`, u: ["dagen", "uren", "minuten", "seconden"],
        moi: "Jouw tijd", ici: "lokale tijd", now: "Nu", start: "Start van de races", n: "Nr.", pts: "punten",
        rang: (p, y) => `${p}e in het kampioenschap ${y}` }
};
const T = TEXTES[LANG] || TEXTES.en;
document.documentElement.lang = TEXTES[LANG] ? LANG : "en";
const fmtOk = l => { try { new Intl.DateTimeFormat(l); return l; } catch { return "en-US"; } };
const REGION = (LOCALE.split("-")[1] || "").toUpperCase();
// langue non traduite -> textes ET dates en anglais (régional : en-US ou en-GB)
const LOC = TEXTES[LANG] ? fmtOk(LOCALE) : (REGION === "US" || !REGION ? "en-US" : "en-GB");

/* ---------- Manches ---------- */
const DUREE = 4 * 3600 * 1000; // la manche suivante prend le relais 4 h après le départ des courses
// ---------- Calendrier : lu dans schedule.json, rempli automatiquement depuis le site officiel supermotocross.com ----------
const CLE_PLAN = "plan-v1";
const NOMS_SERIES = { sx: "Supercross", mx: "Pro Motocross", smx: "SMX World Championship" };
const ABR = { sx: "SX", mx: "MX", smx: "SMX" };
let MANCHES = [];
const nomSerie = m => `${NOMS_SERIES[m.serie] || m.serie} ${m.saison}`;
const dansSerie = m => MANCHES.filter(x => x.serie === m.serie && x.saison === m.saison);
const choisir = t => { const i = MANCHES.findIndex(m => t < m.debut + DUREE); return i < 0 ? MANCHES.length - 1 : i; };

function demarrer(plan) {
MANCHES = plan.manches.map(m => ({ ...m, debut: Date.parse(m.debut) })).filter(m => !isNaN(m.debut)).sort((a, b) => a.debut - b.debut);
if (!MANCHES.length) { el("titre").textContent = T.err; return; }

const H24 = /^h2/.test(new Intl.DateTimeFormat(LOC, { hour: "numeric" }).resolvedOptions().hourCycle || ""); // 24 h -> 01:00 ; 12 h -> 1:00 AM
const complet = (tz, sec) => new Intl.DateTimeFormat(LOC, {
  timeZone: tz || tzMoi, weekday: "long", day: "numeric", month: "long", year: "numeric",
  hour: H24 ? "2-digit" : "numeric", minute: "2-digit", ...(sec ? { second: "2-digit" } : {})
});
// ?tz=Asia/Tokyo : pour tester un autre fuseau (sinon, le fuseau de l'appareil)
const tzMoi = (() => {
  const t = new URLSearchParams(location.search).get("tz");
  try { if (t) { new Intl.DateTimeFormat("en", { timeZone: t }); return t; } } catch {}
  return Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC";
})();

// textes fixes
["j", "h", "m", "s"].forEach((k, i) => el("u-" + k).textContent = T.u[i]);
document.querySelectorAll(".t-now").forEach(e => e.textContent = T.now);
document.querySelectorAll(".t-start").forEach(e => e.textContent = T.start);
el("h-moi").textContent = T.moi;

let idx = -1, CIBLE = 0, fNowMoi, fNowLieu;
// rejoue l'animation d'entrée (appelé à chaque changement de manche)
function rejouer() {
  document.querySelectorAll(".hero, .case, .fuseau, .suite").forEach(e => { e.style.animation = "none"; void e.offsetWidth; e.style.animation = ""; });
}
const nomFuseau = tz => { try { return new Intl.DateTimeFormat(LOC, { timeZone: tz, timeZoneName: "short" }).formatToParts(Date.now()).find(x => x.type === "timeZoneName").value; } catch { return tz.replace(/_/g, " "); } };
function appliquer(i) {
  const changement = idx >= 0;
  el("tz-moi").textContent = nomFuseau(tzMoi);
  idx = i;
  const m = MANCHES[i];
  CIBLE = m.debut;
  const serie = dansSerie(m), pos = serie.indexOf(m);
  el("saison").textContent = nomSerie(m);
  el("manche").textContent = T.manche(pos + 1, serie.length);
  el("titre").textContent = m.titre;
  const jour = new Intl.DateTimeFormat(LOC, { timeZone: m.tz, day: "numeric", month: "long" }).format(CIBLE);
  el("lieu").textContent = m.ville ? `${jour} · ${m.ville} · ${m.stade}` : `${jour} · ${T.tba}`;
  const CAT = { w: "250SX West", e: "250SX East" };
  const BADGE_TC = '<span class="badge tc">Triple Crown</span>', BADGE_SD = '<span class="badge sd">Showdown</span>';
  const estSD = x => x.sd || x.cat === "s";   // Showdown = West + East réunis sur la même course
  el("badges").innerHTML = (CAT[m.cat] ? `<span class="badge cat">${CAT[m.cat]}</span>` : "") + (estSD(m) ? BADGE_SD : "") + (m.tc ? BADGE_TC : "");
  // barre de progression
  const prog = el("progres");
  prog.style.gridTemplateColumns = `repeat(${serie.length}, 1fr)`;
  prog.innerHTML = serie.map((x, k) => `<i class="${k < pos ? "fait" : k === pos ? "now" : ""}" title="${k + 1} · ${esc(x.titre)}"></i>`).join("");
  // prochaines manches
  const suite = el("suite"), prochaines = MANCHES.slice(i + 1, i + 4);
  suite.hidden = prochaines.length === 0;
  suite.innerHTML = prochaines.length ? `<span>${T.suite}</span>` + prochaines.map((n, k) => {
    const d = new Intl.DateTimeFormat(LOC, { timeZone: n.tz, day: "numeric", month: "short" }).format(n.debut);
    const num = dansSerie(n).indexOf(n) + 1;
    return `<div class="puce"><b>${n.serie !== m.serie ? ABR[n.serie] + " " + num : num}</b>${esc(n.titre)}<em>${d}</em>${(estSD(n) ? BADGE_SD : "") + (n.tc ? BADGE_TC : "")}</div>`;
  }).join("") : "";
  el("h-lieu").textContent = m.ici || T.tba;
  el("tz-lieu").textContent = m.ici ? T.ici : nomFuseau(m.tz);
  fNowMoi = complet(null, true); fNowLieu = complet(m.tz, true);
  el("cible-moi").textContent = complet(null, false).format(CIBLE) + (m.hf === false ? ` · ${T.hc}` : "");
  el("cible-lieu").textContent = complet(m.tz, false).format(CIBLE) + (m.hf === false ? ` · ${T.hc}` : "");
  el("compteur").hidden = false; el("fini").hidden = true;
  if (changement) rejouer();
}

// on ne touche au DOM que si le texte change (moins de repaint)
const N = { nowMoi: el("now-moi"), nowLieu: el("now-lieu"), j: el("j"), h: el("h"), m: el("m"), s: el("s") };
const ecrire = (n, v) => { v = String(v); if (n._v !== v) { n._v = v; n.textContent = v; } };
function maj() {
  const maintenant = Date.now();
  const i = choisir(maintenant);
  if (i !== idx) appliquer(i);
  const m = MANCHES[idx];
  ecrire(N.nowMoi, fNowMoi.format(maintenant));
  ecrire(N.nowLieu, fNowLieu.format(maintenant));
  let reste = Math.max(0, Math.floor((CIBLE - maintenant) / 1000));
  if (reste === 0) {
    const fin = maintenant >= CIBLE + DUREE;
    el("compteur").hidden = true; el("fini").hidden = false;
    if (el("fini").dataset.etat !== String(fin)) {
      el("fini").dataset.etat = String(fin);
      el("fini").innerHTML = fin ? `<span class="direct fin">${T.fin}</span>` : `<span class="direct"><i></i>${T.live}</span>`;
    }
    document.title = `${m.titre} – ${fin ? T.fin : T.live}`;
    return;
  }
  el("compteur").hidden = false; el("fini").hidden = true;
  const j = Math.floor(reste / 86400); reste %= 86400;
  const h = Math.floor(reste / 3600);  reste %= 3600;
  const mi = Math.floor(reste / 60);
  const sec = reste % 60;
  ecrire(N.j, j); ecrire(N.h, deux(h)); ecrire(N.m, deux(mi)); ecrire(N.s, deux(sec));
  document.title = `${m.titre} · J-${j} ${deux(h)}:${deux(mi)}:${deux(sec)}`;
}
maj(); setInterval(maj, 1000);

/* ---------- Carrousels : Supercross (2 ou 3 colonnes) → Pro Motocross (2) → SMX (2) ---------- */
// Couleurs des marques ; "t" = couleur du texte posé dessus
const MARQUES = {
  Honda:     { c: "#e8202a", t: "#ffffff" },
  Yamaha:    { c: "#2f6bff", t: "#ffffff" },
  Suzuki:    { c: "#ffd60a", t: "#111111" },
  Kawasaki:  { c: "#6cd32a", t: "#111111" },
  KTM:       { c: "#ff6a13", t: "#111111" },
  Husqvarna: { c: "#7f9fe6", t: "#0b1a3d" },
  Ducati:    { c: "#b81d3a", t: "#ffffff" },
  Triumph:   { c: "#d9dde3", t: "#111111" },
  Beta:      { c: "#ff4f8b", t: "#111111" },
  GasGas:    { c: "#c8202f", t: "#ffffff" }
};
const marqueDe = nom => {
  const k = Object.keys(MARQUES).find(x => x.toLowerCase() === String(nom).toLowerCase().replace(/\s/g, ""));
  return k ? { nom: k, ...MARQUES[k] } : { nom: nom || "", c: "#8a94a6", t: "#ffffff" };
};
const LABELS = { sx450: "450SX", sx250w: "250SX West", sx250e: "250SX East", mx450: "450MX", mx250: "250MX", smx450: "450SMX", smx250: "250SMX" };
const GROUPES = [   // un carrousel par championnat ; une colonne n'apparaît que quand sa classe a des points
  { id: "sx", nom: "Supercross", cles: ["sx450", "sx250w", "sx250e"] },
  { id: "mx", nom: "Pro Motocross", cles: ["mx450", "mx250"] },
  { id: "smx", nom: "SMX World Championship", cles: ["smx450", "smx250"] }
];
// Ordre du carrousel selon la saison : Supercross en premier jusqu'à la fin des 17 manches SX ;
// ensuite Motocross → Supercross → SMX ; une fois toutes les manches MX terminées : SMX → Supercross → Motocross.
const serieFinie = id => {
  const act = MANCHES[choisir(Date.now())], l = MANCHES.filter(x => x.serie === id && act && x.saison === act.saison);   // saison en cours
  return l.length > 0 && Date.now() >= Math.max(...l.map(x => x.debut)) + DUREE;
};
const ordreGroupes = () => serieFinie("mx") ? ["smx", "sx", "mx"] : serieFinie("sx") ? ["mx", "sx", "smx"] : ["sx", "mx", "smx"];
const PAS = 7000; // durée de chaque position (1er, 2e... 5e)

// clé stable du pilote (sans accents, espaces ni ponctuation) : « R.J. Hampshire » = « RJ Hampshire »
const clePilote = nom => String(nom).normalize("NFKD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/[^a-z0-9]/g, "");
const pays = (data, nom) => { const R = data.riders || {}, f = R[clePilote(nom)] || R[nom]; return f && f.flag ? { flag: f.flag, home: f.home || "" } : {}; };
const REGIONS = (() => { try { return new Intl.DisplayNames([LOC], { type: "region" }); } catch { return null; } })();
function lireGroupes(data) {
  if (!data || !data.classes) return [];
  return ordreGroupes().map(id => GROUPES.find(g => g.id === id)).map(g => ({
    nom: g.nom,
    panneaux: g.cles.map(k => ({
      label: LABELS[k],
      pilotes: (Array.isArray(data.classes[k]) ? data.classes[k] : []).filter(r => r && r.name && r.points > 0).slice(0, 5).map(r => ({ ...r, ...pays(data, r.name) }))
    })).filter(p => p.pilotes.length)
  })).filter(g => g.panneaux.length);
}

// contour vectoriel : on dessine le trait, puis on efface l'intérieur des lettres avec un masque (pas de trait au milieu)
const FONTE = '"Bahnschrift", "Arial Narrow", Impact, sans-serif';
const mesureur = document.createElement("canvas").getContext("2d");
let uid = 0;

// lueur du fond : une zone par panneau affiché, de la couleur de sa marque, placée au-dessus de la colonne
let ACTIFS = [];
function majLueur() {
  const L = el("lueur");
  for (let i = 0; i < 3; i++) {
    const n = ACTIFS[i], k = i + 1;
    if (!n) { L.style.setProperty("--c" + k, "transparent"); continue; }
    const r = n.getBoundingClientRect();
    L.style.setProperty("--c" + k, n.style.getPropertyValue("--acc") || "transparent");
    L.style.setProperty("--x" + k, (r.left + r.width / 2) + "px");
    L.style.setProperty("--y" + k, (r.top + r.height * 0.15) + "px");
    L.style.setProperty("--w" + k, (r.width * 0.85) + "px");
    L.style.setProperty("--h" + k, (r.height * 0.9) + "px");
  }
}
addEventListener("resize", majLueur);
function contour(texte, ep, align) {
  if (!texte) return "";
  texte = String(texte).replace(/&/g, "&amp;").replace(/</g, "&lt;");
  mesureur.font = `800 100px ${FONTE}`;
  try { mesureur.fontStretch = "condensed"; } catch {}
  const m = mesureur.measureText(texte), p = ep + 2;
  const x = -m.actualBoundingBoxLeft - p, y = -m.actualBoundingBoxAscent - p;
  const w = m.actualBoundingBoxLeft + m.actualBoundingBoxRight + 2 * p, h = m.actualBoundingBoxAscent + m.actualBoundingBoxDescent + 2 * p;
  const id = "ct" + (++uid), box = `x="${x}" y="${y}" width="${w}" height="${h}"`;
  return `<svg class="ct" viewBox="${x} ${y} ${w} ${h}" preserveAspectRatio="${align}" aria-hidden="true">` +
    `<defs><mask id="${id}" maskUnits="userSpaceOnUse" ${box}><rect ${box} fill="#fff"/><text>${texte}</text></mask></defs>` +
    `<text mask="url(#${id})" stroke-width="${ep * 2}">${texte}</text></svg>`;
}

function creerPanneau() {
  const d = document.createElement("article");
  d.className = "panneau";
  d.innerHTML = `<div class="pn-classe"></div><div class="pn-num"></div>
    <div class="pn-plaque"><div class="pn-pos"></div><div class="pn-marque"></div></div>
    <div class="pn-texte"><strong class="pn-nom"></strong><em class="pn-rang"></em><span class="pn-infos"></span><b class="pn-pts"></b></div>
    <div class="pn-contour"></div>`;
  d._r = {};
  ["classe", "num", "pos", "marque", "nom", "rang", "infos", "pts", "contour"].forEach(k => { d._r[k] = d.querySelector(".pn-" + k); });
  return d;
}
function remplir(d, p, k, an) {
  const i = k % p.pilotes.length, r = p.pilotes[i], m = marqueDe(r.brand), n = d._r;
  const num = r.num == null ? "" : String(r.num), nom = r.name.split(" ").slice(-1)[0];
  d.style.setProperty("--acc", m.c); d.style.setProperty("--txt", m.t);
  d.style.setProperty("--nn", Math.max(10, r.name.length)); d.style.setProperty("--n2", Math.max(6, nom.length));
  n.classe.textContent = p.label;
  n.num.innerHTML = contour(num, 1.3, "xMaxYMin meet");
  n.pos.textContent = i + 1; n.marque.textContent = m.nom;
  n.nom.textContent = r.name;
  n.rang.textContent = i === 0 ? T.lead(an) : T.rang(i + 1, an);
  n.infos.replaceChildren();
  const fl = /^[a-z]{2}(-[a-z0-9]{2,4})?$/.test(r.flag || "") ? r.flag : "";      // drapeau du pays indiqué sur la fiche officielle du pilote
  if (fl) {
    let nomPays = ""; try { nomPays = fl.length === 2 && REGIONS ? REGIONS.of(fl.toUpperCase()) : ""; } catch {}
    const im = new Image(); im.className = "flag"; im.alt = nomPays || fl.toUpperCase();
    im.title = [nomPays, r.home].filter(Boolean).join(" · ");
    im.src = `https://flagcdn.com/w80/${fl}.png`;
    im.onerror = () => { im.onerror = () => im.remove(); im.src = `https://flagcdn.com/w40/${fl}.png`; };
    n.infos.append(im);
  }
  n.infos.append(`${T.n} ${num} · ${m.nom}`);
  n.pts.innerHTML = `${r.points}<small>${T.pts}</small>`;
  n.contour.innerHTML = contour(nom.toUpperCase(), 2.6, "xMinYMax meet");
}

let tour = 0, delai = 0;
function lancerCarrousel(groupes, an) {
  clearInterval(tour); clearTimeout(delai);
  const zone = el("carrousel"), conteneur = el("panneaux"), pas = el("pas");
  conteneur.replaceChildren();
  zone.hidden = groupes.length === 0;
  if (!groupes.length) { ACTIFS = []; majLueur(); return; }
  // suite des étapes : [groupe, position] ; 5 positions par carrousel
  const suite = groupes.flatMap((g, gi) => Array.from({ length: Math.max(...g.panneaux.map(p => p.pilotes.length)) }, (_, k) => [gi, k]));
  let i = -1, courant = -1, noeuds = [];
  const marquer = k => [...pas.children].forEach((d, x) => { d.className = x <= k ? "fait" : ""; });
  function etape() {
    if (document.hidden && courant >= 0) return;               // onglet caché : on ne fait rien tourner pour rien
    i = (i + 1) % suite.length;
    const [gi, k] = suite[i], g = groupes[gi];
    if (gi !== courant) {                                   // nouveau carrousel : on refait les colonnes
      const premier = noeuds.length === 0;
      courant = gi;
      noeuds = g.panneaux.map(() => creerPanneau());
      ACTIFS = noeuds;
      if (!premier) noeuds.forEach(n => n.classList.add("sortie"));
      conteneur.style.setProperty("--n", noeuds.length);
      conteneur.replaceChildren(...noeuds);
      el("car-nom").textContent = `${T.classement} · ${g.nom} ${an}`;
      pas.innerHTML = suite.filter(s => s[0] === gi).map(() => "<i></i>").join("");
      g.panneaux.forEach((p, j) => remplir(noeuds[j], p, k, an));
      majLueur();
      marquer(k);
      if (!premier) { void conteneur.offsetWidth; noeuds.forEach(n => n.classList.remove("sortie")); }
    } else {                                                // même carrousel : fondu vers la position suivante
      noeuds.forEach(n => n.classList.add("sortie"));
      delai = setTimeout(() => {
        g.panneaux.forEach((p, j) => remplir(noeuds[j], p, k, an));
        majLueur();
        noeuds.forEach(n => n.classList.remove("sortie"));
        marquer(k);
      }, 320);
    }
  }
  etape();
  if (suite.length > 1) tour = setInterval(etape, PAS);
}

/* ---- données : cache local (affichage immédiat) + vérification en arrière-plan ---- */
const CACHE = "classements-v2";
let SIG = null;
function afficherClassements(data) {
  const groupes = lireGroupes(data), an = data.season || new Date().getFullYear(), sig = JSON.stringify([an, groupes]);
  if (sig === SIG) return;                  // rien n'a changé : on ne touche à rien
  SIG = sig;
  lancerCarrousel(groupes, an);
}
try { const c = JSON.parse(localStorage.getItem(CACHE)); if (c) afficherClassements(c); } catch {}
function rafraichir() {
  // "no-cache" = demande au serveur si le fichier a changé (réponse 304 quasi vide sinon)
  fetch("standings.json", { cache: "no-cache" }).then(r => r.ok ? r.json() : null).then(d => {
    if (!d || !d.classes) return;
    try { localStorage.setItem(CACHE, JSON.stringify({ season: d.season, classes: d.classes, riders: d.riders })); } catch {}
    afficherClassements(d);
  }).catch(() => {});
}
rafraichir();
setInterval(rafraichir, 10 * 60 * 1000);
}

// ---------- Démarrage : calendrier en mémoire locale d'abord (instantané), puis vérification auprès du site ----------
let planActuel = null;
try { planActuel = JSON.parse(localStorage.getItem(CLE_PLAN)); } catch {}
if (!planActuel || !Array.isArray(planActuel.manches) || !planActuel.manches.length) planActuel = null;
const lirePlan = () => fetch("schedule.json", { cache: "no-cache" }).then(r => r.ok ? r.json() : null)
  .then(d => d && Array.isArray(d.manches) && d.manches.length ? d : null).catch(() => null);
function verifierPlan() {
  return lirePlan().then(d => {
    if (!d) { if (!planActuel) el("titre").textContent = T.err; return; }
    try { localStorage.setItem(CLE_PLAN, JSON.stringify(d)); } catch {}
    if (!planActuel) { planActuel = d; demarrer(d); }
    else if (JSON.stringify(d.manches) !== JSON.stringify(planActuel.manches)) location.reload();   // le calendrier officiel a changé : on recharge
  });
}
if (planActuel) demarrer(planActuel);
const essai = () => verifierPlan().then(() => { if (!planActuel) setTimeout(essai, 15000); });
essai();
setInterval(verifierPlan, 30 * 60 * 1000);
