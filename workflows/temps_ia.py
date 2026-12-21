"""Temps passé IA : le récap de fin de sprint de ce que tu as fait sur l'outillage IA hors des tickets Jira, trié par toi
dans la page, puis posé dans le ticket de suivi du sprint (modèle temps_ia).

  python3 -c <ce script> cible <run> [maintenant]  # stdin : la recherche Jira (label du suivi, sprint ouvert, à toi) ;
                                                   #   stdout : la clé du ticket ; pas de ticket, pas le moment : code 3
  python3 -c <ce script> garde <run>               # stdin : le ticket (REST v2) ; tableau déjà rempli : code 3 (0 token)
  python3 -c <ce script> releve <run> [maintenant] # le dossier de l'archiviste (stdout) ; rien de nouveau : code 3
  python3 -c <ce script> propose <run>             # stdin : les lignes de l'archiviste ; stdout : le dataset temps_ia
  python3 -c <ce script> carte_tri <run>           # le message de la gate du tri (ouvre la fenêtre, enregistre)
  python3 -c <ce script> tri                       # stdin : le code « TPIA1:… » de la fenêtre ; tri gardé, gate tri approuvée
  python3 -c <ce script> apercu <run>              # le message de la gate finale : les lignes telles qu'elles seront postées
  python3 -c <ce script> champs <run>              # le corps du PUT Jira (description, points), en JSON
  python3 -c <ce script> fin <run>                 # stdin : la réponse du PUT Jira (ou null) ; le dataset temps_ia de fin ;
                                                   #   posté : les sessions des lignes gardées et écartées retenues

Le ticket de suivi est créé chaque sprint par une automatisation Jira (label temps_ia.label, assigné au boss) : ce script
ne crée jamais de ticket. Son tableau a les colonnes Date | Workflow | Action | Détail ; une ligne vide l'attend. S'il a
déjà une ligne remplie, le run s'arrête dès le départ (garde), sans agent.

Le cron tourne le jeudi aux deux heures UTC où il est temps_ia.heure au bureau (défaut 15) ; il ne travaille que la
semaine où le sprint finit (fin dans temps_ia.avant_fin jours au plus, défaut 2). Un lancement à la main (▶ Lancer,
↻ Relancer) passe toujours, à toute heure.

Le relevé (0 token) lit l'historique de Claude Code (temps_ia.historique, défaut ~/.claude/history.jsonl) sur les dates du
sprint, pour les projets dont le chemin contient un des temps_ia.projets, et les commits des dépôts temps_ia.depots
(chemins locaux) ; une session qui cite une clé du projet Jira (jira.project) a son propre ticket : écartée. Le temps
actif d'une session : les écarts entre deux demandes, chacun compté jusqu'à PAUSE minutes, plus QUEUE minutes.

Le tri : la fenêtre « Temps passé IA » de la page (page/src/47-tempsia.js) copie un code « TPIA1:<base64 JSON> »,
{run, lignes: [{id, garder, date, workflow, action, detail, minutes, pr, origines}], points}, collé dans la carte Kronn du
workflow « Le Bureau · temps IA, tri » ; il est vérifié contre le dataset (même run, tri attendu), gardé dans le dossier
du run, puis la gate « tri » est approuvée. Sans tri (gate approuvée dans Kronn), la proposition de l'archiviste vaut tri.

Points : Story Points et Story Points AI au même nombre, champs temps_ia.champs (sinon jira.points_fields).
Dossier d'un run : ~/.cache/pixel-bureau/temps_ia/<run>/ ; lignes déjà postées ou écartées :
~/.local/share/pixel-bureau/temps_ia/vus.json (jamais reproposées).
Codes de sortie (signaux exit_N de Kronn) : 1 entrée refusée, 3 rien à faire (pas de ticket, pas le moment, tableau
déjà rempli, rien de nouveau).
"""
import base64, datetime, glob, json, os, re, subprocess, sys
from _lib import CFG, TZ, get, send, write_json
from _lib import read_json as _lit
from _gate import carte

PAUSE, QUEUE = 30, 10  # minutes : un écart plus long entre deux demandes ne compte que PAUSE ; QUEUE après la dernière
MAX_SESSIONS, MAX_DEMANDES, MAX_DEMANDE = 60, 14, 180  # dossier de l'archiviste : sous les 100 Ko d'une sortie d'étape
MAX_LIGNES, MAX_TEXTE = 40, 300
ACTIONS = ("Création", "Amélioration", "Correction", "Cadrage", "Réglage")
POINTS = (1, 2, 3, 5, 8, 13, 21)
SEUILS = ((60, 1), (120, 2), (210, 3), (300, 5), (420, 8), (630, 13))  # minutes -> points (< 1 h = 1, ½ j = 3, 1 j = 8, 1 j ½ = 13), au-delà 21
COLONNES = ("Date", "Workflow", "Action", "Détail")
PREFIXE = "TPIA1:"


def read_json(path):
    """Un fichier du dossier du run ou de la garde : absent ou illisible, None."""
    try:
        return _lit(path)
    except (OSError, ValueError):
        return None


def reglage():
    r = CFG.get("temps_ia")
    return r if isinstance(r, dict) else {}


def fail(code, msg):
    print(msg, file=sys.stderr if code == 1 else sys.stdout)
    sys.exit(code)


def maintenant(arg=None):
    if arg:
        return datetime.datetime.fromisoformat(arg).astimezone(TZ)
    return datetime.datetime.now(TZ)


def dossier(run_id):
    if not re.fullmatch(r"[\w-]{6,64}", str(run_id or "")):
        fail(1, "Run invalide.")
    d = os.path.expanduser(os.path.join(reglage().get("cache") or "~/.cache/pixel-bureau/temps_ia", run_id))
    os.makedirs(d, exist_ok=True)
    return d


def vus_path():
    return os.path.expanduser(os.path.join(reglage().get("garde") or "~/.local/share/pixel-bureau/temps_ia", "vus.json"))


def lis_stdin():
    raw = sys.stdin.read().strip()
    if not raw or raw == "null":
        return None
    try:
        return json.loads(raw)
    except ValueError:
        fail(1, "Entrée illisible (JSON attendu).")


def points_de(minutes):
    for limite, p in SEUILS:
        if minutes < limite:
            return p
    return 21


def duree(minutes):
    m = int(round(minutes or 0))
    if m < 60:
        return f"~{max(m, 5)} min"
    h, r = divmod(m, 60)
    return f"~{h} h {r:02d}" if r >= 10 else f"~{h} h"


def date_iso(v):
    try:
        return datetime.datetime.fromisoformat(str(v).replace("Z", "+00:00")).astimezone(TZ)
    except ValueError:
        return None


def autre_passage(local, h):
    """Le passage du cron qui ne tombe pas à temps_ia.heure (il tourne aux deux heures UTC possibles, à la minute 0)."""
    return local.minute < 15 and local.hour != h and abs(local.hour - h) == 1


def lance_par_cron(run_id):
    """Le type de déclenchement du run (trigger_context de Kronn) ; illisible : traité comme un lancement à la main."""
    for wid in [(CFG.get("workflows") or {}).get("temps_ia")]:
        if not wid:
            continue
        try:
            r = get(f"/workflows/{wid}/runs/{run_id}", timeout=20) or {}
        except Exception:
            return False
        t = (r.get("trigger_context") or {}).get("type") or r.get("trigger_type") or ""
        return str(t).lower() == "cron"
    return False


def sprint_de(fields):
    """Le sprint ouvert du ticket, depuis le champ sprint (jira.sprint_field) : {name, start, end} ou None."""
    champ = (CFG.get("jira") or {}).get("sprint_field") or "customfield_10020"
    val = (fields or {}).get(champ) or []
    for s in val if isinstance(val, list) else [val]:
        if isinstance(s, dict) and s.get("state") == "active":
            return {"name": s.get("name") or "", "start": s.get("startDate") or "", "end": s.get("endDate") or ""}
    return None


# ---------- 1. le ticket ----------
def cible(run_id, entree, now):
    issues = (entree or {}).get("issues") or []
    if not issues:
        fail(3, "Pas de ticket de suivi ouvert pour ce sprint (label " + (reglage().get("label") or "suivi-ia") + ") : rien à faire.")
    it = issues[0]
    sp = sprint_de(it.get("fields"))
    if lance_par_cron(run_id):
        h = int(reglage().get("heure") or 15)
        if autre_passage(now, h):
            fail(3, "Autre passage du cron (heure d'été ou d'hiver) : rien à faire.")
        fin = date_iso(sp["end"]) if sp else None
        jours = float(reglage().get("avant_fin") or 2)
        if not fin or (fin - now).total_seconds() > jours * 86400:
            fail(3, "Le sprint ne finit pas cette semaine : le récap attend le jeudi de la fin de sprint.")
    write_json(os.path.join(dossier(run_id), "cible.json"), {"key": it["key"], "sprint": sp})
    print(it["key"])


def lignes_tableau(desc):
    """Les lignes du premier tableau (wiki Jira) d'une description : (index de l'en-tête, [(index, cellules)])."""
    lines = str(desc or "").split("\n")
    head = next((i for i, l in enumerate(lines) if l.strip().startswith("||")), None)
    if head is None:
        return None, []
    rows = []
    for i in range(head + 1, len(lines)):
        l = lines[i].strip()
        if not l.startswith("|") or l.startswith("||"):
            break
        rows.append((i, [c.strip() for c in l.strip("|").split("|")]))
    return head, rows


def rempli(cellules):
    return any(c.strip() and c.strip() not in (" ", "&nbsp;") for c in cellules)


def garde(run_id, issue):
    if not isinstance(issue, dict) or not issue.get("key"):
        fail(1, "Ticket illisible.")
    desc = (issue.get("fields") or {}).get("description") or ""
    head, rows = lignes_tableau(desc)
    if any(rempli(c) for _, c in rows):
        fail(3, f"Le tableau de {issue['key']} a déjà des lignes : rien à faire (le récap ne réécrit jamais un tableau rempli).")
    c = read_json(os.path.join(dossier(run_id), "cible.json")) or {}
    write_json(os.path.join(dossier(run_id), "ticket.json"),
               {"key": issue["key"], "summary": (issue.get("fields") or {}).get("summary") or "", "description": desc,
                "sprint": c.get("sprint") or sprint_de(issue.get("fields"))})
    print(f"{issue['key']} : tableau vide, le relevé peut commencer.")


# ---------- 2. le relevé ----------
def projets():
    return [str(p) for p in reglage().get("projets") or ["pixel-bureau", "Kronn"] if p]


def ticket_re():
    keys = [k for k in [(CFG.get("jira") or {}).get("project")] + list(reglage().get("projets_jira") or []) if k]
    return re.compile(r"\b(?:" + "|".join(re.escape(k) for k in keys) + r")-\d+\b") if keys else None


def vus():
    return set((read_json(vus_path()) or {}).get("sessions") or [])


def sessions(debut, fin, deja):
    """Les sessions de l'historique de Claude Code sur la période, des projets d'outillage IA, sans ticket à elles."""
    path = os.path.expanduser(reglage().get("historique") or "~/.claude/history.jsonl")
    if not os.path.exists(path):
        return []
    pr, tk = projets(), ticket_re()
    par = {}
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            try:
                d = json.loads(line)
            except ValueError:
                continue
            proj = str(d.get("project") or "")
            ts = d.get("timestamp")
            if not isinstance(ts, (int, float)) or not any(p in proj for p in pr):
                continue
            t = datetime.datetime.fromtimestamp(ts / 1000, TZ)
            if not debut <= t <= fin:
                continue
            sid = str(d.get("sessionId") or d.get("session_id") or proj + "@" + t.strftime("%Y-%m-%d"))
            par.setdefault(sid, {"id": sid, "projet": os.path.basename(proj.rstrip("/")), "t": [], "demandes": [], "ticket": False})
            s = par[sid]
            s["t"].append(t)
            txt = re.sub(r"\s+", " ", str(d.get("display") or "")).strip()
            if tk and tk.search(txt):
                s["ticket"] = True
            if txt and not txt.startswith("/") and not txt.startswith("!"):
                s["demandes"].append(txt[:MAX_DEMANDE])
    out = []
    for s in par.values():
        if s["ticket"] or s["id"] in deja or not s["demandes"]:
            continue
        ts = sorted(s["t"])
        actif = sum(min((b - a).total_seconds() / 60, PAUSE) for a, b in zip(ts, ts[1:])) + QUEUE
        dem = s["demandes"]
        out.append({"id": s["id"], "projet": s["projet"], "debut": ts[0].isoformat(timespec="minutes"),
                    "fin": ts[-1].isoformat(timespec="minutes"), "minutes": round(actif), "n": len(dem),
                    "demandes": dem[:MAX_DEMANDES // 2] + dem[-(MAX_DEMANDES // 2):] if len(dem) > MAX_DEMANDES else dem})
    out.sort(key=lambda s: s["debut"])
    return out[-MAX_SESSIONS:]


def commits(debut, fin):
    """Les commits des dépôts d'outillage (chemins locaux) sur la période, sans clé du projet Jira."""
    tk, out = ticket_re(), []
    for depot in reglage().get("depots") or []:
        path = os.path.expanduser(str(depot))
        try:
            r = subprocess.run(["git", "-C", path, "log", "--all", "--no-merges", f"--since={debut.isoformat()}",
                                f"--until={fin.isoformat()}", "--format=%h%x09%ad%x09%s", "--date=iso-strict"],
                               capture_output=True, text=True, timeout=30)
        except (OSError, subprocess.TimeoutExpired):
            continue
        for l in r.stdout.splitlines():
            h, _, rest = l.partition("\t")
            quand, _, sujet = rest.partition("\t")
            if sujet and not (tk and tk.search(sujet)):
                out.append({"depot": os.path.basename(path.rstrip("/")), "commit": h, "date": quand[:16], "sujet": sujet[:160]})
    return out[-200:]


def releve(run_id, now):
    t = read_json(os.path.join(dossier(run_id), "ticket.json"))
    if not t:
        fail(1, "Ticket du run introuvable (étape garde).")
    sp = t.get("sprint") or {}
    debut = date_iso(sp.get("start")) or now - datetime.timedelta(days=14)
    ss, cs = sessions(debut, now, vus()), commits(debut, now)
    if not ss:
        fail(3, "Aucune session d'outillage IA hors ticket sur ce sprint : rien à poster.")
    d = {"ticket": t["key"], "sprint": sp.get("name") or "", "du": debut.date().isoformat(), "au": now.date().isoformat(),
         "actions": list(ACTIONS), "sessions": ss, "commits": cs}
    write_json(os.path.join(dossier(run_id), "releve.json"), d)
    print(json.dumps(d, ensure_ascii=False))


# ---------- 3. la proposition ----------
def texte(v, n=MAX_TEXTE):
    return re.sub(r"\s+", " ", str(v or "")).strip().replace("|", "/")[:n]


def nettoie(l, i):
    action = texte(l.get("action"), 30)
    action = next((a for a in ACTIONS if a.lower() == action.lower()), action or "Amélioration")
    try:
        minutes = max(5, min(int(round(float(l.get("minutes") or 0))), 60 * 24))
    except (TypeError, ValueError):
        minutes = 5
    return {"id": str(l.get("id") or f"L{i}")[:12], "garder": bool(l.get("garder", True)), "date": texte(l.get("date"), 20),
            "workflow": texte(l.get("workflow"), 80), "action": action, "detail": texte(l.get("detail")),
            "minutes": minutes, "pr": texte(l.get("pr"), 60), "preuves": texte(l.get("preuves"), 160),
            "raison": texte(l.get("raison"), 160), "sessions": [str(s)[:80] for s in l.get("sessions") or []][:20],
            "origines": [str(o)[:12] for o in l.get("origines") or []][:10]}


def gardees(lignes):
    return [l for l in lignes if l.get("garder")]


def dataset(run_id, statut, lignes, points=None, extra=None):
    t = read_json(os.path.join(dossier(run_id), "ticket.json")) or {}
    base = ((CFG.get("jira") or {}).get("site") or "").rstrip("/")
    total = sum(l["minutes"] for l in gardees(lignes))
    out = {"generated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"), "run": run_id,
           "statut": statut, "ticket": {"key": t.get("key") or "", "summary": t.get("summary") or "",
                                       "url": f"{base}/browse/{t.get('key')}" if base and t.get("key") else ""},
           "sprint": (t.get("sprint") or {}).get("name") or "", "lignes": lignes, "minutes": total,
           "points_proposes": points_de(total) if total else 0, "points": points or (points_de(total) if total else 0)}
    out.update(extra or {})
    return out


def propose(run_id, entree):
    lignes = [nettoie(l, i) for i, l in enumerate(((entree or {}).get("lignes") or [])[:MAX_LIGNES], 1) if isinstance(l, dict)]
    ids = set()
    for i, l in enumerate(lignes, 1):  # ids uniques, la page s'en sert pour fusionner
        if l["id"] in ids:
            l["id"] = f"L{i}"
        ids.add(l["id"])
    d = dataset(run_id, "tri", lignes)
    write_json(os.path.join(dossier(run_id), "proposition.json"), d)
    print(json.dumps(d, ensure_ascii=False))


def carte_tri(run_id):
    p = read_json(os.path.join(dossier(run_id), "proposition.json")) or {}
    lignes, key = p.get("lignes") or [], (p.get("ticket") or {}).get("key") or "?"
    g = gardees(lignes)
    verdict = (f"L'archiviste propose {len(g)} ligne(s) sur {len(lignes)}, {duree(p.get('minutes'))} au total : "
               f"{p.get('points_proposes') or 0} pts proposés.") if lignes else "L'archiviste n'a trouvé aucune ligne à proposer."
    print(carte("regarder", key, verdict, "Trie les lignes dans la fenêtre « Temps passé IA » du Bureau",
                [("🗂", "Enregistrer le tri (fenêtre)", "valide cette étape avec tes cases, fusions et points"),
                 ("✅", "Approuver", "garde la proposition telle quelle"),
                 ("✏️", "Changements", "l'archiviste refait sa proposition avec ton message"),
                 ("⛔", "Rejeter", "rien n'est posté dans Jira")],
                essentiel=[f"{'☑' if l['garder'] else '☐'} {l['date']} · {l['workflow']} · {l['action']} : {l['detail'][:80]} · {duree(l['minutes'])}"
                           for l in lignes], libelle="À TRIER", vus=8))


# ---------- 4. le tri (fenêtre de la page) ----------
def courant():
    """Le dataset temps_ia de la page, tel que Kronn le garde."""
    page = (CFG.get("page_id") or "")
    for d in (get(f"/pages/{page}") or {}).get("datasets") or []:
        if d.get("name") == "temps_ia":
            cur = d.get("current")
            return json.loads(cur) if isinstance(cur, str) else cur or {}
    return {}


def lit_code(raw):
    raw = str(raw or "").strip()
    if not raw.startswith(PREFIXE):
        fail(1, "Code de tri refusé : il doit commencer par " + PREFIXE + " (bouton « Enregistrer le tri » de la fenêtre).")
    try:
        return json.loads(base64.b64decode(raw[len(PREFIXE):]).decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        fail(1, "Code de tri illisible : recopie-le depuis la fenêtre.")


def valide_tri(code, cur):
    run_id = str(code.get("run") or "")
    if not run_id or run_id != cur.get("run") or cur.get("statut") != "tri":
        fail(1, "Ce tri ne correspond plus au récap en attente (déjà trié, ou un autre run) : recharge la page.")
    connus = {l["id"]: l for l in cur.get("lignes") or []}
    lignes = []
    for i, l in enumerate((code.get("lignes") or [])[:MAX_LIGNES], 1):
        if not isinstance(l, dict):
            fail(1, "Ligne de tri illisible.")
        orig = [o for o in l.get("origines") or [] if o in connus]
        if l.get("id") not in connus and not orig:
            fail(1, "Ligne inconnue dans le tri : " + texte(l.get("id"), 20))
        n = nettoie(l, i)
        n["sessions"] = sorted({s for o in (orig or [l.get("id")]) for s in (connus.get(o) or {}).get("sessions") or []})
        n["preuves"] = n["preuves"] or "; ".join(dict.fromkeys(connus[o]["preuves"] for o in orig if connus[o].get("preuves")))[:160]
        lignes.append(n)
    vus_ids = {o for l in lignes for o in (l["origines"] or [l["id"]])}
    for k, l in connus.items():  # une ligne absente du tri (supprimée) : écartée, ses sessions retenues comme vues
        if k not in vus_ids:
            lignes.append({**l, "garder": False})
    pts = code.get("points")
    if pts not in POINTS:
        pts = None
    return run_id, lignes, pts


def tri(raw):
    code = lit_code(raw)
    run_id, lignes, pts = valide_tri(code, courant())
    d = dataset(run_id, "trie", lignes, pts)
    write_json(os.path.join(dossier(run_id), "tri.json"), d)
    wid = (CFG.get("workflows") or {}).get("temps_ia")
    try:
        send("POST", f"/workflows/{wid}/runs/{run_id}/decide", {"decision": "approve", "gate_step": "tri", "comment": "Tri enregistré depuis la page."})
    except RuntimeError as e:
        fail(1, f"Tri gardé, mais la gate n'a pas été approuvée : {e}")
    print(json.dumps(d, ensure_ascii=False))


# ---------- 5. l'aperçu et le poste ----------
def final(run_id):
    d = dossier(run_id)
    return read_json(os.path.join(d, "tri.json")) or read_json(os.path.join(d, "proposition.json")) or {}


def cellules(l):
    det = l["detail"] + (f" ({l['pr']})" if l.get("pr") else "") + " · " + duree(l["minutes"])
    return [l["date"] or " ", l["workflow"] or " ", l["action"] or " ", det]


def apercu(run_id):
    f = final(run_id)
    g = gardees(f.get("lignes") or [])
    key, pts = (f.get("ticket") or {}).get("key") or "?", f.get("points") or 0
    lignes = [" | ".join(cellules(l)) for l in g]
    autre = pts != f.get("points_proposes")
    print(carte("pret" if g else "regarder", key,
                f"{len(g)} ligne(s) à ajouter au tableau, {duree(f.get('minutes'))} : Story Points et Story Points AI = {pts}"
                + (f" (proposé : {f.get('points_proposes')})." if autre else "."),
                f"Poster dans {key} ?",
                [("✅", "Approuver", f"les lignes vont dans le tableau de {key}, les deux champs de points à {pts}"),
                 ("✏️", "Changements", "l'archiviste refait sa proposition avec ton message, puis un nouveau tri"),
                 ("⛔", "Rejeter", "rien n'est posté dans Jira")],
                essentiel=[f"🗂 {x}" for x in lignes], sections=[("Ce qui sera posté", " | ".join(COLONNES) + "\n" + "\n".join(lignes))],
                puces=[("ok", f"{pts} pts"), (None, f"{len(g)} ligne(s)")], vus=8))


def tableau(desc, g):
    """La description avec les lignes à la place de la (des) ligne(s) vide(s) du tableau ; sans tableau : un tableau ajouté."""
    nouvelles = ["| " + " | ".join(c.replace("|", "/") for c in cellules(l)) + " |" for l in g]
    lines = str(desc or "").split("\n")
    head, rows = lignes_tableau(desc)
    if head is None:
        return str(desc or "").rstrip() + "\n\n||" + "||".join(COLONNES) + "||\n" + "\n".join(nouvelles)
    vides = [i for i, c in rows if not rempli(c)]
    if rows and len(vides) < len(rows):
        fail(3, "Le tableau a été rempli entre-temps : rien n'est posté.")
    debut = rows[0][0] if rows else head + 1
    fin = rows[-1][0] + 1 if rows else head + 1
    return "\n".join(lines[:debut] + nouvelles + lines[fin:])


def champs_points():
    c = reglage().get("champs") or (CFG.get("jira") or {}).get("points_fields") or []
    return [str(x) for x in c if x]


def champs(run_id):
    f = final(run_id)
    t = read_json(os.path.join(dossier(run_id), "ticket.json")) or {}
    g = gardees(f.get("lignes") or [])
    if not g:
        fail(3, "Aucune ligne gardée : rien à poster.")
    fields = {"description": tableau(t.get("description"), g)}
    for c in champs_points():
        fields[c] = f.get("points") or points_de(f.get("minutes") or 0)
    print(json.dumps({"body": {"fields": fields}, "key": t.get("key")}, ensure_ascii=False))


def fin(run_id, poste=False):
    f = final(run_id) if run_id else {}
    if poste and f:
        v = read_json(vus_path()) or {}
        ses = set(v.get("sessions") or []) | {s for l in f.get("lignes") or [] for s in l.get("sessions") or []}
        os.makedirs(os.path.dirname(vus_path()), exist_ok=True)
        write_json(vus_path(), {"sessions": sorted(ses)[-5000:], "maj": datetime.date.today().isoformat()})
        print(json.dumps(dataset(run_id, "poste", f.get("lignes") or [], f.get("points")), ensure_ascii=False))
        return
    d = {"generated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"), "run": run_id or "",
         "statut": "rien", "lignes": []}
    if run_id and f:
        d = dataset(run_id, "rien", [], None)
    print(json.dumps(d, ensure_ascii=False))


def main(argv):
    cmd = argv[1] if len(argv) > 1 else ""
    run_id = argv[2] if len(argv) > 2 else ""
    if cmd == "cible":
        cible(run_id, lis_stdin(), maintenant(argv[3] if len(argv) > 3 else None))
    elif cmd == "garde":
        garde(run_id, lis_stdin())
    elif cmd == "releve":
        releve(run_id, maintenant(argv[3] if len(argv) > 3 else None))
    elif cmd == "propose":
        propose(run_id, lis_stdin())
    elif cmd == "carte_tri":
        carte_tri(run_id)
    elif cmd == "tri":
        tri(sys.stdin.read())
    elif cmd == "apercu":
        apercu(run_id)
    elif cmd == "champs":
        champs(run_id)
    elif cmd == "fin":
        e = lis_stdin()  # la réponse du PUT Jira : posté ; null (garde-fou, rien de gardé, refus) : rien
        fin(run_id, isinstance(e, dict) and bool(e.get("key") or e.get("id")))
    else:
        fail(1, "Sous-commande inconnue : " + cmd)


if __name__ == "__main__":
    main(sys.argv)
