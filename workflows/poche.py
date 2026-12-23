"""Bureau de poche (cron « Le Bureau · poche », chaque minute) : le Bureau sur le téléphone par ntfy.

À chaque passage :
1. lit les réponses du téléphone (sujet <topic>-rep, depuis le dernier message lu) ; garde celles dont la signature
   est bonne (_poche.verify), les met en attente POCHE_DELAY secondes (poche.delay, 30 par défaut) avec une
   notification « Annuler », et oublie celles qu'un « Annuler » rattrape ;
2. notifie une seule fois chaque nouvelle gate, question, échec d'un agent et blocage de quota, avec la tête du
   personnage ; Oui et Non sur une carte 🟢 ou 🟠, seulement « Ouvrir » sur une 🔴 ou une gate sans pastille ;
3. exécute les commandes dont le délai est passé (en attendant au plus 40 s dans ce passage) : décision de gate
   (API decide, comme gate_decide.py), réponse à une question et lancement (les actions « answer » et « relaunch »
   du Bureau, qui revérifient tout), arrêt d'un run d'agent (API cancel) ;
4. publie l'état (agents avec l'étape en cours, gates, questions) quand il change, le catalogue (agents et leurs
   workflows), le programme (quand partent les crons des agents) et le journal du jour (runs des agents et tes
   décisions, au plus toutes les 10 min) ; l'appli
   (poche/index.html) les lit sur <topic>-etat ;
5. le soir (poche.recap, 21 h par défaut), une notification avec le récap de la journée, une fois.
ntfy.sh limite à 250 messages par jour : au-delà de 180, l'état n'est plus republié, les notifications gardent la
réserve. Rien n'entre sur le Mac : il publie et va lire, jamais l'inverse. Sans poche.topic ni poche.secret : rien.
Sortie : une ligne JSON (ce qui a été lu, envoyé, exécuté), les échecs sur stderr.
"""
import json, os as _os, sys, time, urllib.error, urllib.parse, urllib.request
from datetime import datetime, timezone
from _lib import ACTIVE, CFG, TZ, get, read_json, refresh, send, write_json
from _discussion import conclusion, ecrit, range_copie
from _poche import DECISIONS, EXP_APP, EXP_NOTIF, agents, canon, card, catalogue, command, fit, guest, journal, label, owner, parts, programme, starts, state, verify

P = CFG.get("poche") or {}
if not (P.get("topic") and P.get("secret")):
    print(json.dumps({"skipped": "poche.topic ou poche.secret absent de la config"}))
    sys.exit(0)
BASE = str(P.get("ntfy") or "https://ntfy.sh").rstrip("/")
TOPIC, SECRET = str(P["topic"]), str(P["secret"])
ETAT, REP = TOPIC + "-etat", TOPIC + "-rep"
APP = str(P.get("app") or "")
DELAY = int(P.get("delay", 30))
CACHE = _os.path.join(_os.path.expanduser("~"), ".cache", "pixel-bureau", "poche.json")
LIMIT_STATE, LIMIT_ALL = 180, 240  # messages par jour (ntfy.sh : 250)
REFRESH_S = 8 * 3600  # l'état est republié au moins toutes les 8 h (ntfy.sh garde 12 h)
BEAT_S = 1800  # l'état seul, même inchangé, toutes les 30 min : l'appli sait que le Mac tourne (orange au-delà de 45 min)
MIN_GAP_S = 120  # un changement d'état seul (un run qui démarre) attend 2 min depuis la dernière publication
GAP_S = {"etat": MIN_GAP_S, "journal": 600}  # le journal : au plus toutes les 10 min (budget ntfy)
RECAP_H = int(P.get("recap", 21))  # heure du Mac du récap de la journée
START = time.monotonic()
warnings, done, sent = [], [], []


def now():
    return datetime.now(timezone.utc).timestamp()


# minuit, heure du Mac, en UTC comme les dates de Kronn : un échec d'avant ne met plus l'agent en rouge (comme la page)
TODAY = datetime.fromtimestamp(now()).astimezone().replace(hour=0, minute=0, second=0, microsecond=0).astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")


def warn(msg):
    print("poche : " + msg, file=sys.stderr)
    warnings.append(msg[:200])


try:
    C = read_json(CACHE)
except (OSError, ValueError):
    C = {}
day = datetime.now(timezone.utc).strftime("%Y-%m-%d")
if C.get("day") != day:
    C.update(day=day, sent=0)
C.setdefault("used", {})
C.setdefault("pending", [])
C.setdefault("seen", [])
C.setdefault("fails", [])
C["me"] = [m for m in C.get("me") or [] if str(m.get("h") or "") >= TODAY][-30:]  # tes décisions du jour (journal)


def publish(msg, kind="notif"):
    """Un message sur ntfy (JSON, sujet dans le corps). Budget du jour compté ; False s'il est épuisé ou en échec."""
    if C["sent"] >= (LIMIT_STATE if kind == "etat" else LIMIT_ALL):
        warn(f"budget ntfy du jour atteint ({C['sent']} messages) : {kind} pas envoyé")
        return False
    req = urllib.request.Request(BASE, method="POST", data=json.dumps(msg, ensure_ascii=False).encode(),
                                 headers={"content-type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            r.read()
    except (OSError, ValueError) as e:
        warn(f"ntfy n'a pas pris le message ({kind}) : {str(e)[:120]}")
        return False
    C["sent"] += 1
    sent.append(kind)
    return True


def notify(title, message, a=None, actions=(), click="", priority=3):
    msg = {"topic": TOPIC, "title": title[:200], "message": message[:1000] or " ", "priority": priority}
    if a and APP:
        msg["icon"] = f"{APP}avatars/{a['s']}.png"
    if click or APP:
        msg["click"] = click or APP
    if actions:
        msg["actions"] = list(actions)[:3]
    return publish(msg)


def button(text, cmd_c, cmd_a, ttl=EXP_NOTIF):
    """Bouton de notification : il poste au Mac une commande déjà signée, puis efface la notification."""
    return {"action": "http", "label": text, "url": f"{BASE}/{REP}", "method": "POST",
            "body": canon(command(SECRET, cmd_c, cmd_a, now(), ttl)), "clear": True}


def opener(text, anchor=""):
    return {"action": "view", "label": text, "url": APP + (f"#{anchor}" if anchor else ""), "clear": True}


# ---------- ce que le Bureau sait déjà (datasets de la page, publiés par le cron live) ----------
datasets = {}
try:
    for d in get(f"/pages/{CFG['page_id']}", timeout=30).get("datasets") or []:
        cur = d.get("current")
        datasets[d.get("name")] = json.loads(cur) if isinstance(cur, str) else (cur or {})
except (OSError, ValueError, KeyError) as e:
    warn(f"page du Bureau illisible : {str(e)[:120]}")
G = datasets.get("gates") or {}
LIVE = (datasets.get("live") or {}).get("runs") or []
RUNS = LIVE + ((datasets.get("office") or {}).get("runs") or [])  # live d'abord : le plus frais (journal)
AG = agents(CFG.get("agents"), (datasets.get("agents") or {}).get("agents"))
try:
    WFS = get("/workflows", timeout=30) or []
except (OSError, ValueError) as e:
    WFS = []
    warn(f"workflows illisibles : {str(e)[:120]}")
quota = []
try:
    quota = [q for q in get("/orchestration/provider-quotas", timeout=10) or [] if q.get("blocked")]
except urllib.error.HTTPError as e:
    if e.code != 404:
        warn(f"quota non relu : HTTP {e.code}")
except (OSError, ValueError) as e:
    warn(f"quota non relu : {str(e)[:120]}")
CAT = catalogue(AG, G)
for _a in CAT["agents"]:  # têtes dessinées par la page (tools/poche_tetes.py, rangées par tools/templates.py)
    if isinstance((CFG.get("poche_heads") or {}).get(_a["k"]), str):
        _a["i"] = CFG["poche_heads"][_a["k"]]


# ---------- 1. les réponses du téléphone ----------
def poll():
    since = C.get("cursor") or str(int(now()) - 120)  # premier passage : rien d'avant, pas de vieille commande rejouée
    url = f"{BASE}/{urllib.parse.quote(REP)}/json?poll=1&since={urllib.parse.quote(since)}"
    try:
        with urllib.request.urlopen(url, timeout=15) as r:
            lines = r.read().decode("utf-8", "replace").splitlines()
    except (OSError, ValueError) as e:
        warn(f"réponses du téléphone non lues : {str(e)[:120]}")
        return []
    out = []
    for line in lines:
        try:
            m = json.loads(line)
        except ValueError:
            continue
        if m.get("event") != "message":
            continue
        C["cursor"] = m.get("id") or C.get("cursor")
        try:
            out.append(json.loads(m.get("message") or ""))
        except ValueError:
            warn("réponse illisible ignorée")
    return out


t = now()
C["used"] = {n: e for n, e in C["used"].items() if e > t}  # un numéro expiré ne peut plus servir de toute façon
for cmd in poll():
    why = verify(SECRET, cmd, int(t), C["used"])
    if why:
        warn(f"commande refusée : {why}")
        continue
    C["used"][cmd["n"]] = cmd["exp"]
    a = cmd["a"]
    if cmd["c"] == "undo":
        before = len(C["pending"])
        C["pending"] = [p for p in C["pending"] if p["n"] != a.get("n")]
        if len(C["pending"]) < before:
            done.append("annulé")
            notify("↩️ Annulé", "Rien n'a été fait.", priority=2)
        else:
            notify("↩️ Trop tard pour annuler", "La commande était déjà exécutée.", priority=3)
        continue
    if cmd["c"] == "gate" and (a.get("d") not in DECISIONS or (a.get("d") == "request_changes" and not str(a.get("m") or "").strip())):
        warn("décision de gate invalide (changements sans texte ?)")
        continue
    what = label(cmd, G)
    C["pending"].append({"n": cmd["n"], "c": cmd["c"], "a": a, "due": t + DELAY, "what": what})
    if DELAY > 0:
        notify(f"⏳ {what}", f"Exécuté dans {DELAY} s, sauf si tu annules.", priority=2,
               actions=[button("↩️ Annuler", "undo", {"n": cmd["n"]}, ttl=EXP_APP)])

# ---------- 2. ce qui sonne ----------
waiting = {}
for g in G.get("gates") or []:
    waiting[f"g:{g['run']}|{g.get('gate')}"] = ("g", g)
for q in G.get("questions") or []:
    waiting[f"q:{q['id']}"] = ("q", q)
seen = set(C["seen"])
new = [(k, v) for k, v in waiting.items() if k not in seen]
C["seen"] = sorted(set(waiting) | (seen if warnings else set()))  # lecture en échec : on n'oublie rien
busy_runs = {p["a"].get("run") for p in C["pending"] if p["c"] == "gate"}
for k, (kind, x) in new[:5]:
    if kind == "g":
        if x["run"] in busy_runs:
            continue
        c, a = card(x.get("message")), owner(x.get("wf"), AG)
        gk, gn = guest(x.get("wf_name"))
        who = a["n"] if a else gn if gk != "boss" else (x.get("wf_name") or "Le Bureau")
        a = a or ({"s": gk} if gk != "boss" else None)  # le facteur, le marchand : leur tête (poche/avatars, planches communes)
        acts = []
        if c["p"] in ("vert", "orange"):
            acts = [button("✅ Oui", "gate", {"run": x["run"], "d": "approve"}), button("⛔ Non", "gate", {"run": x["run"], "d": "reject"})]
        acts.append(opener("Ouvrir" if acts else "Ouvrir la carte", f"gate-{x['run']}"))
        dot = {"vert": "🟢", "orange": "🟠", "rouge": "🔴"}.get(c["p"], "✋")
        notify(f"{who} : {dot} {c['ref'] or x.get('wf_name') or 'validation'}", c["ver"] or "Une validation t'attend.", a, acts,
               priority=4)
    else:
        opts = x.get("options") or []
        acts = []
        if 0 < len(opts) <= 2 and not x.get("items") and not x.get("multiple"):
            acts = [button(o["label"][:20], "answer", {"choice": f"{x['id']}|{o['id']}"}) for o in opts]
        acts.append(opener("Ouvrir", f"q-{x['id']}"))
        notify(f"❓ {x.get('title') or 'Une question'}", x.get("question") or "", None, acts, priority=4)
if len(new) > 5:
    notify(f"✋ {len(new) - 5} autre(s) décision(s) t'attendent", "Ouvre l'appli pour les voir.", priority=3)
# échecs : le dernier run d'un workflow d'agent, une seule fois
fails = list(C["fails"])  # dans l'ordre d'arrivée : on oublie les plus vieux
for w in WFS:
    a, lr = owner(w.get("id"), AG), w.get("last_run") or {}
    if not a or lr.get("status") != "Failed":
        continue
    key = f"f:{w['id']}|{lr.get('id') or lr.get('started_at')}"
    if key in fails:
        continue
    fails.append(key)
    if C.get("started"):  # premier passage : les vieux échecs ne sonnent pas
        notify(f"⚠️ {a['n']} : échec", f"« {w.get('name')} » a échoué.", a, [opener("Ouvrir", f"a-{a['k']}")], priority=3)
for q in quota:
    key = f"b:{q.get('provider')}|{q.get('reset_at')}"
    if key not in fails:
        fails.append(key)
        notify("🔥 Plus de jetons", f"{q.get('provider')} bloqué jusqu'à {q.get('reset_at') or '?'} : les agents attendent.", priority=4)
C["fails"] = fails[-300:]
C["started"] = True


# ---------- 3. exécuter ----------
def trigger(action, variables):
    wid = (CFG.get("actions") or {}).get(action)
    if not wid:
        raise RuntimeError(f"action « {action} » pas installée")
    send("POST", "/mcp/workflow-trigger", {"workflow_id": wid, "variables": variables})


def execute(p):
    a = p["a"]
    if p["c"] == "gate":
        g = next((g for g in G.get("gates") or [] if g.get("run") == a.get("run")), None)
        if not g:
            raise RuntimeError("cette gate n'attend plus (déjà décidée ?)")
        m, dit = str(a.get("m") or "")[:2000], ""
        if (g.get("disc") or {}).get("id"):  # 💬 la gate du plan discutée : comme gate_decide.py, la décision emporte la discussion
            if ecrit(g["disc"]["id"]):
                raise RuntimeError("l'agent répond encore dans la discussion : décide quand il a fini")
            dit = conclusion(g["disc"]["id"])
        send("POST", f"/workflows/{g['wf']}/runs/{g['run']}/decide",
             {"decision": a["d"], "gate_step": g.get("gate") or None, "comment": "\n\n".join(x for x in (m, dit) if x) or None})
        if dit:
            range_copie(g["disc"]["id"])
        refresh("live")
    elif p["c"] == "answer":
        if a.get("choice") not in {r.get("id") for r in G.get("qrows") or []}:
            raise RuntimeError("cette question n'attend plus de réponse")
        trigger("answer", {"choice": a["choice"], "text": str(a.get("text") or "")[:2000]})
    elif p["c"] == "launch":
        ok = {w["id"] for ag in CAT["agents"] for w in ag["w"]}
        if a.get("wf") not in ok:
            raise RuntimeError("ce workflow ne se lance pas depuis l'appli")
        trigger("relaunch", {"wf_id": a["wf"], "params": str(a.get("params") or "")[:4000]})
    elif p["c"] == "stop":
        if not owner(a.get("wf"), AG):
            raise RuntimeError("seuls les runs des agents s'arrêtent depuis l'appli")
        runs = get(f"/workflows/{a['wf']}/runs?limit=10", timeout=30) or []
        if not any(r.get("id") == a.get("run") and r.get("status") in ACTIVE for r in runs):
            raise RuntimeError("ce run ne tourne plus")
        send("POST", f"/workflows/{a['wf']}/runs/{a['run']}/cancel", {})
        refresh("live")


while C["pending"]:
    t = now()
    due = [p for p in C["pending"] if p["due"] <= t]
    if not due:
        wait = min(p["due"] for p in C["pending"]) - t
        if time.monotonic() - START + wait > 40:
            break  # le prochain passage s'en charge
        time.sleep(max(0.0, wait))
        continue
    for p in due:
        C["pending"].remove(p)
        try:
            execute(p)
            done.append(p["c"])
            C["me"].append({"h": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "n": p["what"]})
            notify(f"✓ {p['what']}", "C'est fait.", priority=2)
        except Exception as e:
            warn(f"{p['c']} pas fait : {str(e)[:160]}")
            notify(f"⚠️ Pas fait : {p['what']}", str(e)[:300], priority=4)


# ---------- 4. l'état pour l'appli ----------
def publish_state(obj, key):
    """Publié s'il a changé (un état seul attend MIN_GAP_S, sauf si une gate ou une question arrive ou part), et au
    moins toutes les REFRESH_S : l'appli relit le dernier message de chaque sorte, que ntfy.sh garde 12 h."""
    body = fit(obj)
    h, t, last = canon(body), now(), C.get(key) or {}
    ids = [g["run"] for g in body.get("gates") or []] + [q["id"] for q in body.get("qs") or []] + [b.get("run") for b in body.get("busy") or []]
    age = t - last.get("at", 0)
    if h == last.get("h") and age < (BEAT_S if key == "etat" else REFRESH_S):
        return
    if h != last.get("h") and ids == last.get("ids") and age < GAP_S.get(key, 0):
        return
    if publish({"topic": ETAT, "title": key, "message": canon(dict(body, at=int(t)))}, "etat"):
        C[key] = {"h": h, "at": t, "ids": ids}


def publish_catalogue(cat):
    """Le catalogue en morceaux (_poche.parts), republié s'il a changé et au moins toutes les REFRESH_S."""
    h, t, last = canon(cat), now(), C.get("catalogue") or {}
    if h == last.get("h") and t - last.get("at", 0) < REFRESH_S:
        return
    if all([publish({"topic": ETAT, "title": "catalogue", "message": canon(dict(b, at=int(t)))}, "etat") for b in parts(cat)]):
        C["catalogue"] = {"h": h, "at": t}


publish_catalogue(CAT)
_inv = {k[2:]: v for k, v in (CFG.get("poche_heads") or {}).items() if k.startswith("g:") and isinstance(v, str)}
if _inv:  # têtes des personnages des gates sans agent (facteur, marchand, boss) : _poche.guest
    publish_state({"t": "invites", "x": _inv}, "invites")
if CFG.get("poche_icon"):  # icône de l'écran d'accueil (tools/templates.py, poche_icon) et enseigne : ntfy.sh les garde 12 h
    publish_state({"t": "icone", "png": CFG["poche_icon"], **({"e": CFG["poche_enseigne"]} if CFG.get("poche_enseigne") else {})}, "icone")
ST = state(AG, WFS, G, bool(quota), TODAY, {r.get("run"): r for r in LIVE})
ST["busy"] = [{"c": p["c"], "run": p["a"].get("run"), "what": p["what"]} for p in C["pending"]]
_mid = int(datetime.fromtimestamp(now()).astimezone().replace(hour=0, minute=0, second=0, microsecond=0).timestamp())
PR = programme(AG, (datasets.get("office") or {}).get("crons"), _mid, TZ)
if PR["c"] or C.get("programme"):
    publish_state(PR, "programme")
    ST["cr"] = starts(WFS, PR)
publish_state(ST, "etat")
J = journal(AG, RUNS, TODAY, C["me"])
if J["ev"] or C.get("journal"):  # rien du jour et jamais publié : pas de message vide
    publish_state(J, "journal")
_local = datetime.fromtimestamp(now()).astimezone()
if _local.hour >= RECAP_H and C.get("recap") != _local.strftime("%Y-%m-%d") and (J["n"]["runs"] or J["n"]["me"]):
    C["recap"] = _local.strftime("%Y-%m-%d")
    n = J["n"]
    notify("📒 Ta journée au Bureau", f"{n['runs']} run(s) des agents, dont {n['ok']} réussi(s) et {n['ko']} en échec · "
           f"{n['me']} décision(s) depuis le téléphone.", None, [opener("Voir le journal", "journal")], priority=2)

try:
    _os.makedirs(_os.path.dirname(CACHE), exist_ok=True)
    write_json(CACHE, C)
except OSError as e:
    warn(f"cache non écrit : {e}")
print(json.dumps({"read": len(C.get("used") or {}), "sent": sent, "done": done, "pending": len(C["pending"]),
                  "budget": C["sent"], "warnings": warnings}, ensure_ascii=False))
