#!/usr/bin/env python3
"""
Tient à jour deux fichiers à partir du site OFFICIEL (supermotocross.com). Rien n'est écrit « en dur ».

  * schedule.json  : le calendrier (dates, heures, fuseaux, stades, séries, catégorie 250, Triple Crown).
                     Il est relu à chaque exécution : si une date ou une heure change, la page suit toute seule.
                     Valable pour toutes les saisons (l'année est lue dans les dates du site).
  * standings.json : le top 5 des classements OFFICIELS + le drapeau (pays) de chaque pilote affiché.

Lancé toutes les heures par GitHub Actions (.github/workflows/standings.yml). Les classements, eux, ne sont lus
que lorsqu'une course vient de se terminer :

  * une course est « à relever » 5 h après son départ (calcul en UTC, donc aucun souci de fuseau ni d'heure d'été) ;
  * pour chaque classe concernée par la course, on lit le classement ; tant que les POINTS n'ont pas changé par rapport
    à ceux d'avant la course, le site n'est pas à jour : on réessaie à chaque heure (jusqu'à 5 jours) ;
  * dès que tous les classements concernés ont changé, la course est terminée pour le robot ;
  * au tout premier lancement (ou avec « forcer »), on relève une fois tous les classements actuels.

Si le site change de présentation et que le script ne comprend plus la page, il NE TOUCHE PAS aux fichiers
existants (la page continue d'afficher les dernières bonnes données) et il explique le problème dans le journal.

Aucune dépendance à installer.
"""
import copy, datetime as dt, html as htmllib, json, os, re, sys, time, unicodedata
import urllib.error, urllib.parse, urllib.request
from html.parser import HTMLParser
from pathlib import Path
from zoneinfo import ZoneInfo

RACINE = Path(__file__).resolve().parent.parent
SORTIE, PLAN = RACINE / "standings.json", RACINE / "schedule.json"
SITE = "https://www.supermotocross.com"
URL_PLAN, URL_PILOTES = SITE + "/schedule/", SITE + "/riders/"
BASE = SITE + "/results/standings/"
PAGES = {                       # clé -> page officielle (Supercross / Pro Motocross)
    "sx450": "sx/450/", "sx250w": "sx/250-west/", "sx250e": "sx/250-east/",
    "mx450": "mx/450/", "mx250": "mx/250/",
}
SMX_SAISON = {"smx450": "smx/450-seeding/", "smx250": "smx/250-seeding/"}   # total de la saison régulière (SX + MX)
SMX_PLAYOFFS = {"smx450": "smx/450/", "smx250": "smx/250/"}                   # classement des finales (septembre)
TOUTES = list(PAGES) + list(SMX_SAISON)
TOP = 5
DELAI = dt.timedelta(hours=5)      # on commence à relever 5 h après le départ de la course (puis toutes les heures)
PATIENCE = dt.timedelta(days=5)    # on réessaie jusqu'à 5 jours si le site n'est pas à jour
SIGNE_DE_VIE = 21                  # jours : le robot réécrit une date dans schedule.json (voir plus bas)
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
UTC, NEW_YORK = dt.timezone.utc, "America/New_York"


# ---------------------------------------------------------------------------------------------- outils
def telecharger(url, essais=3):
    """Télécharge une page ; en cas de panne passagère, on réessaie (2 s puis 6 s). Une page introuvable (404) n'est pas réessayée."""
    for k in range(essais):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "text/html"})
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            if e.code < 500 and e.code != 429 or k == essais - 1:
                raise
        except Exception:
            if k == essais - 1:
                raise
        time.sleep(2 + 4 * k)


def ecrire_json(chemin, donnees):
    """Écrit dans un fichier temporaire puis le remplace : un arrêt en plein milieu ne peut pas laisser un fichier à moitié écrit."""
    tmp = chemin.with_suffix(".tmp")
    tmp.write_text(json.dumps(donnees, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    tmp.replace(chemin)


def lire_json(chemin):
    try:
        return json.loads(chemin.read_text(encoding="utf-8"))
    except Exception:
        return None


def en_utc(texte):
    return dt.datetime.fromisoformat(texte.replace("Z", "+00:00")).astimezone(UTC)


def lignes(fragment):
    """Morceau de HTML -> liste de lignes de texte (une par morceau de texte de la page)."""
    t = re.sub(r"(?is)<(script|style)\b.*?</\1>", "\n", fragment)
    t = re.sub(r"<[^>]+>", "\n", t)
    return [re.sub(r"\s+", " ", l).strip() for l in htmllib.unescape(t).split("\n") if l.strip()]


def slug(texte):
    s = unicodedata.normalize("NFKD", texte).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", re.sub(r"[.'’]", "", s)).strip("-")


# ---------------------------------------------------------------------------------------------- classements
class Tableaux(HTMLParser):
    """Lit tous les <table> : liste de tableaux -> lignes -> cellules {texte, alts}."""
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tables, self._t, self._row, self._cell = [], None, None, None
        self._skip = 0

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "table":
            self._t = []
        elif tag == "tr" and self._t is not None:
            self._row = []
        elif tag in ("td", "th") and self._row is not None:
            self._cell = {"texte": [], "alts": []}
        elif tag in ("script", "style"):
            self._skip += 1
        elif tag == "img" and self._cell is not None:
            alt = (a.get("alt") or a.get("title") or "").strip()
            if alt:
                self._cell["alts"].append(alt)
        elif tag == "br" and self._cell is not None:
            self._cell["texte"].append(" ")

    def handle_endtag(self, tag):
        if tag in ("td", "th") and self._cell is not None and self._row is not None:
            self._cell["texte"] = re.sub(r"\s+", " ", "".join(self._cell["texte"])).strip()
            self._row.append(self._cell)
            self._cell = None
        elif tag == "tr" and self._row is not None and self._t is not None:
            if self._row:
                self._t.append(self._row)
            self._row = None
        elif tag == "table" and self._t is not None:
            self.tables.append(self._t)
            self._t = None
        elif tag in ("script", "style"):
            self._skip = max(0, self._skip - 1)

    def handle_data(self, data):
        if self._cell is not None and not self._skip:
            self._cell["texte"].append(data)


def entier(texte):
    m = re.search(r"-?\d+", (texte or "").replace(",", ""))
    return int(m.group()) if m else None


def lire_classement(html):
    """Renvoie le top 5 : [{pos, num, name, brand, points}] à partir du tableau Pos / # / Rider / Mfr / Team / Points."""
    p = Tableaux()
    p.feed(html)
    for table in p.tables:
        en_tete = [c["texte"].strip().lower() for c in table[0]]
        if "pos" in en_tete and "points" in en_tete and "rider" in en_tete:
            col = {nom: en_tete.index(nom) for nom in ("pos", "#", "rider", "mfr", "points") if nom in en_tete}
            out = []
            for ligne in table[1:]:
                if len(ligne) <= max(col.values()):
                    continue
                pos, pts = entier(ligne[col["pos"]]["texte"]), entier(ligne[col["points"]]["texte"])
                rider = ligne[col["rider"]]
                # nom = texte alternatif de la photo (propre, sans la ville) sinon le texte de la cellule
                name = (rider["alts"][0] if rider["alts"] else rider["texte"]).strip()
                if pos is None or pts is None or not name:
                    continue
                brand = ""
                if "mfr" in col:
                    mfr = ligne[col["mfr"]]
                    brand = (mfr["texte"] or (mfr["alts"][0] if mfr["alts"] else "")).strip()
                num = entier(ligne[col["#"]]["texte"]) if "#" in col else None
                out.append({"pos": pos, "num": num, "name": name, "brand": brand, "points": pts})
            out.sort(key=lambda r: r["pos"])
            out = out[:TOP]
            # contrôle : au moins 3 pilotes et des points qui ne remontent jamais en descendant le classement, sinon page mal lue
            if len(out) < 3 or any(a["points"] < b["points"] for a, b in zip(out, out[1:])):
                return []
            return out
    return []


# ---------------------------------------------------------------------------------------------- calendrier (officiel)
# Chaque course de la page https://www.supermotocross.com/schedule/ a un lien « Add to Calendar » (Apple) qui contient
# tout, de façon structurée : date, heure, titre, stade, ville, fuseau horaire. On s'appuie dessus.
ANCRE = re.compile(r"<a\b[^>]*?href\s*=\s*(\"[^\"]*felds_download_ics[^\"]*\"|'[^']*felds_download_ics[^']*')[^>]*>",
                   re.I | re.S)
HEURE_TITRE = re.compile(r"^(\d{1,2}):(\d{2})\s*([ap])\.?m\.?\s*(?:pt|mt|ct|et)$", re.I)   # « 4:00 pm pt »
HEURE_ET = re.compile(r"^Race\s+(\d{1,2})(?::(\d{2}))?\s*([ap])\.?m\.?\s*ET\b", re.I)       # « Race 7 p.m. ET on »
HEURE_LIEN = re.compile(r"^\s*(\d{1,2})(?::(\d{2}))?\s*([ap])\.?m\.?\s*$", re.I)             # « 4:00 pm » (lien calendrier)


def heure_24(h, m, ampm):
    h, m = int(h), int(m or 0)
    return (h % 12) + (12 if ampm.lower() == "p" else 0), m


def lire_plan_html(page):
    """Page du calendrier officiel -> liste de manches. Les doublons (course « à venir » en haut de page) sont ignorés."""
    liens = list(ANCRE.finditer(page))
    manches, vus, fin_prec = [], set(), 0
    for i, a in enumerate(liens):
        avant = lignes(page[fin_prec:a.start()])                 # en-tête de cette course (classes, ville, heure...)
        apres = lignes(page[a.end(): liens[i + 1].start() if i + 1 < len(liens) else len(page)])   # diffusions
        fin_prec = a.end()
        url = htmllib.unescape(a.group(1).strip("\"'"))
        q = {k: v[0] for k, v in urllib.parse.parse_qs(urllib.parse.urlparse(url).query, keep_blank_values=True).items()}
        try:
            date = dt.datetime.strptime(q["date"], "%Y%m%d").date()
            tz = q.get("timezone") or NEW_YORK
            ZoneInfo(tz)
            morceaux = [p.strip() for p in q["title"].split(" - ")]
            label = morceaux[1] if len(morceaux) >= 2 else q["title"]
        except Exception as e:
            print(f"   ?? course ignorée (lien illisible : {e})")
            continue
        ident = f"{date.year}-{slug(label)}"
        if ident in vus:
            continue
        vus.add(ident)
        venue, adresse = q.get("venue", "").strip(), q.get("address", "").strip()
        inconnu = venue.upper() in ("", "TBA") or adresse.upper() in ("", "TBA")
        ville = "" if inconnu else adresse
        stade = "" if inconnu else venue

        # série : finales SMX / Supercross (classe « 450SX » dans l'en-tête) / sinon Pro Motocross
        classes = ""
        pos450 = [k for k, l in enumerate(avant) if re.match(r"^450\s*SX\b", l, re.I)]
        if pos450:
            morceau = []
            for l in avant[pos450[-1]: pos450[-1] + 6]:
                if re.match(r"^(Round|Pre-Race|Race|Sunday|English)\b", l, re.I) and morceau:
                    break
                morceau.append(l)
            classes = " ".join(morceau).upper()
        if re.search(r"PLAYOFF|WORLD CHAMPIONSHIP FINAL", label, re.I):
            serie = "smx"
        elif classes:
            serie = "sx"
        else:
            serie = "mx"
        cat, sd = "", False
        if serie == "sx":
            a_w = bool(re.search(r"250\s*SX\s*W\b", classes))
            a_e = bool(re.search(r"250\s*SX\s*E\b", classes))
            # Showdown : mentionné par le site, ou West et East réunis sur la même course
            sd = "SHOWDOWN" in classes or (a_w and a_e)
            if sd:
                cat = "s"
            elif a_w:
                cat = "w"
            elif a_e:
                cat = "e"

        # heure de départ : 1) heure locale affichée sur la course (Supercross), 2) heure ET de la diffusion (Pro Motocross),
        # 3) sinon l'heure par défaut du lien calendrier, marquée « à confirmer » (finales SMX)
        hf, zone = True, tz
        titre_h = [HEURE_TITRE.match(l) for l in avant]
        titre_h = [m for m in titre_h if m]
        if titre_h:
            hh, mm = heure_24(titre_h[-1].group(1), titre_h[-1].group(2), titre_h[-1].group(3))
        else:
            et = [HEURE_ET.match(l) for l in apres]
            et = [m for m in et if m]
            if et:
                heures = {heure_24(m.group(1), m.group(2), m.group(3)) for m in et}
                if len(heures) > 1:
                    print(f"   !! {label} : heures contradictoires sur le site officiel, on garde la dernière (Peacock)")
                hh, mm = heure_24(et[-1].group(1), et[-1].group(2), et[-1].group(3))
                zone = NEW_YORK
            else:
                lien = HEURE_LIEN.match(q.get("time", ""))
                hh, mm = heure_24(*lien.groups()) if lien else (12, 0)
                hf = False
        debut = dt.datetime(date.year, date.month, date.day, hh, mm, tzinfo=ZoneInfo(zone)).astimezone(UTC)
        manches.append({
            "id": ident, "label": label, "serie": serie, "saison": date.year, "cat": cat,
            "tc": "TRIPLE CROWN" in classes, "sd": sd, "ville": ville, "stade": stade, "tz": tz,
            "ici": ville.split(",")[0].strip(), "debut": debut.strftime("%Y-%m-%dT%H:%M:%SZ"), "hf": hf,
        })
    # titres : Supercross = ville (+ numéro si la ville revient), Pro Motocross = nom du circuit, finales = leur nom officiel
    manches.sort(key=lambda m: m["debut"])
    for m in manches:
        if m["serie"] == "sx" and m["ici"]:
            memes = [x for x in manches if x["serie"] == "sx" and x["saison"] == m["saison"] and x["ici"] == m["ici"]]
            m["titre"] = m["ici"] if len(memes) == 1 else f"{m['ici']} {memes.index(m) + 1}"
        elif m["serie"] == "mx" and m["stade"]:
            m["titre"] = m["stade"]
        else:
            m["titre"] = m["label"]
    return manches


def fusionner(nouvelles, anciennes, maintenant):
    """Le site n'affiche que les courses À VENIR : on garde en mémoire celles déjà passées (même saison)."""
    ids = {m["id"] for m in nouvelles}
    gardees = [m for m in anciennes if m["id"] not in ids and en_utc(m["debut"]) < maintenant
               and maintenant - en_utc(m["debut"]) < dt.timedelta(days=400)]
    return sorted(nouvelles + gardees, key=lambda m: m["debut"])


def maj_calendrier(maintenant):
    """Relit le calendrier officiel, met schedule.json à jour s'il a changé, renvoie la liste des manches."""
    ancien = lire_json(PLAN) or {}
    anciennes = ancien.get("manches", [])
    try:
        page = telecharger(URL_PLAN)
        nouvelles = lire_plan_html(page)
    except Exception as e:
        print(f"Calendrier : site injoignable ({e}) -> on garde schedule.json")
        return anciennes
    futures = [m for m in anciennes if en_utc(m["debut"]) > maintenant]
    if len(nouvelles) < 3 or (futures and len(nouvelles) < 0.6 * len(futures)):
        print(f"Calendrier : seulement {len(nouvelles)} course(s) comprise(s) sur la page officielle -> schedule.json inchangé")
        print(f"   (page de {len(page)} caractères, {len(ANCRE.findall(page))} lien(s) calendrier trouvé(s) ; "
              "la présentation du site a peut-être changé)")
        return anciennes
    manches = fusionner(nouvelles, anciennes, maintenant)
    print(f"Calendrier : {len(nouvelles)} course(s) lue(s) sur le site officiel, {len(manches)} au total")
    # « signe de vie » : GitHub arrête les robots programmés d'un dépôt public après 60 jours sans activité. En hiver rien ne
    # change pendant plus de 3 mois : tous les 21 jours on réécrit la date « verifie », ce qui crée un commit.
    try:
        age = (maintenant.date() - dt.date.fromisoformat(ancien.get("verifie", "2000-01-01"))).days
    except ValueError:
        age = 999
    if manches != anciennes or age >= SIGNE_DE_VIE:
        ecrire_json(PLAN, {"source": URL_PLAN, "verifie": maintenant.date().isoformat(),
                           "updated": maintenant.strftime("%Y-%m-%dT%H:%M:%SZ") if manches != anciennes else ancien.get("updated", ""),
                           "manches": manches})
        print("schedule.json mis à jour" if manches != anciennes else "schedule.json : signe de vie")
    return manches


def lire_manches(plan):
    """schedule.json -> manches avec l'heure de relevé des classements (10 h après le départ)."""
    out = []
    for m in plan:
        debut = en_utc(m["debut"])
        out.append({**m, "debut": debut, "a_relever": debut + DELAI})
    return sorted(out, key=lambda m: m["debut"])


def points(top):
    return [r["points"] for r in (top or [])]


def attendues(m):
    """Classes dont les points changent après cette course."""
    if m["serie"] == "sx":
        return {"w": ["sx450", "sx250w"], "e": ["sx450", "sx250e"]}.get(m["cat"], ["sx450", "sx250w", "sx250e"])
    if m["serie"] == "mx":
        return ["mx450", "mx250", "smx450", "smx250"]
    return ["smx450", "smx250"]


def page(cle, serie):
    if cle in PAGES:
        return PAGES[cle]
    return (SMX_PLAYOFFS if serie == "smx" else SMX_SAISON)[cle]


def releve(cle, serie):
    try:
        top = lire_classement(telecharger(BASE + page(cle, serie)))
    except Exception as e:
        print(f"   ERR {cle}: {e}")
        return []
    if not top:
        print(f"   --  {cle}: aucun classement lu (page vide ou structure changée)")
    return top


# ---------------------------------------------------------------------------------------------- drapeaux des pilotes
# Chaque pilote a sa fiche officielle (/riders/prenom-nom/) avec un drapeau et sa ville : c'est le pays affiché sur le site.
DRAPEAU = re.compile(r"flagcdn\.com/w\d+/([a-z]{2}(?:-[a-z0-9]{2,4})?)\.png", re.I)


def lire_fiche(html):
    m = DRAPEAU.search(html)
    if not m:
        return None
    ville = ""
    h = re.search(r"flagcdn\.com/[^>]*>\s*([^<]{2,80})", html[m.start():])
    if h:
        ville = re.sub(r"\s+", " ", htmllib.unescape(h.group(1))).strip()
    return {"flag": m.group(1).lower(), "home": ville}


# Filet de sécurité : pays saisi À LA MAIN, utilisé seulement si la fiche officielle n'a pas de drapeau (ou n'existe pas).
# Clé = nom du pilote sans accents, sans espaces ni ponctuation, en minuscules. Dès que le site publie un drapeau, il reprend le dessus.
PAYS_MANUEL = {
    "cotyschock": "us",
    "maxvohland": "us",
}


def cle_pilote(nom):
    """Identifiant stable d'un pilote : « R.J. Hampshire » et « RJ Hampshire » donnent la même clé."""
    s = unicodedata.normalize("NFKD", nom).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]", "", s)


def completer_pilotes(etat, forcer, maintenant):
    """Associe un drapeau à chaque pilote affiché. Chaque entrée dit d'où vient le drapeau (source) et, s'il manque, pourquoi (raison)."""
    # reprise des anciennes données (clé = nom) vers la clé stable
    pil = {}
    for k, v in (etat.get("riders") or {}).items():
        if isinstance(v, dict):
            v = dict(v)
            v.setdefault("name", k)
            if "source" not in v and v.get("flag"):
                v["source"] = "officiel"
            pil[cle_pilote(v["name"])] = v
    etat["riders"] = pil
    noms = sorted({r["name"] for top in etat["classes"].values() for r in top})
    aujourdhui = maintenant.date()

    def a_revoir(nom):
        e = pil.get(cle_pilote(nom))
        if forcer or not e or "source" not in e:
            return True
        try:
            age = (aujourdhui - dt.date.fromisoformat(e.get("verifie", "2000-01-01"))).days
        except ValueError:
            return True
        return age >= (90 if e.get("source") == "officiel" else 7)

    a_faire = [n for n in noms if a_revoir(n)][:40]
    if a_faire:
        print(f"Drapeaux : {len(a_faire)} pilote(s) à lire sur le site officiel")
    index = None
    for nom in a_faire:
        fiche, fini, raison = None, False, ""
        try:
            fiche = lire_fiche(telecharger(f"{URL_PILOTES}{slug(nom)}/"))
            fini = True
            if not fiche:
                raison = "fiche officielle trouvée mais sans drapeau"
        except urllib.error.HTTPError as e:
            if e.code == 404:                       # fiche introuvable avec ce nom : on regarde la liste officielle
                try:
                    if index is None:
                        index = {re.sub(r"[^a-z0-9]", "", s): s for s in re.findall(r"/riders/([a-z0-9-]+)/", telecharger(URL_PILOTES))}
                    vrai = index.get(cle_pilote(nom))
                    if vrai:
                        fiche = lire_fiche(telecharger(f"{URL_PILOTES}{vrai}/"))
                        raison = "" if fiche else "fiche officielle trouvée mais sans drapeau"
                    else:
                        raison = "aucune fiche officielle à ce nom (404 et absent de la liste /riders/)"
                    fini = True
                except Exception as e2:
                    print(f"   ERR {nom}: {e2}")
            else:
                print(f"   ERR {nom}: {e}")
        except Exception as e:
            print(f"   ERR {nom}: {e}")
        if not fini:
            continue                                # panne passagère : réessai à la prochaine exécution
        flag, home, source = (fiche or {}).get("flag", ""), (fiche or {}).get("home", ""), "officiel"
        if not flag:
            flag = PAYS_MANUEL.get(cle_pilote(nom), "")
            source = "manuel" if flag else "aucune"
        entree = {"name": nom, "flag": flag, "home": home, "source": source, "verifie": aujourdhui.isoformat()}
        if source != "officiel":
            entree["raison"] = raison + (" ; pays saisi à la main dans le robot" if source == "manuel" else "")
        pil[cle_pilote(nom)] = entree
        print(f"   {'OK ' if source == 'officiel' else '-- '} {nom}: {flag or 'PAS DE DRAPEAU'} {home} {entree.get('raison', '')}".rstrip())
    etat["riders"] = dict(sorted(pil.items()))
    # contrôle final : tout pilote affiché doit avoir un drapeau, sinon alerte visible dans le journal GitHub Actions
    manquants = [n for n in noms if not (pil.get(cle_pilote(n)) or {}).get("flag")]
    if manquants:
        print(f"::warning::Pilotes sans drapeau : {', '.join(manquants)} (voir « raison » dans standings.json)")


# ---------------------------------------------------------------------------------------------- principal
def main(maintenant=None, forcer=None):
    maintenant = maintenant or dt.datetime.now(UTC)
    forcer = bool(os.environ.get("FORCE")) if forcer is None else forcer
    etat = {"season": None, "classes": {}, "rounds": {}, "riders": {}}
    anciennes_donnees = lire_json(SORTIE)
    if isinstance(anciennes_donnees, dict):
        etat.update(anciennes_donnees)
    avant = copy.deepcopy(etat)
    manches = lire_manches(maj_calendrier(maintenant))
    print(f"{len(manches)} manches au calendrier ; maintenant = {maintenant:%Y-%m-%d %H:%M} UTC")

    if forcer or not etat["classes"]:
        # premier lancement : on relève une fois tous les classements actuels du site
        print("Relevé complet (premier lancement ou « forcer »)")
        etat["classes"], reussis = {}, 0
        for cle in TOUTES:
            top = releve(cle, "sx")
            if top:
                etat["classes"][cle] = top
                reussis += 1
                print(f"   OK  {cle}: {top[0]['name']} {top[0]['points']} pts")
        if not reussis:
            print("Aucune page lue : standings.json inchangé.")
            return 1
        etat["season"] = maintenant.year
        for m in manches:                       # les courses déjà passées ne sont plus à relever
            if m["a_relever"] <= maintenant:
                etat["rounds"][m["id"]] = {"done": True, "note": "déjà passée au premier lancement"}
    else:
        for m in manches:
            if m["a_relever"] > maintenant:
                break                                # courses suivantes : pas encore l'heure
            info = etat["rounds"].setdefault(m["id"], {"done": False, "confirmed": []})
            if info.get("done"):
                continue
            if "ref" not in info:                       # photo des classements d'AVANT la course : c'est avec elle qu'on compare
                info["ref"] = {cle: etat["classes"].get(cle) for cle in attendues(m)}
            print(f"À relever : {m['titre']} (départ {m['debut']:%Y-%m-%d %H:%M} UTC)")
            for cle in attendues(m):
                if cle in info["confirmed"]:
                    continue
                top = releve(cle, m["serie"])
                # le site est à jour quand les POINTS ont changé (un simple changement de nom ou de marque ne compte pas)
                if top and points(top) != points(info["ref"].get(cle)):
                    if etat["season"] != m["debut"].year:       # 1er classement de la nouvelle saison : on repart de zéro
                        etat["classes"], etat["season"] = {}, m["debut"].year
                    etat["classes"][cle] = top
                    info["confirmed"].append(cle)
                    print(f"   OK  {cle}: {top[0]['name']} {top[0]['points']} pts")
                elif top:
                    print(f"   ..  {cle}: pas encore mis à jour sur le site, on réessaiera")
            if all(c in info["confirmed"] for c in attendues(m)):
                info["done"] = True
                print(f"   Terminé : {m['titre']}")
            elif maintenant > m["a_relever"] + PATIENCE:
                info["done"], info["note"] = True, "abandonnée (site non mis à jour après 5 jours)"
                print(f"   Abandon : {m['titre']} (site non mis à jour après 5 jours)")
            if info["done"]:
                info.pop("ref", None)                   # plus besoin : on garde le fichier léger
        for ident in [i for i in etat["rounds"] if i[:4].isdigit() and int(i[:4]) < maintenant.year - 1]:
            del etat["rounds"][ident]                   # on oublie les courses de plus d'un an

    completer_pilotes(etat, forcer, maintenant)

    if etat != avant:
        etat["updated"] = maintenant.strftime("%Y-%m-%dT%H:%M:%SZ")
        etat["source"] = "https://www.supermotocross.com/points-championship/"
        ecrire_json(SORTIE, etat)
        print("standings.json mis à jour")
    else:
        print("Rien à faire")
    return 0


if __name__ == "__main__":
    sys.exit(main())
