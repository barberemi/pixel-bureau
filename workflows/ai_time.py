"""Estimer le temps gagné par l'IA sur un ticket (#79) : une sous-commande par étape Exec du modèle ai_time.json.

  python3 -c <ce script> instance                      # stdin : résumé dev-status de Jira ; sortie : clé d'instance des PR
  python3 -c <ce script> discover <ticket> <prs> <force> <id du run>
                                                       # stdin : ticket Jira, « ===SEP=== », détail dev-status des PR
  python3 -c <ce script> compose <id du run> <estimation JSON>   # sortie JSON : comment, labels, preview (CollectApiData)
  python3 -c <ce script> gate <oui|non>                # non : code 3, le modèle saute la validation (appel de la mise en prod)
  python3 -c <ce script> done <id du run>

Découverte sans IA : les PR liées au ticket dans le panneau Development de Jira (API dev-status, clé d'instance lue dans
summary.pullrequest.byInstanceType : « GitHub » renverrait une liste vide), sinon la recherche GitHub de la clé dans les
dépôts suivis (github.pr_repos, sinon le dépôt principal et ceux des déploiements), titre ou branche seulement. « prs »
(owner/dépôt#n, séparés par des virgules) impose la liste. Puis, par « gh pr view » et « gh pr diff », ce que l'agent lit
(titre, volume, diff borné) et ce qu'il ne devine pas : l'outil et le modèle qui ont écrit le code (lignes Co-Authored-By
des commits, « Generated with Claude Code » ou marque « bureau-ia » dans la description), la relecture par un autre modèle (review de Copilot, ou
du modèle de revue du Bureau, signée « Review automatique »), et les allers-retours de review de chaque PR (reviews
« changements demandés », commits poussés après la première review d'un autre que l'auteur, passes du workflow
« corriger » comptées dans la description de la PR ; le champ de version du ticket, jira.review_version_field, quand
il en compte plus). L'agent les ajoute au temps avec IA et en tire went_wrong.
Garde-fous : label de suivi déjà posé (sauf force = oui) code 3 ; aucune PR mergée code 4 ; une PR encore ouverte code 5
(la liste trouvée, relancer avec « prs ») ; une PR fermée sans merge est écartée. Ticket illisible ou « prs » invalide : 2.
État du run dans ~/.cache/pixel-bureau/ai_time/<run>.json, relu par compose et done.
Réglage jira.ai_feedback (config ou pack) : label, lang (fr, en), title, fields ([libellé, valeur] ; valeurs avec
{tool}, {model}, {challenged}, {went_well}, {went_wrong}, {round_trips}, {saved}, {per_pr}, {confidence}, {ticket},
{ai_points}), tool et model par
défaut ; points (facultatif) : {field} le champ Jira des points « avec l'IA » (l'effort restant avec l'assistant) :
Story Points du ticket (jira.points_fields, le premier rempli) × heures avec IA / heures sans IA, arrondi en Fibonacci ;
sans Story Points, rien n'est calculé ; une valeur déjà posée est gardée, sauf force = oui.
"""
import json, os, re, subprocess, sys
from _lib import CFG, dumps, read_json, refresh, write_json
from _ia import MARQUE_IA, outil_ia

HOME = os.path.expanduser("~/.cache/pixel-bureau/ai_time")
SEP = "\n===SEP===\n"
DIFF_BUDGET = 60_000  # octets de diff pour toutes les PR : sortie Exec sous 100 Ko avec le reste
GENERATED = re.compile(r"(^|/)(package-lock\.json|yarn\.lock|pnpm-lock\.yaml|composer\.lock|Cargo\.lock|.*\.min\.(js|css)|.*\.snap|"
                       r"dist/.*|build/.*|vendor/.*)$")
KEY = re.compile(r"^[A-Z][A-Z0-9]+-\d+$")
PR_REF = re.compile(r"(?:https://github\.com/)?([\w.-]+/[\w.-]+)(?:#|/pull/)(\d+)")
COAUTHOR = re.compile(r"^\s*co-authored-by\s*:\s*(.+?)\s*<([^>]*)>\s*$", re.I | re.M)
TOOLS = [(re.compile(r"claude|anthropic", re.I), "Claude Code"), (re.compile(r"copilot", re.I), "GitHub Copilot"),
         (re.compile(r"codex|openai", re.I), "Codex"), (re.compile(r"cursor", re.I), "Cursor"), (re.compile(r"gemini", re.I), "Gemini")]
VERSION_MARK = re.compile(r"<!-- bureau-fix:version=(\d+) -->")  # compteur des passes de « corriger » (pr_update.py)
MERGE_COMMIT = re.compile(r"^Merge (branch|remote-tracking branch|pull request) ")  # la base ramenée dans la branche
KRONN_REVIEW = "Review automatique"  # signature des avis du modèle de revue du Bureau (review_child.json, étape post)
WORDS = {
    "fr": {"no": "Non", "unknown": "non renseigné", "total": "~{gain} au total (sans IA ~{without}, avec IA ~{with})",
           "prs": "{n} PR : {list}", "conf": {"high": "élevée", "medium": "moyenne", "low": "faible"}, "lang": "français",
           "nothing": "Rien", "none": "Aucun",
           "rt": ["{n} review(s) avec changements demandés", "{n} commit(s) après review", "{n} passe(s) de corrections"]},
    "en": {"no": "No", "unknown": "not specified", "total": "~{gain} total (without AI ~{without}, with AI ~{with})",
           "prs": "{n} PR(s): {list}", "conf": {"high": "high", "medium": "medium", "low": "low"}, "lang": "English",
           "nothing": "Nothing", "none": "None",
           "rt": ["{n} change request(s)", "{n} commit(s) after review", "{n} correction pass(es)"]},
}
DEFAULT = {"label": "temps_gagne_ia", "lang": "fr", "title": "Temps gagné grâce à l'IA", "tool": "", "model": "",
           "fields": [["Outil", "{tool}"], ["Modèle", "{model}"], ["Suggestions relues par un autre modèle ?", "{challenged}"],
                      ["Ce qui a bien marché", "{went_well}"], ["Temps gagné (estimation)", "{saved}"],
                      ["Ce qui a moins bien marché", "{went_wrong}"], ["Temps perdu (estimation)", "Aucun"],
                      ["Confiance dans l'estimation", "{confidence}"], ["Documentation mise à jour avec l'IA", "Non"],
                      ["Détail", "{per_pr}"]]}


FIB = [0.5, 1, 2, 3, 5, 8, 13, 21]


def ai_points(sp, without_h, with_h):
    """Points de l'effort restant avec l'IA : les Story Points du ticket (l'effort humain fixé par l'équipe) réduits du
    rapport heures avec IA / heures sans IA de l'estimation, puis la valeur de Fibonacci la plus proche (la plus haute en
    cas d'égalité). Sans heures sans IA, le rapport vaut 1."""
    ratio = float(with_h) / float(without_h) if float(without_h) > 0 else 1.0
    v = float(sp) * min(ratio, 1.0)
    return min(FIB, key=lambda f: (abs(f - v), -f))


def sp_fields():
    return [f for f in ((CFG.get("jira") or {}).get("points_fields") or []) if f]


def points_field(s):
    return str(((s.get("points") or {}).get("field")) or "").strip()


def settings():
    s = {**DEFAULT, **(((CFG.get("jira") or {}).get("ai_feedback")) or {})}
    s["lang"] = s["lang"] if s.get("lang") in WORDS else "fr"
    return s


def fail(code, msg):
    print(msg)
    sys.exit(code)


def gh(*args, check=True):
    r = subprocess.run(["gh", *args], capture_output=True, text=True)
    if check and r.returncode:
        raise RuntimeError(f"gh {' '.join(args[:2])} : {(r.stderr or r.stdout).strip()[:300]}")
    return r.stdout


def loads(text):
    try:
        v = json.loads(text or "null")
    except ValueError:
        return None
    return v["data"] if isinstance(v, dict) and list(v) == ["data"] else v  # enveloppe {data: …} d'une étape, au besoin


def state_path(run_id):
    return os.path.join(HOME, re.sub(r"[^\w-]", "_", run_id or "local") + ".json")


# ---------- découverte ----------
def instance():
    """Clé d'instance GitHub du panneau Development (la plus fournie) ; code 3 sans PR liée (repli sur la recherche)."""
    s = loads(sys.stdin.read()) or {}
    by = (((s.get("summary") or {}).get("pullrequest") or {}).get("byInstanceType") or {}) if isinstance(s, dict) else {}
    keys = sorted(((v or {}).get("count") or 0, k) for k, v in by.items() if ((v or {}).get("count") or 0) > 0)
    if not keys:
        fail(3, "Aucune PR liée dans le panneau Development de Jira : recherche GitHub.")
    sys.stdout.write(keys[-1][1])


def repos():
    g = CFG.get("github") or {}
    out = g.get("pr_repos") or [g.get("repo")] + [d.get("repo") for d in g.get("deploys") or []]
    return list(dict.fromkeys(r for r in out if r))


def ref(repo, n):
    return f"{repo}#{n}"


def from_dev_status(detail):
    out = []
    for d in (detail or {}).get("detail") or [] if isinstance(detail, dict) else []:
        for p in d.get("pullRequests") or []:
            m = PR_REF.search(p.get("url") or "")
            if m:
                out.append(ref(m.group(1), m.group(2)))
    return out


def from_search(key):
    """PR des dépôts suivis dont le titre cite la clé (la recherche GitHub trouve aussi une simple mention dans le texte)."""
    found, rs = [], repos()
    for i in range(0, len(rs), 5):  # requête de recherche bornée en longueur : 5 dépôts par appel
        q = f'"{key}" type:pr ' + " ".join("repo:" + r for r in rs[i:i + 5])
        try:
            items = json.loads(gh("api", "-X", "GET", "search/issues", "-f", "q=" + q, "-f", "per_page=50") or "{}").get("items") or []
        except (RuntimeError, ValueError) as e:
            print(f"recherche GitHub en échec : {e}", file=sys.stderr)
            continue
        for it in items:
            m = PR_REF.search(it.get("html_url") or "")
            if m:
                found.append(ref(m.group(1), m.group(2)))
    return found


def tools_of(pr):
    """(outils, modèles) qui ont écrit le code : les marques « bureau-ia » de la description (posées par le Bureau quand
    il retire les co-auteurs IA, github.ai_coauthor à false : outil et modèle de l'étape Kronn, ou le nom du co-auteur
    retiré), puis les Co-Authored-By des commits, « Generated with Claude Code »."""
    tools, models = [], []
    for outil, modele in MARQUE_IA.findall(pr.get("body") or ""):
        tools.append(next((t for rx, t in TOOLS if rx.search(outil) or rx.search(modele)), outil.strip()))
        modele = re.sub(r"\s*\([^)]*\)", "", modele).strip()
        if modele and modele.lower() not in ("claude", "copilot", "codex", "cursor", "gemini"):
            models.append(modele)
    for c in pr.get("commits") or []:
        for name, mail in COAUTHOR.findall((c.get("messageHeadline") or "") + "\n" + (c.get("messageBody") or "")):
            tool = outil_ia(mail)
            if not tool:
                continue  # un collègue en co-auteur, même prénommé Claude : l'outil se reconnaît à son adresse
            tools.append(tool)
            model = re.sub(r"\s*\([^)]*\)", "", name).strip()
            if model.lower() not in (tool.lower(), "claude", "copilot", "codex", "cursor", "gemini"):
                models.append(model)
    if re.search(r"generated with \[?claude code", pr.get("body") or "", re.I):
        tools.append("Claude Code")
    return tools, models


def challenged_of(pr):
    out = []
    for r in pr.get("reviews") or []:
        login = ((r.get("author") or {}).get("login") or "").lower()
        if "copilot" in login:
            out.append("Copilot")
        elif KRONN_REVIEW in (r.get("body") or ""):
            out.append("Claude (revue Kronn)")
    return out


def round_trips_of(pr):
    """Allers-retours de review d'une PR : reviews « changements demandés », commits poussés après la première review
    d'un autre que l'auteur (sans les merges de la base), passes de « corriger » (bloc bureau-fix de la description) ;
    asked : le texte des demandes de changements, borné, pour que l'agent dise ce qui a été repris."""
    author = ((pr.get("author") or {}).get("login") or "").lower()
    revs = [r for r in pr.get("reviews") or [] if ((r.get("author") or {}).get("login") or "").lower() != author or not author]
    asked = [r for r in revs if r.get("state") == "CHANGES_REQUESTED"]
    first = min((r.get("submittedAt") for r in revs if r.get("submittedAt")), default=None)
    after = [c for c in pr.get("commits") or [] if first and (c.get("committedDate") or "") > first
             and not MERGE_COMMIT.match(c.get("messageHeadline") or "")]
    return {"changes": len(asked), "after": len(after), "fix": max(map(int, VERSION_MARK.findall(pr.get("body") or "")), default=0),
            "asked": [re.sub(r"\s+", " ", r.get("body") or "").strip()[:300] for r in asked if (r.get("body") or "").strip()][:3]}


def rt_text(rt, w):
    """« 2 review(s) avec changements demandés, 5 commit(s) après review… », ou rien sans aller-retour."""
    return ", ".join(t.replace("{n}", str(rt.get(k) or 0)) for k, t in zip(("changes", "after", "fix"), w["rt"]) if rt.get(k))


def rt_total(st):
    """Le compte du ticket : la somme des PR ; pour les passes, le champ de version du ticket s'il en compte plus (le
    bloc de la description a pu être effacé)."""
    prs = [p.get("rt") or {} for p in st["prs"]]
    return {"changes": sum(p.get("changes") or 0 for p in prs), "after": sum(p.get("after") or 0 for p in prs),
            "fix": max(sum(p.get("fix") or 0 for p in prs), int(st.get("review_version") or 0))}


def diff_of(repo, n, budget):
    """Diff de la PR, fichiers générés réduits à leur nom, borné à budget octets."""
    raw = gh("pr", "diff", str(n), "-R", repo, check=False)
    parts, out = re.split(r"(?m)^(?=diff --git )", raw), []
    for part in parts:
        m = re.match(r"diff --git a/(\S+)", part)
        if m and GENERATED.search(m.group(1)):
            out.append(f"diff --git a/{m.group(1)} (fichier généré : diff omis)\n")
        else:
            out.append(part)
    text = "".join(out)
    data = text.encode()
    if len(data) <= budget:
        return text
    cut = data[:budget].decode(errors="ignore")
    return cut + f"\n[… diff tronqué : {text.count(chr(10)) - cut.count(chr(10))} lignes de plus]\n"


def uniq(xs):
    return list(dict.fromkeys(x for x in xs if x))


def discover(key, prs, force, run_id):
    key = key.strip().upper()
    if not KEY.match(key):
        fail(2, f"Clé de ticket invalide : « {key} ».")
    s, w = settings(), WORDS[settings()["lang"]]
    raw = sys.stdin.read().split(SEP)
    ticket = loads(raw[0]) or {}
    detail = loads(raw[1]) if len(raw) > 1 else None
    fields = ticket.get("fields") if isinstance(ticket, dict) else None
    if not isinstance(fields, dict):
        fail(2, f"Ticket {key} illisible dans Jira.")
    if s["label"] in (fields.get("labels") or []) and force.strip().lower() not in ("oui", "yes"):
        fail(3, f"{key} porte déjà le label {s['label']} : temps gagné déjà posté. Relance avec « Forcer » = oui pour le reposter.")
    forced = prs.strip()
    if forced:
        refs = [ref(m.group(1), m.group(2)) for m in PR_REF.finditer(forced)]
        if not refs:
            fail(2, f"« prs » illisible : « {forced} » (owner/dépôt#n, séparés par des virgules).")
        source = "liste imposée"
    else:
        refs = from_dev_status(detail)
        source = "panneau Development de Jira"
        if not refs:
            refs, source = from_search(key), "recherche GitHub"
    picked, ignored, opened = [], [], []
    for r in uniq(refs):
        repo, n = r.rsplit("#", 1)
        try:
            pr = json.loads(gh("pr", "view", n, "-R", repo, "--json",
                               "number,title,body,state,url,author,headRefName,additions,deletions,changedFiles,commits,reviews"))
        except (RuntimeError, ValueError) as e:
            ignored.append(f"{r} (illisible : {str(e)[:80]})")
            continue
        # panneau Jira comme recherche GitHub : une PR qui ne fait que citer le ticket (celle d'un autre ticket qui le
        # mentionne) n'en est pas une ; la clé doit être dans son titre ou sa branche, entière (DM-785 ≠ DM-7851)
        if source != "liste imposée" and not re.search(r"(?<![A-Z0-9])" + re.escape(key) + r"(?!\d)",
                                                       (pr.get("title") or "").upper() + " " + (pr.get("headRefName") or "").upper()):
            ignored.append(f"{r} (cite seulement {key} dans son texte)")
            continue
        state = pr.get("state")
        if state == "MERGED" or forced:
            picked.append((r, pr))
        elif state == "OPEN":
            opened.append(r)
        else:
            ignored.append(f"{r} (fermée sans merge)")
    found = [r for r, _ in picked] + opened
    if opened and not forced:
        fail(5, f"{key} a encore une PR ouverte : {', '.join(opened)}. PR trouvées ({source}) : {', '.join(found)}"
                + (f" ; écartées : {', '.join(ignored)}" if ignored else "")
                + ". Relance une fois tout mergé, ou avec « prs » = seulement les PR à estimer (owner/dépôt#n, …).")
    if not picked:
        fail(4, f"Aucune PR mergée trouvée pour {key} ({source})" + (f" ; écartées : {', '.join(ignored)}" if ignored else "")
                + ". Relance avec « prs » (owner/dépôt#n, …).")
    tools, models, challenged = [], [], []
    for _, pr in picked:
        t, m = tools_of(pr)
        tools += t
        models += m
        challenged += challenged_of(pr)
    pf = points_field(s)
    rv = fields.get((CFG.get("jira") or {}).get("review_version_field") or "")
    st = {"ticket": key, "review_version": int(rv) if isinstance(rv, (int, float)) else 0, "summary": fields.get("summary") or "", "source": source, "ignored": ignored,
          "points_before": fields.get(pf) if pf else None, "force": force.strip().lower() in ("oui", "yes"),
          "sp": next((fields.get(f) for f in sp_fields() if fields.get(f) not in (None, "")), None),
          "tool": ", ".join(uniq(tools)) or s.get("tool") or w["unknown"],
          "model": ", ".join(uniq(models)) or s.get("model") or w["unknown"],
          "challenged": ", ".join(uniq(challenged)) or w["no"],
          "prs": [{"id": r, "title": pr.get("title") or "", "url": pr.get("url") or "", "add": pr.get("additions") or 0,
                   "del": pr.get("deletions") or 0, "files": pr.get("changedFiles") or 0, "rt": round_trips_of(pr)} for r, pr in picked]}
    os.makedirs(HOME, exist_ok=True)
    write_json(state_path(run_id), st)
    budget = DIFF_BUDGET // len(picked)
    print(f"Ticket {key} : {st['summary']}")
    print(f"PR mergées ({source}) : {len(picked)}" + (f" ; écartées : {', '.join(ignored)}" if ignored else ""))
    print(f"Langue de went_well et de went_wrong : {w['lang']}.")
    fr = WORDS["fr"]
    print(f"Allers-retours de review du ticket : {rt_text(rt_total(st), fr) or 'aucun'}.")
    for (r, pr), p in zip(picked, st["prs"]):
        print(f"\n===== PR {r} : {p['title']}")
        print(f"+{p['add']} -{p['del']}, {p['files']} fichier(s)")
        print(f"Allers-retours : {rt_text(p['rt'], fr) or 'aucun'}.")
        for a in p["rt"]["asked"]:
            print(f"Changements demandés par un relecteur : « {a} »")
        print(diff_of(*r.rsplit("#", 1), budget))


# ---------- commentaire ----------
def hours(h, lang):
    v = round(max(float(h), 0) * 4) / 4
    txt = (f"{v:g}").replace(".", "," if lang == "fr" else ".")
    return txt + (" h" if lang == "fr" else "h")


def estimation(rows, p, prs):
    """La ligne de l'agent pour la PR p : son id complet, ou dépôt#n ; « #n » seul seulement si aucune autre PR du ticket
    n'a ce numéro. Jamais celle d'un autre dépôt au même numéro (dm/api#12 pour dm/site#12)."""
    court, n = p["id"].split("/", 1)[-1], p["id"].rsplit("#", 1)[-1]
    x = rows.get(p["id"]) or rows.get(court)
    if x is None and sum(q["id"].rsplit("#", 1)[-1] == n for q in prs) == 1:
        x = rows.get("#" + n) or rows.get(n)
    return x


def compose(run_id, raw):
    s = settings()
    w, lang = WORDS[s["lang"]], s["lang"]
    try:
        st = read_json(state_path(run_id))
    except (OSError, ValueError):
        fail(2, "État de la découverte introuvable : relance le modèle.")
    est = loads(raw) or {}
    rows = {str(x.get("pr") or "").strip(): x for x in (est.get("prs") or []) if isinstance(x, dict)} if isinstance(est, dict) else {}
    if not rows:
        fail(2, "Estimation de l'agent illisible : rien n'est posté.")
    per, tot_without, tot_with = [], 0.0, 0.0
    for p in st["prs"]:
        x = estimation(rows, p, st["prs"])
        if not x:
            fail(2, f"Pas d'estimation pour {p['id']} : rien n'est posté.")
        a, b = float(x.get("without_ai_h") or 0), float(x.get("with_ai_h") or 0)
        tot_without, tot_with = tot_without + a, tot_with + b
        per.append((p, a, b, str(x.get("why") or "").strip()))
    gain = max(tot_without - tot_with, 0)
    pf, before = points_field(s), st.get("points_before")
    sp = st.get("sp")
    pts = ai_points(sp, tot_without, tot_with) if pf and sp not in (None, "") else None
    write_pts = pts is not None and (before in (None, "") or st.get("force"))
    short = lambda p: p["id"].split("/", 1)[-1]  # noqa: E731  (dépôt#n, sans le propriétaire)
    total = rt_total(st)
    trips = rt_text(total, w)
    wrong = str(est.get("went_wrong") or "").strip().rstrip(".")
    if trips:  # le compte est un fait : il suit la phrase de l'agent, et la remplace si elle dit « rien »
        wrong = f"{wrong} ({trips})" if wrong and wrong.lower() not in ("rien", "nothing", "aucun", "none") else trips
    vals = {"tool": st["tool"], "model": st["model"], "challenged": st["challenged"], "ticket": st["ticket"],
            "went_well": str(est.get("went_well") or "").strip() or w["unknown"],
            "went_wrong": wrong or w["nothing"], "round_trips": trips or w["none"],
            "confidence": w["conf"].get(str(est.get("confidence") or "").lower(), str(est.get("confidence") or w["unknown"])),
            "saved": w["total"].replace("{gain}", hours(gain, lang)).replace("{without}", hours(tot_without, lang)).replace("{with}", hours(tot_with, lang)),
            "ai_points": str(pts if pts is not None else w["unknown"]),
            "per_pr": w["prs"].replace("{n}", str(len(per))).replace("{list}", ", ".join(f"{short(p)} ~{hours(a - b, lang)}" for p, a, b, _ in per))}

    def fill(t):
        return re.sub(r"\{(\w+)\}", lambda m: vals.get(m.group(1), m.group(0)), str(t))
    lab = lambda t: fill(t) if fill(t).rstrip().endswith("?") else fill(t) + ":"  # noqa: E731  (une question sans deux-points)
    body = f"*{s['title']}*\n" + "\n".join(f"* *{lab(k)}* {fill(v)}" for k, v in s["fields"] or [])
    preview = [f"## ⏱ Temps gagné par l'IA · {st['ticket']}", "", st["summary"], ""]
    preview += [f"- **{short(p)}** {p['title']} : sans IA ~{hours(a, 'fr')}, avec IA ~{hours(b, 'fr')}, gagné ~{hours(a - b, 'fr')}"
                + (f". {why}" if why else "")
                + (f" Allers-retours : {rt_text(p.get('rt') or {}, WORDS['fr'])}." if rt_text(p.get("rt") or {}, WORDS["fr"]) else "")
                for p, a, b, why in per]
    preview += ["", f"Allers-retours de review : {rt_text(total, WORDS['fr']) or 'aucun'}"
                + (f" (champ de version du ticket : {st['review_version']})" if st.get("review_version") else "") + "."]
    preview += ["", f"Source des PR : {st['source']}." + (f" Écartées : {', '.join(st['ignored'])}." if st["ignored"] else ""),
                "", f"Commentaire posté sur {st['ticket']}, puis label `{s['label']}` :", "", "```", body, "```"]
    if pf and pts is None:
        preview[4:4] = ["**Points avec l'IA** : non calculés, le ticket n'a pas de Story Points.", ""]
    if pts is not None:
        why = f"{sp:g} Story Points × {hours(tot_with, 'fr')} / {hours(tot_without, 'fr')}"
        preview[4:4] = [f"**Points avec l'IA : {pts}** ({why}, champ `{pf}`)" + ("" if write_pts else
                        f" : non écrits, le ticket en a déjà ({before}) ; « Forcer » pour les remplacer"), ""]
    labels = {"update": {"labels": [{"add": s["label"]}]}}
    if write_pts:
        labels["fields"] = {pf: pts}
    print(dumps({"comment": {"body": body}, "labels": labels, "preview": "\n".join(preview)}))


def gate(ask):
    if ask.strip().lower() in ("non", "no", "false", "0"):
        fail(3, "Sans validation (appel de la mise en prod) : commentaire posté directement.")
    print("Validation du commentaire.")


def done(run_id):
    path = state_path(run_id)
    try:
        st = read_json(path)
        os.remove(path)
    except (OSError, ValueError):
        st = {}
    print(f"Temps gagné posté sur {st.get('ticket', 'le ticket')}, label {settings()['label']} posé.")
    refresh("team")  # le cron équipe relit le ticket tout de suite (label, temps gagné), sauf s'il tourne déjà


if __name__ == "__main__":
    cmd, args = sys.argv[1], sys.argv[2:]
    if cmd == "instance":
        instance()
    elif cmd == "discover":
        discover(*(args + [""] * 4)[:4])
    elif cmd == "compose":
        compose(*(args + [""] * 2)[:2])
    elif cmd == "gate":
        gate((args + [""])[0])
    elif cmd == "done":
        done((args + [""])[0])
    else:
        fail(2, f"Sous-commande inconnue : {cmd}")
