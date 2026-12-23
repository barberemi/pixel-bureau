"""Bureau de poche : le Bureau sur le téléphone par ntfy, sans VPN ni port ouvert (poche.py, cron chaque minute).

Le Mac publie sur trois sujets ntfy dérivés de poche.topic (config) : <topic> les notifications, <topic>-etat l'état
du Bureau lu par l'appli (poche/index.html), <topic>-rep les réponses du téléphone, que le Mac va lire lui-même (rien
n'entre sur le Mac). Une réponse est une commande signée (HMAC-SHA256 avec poche.secret, partagé avec l'appli par le
lien d'appairage) : {c, a, exp, n, s}. Le Mac ne l'exécute que si la signature est bonne, si elle n'a pas expiré et si
son numéro n n'a jamais servi. Les boutons des notifications portent des commandes déjà signées par le Mac.

Fonctions pures ici (testées par tests/test_poche.py) ; les appels réseau et le cache sont dans poche.py.
"""
import hashlib as _hashlib, hmac as _hmac, json as _json, re as _re, secrets as _secrets
from datetime import datetime as _datetime, timedelta as _timedelta, timezone as _timezone

COMMANDS = ("gate", "answer", "launch", "stop", "undo")
DECISIONS = ("approve", "reject", "request_changes")
EXP_APP = 15 * 60  # une commande écrite par l'appli vit 15 min
EXP_NOTIF = 24 * 3600  # celle d'un bouton de notification, une journée (la gate peut attendre)
MAX_BYTES = 3900  # ntfy.sh : 4 096 octets par message, au-delà il en fait une pièce jointe
LIGHTS = {"🟢": "vert", "🟠": "orange", "🔴": "rouge"}
AVATAR_KEYS = r"^[a-z][a-z0-9_]{0,30}$"


def canon(obj):
    """Le texte signé : clés triées, sans espace, sans échappement de l'unicode (même rendu que canon() de l'appli)."""
    return _json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def signature(secret, cmd):
    body = {k: v for k, v in cmd.items() if k != "s"}
    return _hmac.new(str(secret).encode(), canon(body).encode(), _hashlib.sha256).hexdigest()


def command(secret, c, a, now, ttl):
    """Commande signée prête à poster (boutons des notifications, « Annuler »)."""
    cmd = {"c": c, "a": a, "exp": int(now + ttl), "n": _secrets.token_urlsafe(12)}
    return dict(cmd, s=signature(secret, cmd))


def verify(secret, cmd, now, used):
    """None si la commande est bonne, sinon la raison du refus (jamais exécutée)."""
    if not isinstance(cmd, dict) or not isinstance(cmd.get("s"), str):
        return "pas une commande signée"
    if not _hmac.compare_digest(cmd["s"], signature(secret, cmd)):
        return "signature fausse"
    if cmd.get("c") not in COMMANDS or not isinstance(cmd.get("a"), dict):
        return "commande inconnue"
    n, exp = cmd.get("n"), cmd.get("exp")
    if not isinstance(n, str) or not 8 <= len(n) <= 64:
        return "numéro invalide"
    if n in used:
        return "déjà reçue"
    if not isinstance(exp, int) or exp <= now:
        return "expirée"
    if exp > now + EXP_NOTIF + 3600:
        return "expiration trop lointaine"
    return None


def light(message):
    """La pastille de la carte d'une gate (vert, orange, rouge), None si le message n'en a pas (texte libre)."""
    first = next((x.strip() for x in str(message or "").splitlines() if x.strip()), "")
    return next((v for k, v in LIGHTS.items() if first.startswith(k)), None)


TXT_MAX = 1200  # texte d'une gate sans carte : de quoi décider, sous la limite d'un message avec le reste


def card(message):
    """Le haut de la carte d'une gate (docs/conventions/gates.md) : pastille, référence, verdict, trois lignes de
    l'essentiel. Un message sans pastille (texte libre) donne sa première ligne en verdict."""
    lines = [x.rstrip() for x in str(message or "").splitlines()]
    full = [x.strip() for x in lines if x.strip()]
    p = light(message)
    if not full:
        return {"p": None, "ref": "", "ver": "", "ess": []}
    if not p:  # texte libre (le facteur, la mémoire…) : la première ligne en verdict, la suite telle quelle (txt)
        rest = "\n".join(x for x in lines[lines.index(next(y for y in lines if y.strip())) + 1:]).strip()
        rest = _re.sub(r"\n{3,}", "\n\n", rest)
        return {"p": None, "ref": "", "ver": full[0].lstrip("#>*- ").strip()[:200], "ess": [],
                **({"txt": rest[:TXT_MAX] + ("…" if len(rest) > TXT_MAX else "")} if rest else {})}
    head = full[0][1:].strip()
    ref = head.split(" · ", 1)[1].strip() if " · " in head else head
    ver = full[1] if len(full) > 1 and not full[1].startswith(("◦", "⚠", "▶", "──")) else ""
    ess, inside = [], False
    for x in lines:
        s = x.strip()
        if s.startswith("──"):
            if inside:
                break
            inside = "essentiel" in s.lower()
            continue
        if inside and s and not s.startswith("+ "):
            ess.append(s[:120])
    return {"p": p, "ref": ref[:80], "ver": ver[:200], "ess": ess[:3]}


def agents(cfg_agents, extra):
    """Les agents du plan : ceux de la config (clé = personnage du casting) puis ceux ajoutés depuis la page (dataset
    agents, clés a_…). wf : préfixes d'id de leurs workflows. s : le dessin (avatar de l'appli)."""
    out = []
    for a in cfg_agents or []:
        k = str(a.get("key") or "")
        if not _re.match(AVATAR_KEYS, k) or not a.get("wf"):
            continue
        sprite = str(a.get("sprite") or k)
        out.append({"k": k, "n": str(a.get("name") or k.capitalize())[:24], "r": str(a.get("role") or "")[:60],
                    "s": sprite if _re.match(AVATAR_KEYS, sprite) else "temp", "wf": [str(w)[:8] for w in a["wf"]]})
    for k, a in sorted((extra or {}).items(), key=lambda x: (+(x[1] or {}).get("at", 0) if isinstance(x[1], dict) else 0, x[0])):
        if not _re.match(r"^a_[a-z0-9_]{1,30}$", k) or not isinstance(a, dict) or not isinstance(a.get("wf"), list) or not a["wf"]:
            continue
        sprite = str(a.get("sprite") or "temp")
        out.append({"k": k, "n": str(a.get("name") or k)[:24], "r": str(a.get("role") or "")[:60],
                    "s": sprite if _re.match(AVATAR_KEYS, sprite) else "temp", "wf": [str(w)[:8] for w in a["wf"]]})
    return out


def owner(wf_id, ags):
    """L'agent d'un workflow (préfixe d'id), None sinon (workflow du Bureau ou sans personnage)."""
    return next((a for a in ags if any(str(wf_id or "").startswith(p) for p in a["wf"])), None)


def field(v):
    out = {"name": v.get("name"), "label": str(v.get("label") or v.get("name"))[:40]}
    if v.get("required"):
        out["req"] = 1
    for k in ("placeholder", "pattern", "default"):
        if v.get(k):
            out[k] = str(v[k])[:80]
    if v.get("multiline"):
        out["multi"] = 1
    if v.get("options"):
        out["options"] = [{"v": str(o.get("value"))[:60], "l": str(o.get("label") or o.get("value"))[:40]} for o in v["options"][:10]]
    return out


def catalogue(ags, gates_data):
    """Les agents et ce qu'on peut lancer pour chacun : les workflows que la page relance sans saisie (gates.workflows)
    et ceux qui demandent une valeur (gates.launchable, un champ par variable) ; relaunch.py revérifie au lancement.
    Un cron du Bureau incarné par un agent (Hank, Angela) en est, comme sur la page ; sans agent, il n'est chez personne."""
    plain = {w["wf"]: w for w in gates_data.get("workflows") or []}
    asked = {w["wf"]: w for w in gates_data.get("launchable") or []}
    out = []
    for a in ags:
        wfs = []
        for wid in list(plain) + [w for w in asked if w not in plain]:
            if owner(wid, [a]):
                w = asked.get(wid) or plain[wid]
                wfs.append({"id": wid, "n": str(w.get("name") or "")[:60], **({"v": [field(v) for v in w.get("vars") or []]} if wid in asked else {})})
        out.append({"k": a["k"], "n": a["n"], "r": a["r"], "s": a["s"], "w": wfs})
    return {"t": "catalogue", "agents": out}


def parts(cat):
    """Le catalogue en morceaux qui tiennent chacun dans un message ntfy (agents entiers, formulaires complets) : l'appli
    les recolle par leur id. Un agent seul trop gros pour un message est rogné par fit, lui seul."""
    cid = signature("catalogue", cat)[:12]
    room = MAX_BYTES - 120  # t, id, p, of, at
    chunks, cur = [], []
    for a in cat.get("agents") or []:
        if cur and len(canon(cur + [a]).encode()) > room:
            chunks.append(cur)
            cur = []
        cur.append(a)
    chunks.append(cur)
    return [fit({"t": "catalogue", "id": cid, "p": i, "of": len(chunks), "agents": c}) for i, c in enumerate(chunks)]


ACTIVE = ("Running", "WaitingApproval", "Pending", "WaitingQuota")


def statuses(ags, workflows, gates, since="", live=None):
    """L'état de chaque agent d'après le dernier run de ses workflows : wait (une gate l'attend), run (il travaille,
    avec de quoi l'arrêter et, d'après live (id du run -> sa ligne du dataset live), l'étape en cours (x sur of, sn) et son ticket ou sa PR (tk)),
    fail (son dernier run a échoué), idle."""
    waiting = {g["wf"] for g in gates}
    out = []
    for a in ags:
        mine = sorted((w for w in workflows if owner(w.get("id"), [a])),
                      key=lambda w: str((w.get("last_run") or {}).get("started_at") or ""), reverse=True)
        st, cur = ("wait" if any(owner(w, [a]) for w in waiting) else "idle"), None
        for w in ([] if st == "wait" else mine):
            lr = w.get("last_run") or {}
            if w["id"] in waiting or lr.get("status") == "WaitingApproval":
                st = "wait"
                break
            if lr.get("status") in ACTIVE and cur is None:
                st, cur = "run", {"wf": w["id"], "id": lr.get("id"), "n": str(w.get("name") or "")[:60], "at": lr.get("started_at")}
                row = (live or {}).get(lr.get("id")) or {}
                steps, rv = row.get("steps") or [], row.get("vars") or {}
                if steps and w.get("step_count"):
                    cur.update(x=min(len(steps), int(w["step_count"])), of=int(w["step_count"]), sn=str(steps[-1].get("n") or "")[:40])
                tk = rv.get("jira_ticket_key") or rv.get("ticket") or (f"PR #{rv.get('pr') or rv.get('current_task.number')}" if rv.get("pr") or rv.get("current_task.number") else "")
                if tk:
                    cur["tk"] = str(tk)[:20]  # le ticket ou la PR du run : la bulle de pensée de l'appli, comme sur la page
        lr0 = (mine[0].get("last_run") or {}) if mine else {}
        if st == "idle" and lr0.get("status") == "Failed" and str(lr0.get("finished_at") or lr0.get("started_at") or "") >= since:
            st = "fail"  # seul le dernier run compte, et seulement du jour (since : minuit, comme la page) : hier est oublié
        last = max((str((w.get("last_run") or {}).get("finished_at") or "") for w in mine), default="")
        out.append({"k": a["k"], "st": st, **({"run": cur} if st == "run" and cur else {}), **({"last": last} if last else {})})
    return out


# gates des workflows du Bureau sans agent, au personnage qui les porte dans la page (postmanOwns, 48-mail.js ;
# sandmanOwns, 49-marchand.js) ; les autres sont au boss (loneGates, 55-actions.js)
GUESTS = {"Le Bureau · règles du courrier": ("facteur", "Le facteur"), "Le Bureau · mémoire du soir": ("marchand", "Le marchand de sable")}


def guest(wf_name):
    """(clé, nom) du personnage d'une gate sans agent : facteur, marchand de sable, sinon le boss."""
    return GUESTS.get(str(wf_name or "").strip(), ("boss", "Le boss"))


def state(ags, workflows, gates_data, quota_blocked, since="", live=None):
    """L'état du Bureau lu par l'appli : agents, gates (haut de carte), questions."""
    gates = gates_data.get("gates") or []
    gs = []
    for g in gates:
        a = owner(g.get("wf"), ags)
        gs.append({"run": g["run"], "wf": g["wf"], "n": str(g.get("wf_name") or "")[:60], "a": a["k"] if a else guest(g.get("wf_name"))[0],
                   "since": g.get("since"), **card(g.get("message"))})
    qs = []
    for q in gates_data.get("questions") or []:
        form = bool(q.get("items"))
        qs.append({"id": q["id"], "t": str(q.get("title") or "")[:60], "q": str(q.get("question") or "")[:240],
                   "since": q.get("since"), "form": 1 if form or q.get("multiple") else 0,
                   "o": [{"id": o["id"], "l": str(o.get("label") or o["id"])[:40]} for o in (q.get("options") or [])[:6]]})
    return {"t": "etat", "agents": statuses(ags, workflows, gates, since, live), "gates": gs, "qs": qs, **({"quota": 1} if quota_blocked else {})}


RUN_SHORT = {"Success": "ok", "Failed": "ko", "WaitingApproval": "wait"}


def host(wf_id, wf_name, ags):
    """La clé du personnage d'un workflow : son agent, sinon son invité (GUESTS : le marchand de sable), None sinon."""
    a = owner(wf_id, ags)
    return a["k"] if a else GUESTS.get(str(wf_name or "").strip(), (None,))[0]


def failure(r):
    """Où et après combien de temps un run a échoué : e (l'étape), m (minutes) ; rien de ce qu'on ne sait pas."""
    bad = next((s for s in reversed(r.get("steps") or []) if s.get("s") == "Failed"), {})
    out = {"e": str(bad["n"])[:40]} if bad.get("n") else {}
    try:
        t0, t1 = (_datetime.fromisoformat(str(r.get(k))[:19]) for k in ("start", "end"))
        out["m"] = max(0, round((t1 - t0).total_seconds() / 60))
    except ValueError:
        pass
    return out


def cron_values(field, lo, hi):
    """Les valeurs d'un champ cron (« * », « 1-5 », « 7,10 », « 8-59/15 ») ; même lecture que cronField (30-data.js)."""
    out = set()
    for part in field.split(","):
        r, _, st = part.partition("/")
        a, b = (lo, hi) if r == "*" else map(int, r.split("-")) if "-" in r else (int(r), hi if st else int(r))
        out.update(range(a, min(b, hi) + 1, int(st or 1)))
    return out


def passages(schedule, tz, start, days):
    """Les passages d'un cron (secondes), depuis start (minuit, secondes) pendant days jours ; tz : son fuseau."""
    mi, ho, dom, mon, dow = schedule.split()
    mi, ho, dom, mon, dow = (sorted(cron_values(f, a, b)) for f, a, b in ((mi, 0, 59), (ho, 0, 23), (dom, 1, 31), (mon, 1, 12), (dow, 0, 7)))
    end, out = start + days * 86400, []
    d = _datetime.fromtimestamp(start, tz)
    for i in range(-1, days + 2):
        x = d + _timedelta(days=i)
        wd = x.isoweekday() % 7
        if x.day in dom and x.month in mon and (wd in dow or (wd == 0 and 7 in dow)):
            out += [int(_datetime(x.year, x.month, x.day, h, m, tzinfo=tz).timestamp()) for h in ho for m in mi]
    return [t for t in out if start <= t < end]


DENSE = 12  # un cron qui passe plus de fois par jour n'a pas d'heure affichée : il tourne tout le temps


def programme(ags, crons, midnight, tz):
    """Quand partent les crons des agents et du marchand de sable : b, minuit du jour (secondes) ; c, un par cron : le
    personnage (a), le workflow (w), son nom, les minutes de ses passages depuis b (at). Huit jours, moins s'il le faut pour
    tenir dans un message : l'appli sait donc l'heure suivante même quand le Mac dort. d : ses jours, lundi 1."""
    rows = []
    for c in crons or []:
        k = host(c.get("wf"), c.get("name"), ags)
        if not k:
            continue
        try:
            ts = passages(str(c.get("schedule") or ""), tz if c.get("loc") else _timezone.utc, midnight, 8)
        except ValueError:
            continue  # expression que la page ne lit pas non plus : pas d'heure plutôt qu'une fausse
        days = [_datetime.fromtimestamp(t, tz).isoweekday() for t in ts if t < midnight + 7 * 86400]
        if not ts or max((days.count(d) for d in set(days)), default=0) > DENSE:
            continue
        rows.append({"a": k, "w": str(c["wf"])[:8], "n": str(c.get("name") or "")[:50], "d": "".join(map(str, sorted(set(days)))),
                     "at": [(t - midnight) // 60 for t in ts]})
    for n in range(8, 0, -1):
        out = {"t": "programme", "b": midnight, "c": [dict(r, at=[m for m in r["at"] if m < n * 1440]) for r in rows]}
        if len(canon(out).encode()) <= MAX_BYTES - 30:  # at : la date de publication
            break
    return out


def starts(workflows, prog):
    """Le dernier départ de chaque cron du programme (secondes) : l'appli voit ainsi celui qui n'est pas parti."""
    out = {}
    for w in workflows:
        at = str((w.get("last_run") or {}).get("started_at") or "")[:19]
        if at and str(w.get("id"))[:8] in {c["w"] for c in prog["c"]}:
            out[str(w["id"])[:8]] = int(_datetime.fromisoformat(at).replace(tzinfo=_timezone.utc).timestamp())
    return out


def journal(ags, runs, since="", me=(), n=15):
    """Le journal du jour lu par l'appli : les runs des agents (et du marchand de sable, programme) commencés depuis since (minuit), sans les sous-runs, et
    tes décisions faites depuis le téléphone (me : [{h, n}]), du plus récent au plus vieux (n au plus) ; avec les
    compteurs du jour (runs, ok, ko, me). runs : lignes des datasets office et live (run_row), le même run une fois."""
    ev, seen = [], set()
    for r in runs:
        if r.get("run") in seen or r.get("parent") or str(r.get("start") or "") < since:
            continue
        seen.add(r.get("run"))
        k = host(r.get("wf"), r.get("wf_name"), ags)
        if k:
            st = r.get("status")
            ev.append({"h": r.get("start"), "a": k, "n": str(r.get("wf_name") or "")[:50], "w": str(r.get("wf") or "")[:8],
                       "s": RUN_SHORT.get(st) or ("run" if st in ACTIVE else "stop"), **(failure(r) if st == "Failed" else {})})
    mine = [m for m in me if str(m.get("h") or "") >= since]
    ev += [{"h": m["h"], "a": "boss", "n": str(m.get("n") or "")[:50], "s": "me"} for m in mine]
    ev.sort(key=lambda e: str(e["h"] or ""), reverse=True)
    count = {"runs": sum(e["s"] != "me" for e in ev), "ok": sum(e["s"] == "ok" for e in ev), "ko": sum(e["s"] == "ko" for e in ev), "me": len(mine)}
    return {"t": "journal", "ev": ev[:n], "n": count}


def fit(obj):
    """Ramène un message sous MAX_BYTES : on coupe d'abord le détail (essentiel, placeholders), puis les listes."""
    def size(o):
        return len(canon(o).encode())
    if size(obj) <= MAX_BYTES:
        return obj
    o = _json.loads(canon(obj))
    for g in o.get("gates") or []:
        g["ess"] = g.get("ess", [])[:1]
        if len(g.get("txt") or "") > 300:
            g["txt"] = g["txt"][:300] + "…"
    for a in o.get("agents") or []:
        for w in a.get("w") or []:
            for v in w.get("v") or []:
                v.pop("placeholder", None)
                v.pop("pattern", None)
    for key in ("qs", "gates"):
        while size(o) > MAX_BYTES and len(o.get(key) or []) > 1:
            o[key].pop()
            o["cut"] = 1
    for a in o.get("agents") or []:
        if size(o) <= MAX_BYTES:
            break
        for w in a.get("w") or []:
            if "v" in w:
                w["v"] = "trop"
    return o


def label(cmd, gates_data):
    """Ce que fait une commande, en clair (notification de retour)."""
    a = cmd.get("a") or {}
    c = cmd.get("c")
    if c == "gate":
        g = next((g for g in gates_data.get("gates") or [] if g.get("run") == a.get("run")), {})
        what = {"approve": "✅ Oui", "reject": "⛔ Non", "request_changes": "✏️ Changements"}.get(a.get("d"), "?")
        return f"{what} · {card(g.get('message')).get('ref') or g.get('wf_name') or 'gate'}"
    if c == "answer":
        return "💬 Réponse envoyée à la question"
    if c == "launch":
        return "▶ Lancement demandé"
    if c == "stop":
        return "■ Arrêt demandé"
    return c or "?"
