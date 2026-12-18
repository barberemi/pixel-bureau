"""Le kiosque : les alertes d'info (breakings) de tes éditions, pour le bandeau du HUD et l'écran BREAKING (modèle kiosque).

  python3 -c <ce script> releve      # stdout : le dataset kiosque (JSON), publié tel quel dans la page

Réglage kiosque (pack ou config), rien d'autre ; le Bureau ne connaît aucun site :
  {"langues": ["fr", "en"],               # éditions suivies (un appel par langue et par source)
   "langue": "fr",                        # celle du Bureau : affichée d'abord quand l'alerte existe dans cette langue
   "hotes": {"fr": "fr.news.example"},     # {hote} de chaque langue dans les adresses
   "source":  {"url": "https://{hote}/api/alertes.json", "items": "",
               "champs": {"id": "storyId", "titre": "title", "lien": "path", "heure": "updatedAt"},
               "lien": "https://{hote}{lien}"},
   "secours": {...même forme, essayée quand la source refuse (406, 403, 429) ou ne répond pas...},
   "detail":  {"url": "https://api.news.example/articles?story={id}&lang={langue}", "items": "items",
               "champs": {"ville": "town.0.title", "pays": "country.0.title", "lat": "geo.lat", "lon": "geo.lon",
                          "chapo": "leadin", "image": "images.0.url", "direct": "isLiveCoverage", "lien": "url"},
               "lien": "https://{hote}{lien}"},
   "user_agent": "LeBureau-kiosque/1.0", "duree": 7200, "pause": 600, "timeout": 8}
Chemins des champs : clés séparées par des points, un nombre pour un rang de liste ; "" = la réponse entière. Adresses :
{langue}, {hote} et {id} (l'identifiant de l'alerte, le même dans toutes les langues : il regroupe les éditions).
Sans heure dans la source, une alerte garde l'heure où on l'a vue la première fois. Une source qui refuse est mise
en pause `pause` secondes (on n'insiste pas) ; sans réponse de personne, la dernière
liste connue reste. Le détail (lieu, chapô, image) n'est demandé qu'une fois par alerte et par langue, gardé dans
~/.cache/pixel-bureau/kiosque/etat.json. Une alerte disparaît après `duree` secondes (2 h).
Codes de sortie (signaux exit_N de Kronn) : 2 réglage absent ou sans source.
"""
import json, os, re, sys, time
import urllib.error, urllib.parse, urllib.request
from datetime import datetime, timezone
from _cfg import CFG

HOME = os.path.expanduser("~/.cache/pixel-bureau/kiosque")
REFUS = (403, 406, 429)  # la source ne veut pas de nous pour l'instant : pause
DETAILS_PAR_PASSAGE = 6  # appels de détail au plus par passage (2 min) : une rafale d'alertes ne fait pas une rafale d'appels
REESSAI_DETAIL = 1800  # un détail introuvable est redemandé au bout de 30 min (l'article lié arrive parfois après l'alerte)
TAILLE_IMAGE = re.compile(r"\{\{\s*([wh])\s*\}\}")  # gabarit d'image « …/{w}x{h}/… » entre doubles accolades


def fail(code, msg):
    print(msg)
    sys.exit(code)


def reglage():
    r = dict(CFG.get("kiosque") or {})
    r["langues"] = [str(x) for x in (r.get("langues") or ["en"])]
    r["langue"] = str(r.get("langue") or r["langues"][0])
    r.setdefault("hotes", {})
    r.setdefault("user_agent", "LeBureau-kiosque/1.0")
    for k, v in (("duree", 7200), ("pause", 600), ("timeout", 8)):
        r[k] = int(r.get(k) or v)
    return r


def chemin(obj, path):
    """La valeur au bout de « a.0.b » (None si un maillon manque)."""
    for part in [p for p in str(path or "").split(".") if p != ""]:
        if isinstance(obj, list) and part.isdigit():
            obj = obj[int(part)] if int(part) < len(obj) else None
        elif isinstance(obj, dict):
            obj = obj.get(part)
        else:
            return None
        if obj is None:
            return None
    return obj


def remplir(modele, **vals):
    out = str(modele or "")
    for k, v in vals.items():
        out = out.replace("{" + k + "}", urllib.parse.quote(str(v), safe="/:.-_~") if k == "id" else str(v))
    return out


def heure(v):
    """Secondes epoch depuis un nombre (secondes ou millisecondes) ou une date ISO ; None sinon."""
    if isinstance(v, (int, float)) or (isinstance(v, str) and v.strip().isdigit()):
        v = float(v)
        return int(v / 1000 if v > 1e11 else v)
    if isinstance(v, str) and v:
        try:
            return int(datetime.fromisoformat(v.replace("Z", "+00:00")).timestamp())
        except ValueError:
            return None
    return None


def lire(url, r):
    """(code HTTP, JSON) ; code 0 sans réponse ; 204 = liste vide."""
    req = urllib.request.Request(url, headers={"User-Agent": r["user_agent"], "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=r["timeout"]) as resp:
            body = resp.read()
            return resp.status, (json.loads(body) if resp.status != 204 and body.strip() else [])
    except urllib.error.HTTPError as e:
        return e.code, None
    except (urllib.error.URLError, OSError, ValueError):
        return 0, None


def liste(src, langue, r):
    """Les alertes d'une langue depuis une source : (code, [{id, titre, lien, heure}] ou None)."""
    hote = (r["hotes"] or {}).get(langue, "")
    code, data = lire(remplir(src.get("url"), langue=langue, hote=hote), r)
    if code == 204:  # réponse vide : plus aucune alerte (pas « pas de réponse » : la dernière liste ne doit pas rester)
        return code, []
    if data is None:
        return code, None
    items = chemin(data, src.get("items", ""))
    if not isinstance(items, list):
        return code, None
    ch, out = src.get("champs") or {}, []
    for it in items:
        aid, titre = chemin(it, ch.get("id", "id")), chemin(it, ch.get("titre", "title"))
        if aid in (None, "") or not titre:
            continue
        lien = chemin(it, ch.get("lien", "url")) or ""
        if lien and src.get("lien"):
            lien = remplir(src["lien"], hote=hote, lien=lien, langue=langue)
        out.append({"id": str(aid), "titre": str(titre).strip(), "lien": str(lien), "heure": heure(chemin(it, ch.get("heure", "updatedAt")))})
    return code, out


def detail(aid, langue, r):
    """Lieu, chapô, image et direct de l'article lié à l'alerte, dans cette langue ; {} si rien."""
    src = r.get("detail") or {}
    if not src.get("url"):
        return {}
    hote = (r["hotes"] or {}).get(langue, "")
    _, data = lire(remplir(src["url"], langue=langue, hote=hote, id=aid), r)
    it = chemin(data, src.get("items", "")) if data is not None else None
    if isinstance(it, list):
        it = it[0] if it else None
    if not isinstance(it, dict):
        return {}
    ch, out = src.get("champs") or {}, {}
    for k in ("ville", "pays", "chapo", "image", "lien"):
        v = chemin(it, ch.get(k, ""))
        if isinstance(v, str) and v.strip():
            out[k] = v.strip()
    for k in ("lat", "lon"):
        try:
            v = float(chemin(it, ch.get(k, "")))
            if -180 <= v <= 180:
                out[k] = round(v, 3)
        except (TypeError, ValueError):
            pass
    if "image" in out:
        out["image"] = TAILLE_IMAGE.sub(lambda m: "640" if m.group(1) == "w" else "360", out["image"])
    if out.get("lien") and src.get("lien"):
        out["lien"] = remplir(src["lien"], hote=hote, lien=out["lien"], langue=langue)
    if chemin(it, ch.get("direct", "")) in (True, 1, "1", "true"):
        out["direct"] = True
    return out


def charger():
    try:
        with open(os.path.join(HOME, "etat.json"), encoding="utf-8") as f:
            e = json.load(f)
            return e if isinstance(e, dict) else {}
    except (OSError, ValueError):
        return {}


def garder(etat):
    os.makedirs(HOME, exist_ok=True)
    tmp = os.path.join(HOME, "etat.json.tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(etat, f, ensure_ascii=False)
    os.replace(tmp, os.path.join(HOME, "etat.json"))


def releve(now=None):
    r = reglage()
    if not (r.get("source") or {}).get("url") and not (r.get("secours") or {}).get("url"):
        fail(2, "Pas de réglage kiosque (kiosque.source.url ou kiosque.secours.url) : rien à relever.")
    now = int(now or time.time())
    etat = charger()
    pauses, vu, details = etat.get("pauses") or {}, etat.get("listes") or {}, etat.get("details") or {}
    premiers = etat.get("premiers") or {}  # alerte sans heure dans la source : l'heure où on l'a vue la première fois
    sources, listes = {}, {}
    for langue in r["langues"]:
        got = None
        for nom in ("source", "secours"):
            src = r.get(nom) or {}
            cle = f"{nom}:{langue}"
            if not src.get("url") or pauses.get(cle, 0) > now:
                continue
            code, got = liste(src, langue, r)
            if got is not None:
                sources[langue] = nom
                break
            if code in REFUS:
                pauses[cle] = now + r["pause"]
        if got is None:  # personne n'a répondu : la dernière liste connue de cette langue
            got, sources[langue] = vu.get(langue) or [], "cache" if vu.get(langue) else "aucune"
        listes[langue] = got
    # une alerte par identifiant, toutes éditions confondues ; trop vieille (duree) : retirée
    par_id = {}
    for langue in r["langues"]:
        for a in listes[langue]:
            t = a.get("heure") or premiers.setdefault(a["id"], now)
            if now - t > r["duree"]:
                continue
            x = par_id.setdefault(a["id"], {"id": a["id"], "t": t, "v": {}})
            x["t"] = max(x["t"], t)
            x["v"][langue] = {"titre": a["titre"], "lien": a["lien"]}
    # le détail de chaque édition, une fois (redemandé au bout de REESSAI_DETAIL s'il était vide)
    budget = DETAILS_PAR_PASSAGE
    for x in sorted(par_id.values(), key=lambda x: -x["t"]):
        for langue in sorted(x["v"], key=lambda l: l != r["langue"]):
            cle = f"{x['id']}:{langue}"
            d = details.get(cle)
            if budget and (d is None or (not d.get("v") and now - d.get("at", 0) > REESSAI_DETAIL)):
                budget -= 1
                d = details[cle] = {"at": now, "v": detail(x["id"], langue, r)}
            v = (d or {}).get("v") or {}
            for k in ("chapo", "image", "direct"):
                if v.get(k):
                    x["v"][langue][k] = v[k]
            if v.get("lien"):
                x["v"][langue]["lien"] = x["v"][langue]["lien"] or v["lien"]
            for k in ("ville", "pays", "lat", "lon"):
                if k not in x and v.get(k) is not None:
                    x[k] = v[k]
            if "lat" in x and "lon" not in x or "lon" in x and "lat" not in x:  # une coordonnée seule ne place rien
                x.pop("lat", None), x.pop("lon", None)
    vivants = set(par_id)
    etat = {"pauses": {k: v for k, v in pauses.items() if v > now}, "listes": listes,
            "premiers": {k: v for k, v in premiers.items() if k in vivants},
            "details": {k: v for k, v in details.items() if k.rsplit(":", 1)[0] in vivants}}
    garder(etat)
    items = sorted(par_id.values(), key=lambda x: -x["t"])
    for x in items:
        x["eds"] = [l for l in r["langues"] if l in x["v"]]
    return {"generated_at": datetime.fromtimestamp(now, timezone.utc).isoformat(timespec="seconds"), "langue": r["langue"], "langues": r["langues"], "sources": sources, "items": items}


if __name__ == "__main__":
    if (sys.argv[1:2] or [""])[0] != "releve":
        fail(2, "usage : releve")
    print(json.dumps(releve(), ensure_ascii=False, separators=(",", ":")))
