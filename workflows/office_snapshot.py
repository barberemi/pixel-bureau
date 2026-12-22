"""Instantané de la journée (toutes les 10 min) : runs et discussions du jour, crons, purge des vieux runs du Bureau.

warnings (#8) : lectures ou écritures en échec dont le dataset est publié quand même, incomplet (question d'un
« interroger » illisible, bilan du nettoyage non gardé ou illisible) ; chacune écrite aussi sur stderr (run Kronn).
"""
import os as _os, re, sys, urllib.request
from datetime import datetime, timedelta, timezone
from _lib import API, CFG, TZ, ACTIVE, dumps, get, get_all, bureau_hidden, is_bureau_disc, run_row, disc_row, err_of, read_json, write_json
from _vars import run_vars
from _defs import definition, save_definitions


now = datetime.now(TZ)
PURGE_HOURS = (7, 13)  # heures de Paris du nettoyage des vieux runs (premier passage de l'heure)
PURGE_LOG = _os.path.join(_os.path.expanduser("~"), ".cache", "pixel-bureau", "purge.json")
day_start = now.replace(hour=0, minute=0, second=0, microsecond=0).astimezone(timezone.utc)
since = day_start.isoformat().replace("+00:00", "Z")
warnings = []


def warn(msg):
    print("bureau : " + msg, file=sys.stderr)
    warnings.append(msg)


WFS = get("/workflows")
runs = []
for wf in WFS:
    if bureau_hidden(wf):  # désactivé, il garde ses runs du jour (live_snapshot.py) ; Angela (temps_ia) : ses runs restent
        continue
    lr = wf.get("last_run") or {}
    if (lr.get("started_at") or "") < since and lr.get("status") not in ACTIVE:
        continue
    page, off = [], 0
    while True:
        batch = get(f"/workflows/{wf['id']}/runs?limit=15&offset={off}")
        page += batch
        off += 15
        if len(batch) < 15 or min((b.get("started_at") or "") for b in batch) < since:
            break
    for r in page:
        if (r.get("started_at") or "") < since and r.get("status") not in ACTIVE:
            continue
        runs.append(run_row(wf, r))
        runs[-1]["vars"] = run_vars(wf, r, runs[-1]["vars"])  # Kronn ne les rend plus (_vars.py)

projects = {p["id"]: p.get("name") for p in get("/projects")}
ALL_DISCS = get_all("/discussions", since=since)  # du jour (et un peu plus : la page qui franchit since)
discs = [disc_row(d, projects) for d in ALL_DISCS
         if d["updated_at"] >= since and not d.get("archived") and not is_bureau_disc(d)]

# Tes actions du jour depuis Le Bureau que les runs des agents ne disent pas (le fil : « Tu commentes », « Tu interroges ») :
# - comment : runs du workflow « commenter un ticket » (ses variables : clé et texte du commentaire) ;
# - ask : discussions du Quick Prompt « interroger un agent » (le prompt rendu porte l'id du workflow et la question).
# Les relances et lancements se lisent sur les runs eux-mêmes (« man »), les validations sur leur étape Gate.
actions = []
ACTIONS = CFG.get("actions") or {}
for wf in WFS:
    if wf["id"] != ACTIONS.get("comment") or ((wf.get("last_run") or {}).get("started_at") or "") < since:
        continue
    for r in get(f"/workflows/{wf['id']}/runs?limit=15"):
        if (r.get("started_at") or "") < since:
            continue
        tc = r.get("trigger_context") if isinstance(r.get("trigger_context"), dict) else {}
        actions.append({"k": "comment", "at": r.get("started_at"), "ok": r.get("status") == "Success",
                        "key": str(tc.get("jira_ticket_key") or "")[:20], "txt": " ".join(str(tc.get("comment") or "").split())[:80]})
ASK_WF = re.compile(r"workflow Kronn d'id ([0-9a-f-]{36})")
ASK_Q = re.compile(r"à cette question : (.+)")
for d in ALL_DISCS:
    if not str(d.get("title") or "").startswith("Le Bureau · interroger") or (d.get("created_at") or "") < since:
        continue
    try:
        first = str(((get(f"/discussions/{d['id']}").get("messages") or [{}])[0]).get("content") or "")
    except Exception as e:
        first = ""
        warn(f"question d'un « interroger » illisible ({str(e)[:120] or type(e).__name__})")
    w, q = ASK_WF.search(first), ASK_Q.search(first)
    actions.append({"k": "ask", "at": d["created_at"], "wf": w and w.group(1), "q": q and q.group(1).strip()[:80]})


# Nettoyage : uniquement les runs des crons du Bureau, terminés depuis plus de 7 jours.
# (Kronn n'a qu'une purge globale ; on ne touche ici à aucun autre workflow.)
# Kronn ne sait pas lister « les runs de plus de 7 jours » : il faut relire tous les runs (~6 000, ~120 GET).
# On ne le fait donc qu'au premier passage de 7h et de 13h (heure de Paris), pas toutes les 10 min ;
# 13h rattrape une matinée où le Mac dormait.
BUREAU_WORKFLOWS = [w for w in (CFG.get("workflows") or {}).values() if w]
cutoff = (datetime.now(timezone.utc) - timedelta(days=7)).isoformat().replace("+00:00", "Z")
purge = {"at": None, "deleted": 0, "errors": 0, "last_error": None}
if now.hour in PURGE_HOURS and now.minute < 10:
    purge["at"] = datetime.now(timezone.utc).isoformat()
    for wid in BUREAU_WORKFLOWS:
        try:
            old = []
            off = 0
            while True:
                batch = get(f"/workflows/{wid}/runs?limit=50&offset={off}")
                old += [r["id"] for r in batch if r.get("finished_at") and r["finished_at"] < cutoff
                        and r.get("status") in ("Success", "Failed", "Cancelled", "Partial", "Interrupted")]
                off += 50
                if len(batch) < 50:
                    break
        except Exception as e:
            purge["errors"] += 1
            purge["last_error"] = f"liste des runs de {wid[:8]} : {e}"[:200]
            continue
        for rid in old:
            try:
                urllib.request.urlopen(urllib.request.Request(f"{API}/workflows/{wid}/runs/{rid}", method="DELETE"), timeout=30)
                purge["deleted"] += 1
            except Exception as e:
                purge["errors"] += 1
                purge["last_error"] = f"suppression du run {rid[:8]} : {e}"[:200]
    try:  # bilan gardé hors du dépôt : la page l'affiche jusqu'au nettoyage suivant
        _os.makedirs(_os.path.dirname(PURGE_LOG), exist_ok=True)
        write_json(PURGE_LOG, purge)
    except Exception as e:
        warn(f"bilan du nettoyage non gardé, absent des prochains passages ({str(e)[:120] or type(e).__name__})")
else:
    try:
        purge = read_json(PURGE_LOG)
    except FileNotFoundError:
        pass  # aucun nettoyage encore fait sur cette machine : rien à afficher, pas une erreur
    except Exception as e:
        warn(f"bilan du dernier nettoyage illisible ({str(e)[:120] or type(e).__name__})")

runs.sort(key=lambda x: x["start"] or "")
crons = []
# workflows désactivés : leurs échecs passés ne sont plus à traiter (la page les montre « désactivé »)
disabled = [w["id"] for w in WFS if not w.get("enabled")]
for w in WFS:
    if w.get("enabled") and w.get("trigger_type") == "cron" and not bureau_hidden(w):
        tr = definition(w["id"]).get("trigger") or {}  # cache disque 10 min partagé avec gates_snapshot (#17)
        if tr.get("schedule"):
            c = {"wf": w["id"], "name": w["name"], "schedule": tr["schedule"]}
            if tr.get("timezone") == ((CFG.get("rhythm") or {}).get("timezone") or "Europe/Paris"):
                c["loc"] = True  # heures écrites à l'heure du bureau, pas en UTC (34-cron.js)
            crons.append(c)
save_definitions()

# crons du Bureau dont le dernier passage a échoué (Jira refusé, script en erreur…) : la page le dit dans le panneau
# Fraîcheur au lieu d'un simple retard. Un GET de plus seulement pour un cron en échec.
health = {}
for key, wid in (CFG.get("workflows") or {}).items():
    lr = next(((w.get("last_run") or {}) for w in WFS if w["id"] == wid), {})
    if lr.get("status") != "Failed":
        continue
    last = next(iter(get(f"/workflows/{wid}/runs?limit=1")), {})
    bad = next((s for s in last.get("step_results") or [] if s.get("status") == "Failed"), None)
    health[key] = {"at": last.get("finished_at") or lr.get("finished_at"), "step": bad and bad["step_name"], "err": bad and err_of(bad)}

snap = {"generated_at": datetime.now(timezone.utc).isoformat(), "day": now.strftime("%Y-%m-%d"), "runs": runs, "discussions": discs,
        "crons": crons, "disabled": disabled, "purge": purge, "bureau_failed": health, "actions": actions,
        "warnings": warnings}
out = dumps(snap)
# Sous la limite de 100 Ko d'une sortie Exec, par paliers : étapes des runs réussis finis depuis plus de 3 h (sauf Gate),
# puis de tous les runs réussis, puis les plus vieux runs réussis eux-mêmes (comptés dans « truncated »).
cut = (datetime.now(timezone.utc) - timedelta(hours=3)).isoformat()
for older in (cut, "9999"):
    for r in runs:
        if len(out.encode()) < 90000:
            break
        if r["status"] == "Success" and any(s.get("k") != "Gate" for s in r["steps"]) and (r["end"] or "") < older:
            r["steps"] = [s for s in r["steps"] if s.get("k") == "Gate"]  # la page date tes validations par leur étape Gate
            out = dumps(snap)
while len(out.encode()) >= 90000 and any(r["status"] == "Success" for r in runs):
    ok = [i for i, r in enumerate(runs) if r["status"] == "Success"][:max(1, len(runs) // 10)]
    for i in reversed(ok):
        del runs[i]
    snap["truncated"] = snap.get("truncated", 0) + len(ok)
    out = dumps(snap)
print(out)
