"""Assemble la page autonome : modèle + calques LPC + recettes + sprites fournis + instantanés de démo -> dist/office.html.

Sources de la page : page/office_template.html (squelette HTML + blocs kronn-action) avec deux marqueurs,
`/*__STYLES__*/` <- page/src/styles.css et `/*__SCRIPTS__*/` <- page/src/*.js concaténés dans l'ordre du nom
(00-, 10-, ...) en un seul <script> inline : une seule portée globale, pas de modules, pas de bundler.

Les avatars sont assemblés dans le navigateur (calques de sprites/layers.json + recettes de sprites/cast.json et du
profil d'équipe) ; seuls les sprites fournis tels quels (teams/<équipe>/sprites/, sprites/custom/) sont embarqués comme planches.
"""
import base64, json, math, os, re, sys
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from compact import alias_js, strip_css, strip_js  # noqa: E402

# boutons de la page : bloc kronn-action du squelette -> (clé dans bureau.config.json « actions » ou « launch »,
# marqueur de l'id). actions = workflows du Bureau (créés par l'installateur) ; launch = tes workflows lancés depuis la
# fiche d'un ticket ou d'une PR (impl : clé du ticket ; mep : clé + n° de PR ; review : dépôt + n° de PR ; fix : n° de PR + consignes,
# et le dépôt si ton workflow le prend (launch.fix.vars.repo) ;
# estimate : clé du ticket, Story Points et raison saisis dans la carte)
ACTIONS = {"bureau-avatar": ("avatar", "__AVATAR_WF__"), "bureau-gate": ("gate", "__GATE_WF__"), "bureau-answer": ("answer", "__ANSWER_WF__"),
           "bureau-relaunch": ("relaunch", "__RELAUNCH_WF__"), "bureau-launch": ("relaunch", "__RELAUNCH_WF__"), "bureau-ask": ("ask", "__ASK_QP__"),
           "bureau-ask-repo": ("ask_repo", "__ASKREPO_QP__"),  # les agents dont le workflow est dans le projet du dépôt principal
           "bureau-impl": ("impl", "__IMPL_WF__"), "bureau-mep": ("mep", "__MEP_WF__"),
           "bureau-review": ("review", "__REVIEW_WF__"), "bureau-fix": ("fix", "__FIX_WF__"),
           "bureau-comment": ("comment", "__COMMENT_WF__"), "bureau-duck": ("duck", "__DUCK_WF__"),
           "bureau-estimate": ("estimate", "__ESTIMATE_WF__"), "bureau-mailrules": ("mail_rules", "__MAILRULES_WF__"),
           "bureau-agent": ("agent", "__AGENT_WF__"), "bureau-pages": ("pages", "__PAGES_WF__"),
           "bureau-meppr": ("mep_pr", "__MEPPR_WF__"), "bureau-rebase": ("rebase", "__REBASE_WF__"),
           "bureau-fixpr": ("fix_pr", "__FIXPR_WF__"), "bureau-todo": ("todo", "__TODO_WF__"),
           "bureau-move": ("move", "__MOVE_WF__"),  # déplacer un ticket d'une colonne (statut cible relu dans actions.moves)
           "bureau-env": ("env", "__ENV_WF__"),  # ton workflow d'env de branche d'une PR (launch.env), sur les dépôts de launch.env.repos
           "bureau-deploy": ("deploy", "__DEPLOY_WF__"),  # déployer la branche d'une PR hors prod (modèle deploy, ligne actions.deploys)
           "bureau-aitime": ("ai_time", "__AITIME_WF__"),  # temps gagné par l'IA sur un ticket terminé (modèle ai_time, #79)
           # console Support (#62) : investiguer un message (modèle support) ; relever le canal : « ↻ » du panneau Fraîcheur
           "bureau-support": ("support", "__SUPPORT_WF__"),
           "bureau-spskip": ("support_skip", "__SPSKIP_WF__"),  # 🔕 ignorer un fil du Support, ou le réactiver (threads[].skip)
           "bureau-sprintquest": ("sprintquest", "__SPRINTQUEST_WF__"),  # « Préparer la partie » de la borne des Combles
           # Palpatine rejoue un ticket livré (modèle rejeu) : depuis sa fiche (jeu et cas à saisir), ou depuis la fiche
           # d'un ticket terminé (cas = le ticket)
           "bureau-rejeu": ("rejeu", "__REJEU_WF__"), "bureau-rejeu-ticket": ("rejeu", "__REJEU_WF__"),
           "bureau-tempsia": ("temps_ia", "__TEMPSIA_WF__")}  # « Enregistrer le tri » de la fenêtre Temps passé IA (modèle temps_ia_tri)
# variables des workflows de la clé launch : rôle -> nom par défaut ; launch.<action> = id seul, ou {wf, vars: {rôle: nom
# chez toi, ou null si ton workflow n'a pas cette variable}}
LAUNCH_VARS = {"impl": {"ticket": "jira_ticket_key"}, "mep": {"ticket": "jira_ticket_key", "pr": "pr_number"},
               "review": {"repo": "repo", "pr": "pr"}, "fix": {"pr": "pr", "notes": "notes", "repo": "repo"},
               "estimate": {"ticket": "jira_ticket_key", "points": "story_points", "reason": "raison"},
               "mep_pr": {},
               "env": {"pr": "pr_number", "action": "action", "repo": "repo"}}  # mise en prod d'une PR (#58) : le modèle mep.json du Bureau, variables fixes
# rôles facultatifs : absents du bloc tant que launch.<action>.vars ne les nomme pas (#56 : un workflow « Corriger »
# d'un seul dépôt n'a pas de variable repo ; il ne reçoit alors que les PR du dépôt principal)
LAUNCH_OPTIONAL = {"fix": ("repo",), "env": ("action", "repo")}
ACTION_RE = re.compile(r'<script type="application/kronn-action" data-action-id="([^"]+)">.*?</script>\n?', re.S)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
p = lambda *a: os.path.join(ROOT, *a)

SRC = p("page", "src")
JS_FILES = sorted(f for f in os.listdir(SRC) if f.endswith(".js"))
# thèmes d'interface (ui.skin, bouton 🎨) : leurs couleurs, posées après styles.css et pixel.css (habillage commun)
# le HUD (85-hud.js) : hud.css puis une feuille par panneau (hud-<panneau>.css), après styles.css, avant l'habillage
HUD_FILES = sorted((f for f in os.listdir(SRC) if f.startswith("hud") and f.endswith(".css")), key=lambda f: (f != "hud.css", f))
THEME_FILES = sorted(f for f in os.listdir(SRC) if f.startswith("theme-") and f.endswith(".css"))


def theme_paths(cfg=None):
    """Fichiers des thèmes d'interface {id: chemin} : page/src/theme-<id>.css, puis ceux du pack d'équipe
    (<pack>/themes/theme-<id>.css), qui remplacent un thème de même id."""
    out = {f[len("theme-"):-len(".css")]: os.path.join(SRC, f) for f in THEME_FILES}
    d = team_dir(cfg)
    tdir = os.path.join(d, "themes") if d else None
    if tdir and os.path.isdir(tdir):
        for f in sorted(os.listdir(tdir)):
            if f.startswith("theme-") and f.endswith(".css"):
                out[f[len("theme-"):-len(".css")]] = os.path.join(tdir, f)
    return out


def themes(cfg=None):
    """Thèmes d'interface {id: nom}, nom lu dans la première ligne du fichier « /* @nom: … */ »."""
    out = {}
    for t, path in theme_paths(cfg).items():
        m = re.match(r"/\*\s*@nom:\s*(.+?)\s*\*/", Path(path).read_text())
        assert m, f"{path} : première ligne attendue /* @nom: Nom du thème */"
        out[t] = m.group(1)
    return out


def _nl(s):
    return s if s.endswith("\n") else s + "\n"


def page_parts(cfg=None, visite=None):
    """(css, js, polices) : le CSS compacté (polices comprises), le JS compacté, et les octets des polices en base64.
    cfg : pour les thèmes du pack d'équipe (défaut : ceux de page/src seulement). visite : voir build()."""
    # styles.css, pixel.css (habillage commun) puis les thèmes, qui l'emportent à spécificité égale ;
    # @@font:chemin@@ = police intégrée en base64 (la sandbox des pages n'accepte que font-src data:), chemin relatif
    # au dépôt, ou au pack pour un thème du pack
    fonts = [0]

    def embed(path):
        b64 = base64.b64encode(Path(path).read_bytes()).decode()
        fonts[0] += len(b64)
        return b64

    def font(css, base):
        return re.sub(r"@@font:([\w./-]+)@@", lambda m: embed(os.path.join(base, m.group(1))), css)

    def pack_font(m):
        # le pack est une frontière de confiance : une police du pack est fonts/<nom>.woff2 ou .ttf, dans le pack
        rel = m.group(1)
        if not PACK_FONT.fullmatch(rel):
            raise ValueError(f"@@font:{rel}@@ : une police d'un thème du pack est fonts/<nom>.woff2 ou fonts/<nom>.ttf")
        return embed(confined(pack, rel, pack, "police du thème"))

    def theme_css(f):
        css = _nl(Path(f).read_text())
        if not (pack and f.startswith(pack + os.sep)):
            return font(css, ROOT)
        if re.search(r"</style", css, re.I):  # fermerait la feuille de style : du HTML (un <script>) suivrait
            raise ValueError(f"{f} : « </style » interdit dans un thème du pack")
        return re.sub(r"@@font:([^@]*)@@", pack_font, css)
    pack = team_dir(cfg)
    files = [os.path.join(SRC, f) for f in ["styles.css", *HUD_FILES, "pixel.css"]] + list(theme_paths(cfg).values())
    css = "".join(theme_css(f) for f in files)
    css = strip_css(css)  # KT-28 : sans commentaires ni indentation (tools/compact.py), les sources gardent les leurs
    srcs = {f: _nl(Path(os.path.join(SRC, f)).read_text()) for f in JS_FILES}
    if visite:  # avant le démarrage (90-boot.js) : la visite remplace des fonctions que hudInit accroche
        css += _nl(strip_css(visite["css"]))
        srcs["90-boot.js"] = _nl(visite["js"]) + srcs["90-boot.js"]
    js = strip_js("".join(srcs.values()))
    js = alias_js(visite["textes"](js) if visite else js)
    return css, js, fonts[0]


def page_html(cfg=None, fill=None, visite=None):
    """Squelette + CSS + JS concaténés. fill(texte) : remplit les marqueurs de données (__SPRITES__...) du corps de la
    page (tout ce qui suit la feuille de style : HTML, blocs d'action, script), jamais du CSS ; sans fill, les marqueurs
    restent. cfg : pour les thèmes du pack d'équipe (défaut : ceux de page/src seulement)."""
    html = Path(p("page", "office_template.html")).read_text()
    if visite:
        html = visite["textes"](html)
    css, js, _ = page_parts(cfg, visite)
    for mark in ("/*__STYLES__*/", "/*__SCRIPTS__*/"):
        assert html.count(mark + "\n") == 1, mark
    # le marqueur occupe sa propre ligne ; chaque fichier source se termine par un saut de ligne
    head, body = html.split("/*__STYLES__*/\n")
    body = body.replace("/*__SCRIPTS__*/\n", _nl(js))
    return head + _nl(css) + (fill(body) if fill else body)


def config():
    """bureau.config.json (propre à l'installation) ; absent : page sans boss ni boutons d'action."""
    try:
        return json.loads(Path(p("bureau.config.json")).read_text())
    except FileNotFoundError:
        return {}


def demo_config():
    """Installation de démonstration (équipe fictive) : aperçu local, captures de la documentation, tests."""
    return json.loads(Path(p("tests", "fixtures", "bureau.config.json")).read_text())


def cron_hours(cfg, veille=False):
    """Heures UTC où tournent les crons du Bureau (champ « heures » de leurs expressions cron, que Kronn lit en UTC) :
    les heures de bureau (rhythm.office_hours, heure locale de rhythm.timezone), 2 h avant et 1 h après, été comme hiver.
    Paris, 8h-20h : « 4-20 ». Une plage qui passe minuit UTC devient deux plages (« 13-23,0-4 »).
    veille : les crons qui montrent ce qui tourne (@@cron_veille@@ : live, office, team, bilans des étages) vont jusqu'à
    rhythm.veille (heure locale, défaut 24 : minuit), jamais avant la fin des autres. Paris : « 4-22 »."""
    r = (cfg or {}).get("rhythm") or {}
    tz = ZoneInfo(r.get("timezone") or "Europe/Paris")
    h0, h1 = (r.get("office_hours") or [8, 20])[:2]
    last = max(h1 + 1, (r.get("veille") or 24) - 1) if veille else h1 + 1  # dernière heure locale où un cron tourne
    year = datetime.now().year
    offs = [tz.utcoffset(datetime(year, m, 1)).total_seconds() / 3600 for m in (1, 7)]  # hiver et été
    a, b = math.floor(h0 - 2 - max(offs)), math.ceil(last - min(offs))
    if b - a >= 23:
        return "*"
    a, b = a % 24, b % 24
    span = lambda x, y: str(x) if x == y else f"{x}-{y}"
    return span(a, b) if a <= b else f"{span(a, 23)},{span(0, b)}"


def heure_locale(cfg, key):
    """L'heure du bureau d'un cron à heure locale fixe (LOCAL_HOUR_CRONS : réglage <key>.heure, sinon son défaut), en
    texte. Son modèle a le fuseau du bureau (`timezone`, lu par Kronn, heure d'été comprise) : un seul passage."""
    return str(int((merged(cfg).get(key) or {}).get("heure") or LOCAL_HOUR_CRONS[key]) % 24)


LOCAL_HOUR_CRONS = {"memoire": 22, "cve": 9, "temps_ia": 15}  # clé du modèle et du réglage : heure par défaut


def cron_schedules(cfg=None):
    """Calendrier de chaque cron du Bureau : celui de ses modèles (workflows/templates), heures calées sur le bureau."""
    out = {}
    for key in ("office", "live", "team", "payroll", "canard", "absences", "courrier", "support_poll", "kiosque"):
        path = p("workflows", "templates", key + ".json")
        if os.path.exists(path):
            s = (json.loads(Path(path).read_text())["definition"].get("trigger") or {}).get("schedule")
            out[key] = s.replace("@@cron_hours@@", cron_hours(cfg)).replace("@@cron_veille@@", cron_hours(cfg, True)) if s else s
    return out


def version():
    """Version du Bureau (fichier VERSION, « 0.MINOR.PATCH ») : affichée en pied de page, tag de la release (KT-66)."""
    return Path(p("VERSION")).read_text().strip()


LOGO_MAX = 20_000  # octets : un logo de 48 px en fait 2 000 (tools/teams_logo.py)


def mep_projects(cfg):
    """Projets qu'on peut mettre en prod (#58) : le dépôt principal (github) et ceux de github.deploys qui ont une clé mep,
    comme projects() de workflows/mep.py ; [(dépôt, nom court)]."""
    g = (cfg or {}).get("github") or {}
    out = []
    for d in [g] + list(g.get("deploys") or []):
        if d.get("repo") and isinstance(d.get("mep"), dict) and d.get("prod_workflow") and d["repo"] not in [r for r, _ in out]:
            out.append((d["repo"], d.get("label") or d["repo"].split("/")[-1]))
    return out


def logos(cfg):
    """{dépôt: PNG en data:} des logos de projet (mep.logo, chemin relatif au pack), pour les tuiles du tableau des départs ;
    un logo absent, hors du pack, trop lourd ou qui n'est pas un PNG est ignoré : la page pose les initiales."""
    g, base, out = (cfg or {}).get("github") or {}, team_dir(cfg), {}
    for d in [g] + list(g.get("deploys") or []):
        rel = d.get("mep").get("logo") if isinstance(d.get("mep"), dict) else None
        if not (base and rel and d.get("repo")):
            continue
        root = os.path.realpath(base)
        path = os.path.realpath(os.path.join(root, rel))
        if not path.startswith(root + os.sep) or not os.path.isfile(path) or os.path.getsize(path) > LOGO_MAX:
            continue
        with open(path, "rb") as f:
            png = f.read()
        if png.startswith(b"\x89PNG"):
            out[d["repo"]] = "data:image/png;base64," + base64.b64encode(png).decode()
    return out


def page_config(cfg):
    """La partie de bureau.config.json utile à la page (pas d'ids de workflows ni de connexions)."""
    return {
        "kronn_ui": (cfg.get("kronn") or {}).get("ui"),
        "mep_repos": [r for r, _ in mep_projects(cfg)],  # « 🚀 Mise en prod » sur les PR de ces dépôts (#58)
        "logos": logos(cfg),  # tuiles du tableau des départs (62-departs.js)
        "jira_site": (cfg.get("jira") or {}).get("site"),
        # statuts Jira des scènes d'équipe : ticket à tester, validé, réouvert
        "jira_flow": {**JIRA_FLOW, **{k: v for k, v in ((cfg.get("jira") or {}).get("flow") or {}).items() if v}},
        # statut principal de chaque colonne (le premier de jira.statuses) : « déplacer un ticket » y passe quand Jira l'exige
        "jira_main": {c: s for s, c in reversed(list(((cfg.get("jira") or {}).get("statuses") or {}).items()))},
        "github_repo": (cfg.get("github") or {}).get("repo"),
        # « Corriger » sur la PR d'un autre dépôt : seulement si ton workflow prend le dépôt (launch.fix.vars.repo, #56)
        "fix_any_repo": bool(launch(cfg).get("fix", ("", {}))[1].get("repo")),
        "env_repos": env_repos(cfg),  # « 🌿 Générer l'env de branche » sur les PR de ces dépôts (launch.env)
        "deploy_envs": deploy_envs(cfg),  # « 🚀 Déployer la branche » : {dépôt: [env]} (réglage deploy, modèle installé)
        "rhythm": cfg.get("rhythm") or {},
        "mep_workflow": cfg.get("mep_workflow"),
        "workflows": cfg.get("workflows") or {},  # ids des crons : calendrier et fraîcheur des données
        "schedules": cron_schedules(cfg),  # calendrier des crons du Bureau (modèles de workflows)
        "agents": cfg.get("agents") or [],
        # préfixe du workflow de chaque bouton des fiches (#86) : la page y retrouve l'agent qui l'incarne (agents[].wf)
        "action_wf": {**{k: str(v)[:8] for k, v in action_ids(cfg).items() if k in FICHE_ACTIONS and v},
                      **{"libre-" + b["id"]: str(((cfg.get("boutons_wf") or {}).get(b["id"])))[:8] for b in boutons_page(cfg)}},
        "boutons": boutons_page(cfg),  # boutons libres des fiches (lot 7 des habillages)
        "ui": cfg.get("ui") or {},
        "enseigne": enseigne(cfg) or None,  # le panneau mural du plan (décor sign) : texte et couleurs de l'équipe
        "scenes": cfg.get("scenes") or {},  # réglage scenes : seuils des lettres et des grosses PR, hyperespace (43-pop.js)
        "skins": themes(cfg),  # thèmes d'interface (theme-*.css) proposés par le bouton 🎨
        "support": support_page(cfg),  # console Support (#62)
        # créer un ticket (#77) : préfixe du modèle (l'agent qui l'incarne), pour sa validation et son dernier ticket créé
        "ticket": ticket_page(cfg),
        # 1er étage, l'atelier d'implémentation (#125) : ses onglets quand la chaîne est installée (models.impl_chain)
        "atelier": bool((cfg.get("models") or {}).get("impl_chain")) or bool(branche_atelier(cfg)),
        # 3e étage, les retours de PR : ses onglets quand le modèle « corriger les commentaires d'une PR » est installé
        "retours": bool((cfg.get("actions") or {}).get("fix_pr")),
        # 2e étage, la revue des PR : préfixes des runs de relecture d'une PR (le sous-workflow commun et la revue à la demande)
        # 2e étage, la salle de rédaction : une bibliothèque par composant de l'équipe (jira.create.components)
        "redaction_shelves": [str(c.get("name") if isinstance(c, dict) else c) for c in (((cfg.get("jira") or {}).get("create") or {}).get("components") or [])][:4],
        "revue_wf": sorted({str((cfg.get("models") or {}).get(k) or "")[:8] for k in ("review_child", "review_one") if (cfg.get("models") or {}).get(k)}),
        # la revue à la demande seule (models.review_one) : elle lance un review_child par PR ; son run ne prend pas de bureau
        "revue_one_wf": [str((cfg.get("models") or {}).get("review_one"))[:8]] if (cfg.get("models") or {}).get("review_one") else [],
        # la file de la salle de revue : les passages du cron des revues (models.review_cron), parents des revues de la file
        "revue_cron_wf": [str((cfg.get("models") or {}).get("review_cron"))[:8]] if (cfg.get("models") or {}).get("review_cron") else [],
        # ses postes (sous-workflows review_<poste>) : lus comme des étapes du run de la revue, jamais au RDC
        "revue_postes_wf": sorted({str(v)[:8] for k, v in (cfg.get("models") or {}).items() if k.startswith("review_") and k not in ("review_child", "review_one", "review_cron") and v}),
        # ses workflows (modèles impl*) : leurs runs vont au 1er, ni au RDC ni dans « Nouvel agent »
        "atelier_wf": sorted({str(v)[:8] for k, v in (cfg.get("models") or {}).items() if k.startswith("impl") and k != "impl" and v}),
        # le lanceur (models.impl) reste au RDC : l'agent qui l'incarne (Ryan) y travaille et porte le carton à l'entrée
        "atelier_launcher": str((cfg.get("models") or {}).get("impl") or "")[:8],
        "atelier_chain": str((cfg.get("models") or {}).get("impl_chain") or branche_atelier(cfg) or "")[:8],  # tickets sortis aujourd'hui (runs de la chaîne)
        # le rejeu (models.impl_rejeu) : ses runs restent hors du 1er et du RDC ; Palpatine les joue à la salle des serveurs
        "rejeu_wf": str((cfg.get("models") or {}).get("impl_rejeu") or "")[:8],
        # le récap Temps passé IA (workflows.temps_ia) : Angela (49-angela.js) l'incarne au RDC, son registre au bureau du boss
        "tempsia_wf": str((cfg.get("workflows") or {}).get("temps_ia") or "")[:8],
        "combles_url": combles_url(cfg),  # l'étage secret (68-combles.js) : la borne ouvre Sprint Quest
        "noel_url": combles_noel_url(cfg),  # en décembre, le sapin des Combles ouvre Pixel Noël
    }


HEX = re.compile(r"^#[0-9a-fA-F]{6}$")


def enseigne(cfg):
    """Réglage enseigne (pack ou config) : un texte, ou {text, bg, accent} (couleurs en #rrggbb) ; {} sans réglage.
    Le texte est coupé à 24 signes, une couleur mal écrite est ignorée (le panneau garde celle du plan)."""
    e = (cfg or {}).get("enseigne")
    e = {"text": e} if isinstance(e, str) else e if isinstance(e, dict) else {}
    out = {"text": str(e["text"])[:24]} if isinstance(e.get("text"), str) else {}
    return {**out, **{k: e[k] for k in ("bg", "accent") if isinstance(e.get(k), str) and HEX.match(e[k])}}


def combles_url(cfg):
    """Adresse de Sprint Quest pour la borne des Combles (combles.url) : une adresse https, sinon None (borne débranchée)."""
    u = (cfg.get("combles") or {}).get("url")
    return u if isinstance(u, str) and u.startswith("https://") else None


def combles_noel_url(cfg):
    """Adresse de Pixel Noël pour le sapin des Combles (combles.noel_url) : une adresse https, sinon None (sapin débranché)."""
    u = (cfg.get("combles") or {}).get("noel_url")
    return u if isinstance(u, str) and u.startswith("https://") else None


def env_repos(cfg):
    """Dépôts dont les PR ont le bouton d'env de branche : launch.env.repos, sinon env.repos (réglage d'équipe, pack),
    sinon le dépôt principal ; [] sans launch.env ni modèle installé (models.env)."""
    cfg = merged(cfg or {})
    v = (cfg.get("launch") or {}).get("env")
    if not v and not (cfg.get("models") or {}).get("env"):
        return []
    return list((v.get("repos") if isinstance(v, dict) else None) or (cfg.get("env") or {}).get("repos")
                or [r for r in [(cfg.get("github") or {}).get("repo")] if r])


def deploy_envs(cfg):
    """Envs hors prod où déployer la branche d'une PR, par dépôt : {dépôt: [env]} du réglage deploy (pack ou config),
    dépôts qui ont un workflow (deploy.repos.<dépôt>.workflow, sinon son staging_workflow) ; {} sans le modèle deploy."""
    cfg = merged(cfg or {})
    if not (cfg.get("models") or {}).get("deploy"):
        return {}
    g = cfg.get("github") or {}
    staging = {d["repo"]: d.get("staging_workflow") for d in [g] + list(g.get("deploys") or []) if d.get("repo")}
    return {repo: list(t["envs"]) for repo, t in ((cfg.get("deploy") or {}).get("repos") or {}).items()
            if isinstance(t, dict) and isinstance(t.get("envs"), dict) and t["envs"] and (t.get("workflow") or staging.get(repo))}


def ticket_page(cfg):
    """Créer un ticket (#77) pour la page : préfixe du modèle (l'agent qui l'incarne) et de ses postes, ceux de la salle de
    rédaction (ticket_recherche, ticket_redaction, ticket_critique) et le sous-workflow par ticket (ticket_un) : leurs runs
    se lisent au 2e étage, jamais au RDC ni dans « Nouvel agent ». None sans le modèle."""
    m = cfg.get("models") or {}
    if not m.get("ticket"):
        return None
    return {"wf": str(m["ticket"])[:8], "postes_wf": sorted({str(v)[:8] for k, v in m.items() if k.startswith("ticket_") and v})}


def support_page(cfg):
    """Console Support (#62) pour la page : nom du canal et préfixe du modèle d'investigation (l'agent qui l'incarne),
    ou None sans canal réglé (support.team et support.channel)."""
    s = cfg.get("support") or {}
    if not (s.get("team") and s.get("channel")):
        return None
    m = cfg.get("models") or {}
    # postes (sous-workflows support_*) : leurs runs ne passent pas au RDC, ils sont dans la caserne (68-caserne.js)
    return {"name": s.get("name") or "Support", "wf": str(m.get("support") or "")[:8],
            "postes_wf": sorted({str(v)[:8] for k, v in m.items() if k.startswith("support_") and k not in ("support_poll", "support_skip") and v})}


FICHE_ACTIONS = ("impl", "mep", "mep_pr", "review", "fix", "fix_pr", "rebase", "comment", "estimate", "env", "deploy", "ai_time", "rejeu")
# statuts Jira par défaut du flux de l'équipe (jira.flow) : requêtes du cron équipe et scènes de la page
JIRA_FLOW = {"triage_from": "Proposed", "test": "To Test", "validated": "To Deploy", "reopened": "Reopen"}
DEFAULT_LAYOUT = "layouts/darkmode.json"  # plan type, sans équipe


# ---------- profils d'équipe (teams/<équipe>/) et packs d'équipe (KT-60) ----------
# Un profil = team.json (nom, organisation GitHub requise, plan), roster.json, defaults.json, cast.json, sprites.json,
# music/ ; un pack d'équipe = le même dossier hors du dépôt (ex. un dépôt privé), qui peut apporter en plus ses plans
# (layouts/) et ses thèmes de page (themes/theme-<id>.css, polices dans fonts/). Format : docs/conventions/pack-equipe.md.
# bureau.config.json, clé team : l'id d'un profil de teams/, ou le chemin d'un pack (« ~/Sites/bureau-monequipe ») ;
# absente = équipe neuve (roster vide).
# Les personnes ajoutées à une installation (clé people de la config, jamais commitée) suivent le roster du profil.
TEAMS = p("teams")  # profils d'équipe du dépôt (aucun n'est livré : une équipe vit dans son pack)


def teams():
    """Profils d'équipe disponibles : {id: team.json}."""
    base = TEAMS
    out = {}
    for d in sorted(os.listdir(base)) if os.path.isdir(base) else []:
        if os.path.exists(os.path.join(base, d, "team.json")):
            out[d] = json.loads(Path(os.path.join(base, d, "team.json")).read_text())
    return out


def is_pack(team):
    """La clé team désigne-t-elle un pack (un chemin) plutôt qu'un profil de teams/ (un id) ?"""
    return isinstance(team, str) and ("/" in team or team.startswith(("~", ".")))


def team_dir(cfg):
    """Dossier de l'équipe de l'installation : le pack (chemin, ~ compris ; relatif = au dépôt) ou teams/<id> ;
    None pour une équipe neuve. Un pack introuvable est une erreur : la page n'aurait plus son équipe."""
    t = (cfg or {}).get("team")
    if not t:
        return None
    if is_pack(t):
        d = os.path.abspath(os.path.join(ROOT, os.path.expanduser(t)))
        if not os.path.isfile(os.path.join(d, "team.json")):
            raise ValueError(f"pack d'équipe introuvable : {t} (team.json attendu dans {d})")
        return d
    d = os.path.join(TEAMS, t)
    return d if os.path.isdir(d) else None


def team_meta(cfg):
    """team.json de l'équipe de l'installation ({} pour une équipe neuve)."""
    d = team_dir(cfg)
    return json.loads(Path(os.path.join(d, "team.json")).read_text()) if d and os.path.exists(os.path.join(d, "team.json")) else {}


def _team_file(cfg, *parts):
    d = team_dir(cfg)
    path = os.path.join(d, *parts) if d else None
    return path if path and os.path.exists(path) else None


def sprintquest_team(cfg):
    """L'équipe du jeu Sprint Quest (sprintquest.json du pack : people, au format team/roster de l'artefact) ; [] sans fichier."""
    path = _team_file(cfg, "sprintquest.json")
    people = json.loads(Path(path).read_text()).get("people") if path else None
    return [p for p in people if isinstance(p, dict) and p.get("k")] if isinstance(people, list) else []


def roster(cfg):
    """L'équipe de l'installation : roster du profil, puis les personnes ajoutées à l'installation (clé people)."""
    path = _team_file(cfg, "roster.json")
    people = json.loads(Path(path).read_text())["people"] if path else []
    return people + list((cfg or {}).get("people") or [])


def guests(cfg):
    """Invités de passage : les communs (team/guests.json : les hérauts Yoda et Gandalf ; config common_guests false pour
    les retirer), puis ceux du profil (clé guests de son roster), puis ceux de l'installation. Même clé : le dernier
    remplace le précédent. Au plus une visite par jour ouvré."""
    path = _team_file(cfg, "roster.json")
    common = [] if (cfg or {}).get("common_guests") is False else json.loads(Path(p("team", "guests.json")).read_text())["guests"]
    out = {}
    for g in common + (json.loads(Path(path).read_text()).get("guests") or [] if path else []) + list((cfg or {}).get("guests") or []):
        out.pop(g["key"], None)
        out[g["key"]] = g
    return list(out.values())


def defaults(cfg):
    """Valeurs proposées à l'installation : team/defaults.json, complété par le profil (clé à clé au premier niveau)."""
    d = json.loads(Path(p("team", "defaults.json")).read_text())
    path = _team_file(cfg, "defaults.json")
    if path:
        for k, v in json.loads(Path(path).read_text()).items():
            if not k.startswith("_"):
                d[k] = {**d[k], **v} if isinstance(v, dict) and isinstance(d.get(k), dict) else v
    return d


# ---------- réglages d'équipe du pack (settings.json, #32) ----------
# Le pack porte l'équipe, la config porte l'installation. settings.json du pack, lu à chaque assemblage et rendu des
# modèles : rythme, GitFut, affiches du Top 3, planning des absences (sans config_id) et personnages des agents (sans
# ids de workflows). La config peut surcharger chacun ; elle seule rattache un personnage à ses workflows (agents[].wf).
SETTINGS = ("rhythm", "gitfut", "wiki_posters", "microsoft", "agents", "review", "fix", "support", "env", "deploy", "jira", "impl", "mep", "combles", "fastly", "scenes", "enseigne", "branchements", "boutons",
            "rejeu", "traductions", "cve", "kiosque", "temps_ia")
# crons du Bureau incarnés par un personnage du casting (clé model) : leur id est rangé sous workflows, pas sous models
CRON_MODELS = ("cve", "temps_ia", "memoire")  # temps_ia : Angela (49-angela.js) ; memoire : le marchand de sable, un invité (49-marchand.js)
AGENT_FIELDS = ("key", "name", "role", "wf", "seat", "sprite")  # ordre des champs d'un agent, comme l'installateur l'écrit


def pack_settings(cfg):
    """settings.json du pack d'équipe ({} sans pack ni fichier) : seulement les clés de SETTINGS, jamais d'id Kronn
    (microsoft.config_id et agents[].wf ignorés : ils sont propres à l'installation)."""
    path = _team_file(cfg, "settings.json")
    if not path:
        return {}
    s = {k: v for k, v in json.loads(Path(path).read_text()).items() if k in SETTINGS}
    if isinstance(s.get("microsoft"), dict):
        s["microsoft"] = {k: v for k, v in s["microsoft"].items() if k != "config_id"}
    if "jira" in s:  # de Jira, l'équipe ne règle que la création de tickets (#77) et le temps gagné par l'IA (#79) :
        # connexion, projet et board restent à l'installation
        j = s["jira"] if isinstance(s["jira"], dict) else {}
        s["jira"] = {k: j[k] for k in ("create", "ai_feedback") if isinstance(j.get(k), dict)}
    if isinstance(s.get("agents"), list):
        s["agents"] = [{k: v for k, v in a.items() if k != "wf"} for a in s["agents"] if isinstance(a, dict) and a.get("key")]
    return s


def team_agents(cfg):
    """Personnages des agents : ceux du pack (settings.json, agents) d'abord, puis le casting par défaut (team/agents.json)
    hors des clés que le pack a déjà. Un personnage du pack avec son nom remplace celui du casting ; sans nom, il le
    complète (sa place seat ou near, une icône…). Sans workflow : la config les rattache."""
    base = {a["key"]: a for a in json.loads(Path(p("team", "agents.json")).read_text())["agents"]}
    pack = [a if a.get("name") or a["key"] not in base else {**base[a["key"]], **a} for a in pack_settings(cfg).get("agents") or []]
    mine = {a["key"] for a in pack}
    return pack + [a for k, a in base.items() if k not in mine]


def _agent(persona, binding):
    """Agent de l'installation : le personnage du pack, surchargé par sa ligne de config (wf, place…), champs dans
    l'ordre de l'installateur."""
    a = {**persona, **binding}
    return {**{k: a[k] for k in AGENT_FIELDS if k in a}, **{k: v for k, v in a.items() if k not in AGENT_FIELDS}}


def merged(cfg):
    """La config d'installation posée sur les réglages d'équipe du pack (settings.json) : ce que lisent la page, les
    scripts des crons et les modèles. Rythme et planning des absences fusionnés clé à clé ; GitFut et affiches : ceux de
    la config s'ils y sont ; agents : ceux de la config (ordre et wf), complétés par leur personnage du pack (même clé),
    un personnage sans workflow dans la config n'apparaît pas. Idempotent : merged(merged(c)) == merged(c)."""
    cfg = cfg or {}
    s = pack_settings(cfg)
    out = dict(cfg)
    if "rhythm" in s:
        out["rhythm"] = {**(s["rhythm"] or {}), **(cfg.get("rhythm") or {})}
    for k in ("gitfut", "wiki_posters"):
        if k in s and k not in cfg:
            out[k] = s[k]
    if "microsoft" in s:
        m, pm = cfg.get("microsoft") or {}, s["microsoft"] or {}
        planning = {**(pm.get("planning") or {}), **(m.get("planning") or {})}
        out["microsoft"] = {**m, **{k: v for k, v in pm.items() if k not in m}}
        if planning:
            out["microsoft"]["planning"] = planning
    if "support" in s:  # console Support (#62) : canal de l'équipe (team, channel, name) ; la config peut le surcharger
        out["support"] = {**(s["support"] or {}), **(cfg.get("support") or {})}
    if "env" in s:  # env de branche d'une PR : label et dépôts de l'équipe ; la config peut les surcharger
        out["env"] = {**(s["env"] or {}), **(cfg.get("env") or {})}
    if "combles" in s:  # la borne des Combles (Sprint Quest) : l'adresse de l'équipe ; la config la surcharge
        out["combles"] = {**(s["combles"] or {}), **(cfg.get("combles") or {})}
    if "mep" in s:  # mise en prod : statut de fin et canal Teams de l'équipe ; la config les surcharge (canal de test : le sien)
        m, pm = cfg.get("mep") or {}, s["mep"] or {}
        out["mep"] = {**pm, **m, **({"teams": {**(pm.get("teams") or {}), **(m.get("teams") or {})}} if pm.get("teams") or m.get("teams") else {})}
    if "deploy" in s:  # déployer la branche d'une PR hors prod : dépôts et envs de l'équipe ; la config peut les surcharger
        out["deploy"] = {**(s["deploy"] or {}), **(cfg.get("deploy") or {})}
    if "fastly" in s:  # purger le cache Fastly : services de l'équipe ; la config peut les surcharger
        out["fastly"] = {**(s["fastly"] or {}), **(cfg.get("fastly") or {})}
    if "traductions" in s:  # traductions depuis Tools : adresse, envs et dépôt de l'équipe ; la config peut les surcharger
        out["traductions"] = {**(s["traductions"] or {}), **(cfg.get("traductions") or {})}
    if "cve" in s:  # failles de sécurité des dépendances : dépôts et champs du ticket de l'équipe ; la config peut les surcharger
        out["cve"] = {**(s["cve"] or {}), **(cfg.get("cve") or {})}
    if "kiosque" in s:  # le kiosque : sources des alertes d'info de l'équipe ; la config peut les surcharger
        out["kiosque"] = {**(s["kiosque"] or {}), **(cfg.get("kiosque") or {})}
    if "rejeu" in s:  # rejeu d'un ticket livré : dépôt et jeu témoin de l'équipe ; la config peut les surcharger
        out["rejeu"] = {**(s["rejeu"] or {}), **(cfg.get("rejeu") or {})}
    if s.get("branchements") or cfg.get("branchements"):  # tes workflows sur les boutons, par nom : la config l'emporte, bouton par bouton
        out["branchements"] = {**(s.get("branchements") or {}), **(cfg.get("branchements") or {})}
    if s.get("boutons") or cfg.get("boutons"):  # boutons libres des fiches : ceux du pack, puis ceux de la config (même id : remplacé)
        mine = {b.get("id") for b in cfg.get("boutons") or [] if isinstance(b, dict)}
        out["boutons"] = [b for b in s.get("boutons") or [] if isinstance(b, dict) and b.get("id") not in mine] + list(cfg.get("boutons") or [])
    if "enseigne" in s:  # l'enseigne au mur du plan : celle de l'équipe, que la config surcharge champ à champ
        out["enseigne"] = {**enseigne(s), **enseigne(cfg)}
    if "scenes" in s:  # scènes du plan (seuils des lettres et des grosses PR, hyperespace) : celles de l'équipe, scène par scène
        out["scenes"] = {**(s["scenes"] or {}), **(cfg.get("scenes") or {})}
    # créer un ticket (#77), temps gagné par l'IA (#79) : jira.create et jira.ai_feedback de l'équipe ; la config les surcharge
    for k in ("create", "ai_feedback"):
        if (s.get("jira") or {}).get(k):
            j = dict(out.get("jira") or {})
            j[k] = {**s["jira"][k], **(j.get(k) or {})}
            out["jira"] = j
    if "review" in s:  # revue de PR (#78) : consignes, skills, dépôts, horaire de l'équipe ; page et projet de l'installation
        out["review"] = {**(s["review"] or {}), **(cfg.get("review") or {})}
    if "fix" in s:  # corriger les commentaires d'une PR (#75) : consignes, skills et contrôles de l'équipe ; la config surcharge
        f = cfg.get("fix") or {}
        out["fix"] = {**(s["fix"] or {}), **f, "checks": {**((s["fix"] or {}).get("checks") or {}), **(f.get("checks") or {})}}
    if "impl" in s:  # chaîne d'implémentation (#76) : dépôts, postes et consignes de l'équipe ; la config surcharge clé à clé
        i, si = cfg.get("impl") or {}, s["impl"] or {}
        out["impl"] = {**si, **i, **{k: {**(si.get(k) or {}), **(i.get(k) or {})} for k in ("repos", "postes", "components")}}
    # agents : le casting par défaut (team/agents.json) sous celui du pack ; une ligne de config prend le personnage du pack
    # de sa clé, ou celui du casting par défaut si elle n'a pas son propre nom (un agent à soi garde le sien)
    casting, mine = team_agents(cfg), {a["key"] for a in s.get("agents") or []}
    if casting and (cfg.get("agents") or any(a.get("model") for a in casting)):
        personas = {a["key"]: {k: v for k, v in a.items() if k != "model"} for a in casting}
        out["agents"] = [_agent(personas.get(a.get("key"), {}) if a.get("key") in mine or not a.get("name") else {}, a)
                         for a in cfg.get("agents") or []]
        # personnage qui incarne un modèle du Bureau (clé model, #78) : rattaché d'office à ses workflows créés par
        # l'installateur (models), sauf si la config le rattache déjà ou qu'un autre agent a déjà ce workflow ; aussi un
        # bouton des fiches (« rebase », « env » : le workflow du Bureau ou le tien, action_ids), que l'installateur ne
        # propose jamais comme agent
        bound, models = {a.get("key") for a in out["agents"]}, {**action_ids(cfg), **(cfg.get("models") or {}),
                                                                **{k: w for k, w in (cfg.get("workflows") or {}).items() if k in CRON_MODELS}}
        used = {str(w)[:8] for a in out["agents"] for w in a.get("wf") or []}
        for a in casting:
            want = [a["model"]] if isinstance(a.get("model"), str) else a.get("model") or []
            wf = [str(models[m])[:8] for m in want if models.get(m)]
            if a["key"] not in bound and wf and not used & set(wf):
                out["agents"].append(_agent({k: v for k, v in a.items() if k != "model"}, {"wf": wf}))
                used |= set(wf)
    # un bouton libre rattaché à un agent (boutons[].agent, lot 7 des habillages) : son workflow s'ajoute à ceux de l'agent
    wfs = {b.get("agent"): str((cfg.get("boutons_wf") or {}).get(b.get("id")) or "")[:8]
           for b in out.get("boutons") or [] if isinstance(b, dict) and b.get("agent")}
    if any(wfs.values()):
        out["agents"] = [dict(a, wf=list(a.get("wf") or []) + [wfs[a.get("key")]])
                         if wfs.get(a.get("key")) and wfs[a.get("key")] not in (a.get("wf") or []) else a for a in out.get("agents") or []]
    return out


def gitfut(cfg):
    """Cartes GitFut de la fiche, {clé: login GitHub} : la clé gitfut de la config si elle est posée (false = aucune
    carte), sinon toute personne du roster qui a son login GitHub (champ github, le vrai login : gitfut.com/<login>)."""
    v = (cfg or {}).get("gitfut")
    if v is False:
        return {}
    if isinstance(v, dict):
        return v
    return {p["key"]: p["github"] for p in roster(cfg) if p.get("github")}


def planning_names(cfg):
    """{clé: nom complet} des personnes du roster (champ person, sinon name), pour retrouver chacun dans le planning des
    absences (« Nom Prénom » du classeur, comparé sans accents ni ordre des mots)."""
    return {p["key"]: p.get("person") or p.get("name") for p in roster(cfg) if p.get("key") and (p.get("person") or p.get("name"))}


def wiki_posters(cfg):
    """Pages de la Wikipédia anglaise des affiches des cartes Top 3 : celles du roster (passion.top3.wiki), puis la
    clé wiki_posters de la config, sans doublon."""
    pages = [w for p in roster(cfg) for w in (((p.get("passion") or {}).get("top3") or {}).get("wiki") or [])]
    pages += list((cfg or {}).get("wiki_posters") or [])
    return list(dict.fromkeys(w for w in pages if isinstance(w, str) and w))


# pochette d'un morceau : une image en data URI, rien d'autre (même motif que COVER_OK de page/src/55-actions.js)
COVER_OK = re.compile(r"data:image/(jpeg|png|webp);base64,[A-Za-z0-9+/=]+")
PACK_FONT = re.compile(r"fonts/[\w-][\w.-]*\.(woff2|ttf)")  # police d'un thème du pack (@@font:…@@)


def confined(base, rel, root, what):
    """Chemin de rel (relatif à base) s'il reste dans root, liens résolus ; sinon ValueError. Un pack d'équipe est
    partagé par les collègues : il ne fait jamais lire un fichier hors de son dossier (« ../ », lien symbolique)."""
    target = Path(base, rel).resolve()
    try:
        target.relative_to(Path(root).resolve())
    except ValueError:
        raise ValueError(f"{what} : « {rel} » sort du dossier {root}") from None
    return target


def music(cfg):
    """Morceaux des collègues (carte « Sa musique ») : ceux du profil, puis ceux de l'installation (clé music)."""
    path = _team_file(cfg, "music", "music.json")
    m = json.loads(Path(path).read_text()) if path else {}
    for k, v in m.items():
        if v.get("cover"):  # pochette embarquée en data URI, rangée à côté de music.json (un nom de fichier, sans dossier)
            rel, mdir = v["cover"], os.path.dirname(path)
            if not isinstance(rel, str) or not re.fullmatch(r"[\w-][\w.-]*", rel):
                raise ValueError(f"music.json, {k} : pochette « {rel} » attendue en simple nom de fichier, à côté de music.json")
            data = confined(mdir, rel, mdir, f"music.json, {k}, pochette").read_text().strip()
            if not COVER_OK.fullmatch(data):
                raise ValueError(f"music.json, {k} : la pochette {rel} n'est pas une image en data URI (jpeg, png ou webp, base64)")
            v["cover"] = data
    return {**m, **((cfg or {}).get("music") or {})}


def recipes(cfg):
    """Recettes des avatars : communes (agents, intérimaires, visiteurs, équipe de démo), puis celles du profil."""
    path = _team_file(cfg, "cast.json")
    return {**json.loads(Path(p("sprites", "cast.json")).read_text()), **(json.loads(Path(path).read_text()) if path else {})}


def sprites(cfg):
    """Sprites fournis tels quels (planches) : les communs (sprites/common.json, hérauts), ceux de l'installation
    (sprites/sprites.json, local), puis ceux du profil. Les avatars des recettes sont composés dans le navigateur :
    leurs planches ne sont pas embarquées."""
    local = p("sprites", "sprites.json")
    shared = json.loads(Path(p("sprites", "common.json")).read_text())
    common = json.loads(Path(p("sprites", "cast.json")).read_text())
    out = {k: v for k, v in (json.loads(Path(local).read_text()) if os.path.exists(local) else {}).items() if k not in common}
    path = _team_file(cfg, "sprites.json")
    every = {**shared, **out, **(json.loads(Path(path).read_text()) if path else {})}
    used = used_sprites(cfg)
    return {k: v for k, v in every.items() if k in used}


def decor():
    """Feuilles de décor LPC Revised (sprites/decor/*.png : sols, murs, meubles, sapin) en data URI, par nom de fichier."""
    d = p("sprites", "decor")
    return {f[:-4]: "data:image/png;base64," + base64.b64encode(Path(d, f).read_bytes()).decode()
            for f in sorted(os.listdir(d)) if f.endswith(".png")}


def used_sprites(cfg):
    """Noms de sprite qu'un personnage peut porter (KT-28 : seules ces planches sont embarquées) : clé ou sprite du
    roster, des invités et des agents (sprite d'un personnage = son sprite, sinon sa clé), boss_sprite, ses dessins d'étage
    (captain_sprite en capitaine à la caserne, atelier_sprite au 1er, redaction_sprite au 2e), et tout nom cité entre
    apostrophes dans le JS de la page (« 'temp' », VISITOR) ; et pour chacun, <nom>_cast (images de lancer), s'il existe."""
    defs = roster(cfg) + guests(cfg) + list((cfg or {}).get("agents") or [])
    names = {d.get(f) for d in defs for f in ("key", "sprite", "boss_sprite", "captain_sprite", "atelier_sprite", "redaction_sprite")} - {None}
    js = "".join(Path(os.path.join(SRC, f)).read_text() for f in JS_FILES)
    names |= set(re.findall(r"'([\w-]+)'", js))
    return names | {n + "_cast" for n in names}  # ses images de lancer (Palpatine, 49-palpatine.js : IMG[sprite + '_cast'])


def layout_path(cfg):
    """Plan du bureau de cette installation : clé layout de la config, sinon celui du profil ou du pack (chemin relatif
    au pack s'il y est, sinon au dépôt), sinon le plan type."""
    if (cfg or {}).get("layout"):
        return cfg["layout"]
    lay, d = team_meta(cfg).get("layout"), team_dir(cfg)
    if lay and d and os.path.exists(os.path.join(d, lay)):
        confined(d, lay, d, "team.json, layout")  # le plan du pack reste dans le pack
        return os.path.join(d, lay)
    if lay:  # sinon un plan du dépôt (layouts/), jamais un autre fichier
        confined(ROOT, lay, p("layouts"), "team.json, layout")
    return lay or DEFAULT_LAYOUT


def launch(cfg):
    """Clé launch : {action: (id du workflow, {nom par défaut: nom chez toi, ou None})}. Rôle inconnu : ValueError."""
    out = {}
    for k, v in ((cfg or {}).get("launch") or {}).items():
        wf, names = (v.get("wf") or "", v.get("vars") or {}) if isinstance(v, dict) else (v or "", {})
        roles = LAUNCH_VARS.get(k, {})
        bad = sorted(set(names) - set(roles))
        if bad:
            raise ValueError(f"launch.{k}.vars : rôle inconnu {', '.join(bad)} (rôles : {', '.join(roles) or 'aucun'})")
        out[k] = (wf, {roles[r]: n for r, n in names.items()})
    return out


# ---------- branchements : tes workflows sur les boutons des fiches, par leur nom (lot 6 des habillages) ----------
# Un id de workflow est propre à chaque Kronn : le pack (settings.json) et la config nomment le workflow, l'installateur
# et la mise à jour retrouvent son id et remplissent launch. branchements.<bouton> = {wf: nom, vars: {rôle: nom chez toi},
# postes: {étape: poste de l'étage}} ; bouton = une clé de LAUNCH_VARS ; postes : seulement impl (1er étage, l'atelier).
BRANCHE_POSTES = {"impl": ("cadrage", "gate", "code", "regles", "securite", "tests", "perf", "besoin", "doc", "pr", "revue_pr", "retours")}
POSTE_ALIAS = {"plan": "cadrage", "revue": "revue_pr"}  # noms courts acceptés dans postes


def branchements(cfg):
    """Branchements normalisés {bouton: {wf, vars, postes}} (pack sous la config, merged) ; ValueError sur un bouton,
    un rôle ou un poste inconnus, ou un nom de workflow manquant."""
    out = {}
    for b, v in ((merged(cfg or {}).get("branchements")) or {}).items():
        if b not in LAUNCH_VARS:
            raise ValueError(f"branchements.{b} : bouton inconnu (boutons : {', '.join(LAUNCH_VARS)})")
        v = {"wf": v} if isinstance(v, str) else v if isinstance(v, dict) else {}
        if not isinstance(v.get("wf"), str) or not v["wf"].strip():
            raise ValueError(f"branchements.{b}.wf : le nom du workflow dans Kronn")
        names = v.get("vars") or {}
        bad = sorted(set(names) - set(LAUNCH_VARS[b]))
        if bad:
            raise ValueError(f"branchements.{b}.vars : rôle inconnu {', '.join(bad)} (rôles : {', '.join(LAUNCH_VARS[b]) or 'aucun'})")
        postes = {str(k): POSTE_ALIAS.get(x, x) for k, x in (v.get("postes") or {}).items()}
        if postes and b not in BRANCHE_POSTES:
            raise ValueError(f"branchements.{b}.postes : seul impl a ses postes (1er étage)")
        bad = sorted(set(postes.values()) - set(BRANCHE_POSTES.get(b, ())))
        if bad:
            raise ValueError(f"branchements.{b}.postes : poste inconnu {', '.join(bad)} (postes : {', '.join(BRANCHE_POSTES[b])}, plan, revue)")
        out[b] = {"wf": v["wf"].strip(), "vars": dict(names), "postes": postes}
    return out


# ---------- boutons libres sur les fiches (lot 7 des habillages) ----------
# Un workflow sans bouton équivalent dans le Bureau (une recette, une réouverture, la description d'une PR) : le pack ou la
# config déclare un bouton, boutons = [{id, label, fiche: ticket|pr, wf: nom du workflow, vars: {variable: valeur}, sub?,
# verb?, agent?}] ; valeur = {ticket} (fiche d'un ticket), {pr} ou {repo} (fiche d'une PR), ou « ? » (saisie dans la carte
# Kronn). L'installateur retrouve l'id du workflow par son nom (boutons_wf, comme branchements) ; agent : la clé de l'agent
# qui le porte (sa fiche, son run sur le plan).
BOUTON_ID = re.compile(r"^[a-z0-9_-]{1,30}$")
BOUTON_VALS = {"ticket": {"{ticket}": "<page.dataset.actions.tickets.find(key).key>"},
               "pr": {"{pr}": "<page.dataset.actions.prs.find(id).n>", "{repo}": "<page.dataset.actions.prs.find(id).repo>"}}


def boutons(cfg):
    """Boutons libres normalisés (pack puis config, merged), chacun avec son id Kronn (wfid) s'il est trouvé ; ValueError
    sur un id, une fiche ou une valeur de variable inconnus."""
    out = []
    for b in merged(cfg or {}).get("boutons") or []:
        bid = str((b or {}).get("id") or "")
        if not BOUTON_ID.match(bid):
            raise ValueError(f"boutons : id « {bid} » (minuscules, chiffres, - ou _, 30 signes au plus)")
        if b.get("fiche") not in BOUTON_VALS:
            raise ValueError(f"boutons.{bid}.fiche : ticket ou pr")
        if not isinstance(b.get("wf"), str) or not b["wf"].strip() or not isinstance(b.get("label"), str) or not b["label"].strip():
            raise ValueError(f"boutons.{bid} : label et wf (le nom du workflow dans Kronn) obligatoires")
        vars_ = b.get("vars") or {}
        bad = sorted(f"{k}={v}" for k, v in vars_.items() if not re.match(r"^[\w-]+$", str(k)) or (v != "?" and v not in BOUTON_VALS[b["fiche"]]))
        if bad:
            raise ValueError(f"boutons.{bid}.vars : {', '.join(bad)} (valeurs : {', '.join(BOUTON_VALS[b['fiche']])} ou ?)")
        out.append({"id": bid, "label": b["label"].strip()[:40], "fiche": b["fiche"], "wf": b["wf"].strip(), "vars": dict(vars_),
                    **{k: str(b[k])[:120] for k in ("sub", "verb") if b.get(k)}, **({"agent": b["agent"]} if b.get("agent") else {}),
                    "wfid": ((cfg or {}).get("boutons_wf") or {}).get(bid)})
    return out


def bouton_blocks(cfg):
    """Blocs kronn-action des boutons libres trouvés dans Kronn (data-action-id bureau-libre-<id>)."""
    out = []
    for b in boutons(cfg):
        if b["wfid"]:
            vals = [{"name": k, "provenance": "user_input"} if v == "?" else
                    {"name": k, "provenance": "dynamic_binding", "source_ref": BOUTON_VALS[b["fiche"]][v]} for k, v in b["vars"].items()]
            spec = {"kind": "workflow", "target_id": b["wfid"], "values": vals}
            out.append(f'<script type="application/kronn-action" data-action-id="bureau-libre-{b["id"]}">'
                       + json.dumps(spec, ensure_ascii=False, separators=(",", ":")) + "</script>\n")
    return "".join(out)


def boutons_page(cfg):
    """Ce que la page sait des boutons libres trouvés : {id, label, fiche, wf, sub?, verb?} ; [] sans réglage ou s'il est faux."""
    try:
        return [{k: b[k] for k in ("id", "label", "fiche", "wf", "sub", "verb") if k in b} for b in boutons(cfg) if b["wfid"]]
    except ValueError:
        return []


def branche_atelier(cfg):
    """Id du workflow branché sur « Implémenter » qui a ses postes (branchements.impl.postes, launch.impl rempli par
    l'installateur) : le 1er étage le lit à la place de la chaîne du Bureau ; None sinon (ou réglage invalide)."""
    try:
        b = branchements(cfg).get("impl") or {}
    except ValueError:
        return None
    wf = launch(cfg).get("impl", ("", {}))[0] if b.get("postes") else None
    return wf or None


def resolve_branchements(cfg, wfs):
    """Retrouve chaque workflow branché par son nom exact parmi ceux de Kronn (wfs : [{id, name, variables?}]) : renvoie
    ({bouton: {wf: id, vars}} pour launch, [problèmes en français]). Un nom absent ou porté par plusieurs workflows est un
    problème, comme une variable nommée dans vars que le workflow ne déclare pas (quand Kronn donne ses variables)."""
    found, problems = {}, []
    for b, v in branchements(cfg).items():
        same = [w for w in wfs or [] if (w.get("name") or "").strip() == v["wf"]]
        if len(same) != 1:
            problems.append(f"{b} : « {v['wf']} » " + ("introuvable dans Kronn" if not same else f"porté par {len(same)} workflows"))
            continue
        w = same[0]
        declared = w.get("variables") if isinstance(w.get("variables"), list) else ((w.get("definition") or {}).get("variables"))
        if isinstance(declared, list):
            have = {x.get("name") for x in declared if isinstance(x, dict)}
            want = {r: n for r, n in v["vars"].items()}
            missing = sorted(n for n in want.values() if n and n not in have)  # None : variable non envoyée
            defaults = sorted(n for r, n in LAUNCH_VARS[b].items() if r not in want and r not in LAUNCH_OPTIONAL.get(b, ()) and n not in have)
            if missing or defaults:
                problems.append(f"{b} : « {v['wf']} » ne déclare pas {', '.join(missing + defaults)} (vars : rôle -> nom de sa variable)")
                continue
        found[b] = {"wf": w["id"], **({"vars": v["vars"]} if v["vars"] else {})}
    return found, problems


# boutons qu'un modèle du Bureau incarné par un agent (models, #78) fait marcher quand tu n'as pas ton propre workflow
# dans launch : action -> clé du modèle ; ses variables portent les noms par défaut de LAUNCH_VARS
MODEL_ACTIONS = {"review": "review_one", "estimate": "estimate", "support": "support", "env": "env", "deploy": "deploy", "ai_time": "ai_time",
                 "rejeu": "rejeu"}
# rôles retirés du bloc quand c'est le modèle qui fait marcher le bouton (il n'a pas ces variables)
MODEL_OPTIONAL = {"env": ("action",)}


def action_ids(cfg):
    """Id de la cible de chaque bouton : workflows du Bureau (actions), modèles incarnés (models), puis tes workflows
    (launch), qui l'emportent."""
    models = cfg.get("models") or {}
    return {**(cfg.get("actions") or {}),
            **{a: models[m] for a, m in MODEL_ACTIONS.items() if models.get(m)},
            **{k: wf for k, (wf, _) in launch(cfg).items()}}


def action_block(block, cfg):
    """Bloc kronn-action du squelette prêt pour cette installation : id de la cible, variables renommées (launch.vars)."""
    aid = re.search(r'data-action-id="([^"]+)"', block).group(1)
    key, mark = ACTIONS[aid]
    block = block.replace(mark, action_ids(cfg).get(key) or "")
    own = launch(cfg)
    opt = MODEL_OPTIONAL.get(key, ()) if key not in own and key in MODEL_ACTIONS else LAUNCH_OPTIONAL.get(key, ())
    names = {**{LAUNCH_VARS[key][r]: None for r in opt}, **own.get(key, ("", {}))[1]}
    if not names:
        return block
    m = re.match(r"(<script[^>]*>)(.*?)(</script>\n?)$", block, re.S)
    spec = json.loads(m.group(2))
    spec["values"] = [dict(v, name=names.get(v["name"], v["name"])) for v in spec["values"] if names.get(v["name"], v["name"])]
    return m.group(1) + json.dumps(spec, ensure_ascii=False, separators=(",", ":")) + m.group(3)


def action_binds(html):
    """Pour chaque bloc kronn-action de la page : {nom de chaque valeur liée : champ de la ligne relue (find(champ))}.
    Kronn attend ces noms, renommages de launch.vars compris, comme clés de data-kronn-bindings."""
    out = {}
    for m in ACTION_RE.finditer(html):
        spec = json.loads(re.search(r">(.*)</script>", m.group(0), re.S).group(1))
        out[m.group(1)] = {v["name"]: f.group(1) for v in spec.get("values") or [] if v.get("provenance") == "dynamic_binding"
                           for f in [re.search(r"\.find\((\w+)\)", v.get("source_ref") or "")] if f}
    return out


def demo_team(cfg):
    """Instantané d'équipe de la démo (data/team_snapshot.json). Avec une autre équipe (pack, smoke.py et shots.py --team),
    réattribué à ses personnes : boss au boss, puis même métier dans l'ordre (« Testeuse » et « Testeur » vont ensemble),
    puis le reste dans l'ordre ; noms complets et prénoms remplacés partout. Une personne de la démo en trop reste de passage."""
    with open(p("data", "team_snapshot.json")) as f:
        text = f.read()
    base = demo_config()
    src, dst = roster(base), roster(cfg)
    if [x.get("key") for x in src] == [x.get("key") for x in dst]:
        return text
    trade = lambda x: str(x.get("role") or "").lower()[:5]  # noqa: E731
    boss = lambda r, c: [x for x in r if x.get("key") == c.get("owner")]  # noqa: E731
    pairs = list(zip(boss(src, base), boss(dst, cfg)))
    left = [x for x in dst if x not in [b for _, b in pairs]]
    alone = []
    for a in (x for x in src if x not in [s for s, _ in pairs]):
        b = next((x for x in left if trade(x) == trade(a)), None)
        if b:
            pairs.append((a, b))
            left.remove(b)
        else:
            alone.append(a)
    pairs += list(zip(alone, left))
    names = {}
    for a, b in pairs:
        names[a.get("person") or a["name"]] = b.get("person") or b["name"]
        names[a["name"]] = b["name"]
    rx = re.compile(r"\b(" + "|".join(map(re.escape, sorted(names, key=len, reverse=True))) + r")\b")
    return rx.sub(lambda m: names[m.group(1)], text)


def js_json(obj):
    """JSON à poser dans le <script> de la page, sans espaces (KT-28 : poids de la page). « < », « > » et « & » écrits
    \\u003c, \\u003e, \\u0026 : une donnée (un nom du roster, du pack partagé) ne ferme jamais le script
    (« </script> ») ni n'ouvre un commentaire HTML ; U+2028 et U+2029 échappés pour les vieux moteurs JS."""
    s = json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
    return (s.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
             .replace("\u2028", "\\u2028").replace("\u2029", "\\u2029"))


def tight(data):
    """js_json d'un objet ou d'un texte JSON (fichier)."""
    return js_json(json.loads(data) if isinstance(data, str) else data)


def to_second(text):
    """Instantanés de démo embarqués : horodatages à la seconde (les fractions ne servent pas au rejeu)."""
    return re.sub(r"(T\d\d:\d\d:\d\d)\.\d+(?=Z|[+-]\d\d:\d\d)", r"\1", text)


def demo_snap():
    return to_second(tight(Path(p("data", "office_snapshot.json")).read_text()))


def build(demo=True, cfg=None, visite=None):
    """Page complète. demo : instantanés de démo embarqués (aperçu local, tests) ; la page publiée n'en a pas.
    cfg : config d'installation (défaut : bureau.config.json). visite : la démo publique guidée (tools/demo.py seulement),
    {css, js, textes: fonction qui retouche le JS et le squelette, vals: {marqueur de données: valeur}}."""
    cfg = merged(config() if cfg is None else cfg)  # réglages d'équipe du pack sous la config (#32)
    ids = action_ids(cfg)
    acts = {k: ids.get(k) or "" for k, _ in ACTIONS.values()}
    vals = {"__SPRITES__": tight(sprites(cfg)), "__LAYERS__": tight(Path(p("sprites", "layers.json")).read_text()),
            "__DECOR__": tight(decor()), "__MUSIC__": tight(music(cfg)), "__CAST__": tight(recipes(cfg)),
            "__ROSTER__": tight({"people": roster(cfg), "guests": guests(cfg)}),
            "__LAYOUT__": tight(Path(p(layout_path(cfg))).read_text()),
            "__OWNER__": js_json(cfg.get("owner")), "__CONFIG__": js_json(page_config(cfg)),
            "__ACTIONS__": js_json({k: bool(v) for k, v in acts.items()}),
            "__DEMO__": "true" if demo else "false", "__VERSION__": version(),
            "__SNAP__": demo_snap() if demo else "null",
            "__TEAM__": to_second(tight(demo_team(cfg))) if demo else "null"}
    vals.update((visite or {}).get("vals") or {})

    def fill(body):
        # bouton sans workflow configuré : sa carte kronn-action disparaît (la page masque le bouton) ; les marqueurs
        # __XXX_WF__ ne sont remplis que dans leur bloc (action_block)
        body = ACTION_RE.sub(lambda m: action_block(m.group(0), cfg) if acts[ACTIONS[m.group(1)][0]] else "", body)
        try:  # boutons libres (lot 7 des habillages) : leurs blocs, après ceux du Bureau
            body = body.replace("<!--__BOUTONS__-->", bouton_blocks(cfg))
        except ValueError:  # réglage faux : signalé par l'installateur, la page reste sans ces boutons
            body = body.replace("<!--__BOUTONS__-->", "")
        vals["__ACTION_BINDS__"] = js_json(action_binds(body))
        # une seule passe sur le squelette : un marqueur écrit dans une donnée déjà posée (un nom « __CONFIG__ ») reste tel quel
        return DATA_MARKS.sub(lambda m: vals[m.group(0)], body)
    return page_html(cfg, fill, visite)


DATA_MARKS = re.compile(r"__(SPRITES|LAYERS|DECOR|MUSIC|CAST|ROSTER|LAYOUT|OWNER|CONFIG|ACTIONS|ACTION_BINDS|DEMO|VERSION|SNAP|TEAM)__")


KRONN_LIMIT = 24 * 1024 * 1024  # garde-fou de Kronn (backend/src/api/live_pages.rs, PAGE_HTML_SAFETY_BYTES, #252) : plus
# de limite de 1 000 000 octets depuis main après le tag 0.15.1 ; la page est seulement dite « lourde » au-delà de 1 Mio
KRONN_WARN = 0.9  # alerte avant d'être bloqué


class PageTooBig(ValueError):
    pass


def publishable(cfg=None):
    """La page à publier (sans démo), contrôlée avant l'envoi : au-delà de KRONN_LIMIT octets, PageTooBig (Kronn la
    refuserait) avec le poids des blocs ; au-delà de KRONN_WARN, un avertissement sur stderr. publish.py, install.py."""
    html = build(demo=False, cfg=cfg)
    size = len(html.encode())
    blocks = " · ".join(f"{k} {v / 1000:.0f} Ko" for k, v in sorted(weights(cfg, demo=False).items(), key=lambda x: -x[1]) if v)
    if size > KRONN_LIMIT:
        raise PageTooBig(f"page de {size} octets, {size - KRONN_LIMIT} de trop pour Kronn (limite {KRONN_LIMIT}) : rien n'est "
                         f"publié ; alléger la page (docs/decisions.md, budget de poids). Poids : {blocks}")
    if size >= KRONN_LIMIT * KRONN_WARN:
        print(f"ALERTE taille : page de {size} octets, {size * 100 // KRONN_LIMIT} % de la limite Kronn ({KRONN_LIMIT - size} "
              f"octets de marge). Poids : {blocks}", file=sys.stderr)
    return html


def weights(cfg=None, demo=True):
    """Poids de la page par bloc, en octets (KT-28, affiché par tools/smoke.py) : JS et CSS compactés, polices en base64,
    sprites fournis et calques LPC de l'éditeur, données de l'équipe (recettes, roster, plan, musique), instantanés de
    démo ; le reste (squelette, config de la page, blocs d'action) par différence avec la page assemblée."""
    cfg = merged(config() if cfg is None else cfg)
    b = lambda s: len(s.encode())  # noqa: E731
    css, js, fonts = page_parts(cfg)
    w = {"JS": b(js), "CSS": b(css) - fonts, "polices": fonts,
         "sprites et calques": b(tight(sprites(cfg))) + b(tight(Path(p("sprites", "layers.json")).read_text())),
         "décor": b(tight(decor())),
         "équipe et plan": b(tight(recipes(cfg))) + b(tight({"people": roster(cfg), "guests": guests(cfg)}))
         + b(tight(Path(p(layout_path(cfg))).read_text())) + b(tight(music(cfg))),
         "démo": b(demo_snap()) + b(to_second(tight(demo_team(cfg)))) if demo else 0}
    w["squelette et réglages"] = b(build(demo=demo, cfg=cfg)) - sum(w.values())
    return w


if __name__ == "__main__":
    html = build()
    os.makedirs(p("dist"), exist_ok=True)
    Path(p("dist", "office.html")).write_text(html)
    print("dist/office.html", len(html.encode()), f"octets (limite Kronn : {KRONN_LIMIT})")
