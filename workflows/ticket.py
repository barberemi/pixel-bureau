"""Créer un ticket Jira depuis la page (#77) : aperçu pour la validation, champs de création, résultat pour la page.

  python3 -c <ce script> apercu <brouillon JSON> <type> <points> <composant> <composant 2> <sprint> <parent>
  python3 -c <ce script> champs <brouillon JSON> <type> <points> <composant> <composant 2> <sprint> <parent> <sprints JSON>
  python3 -c <ce script> resultat <clé créée> <brouillon JSON> <type> <points> <composant> <composant 2> <sprint>

Brouillon = la sortie de l'étape rediger, {summary, description} (description en wiki Jira, REST v2).
apercu : le ticket tel qu'il sera créé, en texte lisible (wiki simplifié), pour le message de la gate.
champs : {"body": corps du POST /rest/api/2/issue, "board_sp": points du champ du board}, lu en JSON par l'étape
CollectApiData (typé : les points restent un nombre, le sprint un id). Les points vont dans le champ de création
(jira.create.points_field, sinon le champ du board) ; l'étape suivante les recopie dans le champ du board s'il diffère,
sauf jira.create.board_copy à false.
sprint : « next » = le premier sprint futur du board (liste lue par l'étape sprints), sinon le backlog.
resultat : {key, url, title, meta} sur stdout, relu par les relevés office et live pour la fiche de l'agent (run.res).
Réglage jira.create (config ou pack) : types, type, components, component_required, points_field, board_copy, template,
templates (le modèle par type : {"Story": "DM-7951", "Bug": "DM-7981"}, la clé d'un ticket Jira, un texte ou un fichier),
link_type, language, title_language, historique, labels (posés sur chaque ticket créé), mots_vides (mots de la maison
ignorés par la recherche des doublons).

La salle de rédaction (2e étage) : une intention peut donner plusieurs tickets, sur un ou plusieurs projets. Le modèle
ticket enchaîne des postes, un sous-workflow chacun (ticket_recherche, ticket_redaction, ticket_critique), puis un
sous-workflow par ticket (ticket_un, foreach) une fois la liste validée au tampon (la gate est dans le parent : Kronn
refuse une gate dans un sous-workflow) : sa création. Le dossier du run
(~/.cache/pixel-bureau/ticket/<run>/) garde la demande, les rapports, les versions et les tickets créés.

  python3 -c <ce script> dossier <run> <intention> <type> <points> <composant> <composant 2> <sprint> <parent> [<discussion>]
                                             discussion : une discussion Kronn (id ou lien), figée au dossier (discussion.json)
                                             pour la recherche ; illisible ou vide : le run s'arrête là
  python3 -c <ce script> modele_cle <run>     l'adresse Jira du ticket modèle du type demandé (/myself sans ticket modèle)
  python3 -c <ce script> modele_jira <run> <réponse JSON>   sa description gardée au dossier (modele.json) pour les postes
  python3 -c <ce script> parent_cle <run>     l'adresse Jira du parent (son ticket, ou /myself sans parent), lue par l'étape suivante
  python3 -c <ce script> parent_check <run> <réponse JSON>   le parent est une épic ; une Story ou une Tâche donnée en parent
                                             passe sous son épic (Jira refuse une Story pour parent), sinon le run s'arrête là
  python3 -c <ce script> poste <recherche|redaction|critique> <run>      consigne du poste (stdout = son prompt)
  python3 -c <ce script> rapport <recherche|redaction|critique> <run>     sortie de l'agent (stdin) rangée au dossier
  python3 -c <ce script> aiguillage <run>     critique « à retoucher » et moins de 3 tours : code 3 (retour à la
                                             rédaction) ; sinon .kronn/tickets.json, un élément par ticket (foreach)
  python3 -c <ce script> apercus <run>         les tickets tels qu'ils seront créés, pour ta validation (gate du parent)
  python3 -c <ce script> lot <champs|resultat|liens> [<sprints JSON> | <clé créée>]   un ticket (.kronn/current_task.json) ;
                                             liens : un corps par lien (« Blocks ») avec les tickets déjà créés du run
  python3 -c <ce script> bilan <run>          {key, url, title, meta} des tickets créés, pour la page (run.res) ; relance
                                             le cron redaction_bilan (page « Rédaction · bilan » à jour tout de suite)

Historique (page « Rédaction · bilan », jamais vidé) : ~/.local/share/pixel-bureau/historique/ticket/<run>.json (réglage
jira.create.historique), réécrit par dossier, parent_check, rapport, poste (tes retours), aiguillage et lot resultat. Le dossier
du run ne garde que la dernière version des tickets et la dernière critique ; l'historique garde chaque version, chaque
critique, tes retours datés et les tickets créés. Jamais au prix de l'étape : une erreur va sur stderr.
"""
import datetime, glob, json, os, re, sys, unicodedata
from _lib import CFG, get, read_json, readable, refresh, write_json
from _gate import carte
from _memoire import MEM_TITRE, memoire_texte

SPRINTS = {"backlog": "Backlog", "next": "Sprint suivant"}


def draft(raw):
    try:
        d = json.loads(raw or "{}")
    except ValueError:
        d = {}
    if isinstance(d, dict) and "summary" not in d and isinstance(d.get("data"), dict):
        d = d["data"]
    return d if isinstance(d, dict) else {}


def number(points):
    f = float(str(points).strip().replace(",", "."))
    return int(f) if f.is_integer() else f


def components(c1, c2):
    return list(dict.fromkeys(c for c in (c1.strip(), c2.strip()) if c))


def meta(type_, points, comps, sprint, parent=""):
    bits = [type_, f"{number(points):g} pts", ", ".join(comps) or "sans composant", SPRINTS.get(sprint, sprint or "Backlog")]
    return " · ".join(bits + ([f"parent {parent}"] if parent else []))


def apercu(raw, type_, points, c1, c2, sprint, parent):
    d = draft(raw)
    print("🎫 " + (d.get("summary") or "(sans titre)").strip())
    print(meta(type_, points, components(c1, c2), sprint, parent.strip()))
    print()
    print(readable(d.get("description") or ""))


def labels():
    """Labels posés sur chaque ticket créé (jira.create.labels de l'équipe : repérer les tickets rédigés par le Bureau),
    sans espace (Jira refuse un label qui en a)."""
    ls = ((CFG.get("jira") or {}).get("create") or {}).get("labels") or []
    return list(dict.fromkeys(str(x).strip().replace(" ", "_") for x in ([ls] if isinstance(ls, str) else ls) if str(x).strip()))


def board_field():
    return ((CFG.get("jira") or {}).get("points_fields") or [""])[0]


def create_field():
    return ((CFG.get("jira") or {}).get("create") or {}).get("points_field") or board_field()


def next_sprint(raw):
    try:
        d = json.loads(raw or "{}")
    except ValueError:
        return None
    if isinstance(d, dict) and "values" not in d and isinstance(d.get("data"), dict):
        d = d["data"]
    vals = [s for s in (d.get("values") if isinstance(d, dict) else None) or [] if s.get("state") == "future"]
    vals.sort(key=lambda s: (s.get("startDate") or "9999", s.get("id") or 0))
    return vals[0]["id"] if vals else None


def champs(raw, type_, points, c1, c2, sprint, parent, sprints):
    j = CFG.get("jira") or {}
    d = draft(raw)
    sp = number(points)
    f = {"project": {"key": j.get("project") or ""}, "issuetype": {"name": type_.strip()},
         "summary": (d.get("summary") or "").strip()[:250], "description": d.get("description") or ""}
    comps = components(c1, c2)
    if comps:
        f["components"] = [{"name": c} for c in comps]
    if parent.strip():
        f["parent"] = {"key": parent.strip()}
    if labels():
        f["labels"] = labels()
    if create_field():
        f[create_field()] = sp
    sid = next_sprint(sprints) if sprint == "next" else None
    if sid is not None and j.get("sprint_field"):
        f[j["sprint_field"]] = sid
    print(json.dumps({"body": {"fields": f}, "board_sp": sp}, ensure_ascii=False))


def resultat(key, raw, type_, points, c1, c2, sprint):
    key = key.strip()
    site = ((CFG.get("jira") or {}).get("site") or "").rstrip("/")
    d = draft(raw)
    print(json.dumps({"key": key, "url": f"{site}/browse/{key}" if site and key else "", "title": (d.get("summary") or "")[:160],
                      "meta": meta(type_, points, components(c1, c2), sprint)}, ensure_ascii=False))


# ---------- la salle de rédaction : les postes et les tickets d'une intention ----------
HOME = os.path.expanduser("~/.cache/pixel-bureau/ticket")
TOURS = 3  # rédaction et critique : trois tours au plus
MAX_TICKETS = 8  # par intention ; au-delà, les livrables mis de côté (hors_liste) sont montrés au tampon, jamais perdus
POSTES = {
    "recherche": ("📚 Recherche", "Cherche dans les dépôts des composants ce qui sert à rédiger : les fichiers, fonctions et tests "
                  "concernés, les tickets ou PR proches, ce qui existe déjà. Ne t'arrête pas aux composants donnés : cherche "
                  "aussi, parmi les dépôts de l'équipe, ceux qui appellent ou consomment ce qui change (un client de l'API, "
                  "une page, un sitemap, un script) ou que l'intention décrit sans les nommer, et dis ce qu'ils font aujourd'hui. "
                  "Couvre chaque livrable de l'intention, pas seulement le premier. Lis 5 à 10 fichiers par dépôt touché "
                  "(grep ou lecture directe) dans le clone local de chaque dépôt, cherché dans les dossiers de travail habituels (~/Sites, "
                  "~/Projects, ~/code ; vérifie le remote avec `git -C <chemin> remote -v`). Tu as Jira (MCP Atlassian), EN LECTURE "
                  "SEULE : lis les tickets que l'intention cite (description, commentaires, sous-tâches, tickets liés), l'épic "
                  "parent et ses tickets, et cherche en JQL ce qui existe déjà ; ne crée, ne modifie, ne commente, ne déplace "
                  "aucun ticket (les tickets sont créés après le tampon, jamais par toi). Une intention qui n'est qu'une clé de "
                  "ticket : c'est ce ticket qu'il faut découper, rapporte ce qu'il demande et ce qu'il contient déjà. Dans un ticket cité, suis ses liens (tickets et idées produit qu'il cite, épic) et reporte dans le rapport, sous « Ticket source », telles qu'il les donne : ses questions ouvertes et décisions en attente (avec qui doit trancher), ses dépendances hors équipe, et les dépôts et chemins qu'il nomme. Ils priment sur ce que tu déduis du code : un ticket qui oppose un ancien et un nouveau système dit lequel est où, ne les confonds pas (vérifie dans le dépôt qu'il nomme). "
                  "Rends UNIQUEMENT le rapport, sans raconter tes recherches : un rapport court en "
                  "Markdown : une ligne `Composants : <liste>` (ceux que l'intention touche vraiment, parmi la liste "
                  "donnée), puis les pistes, une puce chacune, avec le fichier ; pour chaque livrable, de quoi écrire « Comment faire » "
                  "(l'approche qui suit le code existant, les fichiers et services à toucher, les pièges vus) et « Comment "
                  "tester » (les tests voisins à compléter, la page ou la commande pour vérifier). N'invente rien ; rien trouvé : dis-le."),
    "redaction": ("✍ Rédaction", "Rédige le ou les tickets. Une intention qui touche plusieurs projets ou plusieurs livrables "
                  "indépendants se DÉCOUPE en plusieurs tickets (un par projet ou par livrable) ; sinon, un seul ticket. "
                  f"{MAX_TICKETS} tickets au plus : une intention qui en demande davantage, rédige les {MAX_TICKETS} premiers "
                  "livrables (dans son ordre) et donne le titre de chacun des autres dans hors_liste : ils iront dans une "
                  "autre intention. Pour chacun : summary (le titre seul, court et impératif, sans clé ni type), description en WIKI MARKUP "
                  "Jira (REST v2 : h2., {panel:…}…{panel}, * puces, {code}…{code}, jamais de Markdown), au modèle de "
                  "ticket de l'équipe s'il est donné (il est recopié plus haut en entier : suis-le à la lettre, titre "
                  "compris), sinon trois sections h2. Contexte, h2. À faire, h2. Comment tester. Les parties que le modèle "
                  "laisse d'habitude au dev (« Comment faire », « Comment tester », « rempli au framing ») : remplis-les "
                  "aussi, à partir du rapport de la recherche (approche, fichiers et services touchés, points d'attention ; "
                  "tests à ajouter, vérification en recette), comme une proposition que le framing valide ; ce que le code ne "
                  "dit pas (environnement de recette, comptes de test) : « à compléter », jamais inventé ; composant (un de la liste) ; "
                  "points (l'estimation en story points, suite de Fibonacci ; un seul ticket : les points de la demande ; "
                  "plusieurs : répartis-les) ; bloque_par (plusieurs tickets seulement : les numéros, à partir de 1, des "
                  "tickets à livrer AVANT celui-ci, parce qu'il en consomme le résultat ; [] s'il peut partir seul ; jamais "
                  "de boucle). Corrige les notes bloquantes de la critique ; ses conseils, suis-les s'ils sont justes. Pour chaque note "
                  "de la critique, dis en une ligne dans reponses ce que tu as fait, ou pourquoi tu ne la suis pas (preuve à "
                  "l'appui) : elle les relira. Des tickets Jira ouverts proches de l'intention sont listés plus haut : ne "
                  "rédige pas un ticket qui existe déjà ; un ticket proche, cite-le dans la description (« voir EW-… »). Les questions ouvertes et décisions en attente du ticket source (rapport de la recherche) vont dans les questions ouvertes des tickets qu'elles touchent, avec qui doit trancher : jamais « aucune » quand il en reste ; ses dépôts et chemins priment sur ceux que tu déduirais. "
                  "Pas de tiret cadratin ; n'invente ni lien, ni chiffre, ni personne. Ne crée RIEN dans Jira. Rends "
                  "UNIQUEMENT un objet JSON : "
                  '{"tickets": [{"summary": "…", "description": "…", "composant": "…", "points": 3, "bloque_par": []}], '
                  '"hors_liste": [], "reponses": ["ticket 1 : …"]}.'),
    "critique": ("🧐 Critique", "Relis les tickets proposés comme le ferait un relecteur exigeant : chacun se comprend seul, "
                 "se teste, a le bon composant et des points crédibles ; le découpage est juste (ni trop, ni trop peu ; "
                 f"{MAX_TICKETS} tickets au plus, les livrables mis de côté pour une autre intention ne sont pas un défaut) ; "
                 "le modèle de ticket de l'équipe est suivi (sections, panneaux, titre) ; « Comment faire » et « Comment "
                 "tester » sont remplis et s'appuient sur le code (les fichiers cités existent, l'approche suit l'existant) ; les dépendances (bloque_par) sont "
                 "dans le bon sens (un ticket est bloqué par celui dont il consomme le résultat) et sans boucle ; "
                 "rien d'inventé, rien de flou ; aucun ticket ne refait un ticket Jira ouvert listé plus haut. Tu as Jira (MCP Atlassian), EN LECTURE SEULE : relis le ticket source que cite l'intention (et ce qu'il cite) et vérifie que les tickets en respectent les dépôts, chemins et systèmes (un ticket mis dans le dépôt ou le système que le ticket source dit d'abandonner : composant faux, bloquant) et reprennent ses questions ouvertes (une décision en attente absente ou remplacée par « aucune » : bloquant). Ne crée, ne modifie, ne commente, ne déplace aucun ticket. Chaque note "
                 "a une gravité : « bloquant » pour un défaut qui empêche de créer le ticket tel quel (cadrage faux, ticket "
                 "qu'on ne peut pas tester, composant faux, doublon d'un ticket ouvert, modèle de l'équipe pas suivi, "
                 "dépendance à l'envers, chose inventée) ; « conseil » pour le reste (formulation, détail, préférence) : il "
                 "est montré au boss, sans renvoyer à la rédaction. Avant d'écrire qu'une chose manque, n'existe pas ou n'est "
                 "appuyée par rien, vérifie-le dans le code (Grep, Glob, Read) ou dans Jira. Tes relectures précédentes et les réponses "
                 "de la rédaction sont plus haut : ne rouvre pas un point traité, ni un point que la rédaction refuse avec une "
                 "raison valable ; ne contredis ni une de tes notes d'avant, ni un retour du boss (ils sont tranchés). Rends "
                 "UNIQUEMENT un objet JSON : "
                 '{"verdict": "ok" | "a_retoucher", "notes": [{"ticket": <numéro à partir de 1, ou 0 pour le découpage>, '
                 '"gravite": "bloquant" | "conseil", "note": "…"}], "ecarts": [{"ticket": <numéro>, "source": "<clé Jira ou '
                 'document>", "ecart": "…"}]}. « a_retoucher » seulement s\'il reste au moins une '
                 "note bloquante, qui dit quoi changer. « ecarts » (facultatif) : ce qu'un ticket, une épic ou un document "
                 "Jira prévoit autrement que les tickets ; jamais bloquant, montré à part au boss pour qu'il tranche."),
}


def ddir(run):
    d = os.path.join(HOME, re.sub(r"[^\w-]", "", run or "x"))
    os.makedirs(d, exist_ok=True)
    return d


def dget(run, name, default=None):
    try:
        return read_json(os.path.join(ddir(run), name))
    except (OSError, ValueError):
        return default


def dput(run, name, obj):
    write_json(os.path.join(ddir(run), name), obj)


# ---------- historique : la page « Rédaction · bilan » ----------
def historique():
    return os.path.expanduser(((CFG.get("jira") or {}).get("create") or {}).get("historique") or "~/.local/share/pixel-bureau/historique/ticket")


def iso_now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")


def archive(run, **ajout):
    """L'intention du run réécrite dans l'historique : la demande (dossier), le rapport de la recherche, puis ce que donne
    l'étape (ajout : version, critique, retour ou ticket créé, ajoutés à leur liste ; la même version n'est gardée qu'une
    fois). Durées, jetons et passages au tampon : le cron de la page les lit dans l'API Kronn."""
    try:
        path = os.path.join(historique(), re.sub(r"[^\w-]", "", run or "x") + ".json")
        try:
            rec = read_json(path)
            rec = rec if isinstance(rec, dict) else {}
        except (OSError, ValueError):
            rec = {}
        d = dget(run, "demande.json") or {}
        rec.setdefault("at", iso_now())
        rec.update({"v": 1, "run": run, "vu": iso_now(), **{k: d[k] for k in ("intention", "type", "points", "composants", "sprint", "parent",
                                                                              "parent_de", "tour", "discussion", "relance_registre") if k in d}})
        rec["essai"] = bool(re.match(r"\s*\[\s*essai", str(d.get("intention") or ""), re.I))
        dj = dget(run, "doublons.json")
        if dj:
            rec["doublons"] = [{k: x.get(k) for k in ("key", "summary", "status")} for x in dj]
        r = dget(run, "recherche.json")
        if r:
            rec["recherche"] = {"composants": r.get("composants") or [], "texte": str(r.get("texte") or "")[:4000]}
            reg = [x for x in r.get("registre") or [] if x["id"][0] in "DQ"]
            t = dget(run, "tickets.json") or {}
            if reg and "non_places" in t:
                rec["registre"] = {"total": len(reg), "places": len(reg) - len(t["non_places"])}
        for liste, item in ajout.items():
            l = rec.setdefault(liste, [])
            if liste in ("versions", "critiques"):
                l[:] = [x for x in l if x.get("v") != item.get("v")]
            l.append({"at": iso_now(), **item})
            del l[:-12]
        os.makedirs(historique(), exist_ok=True)
        write_json(path, rec)
    except Exception as e:  # noqa: BLE001  l'historique ne fait jamais tomber une étape
        print(f"ticket : historique non écrit ({str(e)[:160]})", file=sys.stderr)


def options():
    """Composants proposés (jira.create.components) : les dépôts de l'équipe."""
    c = (CFG.get("jira") or {}).get("create") or {}
    return [str(x.get("name") if isinstance(x, dict) else x) for x in c.get("components") or []]


TEMPLATE_MAX = 8000


JIRA_KEY = r"[A-Z][A-Z0-9_]*-\d+"


def reglage_modele(type_):
    """Le réglage du modèle pour ce type : jira.create.templates[type] (sans tenir compte de la casse), sinon
    jira.create.template."""
    c = (CFG.get("jira") or {}).get("create") or {}
    par_type = {str(k).strip().lower(): v for k, v in (c.get("templates") or {}).items()}
    return str(par_type.get(str(type_ or "").strip().lower()) or c.get("template") or "").strip()


def modele(run=None):
    """Le modèle de ticket de l'équipe, pour le type de la demande (reglage_modele). La clé d'un ticket Jira (DM-7951) : sa
    description, lue par l'étape modele_jira et gardée au dossier (modele.json). « <chemin> du dépôt <dépôt> » ou
    « <dépôt>:<chemin> » : le fichier, lu dans la copie locale du dépôt (le projet Kronn du même nom, sinon le dossier des
    clones impl.clones, ~/Sites par défaut) et recopié dans la consigne : l'agent n'a plus à le chercher (run ed873fc9 : pas
    trouvé, structure par défaut). Un texte libre, ou un fichier introuvable : le réglage tel quel (une ligne sur stderr
    pour le fichier). Le ticket modèle pas lu : jira.create.template."""
    d = dget(run, "demande.json") or {} if run else {}
    t = reglage_modele(d.get("type"))
    if re.fullmatch(JIRA_KEY, t):
        m = dget(run, "modele.json") or {} if run else {}
        if m.get("cle") == t and m.get("texte"):
            return (f"(le ticket modèle {t} « {m.get('summary') or ''} », pour un ticket de type {d.get('type')} ; ses textes en "
                    "italique disent quoi écrire : remplace-les par le contenu, ne les recopie pas ; une partie dite "
                    "optionnelle qui ne sert pas, supprime-la ; les parties « rempli par le dev » aussi, voir ta mission)\n\n" + m["texte"][:TEMPLATE_MAX])
        # ticket modèle pas lu dans Jira : le modèle commun de l'équipe, s'il n'est pas lui-même un ticket
        t = str(((CFG.get("jira") or {}).get("create") or {}).get("template") or "").strip()
        if re.fullmatch(JIRA_KEY, t):
            return ""
    m = re.fullmatch(r"(\S+\.\w+)\s+du dépôt\s+(\S+)", t) or re.fullmatch(r"([\w.-]+):(\S+\.\w+)", t)
    if not m:
        return t
    path, repo = (m.group(1), m.group(2)) if " " in t else (m.group(2), m.group(1))
    name = repo.split("/")[-1]
    roots = []
    try:
        roots += [p.get("path") for p in get("/projects", timeout=10) or [] if p.get("name") == name and p.get("path")]
    except Exception:  # noqa: BLE001  Kronn injoignable : le dossier des clones
        pass
    roots.append(os.path.join(os.path.expanduser((CFG.get("impl") or {}).get("clones") or "~/Sites"), name))
    for root in roots:
        f = os.path.join(root, path)
        if os.path.isfile(f):
            with open(f, encoding="utf-8") as fh:
                return f"(fichier {path} du dépôt {name})\n\n" + fh.read()[:TEMPLATE_MAX]
    print(f"ticket : modèle {path} introuvable dans {', '.join(roots)}", file=sys.stderr)
    return t


def langue():
    """Langue des tickets (réglage jira.create.language de l'équipe), le français par défaut."""
    return str(((CFG.get("jira") or {}).get("create") or {}).get("language") or "français")


def langue_titre():
    """Langue du titre (jira.create.title_language), sinon celle des tickets : le modèle d'une équipe peut vouloir des
    titres en anglais et des descriptions en français. Sans ce réglage, la rédaction et la critique se contredisent
    d'un tour à l'autre (consigne contre modèle de ticket)."""
    return str(((CFG.get("jira") or {}).get("create") or {}).get("title_language") or langue())


def sans_narration(text):
    """Le rapport de la recherche à partir de sa dernière ligne « Composants : » : l'agent raconte parfois ses recherches
    avant, ou laisse un premier jet en plan avant le vrai rapport (run ccce9f54)."""
    m = list(re.finditer(r"^[ \t*_#-]*Composants\s*\**\s*:", text, re.M | re.I))
    return text[m[-1].start():].strip() if m else text


DISC_ID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", re.I)
DISC_MAX = 60000  # octets de la discussion dans la consigne de la recherche : sortie d'une étape Exec sous 100 Ko
DECISIONS_MAX = 15000  # octets des messages du boss de la discussion, pour la rédaction et la critique
BROUILLON_MIN = 800  # caractères : le dernier message de l'agent sert de brouillon s'il décrit quelque chose (pas un « noté »)
RAPPORT_MAX = 12000  # caractères du rapport de la recherche gardés pour la rédaction et la critique (6 000 coupaient
# « Comment faire », « Comment tester » et la partie Discussion d'une recherche sur deux dépôts, run ccce9f54)


def discussion(ref):
    """La discussion Kronn citée au lancement (son id ou son lien), lue par l'API et figée : les messages de l'humain et
    des agents, sans les traces d'outils (role System). Introuvable : le run s'arrête là, avant la rédaction."""
    m = DISC_ID.search(ref or "")
    if not m:
        return None
    try:
        x = get(f"/discussions/{m.group(0).lower()}")
    except Exception as e:
        sys.exit(f"Discussion Kronn {m.group(0)} illisible ({str(e)[:120] or type(e).__name__}) : vérifie son identifiant.")
    x = x if isinstance(x, dict) else {}
    msgs = [{"qui": "agent" if r.get("role") == "Agent" else "boss", "nom": str(r.get("author_pseudo") or r.get("agent_type") or ""),
             "at": str(r.get("timestamp") or "")[:16].replace("T", " "), "texte": str(r.get("content") or "").strip()}
            for r in x.get("messages") or [] if r.get("role") in ("User", "Agent") and str(r.get("content") or "").strip()]
    if not msgs:
        sys.exit(f"Discussion Kronn {m.group(0)} vide ou introuvable : vérifie son identifiant.")
    return {"id": x.get("id") or m.group(0).lower(), "titre": str(x.get("title") or ""), "messages": msgs}


def discussion_texte(disc, maxi=DISC_MAX, boss=False, sauf=""):
    """La discussion pour la consigne : en entier quand elle tient dans maxi, sinon le premier message (le sujet) et
    les plus récents (les décisions), avec le nombre de messages du milieu laissés de côté. boss : ses messages seuls."""
    # les titres des messages descendent sous ceux de la consigne : un « ## Ticket 1 » n'y ouvre pas une section
    blocs = [f"### {'🤖 Agent' if x['qui'] == 'agent' else '👤 Boss'}{' (' + x['nom'] + ')' if x['nom'] else ''} · {x['at']}\n"
             + re.sub(r"^#{1,3} ", "#### ", x["texte"], flags=re.M) for x in disc["messages"]
             if (not boss or x["qui"] == "boss") and not (sauf and x["texte"] == sauf)]
    taille = lambda l: sum(len(b.encode()) + 2 for b in l)
    if taille(blocs) <= maxi:
        return "\n\n".join(blocs)
    garde = []
    for b in reversed(blocs[1:]):
        if taille([blocs[0], *garde, b]) > maxi:
            break
        garde.insert(0, b)
    saut = len(blocs) - 1 - len(garde)
    return "\n\n".join([blocs[0][:maxi // 2], f"[… {saut} message(s) du milieu laissés de côté : la discussion dépasse {maxi // 1000} Ko …]", *garde])


def brouillon(disc):
    """(texte du boss, récap de l'agent) : son plus long message et le dernier de l'agent, chacun s'il fait BROUILLON_MIN
    caractères ou plus. Run 400a0472 : le récap seul résumait le texte du boss et perdait MainMenu, chore(Wording), le cron."""
    ms = (disc or {}).get("messages") or []
    b = max((x["texte"] for x in ms if x["qui"] == "boss"), key=len, default="")
    a = [x["texte"] for x in ms if x["qui"] == "agent"]
    return (b if len(b) >= BROUILLON_MIN else ""), (a[-1] if a and len(a[-1]) >= BROUILLON_MIN else "")


# les noms précis d'un texte : entre backticks, en CamelCase (MainMenu), un chemin (src/a.php), un préfixe de commit (chore(Wording))
IDENT = re.compile(r"`([^`\n]{3,80})`|\b([A-Z][a-z0-9]+(?:[A-Z][a-z0-9]+)+)\b|(?<![\w/.])([\w.-]*[A-Za-z][\w.-]*/[\w./-]*\w)|\b([a-z]\w*\([\w ]+\))")
ident_norm = lambda s: re.sub(r"[\s{}`*]", "", s).lower()  # noqa: E731 (accolades du wiki Jira, backticks et gras du Markdown)


def absents(disc, tickets):
    """Les noms précis du texte du boss et du récap de l'agent qu'aucun ticket ne reprend (sans IA), 15 au plus."""
    b, a = brouillon(disc)
    src = "\n".join([x["texte"] for x in (disc or {}).get("messages") or [] if x["qui"] == "boss"] + [a])
    dans = ident_norm(" ".join(str(t.get("summary") or "") + " " + str(t.get("description") or "") for t in tickets))
    noms = dict.fromkeys(next(g for g in m.groups() if g).strip() for m in IDENT.finditer(src))
    # un chemin : ASCII, avec un point, un tiret, un souligné ou deux « / » (pas « ticket/mois » ni « ajoutées/supprimées »)
    chemin = lambda n: "/" not in n or (n.isascii() and (re.search(r"[._-]", n) or n.count("/") >= 2))  # noqa: E731
    return [n for n in noms if len(n) >= 4 and chemin(n) and ident_norm(n) not in dans][:15]


REG_LIGNE = re.compile(r"^[\s>*•-]*\**\s*([DXQ])\s*(\d{1,2})\s*\**\s*[:·.)-]\s*\**\s*(.+)$", re.M)


def registre(texte):
    """Le registre de l'investigation dans le rapport de la recherche : D (décision), X (piste écartée), Q (question ouverte),
    une ligne chacun ; la rédaction doit placer chaque D et Q (aiguillage : un tour de plus sinon)."""
    vus, out = set(), []
    for m in REG_LIGNE.finditer(texte or ""):
        i = m.group(1) + m.group(2)
        if i not in vus:
            vus.add(i)
            out.append({"id": i, "texte": m.group(3).strip()[:300]})
    return out[:40]


LECONS_MAX = 4000  # caractères des corrections passées du boss dans les consignes


def lecons(run):
    """Les « Changements » du boss aux tampons des autres intentions, les plus récents d'abord : ce qu'il a déjà dû corriger,
    pour que la rédaction ne refasse pas l'erreur et que la critique la guette (0 token, lus dans l'historique)."""
    out = []
    for f in glob.glob(os.path.join(historique(), "*.json")):
        try:
            h = read_json(f)
        except (OSError, ValueError):
            continue
        if not isinstance(h, dict) or h.get("run") == run:
            continue
        out += [(str(r.get("at") or ""), " ".join(str(r.get("texte") or "").split())) for r in h.get("retours") or [] if str(r.get("texte") or "").strip()]
    garde, n = [], 0
    for _, t in sorted(out, reverse=True):
        if t in garde or n + len(t) > LECONS_MAX:
            continue
        garde.append(t)
        n += len(t)
    return garde


def dossier(run, intention, type_, points, c1, c2, sprint, parent, disc=""):
    d = {"intention": intention.strip(), "type": type_.strip(), "points": points.strip(), "composants": components(c1, c2),
         "sprint": sprint.strip() or "backlog", "parent": parent.strip(), "tour": 1}
    x = discussion(disc)
    if x:
        dput(run, "discussion.json", x)
        d["discussion"] = {"id": x["id"], "titre": x["titre"], "messages": len(x["messages"])}
    dput(run, "demande.json", d)
    archive(run)
    print(f"🎫 {d['intention'][:300]}\n{meta(d['type'], d['points'] or 0, d['composants'], d['sprint'], d['parent'])}"
          + (f"\n💬 Discussion « {x['titre'][:80]} » : {len(x['messages'])} messages, figés pour la recherche" if x else ""))


def parent_cle(run):
    """L'adresse Jira à lire pour vérifier le parent : son ticket, ou /myself sans parent (rien à vérifier, appel sans effet)."""
    p = str((dget(run, "demande.json") or {}).get("parent") or "").strip()
    print(f"/rest/api/2/issue/{p}" if re.fullmatch(r"[A-Z][A-Z0-9_]*-\d+", p) else "/rest/api/2/myself", end="")


def modele_cle(run):
    """L'adresse Jira du ticket modèle pour le type de la demande, ou /myself quand le modèle n'est pas un ticket Jira
    (appel sans effet, comme parent_cle)."""
    t = reglage_modele((dget(run, "demande.json") or {}).get("type"))
    print(f"/rest/api/2/issue/{t}" if re.fullmatch(JIRA_KEY, t) else "/rest/api/2/myself", end="")


def modele_jira(run, raw):
    """La description du ticket modèle (wiki Jira, REST v2, le format des tickets créés) gardée au dossier pour la
    rédaction et la critique. Illisible : la structure par défaut, sans arrêter le run (une ligne sur stderr)."""
    d = dget(run, "demande.json") or {}
    t = reglage_modele(d.get("type"))
    if not re.fullmatch(JIRA_KEY, t):
        print("Modèle : " + ("celui du réglage (pas un ticket Jira)." if t else "aucun, structure par défaut."))
        return
    try:
        o = json.loads(raw or "{}")
    except ValueError:
        o = {}
    if isinstance(o, dict) and "fields" not in o and isinstance(o.get("data"), dict):
        o = o["data"]
    f = (o.get("fields") if isinstance(o, dict) else None) or {}
    texte = f.get("description") if isinstance(f.get("description"), str) else ""
    if not texte.strip():
        print(f"ticket : modèle {t} illisible dans Jira (clé fausse, ticket hors de portée ou sans description)", file=sys.stderr)
        print(f"Modèle {t} pas lu dans Jira : le modèle commun de l'équipe (jira.create.template), sinon la structure par défaut.")
        return
    dput(run, "modele.json", {"cle": t, "summary": str(f.get("summary") or "")[:200], "texte": texte})
    print(f"Modèle {t} « {f.get('summary') or ''} » pour le type {d.get('type')} ({len(texte)} caractères).")


def parent_check(run, raw):
    """Jira n'accepte qu'une épic pour parent d'une Story, d'une Tâche ou d'un Bug (« Veuillez sélectionner un ticket parent
    valide », à la création, après toute la rédaction : run ed873fc9). Vérifié dès le dossier : une épic passe ; un ticket
    qui a une épic la donne à sa place (noté parent_de, montré au tampon) ; sinon le run s'arrête, avec la raison."""
    d = dget(run, "demande.json") or {}
    p = str(d.get("parent") or "").strip()
    if not p:
        print("Sans parent.")
        return
    try:
        o = json.loads(raw or "{}")
    except ValueError:
        o = {}
    if isinstance(o, dict) and "fields" not in o and isinstance(o.get("data"), dict):
        o = o["data"]
    f = (o.get("fields") if isinstance(o, dict) else None) or {}
    it = f.get("issuetype") or {}
    if not it:
        sys.exit(f"Parent {p} introuvable dans Jira (clé fausse, ou ticket hors de portée) : relance avec la clé de l'épic.")
    if it.get("hierarchyLevel") == 1:
        print(f"Parent {p} : l'épic « {f.get('summary') or ''} ».")
        return
    up = f.get("parent") or {}
    if up.get("key") and (((up.get("fields") or {}).get("issuetype") or {}).get("hierarchyLevel")) == 1:
        d["parent"], d["parent_de"] = up["key"], p
        dput(run, "demande.json", d)
        archive(run)
        print(f"Parent {p} : {it.get('name') or 'pas une épic'}. Jira n'accepte qu'une épic : les tickets iront sous son épic "
              f"{up['key']} « {(up.get('fields') or {}).get('summary') or ''} ».")
        return
    sys.exit(f"Parent {p} : {it.get('name') or 'pas une épic'}, sans épic au-dessus. Jira n'accepte qu'une épic pour parent : "
             "relance sans parent, ou avec la clé d'une épic.")


# ---------- doublons : les tickets Jira ouverts proches de l'intention, avant la rédaction ----------
MOTS_VIDES = set("""avec dans pour sans sous vers chez entre depuis pendant aussi plus moins tres tout tous toute toutes cette ceci cela
celle celui ceux elles nous vous leur leurs autre autres faire fait faut doit peut etre sont avoir comme mais donc alors ainsi encore
quand quoi dont elle ticket tickets volet ajouter mettre utiliser plutot afin chaque meme deja apres avant without from with into that
this these those then than when what which where there their about would should could have been were will just only also into over
under make need needs used using want""".split())
DOUBLONS_MAX = 8


def plat(texte):
    """Minuscules sans accents : « Préfixe » et « prefixe » se rejoignent."""
    return "".join(ch for ch in unicodedata.normalize("NFD", str(texte or "").lower()) if unicodedata.category(ch) != "Mn")


def mots_maison():
    """Les mots de la maison, dans presque tous les titres : les morceaux des noms de composants (« front » de front_api,
    gardé entier) et du site Jira, et jira.create.mots_vides de l'équipe."""
    c = (CFG.get("jira") or {}).get("create") or {}
    vus = {}
    for o in options():  # un morceau commun à deux composants au moins (« front »), pas un nom à lui (« apollo »)
        for x in set(re.split(r"[_\W]+", plat(o))):
            vus[x] = vus.get(x, 0) + 1
    bouts = [x for x, k in vus.items() if k >= 2]
    bouts += re.split(r"\W+", plat(re.sub(r"^https?://", "", str((CFG.get("jira") or {}).get("site") or ""))))
    return {x for x in bouts + [plat(m) for m in c.get("mots_vides") or []] if x}


def mots(texte, n=None):
    """Les mots qui portent le sens d'un texte (5 lettres au moins, ni mot vide, ni mot de la maison, ni nombre), du plus
    fréquent au plus long."""
    vus, vides = {}, MOTS_VIDES | mots_maison()
    for w in re.findall(r"[a-z][a-z0-9_]{4,}", plat(texte)):
        if w not in vides:
            vus[w] = vus.get(w, 0) + 1
    return sorted(vus, key=lambda w: (-vus[w], -len(w)))[:n]


def racine(w):
    """Les 6 premières lettres d'un mot : « contrat » et « contract », « préfixe » et « prefixes » se retrouvent."""
    return w if "_" in w or len(w) <= 6 else w[:6]


def doublons_jql(run):
    """Le JQL des tickets ouverts du projet dont le titre partage un mot fort de l'intention, par sa racine (« contra* » :
    une intention en français trouve un titre en anglais ; OU : le plein texte de Jira veut tous les mots), lu par
    l'étape suivante ; le tri par proximité se fait ensuite (doublons). Sans mot : aucun résultat (created > now())."""
    d = dget(run, "demande.json") or {}
    proj = str((CFG.get("jira") or {}).get("project") or "").strip()
    ws = list(dict.fromkeys(w if racine(w) == w else racine(w) + "*" for w in mots(d.get("intention"), 8)))
    base = (f"project = {proj} AND " if re.fullmatch(r"[A-Z][A-Z0-9_]*", proj) else "") + "statusCategory != Done"
    print(base + (" AND (" + " OR ".join(f'summary ~ "{w}"' for w in ws) + ") ORDER BY updated DESC" if ws else " AND created > now()"), end="")


def doublons(run, raw):
    """Les tickets trouvés, rangés par nombre de racines communes avec l'intention (deux au moins, trois
    pour une intention de 12 mots forts ou plus), gardés au dossier
    pour la rédaction, la critique et le tampon. Jira injoignable ou réponse illisible : aucun, sans faire échouer le run."""
    try:
        o = json.loads(raw or "{}")
    except ValueError:
        o = {}
    if isinstance(o, dict) and "issues" not in o and isinstance(o.get("data"), dict):
        o = o["data"]
    issues = (o.get("issues") if isinstance(o, dict) else o if isinstance(o, list) else None) or []
    ref = {racine(w) for w in mots((dget(run, "demande.json") or {}).get("intention"))}
    seuil = 3 if len(ref) >= 12 else 2  # une longue intention partage vite deux mots avec n'importe quel titre
    out = []
    for x in issues:
        f = (x.get("fields") if isinstance(x, dict) else None) or {}
        if not x.get("key") or not f.get("summary"):
            continue
        commun = ref & {racine(w) for w in mots(f["summary"])}
        if len(commun) >= seuil:
            out.append({"key": x["key"], "summary": str(f["summary"])[:200], "status": (f.get("status") or {}).get("name") or "",
                        "communs": sorted(commun)})
    out.sort(key=lambda x: -len(x["communs"]))
    out = out[:DOUBLONS_MAX]
    dput(run, "doublons.json", out)
    archive(run)
    if not out:
        print("Aucun ticket ouvert proche dans Jira." if issues or isinstance(o, dict) and "issues" in o else "Recherche des doublons indisponible : on continue sans.")
        return
    print(f"{len(out)} ticket(s) ouvert(s) proche(s) dans Jira :\n" + "\n".join(f"- {x['key']} · {x['summary']} ({x['status']}) · {', '.join(x['communs'])}" for x in out))


def json_of(text):
    """Le dernier objet JSON d'une sortie d'agent (dans un bloc ```json, ou nu)."""
    text = text or ""
    for m in reversed(list(re.finditer(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.S))):
        try:
            return json.loads(m.group(1))
        except ValueError:
            pass
    for i in [k for k, ch in enumerate(text) if ch == "{"]:
        try:
            return json.loads(text[i:text.rindex("}") + 1])
        except ValueError:
            continue
    return None


def poste(k, run, retours=""):
    if k not in POSTES:
        sys.exit(f"Poste inconnu : {k}")
    d = dget(run, "demande.json")
    if not d:
        sys.exit("Dossier introuvable pour ce run : l'étape dossier n'a pas tourné.")
    titre, mission = POSTES[k]
    parts = [f"Tu es le poste {titre} de la salle de rédaction du Bureau : une chaîne de postes (📚 Recherche, ✍ Rédaction, "
             "🧐 Critique) rédige un ou plusieurs tickets Jira à partir d'une intention ; puis le boss valide chaque ticket "
             "avant que le Bureau le crée lui-même. Tu ne crées, ne modifies et ne commentes RIEN dans Jira.",
             "## La demande\n" + d["intention"] + f"\n\nType : {d['type']} · Estimation : {d['points']} story points · Composants donnés : "
             + (", ".join(d["composants"]) or "aucun") + (f" · Parent : {d['parent']}" if d["parent"] else ""),
             "## Composants possibles (les dépôts de l'équipe)\n" + (", ".join(options()) or ", ".join(d["composants"]) or "aucun"),
             "## Modèle de ticket de l'équipe\n" + (modele(run) or "aucun (structure par défaut)")]
    if k == "recherche" and dget(run, "discussion.json"):
        x = dget(run, "discussion.json")
        parts.append(f"## La discussion Kronn citée : « {x.get('titre') or x.get('id')} » (figée au lancement)\n"
                     "L'investigation déjà faite avec le boss : elle passe avant ce que tu devines du code. Reporte dans le rapport, "
                     "dans une partie « Registre » juste après la ligne `Composants`, une ligne par élément, numérotée et telle "
                     "qu'elle la donne : `D1 : …` pour chaque décision prise (celles du boss d'abord, avec les noms précis : "
                     "commandes, branches, fichiers, valeurs), `X1 : … (pourquoi)` pour chaque piste écartée, `Q1 : … → qui "
                     "tranche` pour chaque question encore ouverte. Un élément par ligne, rien de fusionné : la rédaction devra "
                     "placer chaque D et chaque Q dans un ticket. Puis les fichiers et tickets qu'elle nomme ; vérifie dans le code "
                     "ce qu'elle affirme avant de t'y appuyer, et dis-le quand le code la contredit.\n\n"
                     + "\n\n---- début de la discussion ----\n\n" + discussion_texte(x) + "\n\n---- fin de la discussion ----")
    if k != "recherche" and dget(run, "recherche.json"):
        parts.append("## Rapport de la recherche\n" + dget(run, "recherche.json")["texte"])
    if k != "recherche" and dget(run, "doublons.json"):
        parts.append("## Tickets Jira ouverts proches de l'intention (doublons possibles, du plus proche au moins proche)\n"
                     + "\n".join(f"- {x['key']} · {x['summary']} ({x.get('status') or '?'})" for x in dget(run, "doublons.json")))
    t = dget(run, "tickets.json")
    if k == "critique" or (k == "redaction" and t):
        parts.append("## Les tickets proposés" + (f" (version {t['version']})" if t else "") + "\n" + json.dumps((t or {}).get("tickets") or [], ensure_ascii=False, indent=1))
        if (t or {}).get("hors_liste"):
            parts.append(f"## Mis de côté pour une autre intention ({MAX_TICKETS} tickets au plus)\n" + "\n".join("- " + x for x in t["hors_liste"]))
    retours = (retours or "").strip()
    if k == "redaction" and retours:  # « Changements » à la validation : tes retours, gardés au dossier
        old = dget(run, "retours.json", [])
        if retours not in old:
            dput(run, "retours.json", old + [retours])
            # tes « Changements » relancent la boucle : la critique relit la nouvelle version et peut la renvoyer une fois
            d["tour"] = TOURS - 1
            dput(run, "demande.json", d)
            archive(run, retours={"texte": retours[:1500], "v": (dget(run, "tickets.json") or {}).get("version")})
    x = dget(run, "discussion.json") if k in ("redaction", "critique") else None
    sauf = brouillon(x)[0] if x else ""  # le texte du boss pris comme brouillon n'est pas répété ici
    if x and any(m["qui"] == "boss" and m["texte"] != sauf for m in x.get("messages") or []):
        # run 60507405 : la critique, qui ne voyait pas la discussion, a renversé son découpage d'après une épic Jira
        parts.append(f"## Ce que le boss a écrit et décidé dans la discussion Kronn « {x.get('titre') or x.get('id')} » (tranché)\n"
                     + ("Suis ces décisions : elles passent avant un ticket, une épic ou un document Jira qui dirait autre chose ; "
                        "un tel écart va dans les questions ouvertes du ticket concerné (« DM-123 prévoit … : à mettre à jour »), "
                        "jamais en changeant le découpage ou l'approche décidés."
                        if k == "redaction" else
                        "Ne conteste pas ces décisions : un écart avec un ticket, une épic ou un document Jira n'est jamais "
                        "bloquant ; signale-le en conseil, pour qu'il figure dans les questions ouvertes du ticket. Le reste "
                        "de ta relecture (fichiers, langues, tests, modèle) vaut comme d'habitude.")
                     + "\n\n---- début ----\n\n" + discussion_texte(x, DECISIONS_MAX, boss=True, sauf=sauf) + "\n\n---- fin ----")
    bb, ba = brouillon(x) if x else ("", "")
    if bb or ba:
        h = lambda t: re.sub(r"^#{1,3} ", "#### ", t[:DECISIONS_MAX], flags=re.M)  # noqa: E731
        parts.append("## Brouillon : " + ("le texte du boss dans la discussion" if bb else "") + (", puis " if bb and ba else "")
                     + ("le récap de l'agent" if ba else "") + "\n"
                     + ("S'ils décrivent déjà les tickets, pars-en : le texte du boss est la base, reprends son découpage et "
                        "chacun de ses points (décisions, noms de commandes, de branches, de fichiers et de classes, chiffres, "
                        "critères d'acceptation, points d'attention) ; le récap de l'agent, plus récent, l'emporte là où ils "
                        "divergent, mais ce qu'il omet du texte du boss reste. Mets-les dans le modèle de l'équipe et "
                        "complète-les avec la recherche ; corrige ce que le code contredit et dis-le dans tes réponses. S'ils "
                        "ne décrivent pas de tickets (une investigation, un exposé du problème), c'est du contexte : le registre "
                        "fait foi."
                        if k == "redaction" else
                        "Vérifie la couverture : chaque point de ce brouillon (s'il décrit les tickets) qui manque dans les "
                        "tickets donne une note « manque : … » sur le ticket concerné.")
                     + ("\n\n---- texte du boss ----\n\n" + h(bb) if bb else "")
                     + ("\n\n---- récap de l'agent ----\n\n" + h(ba) if ba else "") + "\n\n---- fin ----")
    ab = (t or {}).get("absents") if k == "critique" else None
    if ab:
        parts.append("## Noms de la discussion absents des tickets (contrôle automatique, sans IA)\n"
                     "Ces noms du texte du boss ou du récap n'apparaissent dans aucun ticket. Pour chacun : s'il manque à tort, "
                     "une note « manque : … » sur le ticket concerné, bloquante si c'est une décision du boss abandonnée sans "
                     "raison, un conseil sinon ; s'il est hors sujet ou déjà repris autrement, ignore-le.\n"
                     + "\n".join("- " + n for n in ab))
    reg = (dget(run, "recherche.json") or {}).get("registre") if k in ("redaction", "critique") else None
    if reg:
        place = (t or {}).get("registre") or {}
        parts.append("## Registre de l'investigation (rapport de la recherche)\n"
                     + ("Chaque décision (D) et chaque question ouverte (Q) doit avoir sa place dans un ticket, avec ses noms "
                        "précis ; une piste écartée (X) ne se réintroduit pas. Ajoute à ton objet JSON la clé \"registre\" : "
                        "{\"D1\": \"T1 · Comment faire\", \"Q1\": \"T2 · Questions ouvertes\", \"D4\": \"hors périmètre : la raison\"}, "
                        "une entrée par D et par Q. Le Bureau vérifie qu'aucun ne manque : sinon, un tour de rédaction de plus."
                        if k == "redaction" else
                        "La rédaction dit où elle a placé chaque D et chaque Q (à droite) : vérifie que c'est vrai. Un élément "
                        "annoncé dans un ticket et qui n'y est pas, ou une piste écartée (X) réintroduite : bloquant. Un « hors "
                        "périmètre » mal justifié pour une décision du boss : bloquant.")
                     + "\n" + "\n".join(f"- {x['id']} : {x['texte']}" + (f"  →  {place[x['id']]}" if k == "critique" and x["id"] in place else "")
                                         for x in reg))
    if k == "redaction" and (t or {}).get("non_places"):
        parts.append("## Éléments du registre sans place (contrôle automatique, à corriger en priorité)\n"
                     "Place chacun dans un ticket, ou dis dans le registre pourquoi il est hors périmètre :\n"
                     + "\n".join("- " + i for i in t["non_places"]))
    mem = memoire_texte("ticket", k)  # la mémoire de l'équipe (cron du soir, leçons validées) remplace les retours bruts
    if mem:
        parts.append("## " + MEM_TITRE + "\n" + mem + ("\nGuette ces erreurs : une leçon déjà apprise et pas appliquée vaut une note "
                                                     "(bloquante si elle revient)." if k == "critique" else ""))
    elif k in ("redaction", "critique") and lecons(run):
        parts.append("## Corrections que le boss a déjà dû faire sur d'autres tickets (les plus récentes d'abord)\n"
                     + ("Ne refais pas ces erreurs : applique ce qui vaut en général (une règle, une habitude de l'équipe), pas "
                        "ce qui ne concernait que ce ticket-là."
                        if k == "redaction" else
                        "Guette ces erreurs : une qui revient vaut une note (bloquante si le boss l'a déjà corrigée plusieurs fois).")
                     + "\n" + "\n".join("- " + x for x in lecons(run)))
    if k in ("redaction", "critique") and dget(run, "retours.json"):
        parts.append("## Retours du boss à la validation (" + ("à appliquer en priorité" if k == "redaction" else "tranchés : ne les conteste pas")
                     + ")\n" + "\n".join("- " + x for x in dget(run, "retours.json")))
    c = dget(run, "critique.json")
    if k == "redaction" and c and (c.get("notes") or c.get("ecarts")) and c.get("version") == (t or {}).get("version"):
        notes = c.get("notes") or []
        bl = [n for n in notes if n.get("gravite") != "conseil"]
        co = [n for n in notes if n.get("gravite") == "conseil"]
        if bl and c.get("verdict") == "a_retoucher":
            parts.append("## Notes bloquantes de la critique (à corriger)\n" + "\n".join(f"- ticket {n.get('ticket')} : {n.get('note')}" for n in bl))
        if c.get("ecarts"):
            parts.append("## Écarts avec Jira relevés par la critique (à mettre dans les questions ouvertes du ticket concerné)\n"
                         + "\n".join(f"- ticket {e.get('ticket')} · {e.get('source')} : {e.get('ecart')}" for e in c["ecarts"]))
        if co:
            parts.append("## Conseils de la critique (à suivre s'ils sont justes)\n" + "\n".join(f"- ticket {n.get('ticket')} : {n.get('note')}" for n in co))
    if k == "critique":
        old = [x for x in dget(run, "critiques.json", []) if x.get("notes")]
        if old:
            parts.append("## Tes relectures précédentes (ne les rouvre pas, ne les contredis pas)\n" + "\n".join(
                f"- version {x.get('version')} · ticket {n.get('ticket')} · {n.get('gravite') or 'bloquant'} : {n.get('note')}" for x in old for n in x["notes"]))
        if (t or {}).get("reponses"):
            parts.append("## Réponses de la rédaction à tes notes\n" + "\n".join("- " + str(x) for x in t["reponses"]))
    lt = langue_titre()
    parts.append("## Langue\n" + ("Rédige en " + langue() + " : le rapport, le titre (summary) et la description des tickets."
                 if lt == langue() else "Rédige en " + langue() + " le rapport et la description des tickets, et le titre (summary) "
                 "en " + lt + " ; cette règle passe avant toute autre consigne de langue.") + " Les noms de fichiers, de classes, "
                 "de fonctions et le code restent tels quels.")
    parts.append("## Ta mission\n" + mission)
    print("\n\n".join(parts))


def rapport(k, run, text):
    text = (text or "").strip()
    if not text:
        sys.exit(f"Le poste {POSTES.get(k, (k,))[0]} n'a rien rendu.")
    if k == "recherche":
        text = sans_narration(text)
        m = re.search(r"Composants\s*\**\s*:\s*\**\s*(.+)", text)  # « Composants : », « **Composants** : », « **Composants :** »
        touched = [x.strip(" *`") for x in re.split(r"[,;]", m.group(1))] if m else []
        dput(run, "recherche.json", {"texte": text[:RAPPORT_MAX], "composants": [x for x in touched if x], **({"registre": registre(text)} if registre(text) else {})})
        archive(run)
        print(text[:2000])
        return
    o = json_of(text) or {}
    if k == "redaction":
        ts = [t for t in (o.get("tickets") or []) if isinstance(t, dict) and str(t.get("summary") or "").strip()]
        if not ts:
            sys.exit("La rédaction n'a rendu aucun ticket (objet JSON {\"tickets\": [...]} attendu).")
        # au-delà de MAX_TICKETS, le surplus rejoint hors_liste : coupé en silence, il n'arrivait ni au tampon ni dans Jira
        hors = [str(t["summary"]).strip() for t in ts[MAX_TICKETS:]] + [str(x).strip() for x in o.get("hors_liste") or [] if str(x).strip()]
        hors = [x[:200] for i, x in enumerate(hors) if x not in hors[:i]][:30]
        ts = dependances(ts[:MAX_TICKETS])
        old = dget(run, "tickets.json") or {}
        v = int(old.get("version") or 0) + 1
        reps = [str(x).strip()[:400] for x in o.get("reponses") or [] if str(x).strip()][:12]
        ab = absents(dget(run, "discussion.json"), ts) if dget(run, "discussion.json") else []
        reg = (dget(run, "recherche.json") or {}).get("registre") or []
        place = {str(k).strip().upper(): str(w).strip()[:200] for k, w in (o.get("registre") or {}).items() if str(w).strip()} if isinstance(o.get("registre"), dict) else {}
        reste = [x["id"] for x in reg if x["id"][0] in "DQ" and x["id"] not in place]
        dput(run, "tickets.json", {"version": v, "tickets": ts, "reponses": reps, "hors_liste": hors, **({"absents": ab} if ab else {}),
                                   **({"registre": place, "non_places": reste} if reg else {})})
        archive(run, versions={"v": v, "tickets": [{"summary": str(t.get("summary") or "")[:200], "composant": t.get("composant"),
                                                    "points": t.get("points"), "bloque_par": t["bloque_par"]} for t in ts], "hors_liste": hors})
        print("\n".join(f"{i}. {t['summary']} · {t.get('composant') or '?'} · {t.get('points') or '?'} pts{bloque(t)}" for i, t in enumerate(ts, 1))
              + (f"\n✂ {len(hors)} mis de côté pour une autre intention ({MAX_TICKETS} tickets au plus)" if hors else ""))
        return
    if k == "critique":
        # une note sans gravité compte comme bloquante ; « à retoucher » seulement s'il en reste une (les conseils vont au tampon)
        notes = [{**n, "gravite": "conseil" if str(n.get("gravite") or "").strip().lower() == "conseil" else "bloquant"}
                 for n in o.get("notes") or [] if isinstance(n, dict)][:12]
        bloquant = any(n["gravite"] == "bloquant" for n in notes)
        v = "a_retoucher" if str(o.get("verdict") or "").strip() == "a_retoucher" and bloquant else "ok"
        ver = (dget(run, "tickets.json") or {}).get("version")
        ecarts = [{"ticket": e.get("ticket"), "source": str(e.get("source") or "")[:80], "ecart": str(e.get("ecart") or "")[:400]}
                  for e in o.get("ecarts") or [] if isinstance(e, dict) and str(e.get("ecart") or "").strip()][:8]
        dput(run, "critique.json", {"verdict": v, "notes": notes, "version": ver, **({"ecarts": ecarts} if ecarts else {})})
        hist = [x for x in dget(run, "critiques.json", []) if x.get("version") != ver]
        dput(run, "critiques.json", (hist + [{"version": ver, "verdict": v, "notes": notes}])[-6:])
        archive(run, critiques={"v": ver, "verdict": v,
                                "notes": [{"ticket": n.get("ticket"), "gravite": n["gravite"], "note": str(n.get("note") or "")[:400]} for n in notes],
                                **({"ecarts": ecarts} if ecarts else {})})
        print(("✓ relu, rien à retoucher" if v == "ok" else "↺ à retoucher")
              + "".join(f"\n- ticket {n.get('ticket')} ({n['gravite']}) : {n.get('note')}" for n in notes)
              + "".join(f"\n⚠ ticket {e['ticket']} · {e['source']} : {e['ecart']}" for e in ecarts))
        return
    sys.exit(f"Poste inconnu : {k}")


def dependances(ts):
    """bloque_par de chaque ticket : des numéros (à partir de 1) d'autres tickets de la liste, sans doublon ni boucle (un lien
    qui fermerait une boucle est retiré : Jira l'accepterait, mais personne ne pourrait commencer)."""
    n, deps = len(ts), []
    for i, t in enumerate(ts, 1):
        raw = t.get("bloque_par")
        raw = raw if isinstance(raw, list) else [raw] if raw not in (None, "") else []
        out = []
        for x in raw:
            try:
                k = int(str(x).strip().lstrip("Tt#"))
            except ValueError:
                continue
            if 1 <= k <= n and k != i and k not in out:
                out.append(k)
        deps.append(out)

    def atteint(a, b, kept):  # b est-il bloqué, de proche en proche, par a ?
        seen, todo = set(), [b]
        while todo:
            c = todo.pop()
            if c == a:
                return True
            if c not in seen:
                seen.add(c)
                todo += kept[c - 1]
        return False
    kept = [[] for _ in ts]
    for i, out in enumerate(deps, 1):
        for k in out:
            if not atteint(i, k, kept):  # i bloqué par k, sauf si k l'est déjà (de proche en proche) par i
                kept[i - 1].append(k)
    return [{**t, "bloque_par": kept[i]} for i, t in enumerate(ts)]


def bloque(t):
    return (" · bloqué par " + ", ".join(f"T{k}" for k in t.get("bloque_par") or [])) if t.get("bloque_par") else ""


def aiguillage(run):
    d, t, c = dget(run, "demande.json") or {}, dget(run, "tickets.json") or {}, dget(run, "critique.json") or {}
    if c.get("verdict") == "a_retoucher" and int(d.get("tour") or 1) < TOURS:
        d["tour"] = int(d.get("tour") or 1) + 1
        dput(run, "demande.json", d)
        archive(run)
        print(f"↺ critique → rédaction · tour {d['tour']}/{TOURS}")
        sys.exit(3)
    reste = t.get("non_places") or []
    if reste and int(d.get("tour") or 1) < TOURS and not d.get("relance_registre"):
        # le registre de l'investigation : un D ou un Q sans place renvoie une fois à la rédaction, sans attendre la critique
        d.update(tour=int(d.get("tour") or 1) + 1, relance_registre=True)
        dput(run, "demande.json", d)
        archive(run)
        print(f"↺ registre : {', '.join(reste)} sans place → rédaction · tour {d['tour']}/{TOURS}")
        sys.exit(3)
    ts = t.get("tickets") or []
    os.makedirs(".kronn", exist_ok=True)
    write_json(os.path.join(".kronn", "tickets.json"), [{"id": f"{run}-{i}", "run": run, "i": i, "summary": x["summary"][:120]} for i, x in enumerate(ts)])
    print(f"{len(ts)} ticket(s) à valider ensemble, puis créés un par un :\n" + "\n".join(f"{i}. {x['summary']}" for i, x in enumerate(ts, 1)))


def current():
    try:
        c = read_json(os.path.join(".kronn", "current_task.json"))
        return c["run"], int(c["i"])
    except (OSError, ValueError, KeyError, TypeError):
        sys.exit("Ticket introuvable : .kronn/current_task.json manquant (lancé hors du modèle ticket ?).")


def one(run, i):
    d, t = dget(run, "demande.json") or {}, (dget(run, "tickets.json") or {}).get("tickets") or []
    x = t[i] if 0 <= i < len(t) else {}
    pts = str(x.get("points") or d.get("points") or "1")
    comp = str(x.get("composant") or "").strip() or ((d.get("composants") or [""])[0])
    return d, x, pts, comp, len(t)


GATE_FULL = 3500  # au-delà, la gate ne garde que le récap (le relevé des gates coupe un message à 4 000 caractères)


def apercus(run):
    """Le message du tampon, en carte de décision (_gate, docs/conventions/gates.md) : un ticket par ligne, les réserves de
    la critique en alertes, puis les écarts avec Jira, les doublons, les conseils, le registre et le détail des tickets
    s'il tient en GATE_FULL caractères (sinon au 2e étage du Bureau, au clic sur sa carte)."""
    d, tj = dget(run, "demande.json") or {}, dget(run, "tickets.json") or {}
    t = tj.get("tickets") or []
    pts = lambda x: str(x.get("points") or d.get("points") or "1")  # noqa: E731
    comp = lambda x: str(x.get("composant") or "") or ((d.get("composants") or [""])[0])  # noqa: E731
    lignes = [f"🎫 T{i + 1} · {(x.get('summary') or '(sans titre)').strip()} · {d.get('type') or '?'} · {number(pts(x)):g} pts · "
              f"{comp(x) or 'sans composant'}{bloque(x)}" for i, x in enumerate(t)]
    total = sum(number(pts(x)) for x in t)
    alertes, sections, motifs = [], [], []
    if d.get("parent_de"):
        alertes.append(f"ℹ Parent : {d.get('parent')}, l'épic de {d['parent_de']} (Jira n'accepte qu'une épic pour parent)")
    hors = tj.get("hors_liste") or []
    if hors:
        alertes.append(f"✂ {len(hors)} livrable(s) hors de cette liste ({MAX_TICKETS} tickets au plus), à lancer dans une autre intention : "
                       + " ; ".join(str(x) for x in hors))
        motifs.append(f"{len(hors)} livrable(s) laissé(s) hors liste")
    c = dget(run, "critique.json") or {}
    if c.get("version") == tj.get("version"):
        qui = lambda n: "découpage" if n.get("ticket") in (0, "0") else "T" + str(n.get("ticket"))  # noqa: E731
        if c.get("verdict") == "a_retoucher":  # tours épuisés sans accord : les réserves restent, à toi de trancher
            res = [n for n in c.get("notes") or [] if n.get("gravite") != "conseil"]
            alertes += [f"⚠ Réserve de la critique · {qui(n)} : {n.get('note')}" for n in res]
            motifs.append(f"la critique garde {len(res)} réserve(s)")
        if c.get("ecarts"):
            sections.append(("Écarts avec Jira · non bloquants, à toi de trancher", "\n".join(
                f"- {qui(e)} · {e.get('source')} : {e.get('ecart')}" for e in c["ecarts"])))
            motifs.append(f"{len(c['ecarts'])} écart(s) avec Jira")
        conseils = [n for n in c.get("notes") or [] if n.get("gravite") == "conseil"]
        if conseils:
            sections.append(("Conseils de la critique · non bloquants", "\n".join(f"- {qui(n)} : {n.get('note')}" for n in conseils)))
    proches = dget(run, "doublons.json", [])[:3]
    if proches:
        sections.insert(0, ("Tickets Jira ouverts proches · doublons possibles", "\n".join(
            f"- {x['key']} · {x['summary']} ({x.get('status') or '?'})" for x in proches)))
        motifs.append(f"{len(proches)} doublon(s) possible(s)")
    reg = [x for x in (dget(run, "recherche.json") or {}).get("registre") or [] if x["id"][0] in "DQ"]
    if reg and "non_places" in tj:
        np_ = tj["non_places"]
        sections.append((f"Registre de l'investigation · {len(reg) - len(np_)}/{len(reg)} placées", "\n".join(
            f"- sans place · {x['id']} : {x['texte']}" for x in reg if x["id"] in np_) or "Toutes les décisions et questions sont placées."))
        if np_:
            motifs.append(f"{len(np_)} décision(s) ou question(s) sans place")
    if tj.get("absents"):
        alertes.append("🔎 Noms de la discussion absents des tickets (contrôle sans IA) : " + ", ".join(tj["absents"]))
    full = [f"━━ T{i + 1} ━━\n🎫 {(x.get('summary') or '(sans titre)').strip()}\n"
            f"{meta(d.get('type') or '', pts(x), [comp(x)] if comp(x) else [], d.get('sprint') or '', d.get('parent') or '')}\n\n"
            + readable(x.get("description") or "") for i, x in enumerate(t)]
    sections.append(("Les tickets en entier", "\n\n".join(full) if sum(len(f) for f in full) <= GATE_FULL
                     else "Le détail de chaque ticket : au 2e étage du Bureau, clic sur sa carte à la table ou sur sa ligne du panneau."))
    oui = ["créés dans Jira l'un après l'autre"] + ([f"liens « {link_type()} » posés"] if any(x.get("bloque_par") for x in t) else []) \
        + ([f"labels {', '.join(labels())}"] if labels() else [])
    print(carte("regarder" if motifs or alertes else "pret", "Créer un ticket" + (f" · {', '.join(d.get('composants') or [])}" if d.get("composants") else ""),
                f"{len(t)} ticket(s) à créer, {total:g} pts" + (" ; " + ", ".join(motifs) if motifs else "") + ".",
                f"On crée {'ce ticket' if len(t) == 1 else f'ces {len(t)} tickets'} dans Jira ?",
                [("✅", "Approuver", ", ".join(oui)),
                 ("✏️", "Changements", "dis ce qui change (« retire T2 », « fusionne T1 et T3 », « T2 : 5 points ») ; la rédaction reprend"),
                 ("⛔", "Rejeter", "rien n'est créé dans Jira")],
                lignes, sections, alertes, libelle=f"{len(t)} TICKET{'S' if len(t) > 1 else ''}", vus=8,
                puces=[(None, f"{len(t)} ticket(s)"), (None, f"{total:g} pts")] + [("warn", m) for m in motifs]))


def link_type():
    """Type de lien Jira des dépendances (jira.create.link_type), « Blocks » par défaut (blocks / is blocked by)."""
    return str(((CFG.get("jira") or {}).get("create") or {}).get("link_type") or "Blocks")


def liens(run, i, key):
    """Les corps des PUT /rest/api/2/issue/<key> qui lient le ticket créé à ceux déjà créés du même run, un par lien
    (items, lus par l'étape BatchApiCall liens : Jira refuse plus d'une opération issuelinks par requête) : il est bloqué
    par ceux de son bloque_par, et bloque ceux qui l'attendent. Vu du ticket mis à jour (comme Jira les montre sur sa
    fiche) : inwardIssue = « is blocked by » ce ticket-là, outwardIssue = « blocks » ce ticket-là. Les tickets sont créés
    l'un après l'autre : chaque lien est posé quand le second des deux existe. Rien à lier : items vide, aucun appel."""
    t = (dget(run, "tickets.json") or {}).get("tickets") or []
    made = {int(m["i"]): m["key"] for m in dget(run, "crees.json", []) if m.get("key") and m.get("i") is not None and int(m["i"]) != i}
    me = t[i] if 0 <= i < len(t) else {}
    ty = {"name": link_type()}
    adds = [{"add": {"type": ty, "inwardIssue": {"key": made[k - 1]}}} for k in me.get("bloque_par") or [] if k - 1 in made]
    adds += [{"add": {"type": ty, "outwardIssue": {"key": made[j]}}} for j, x in enumerate(t) if j in made and i + 1 in (x.get("bloque_par") or [])]
    return {"items": [{"body": {"update": {"issuelinks": [a]}}} for a in adds], "n": len(adds),
            "texte": ", ".join([f"bloqué par {made[k - 1]}" for k in me.get("bloque_par") or [] if k - 1 in made] +
                               [f"bloque {made[j]}" for j, x in enumerate(t) if j in made and i + 1 in (x.get("bloque_par") or [])]) or "aucun lien"}


def lot(cmd, arg=""):
    run, i = current()
    d, x, pts, comp, n = one(run, i)
    raw = json.dumps({"summary": x.get("summary") or "", "description": x.get("description") or ""}, ensure_ascii=False)
    if cmd == "champs":
        champs(raw, d.get("type") or "", pts, comp, "", d.get("sprint") or "", d.get("parent") or "", arg)
    elif cmd == "resultat":
        made = dget(run, "crees.json", [])
        made.append({"i": i, "key": arg.strip(), "title": (x.get("summary") or "")[:160], "composant": comp})
        dput(run, "crees.json", made)
        archive(run, crees={"i": i, "key": arg.strip(), "title": (x.get("summary") or "")[:160], "composant": comp, "points": pts})
        resultat(arg, raw, d.get("type") or "", pts, comp, "", d.get("sprint") or "")
    elif cmd == "liens":
        print(json.dumps(liens(run, i, arg.strip()), ensure_ascii=False))
    else:
        sys.exit(f"commande inconnue : lot {cmd}")


def bilan(run):
    made = dget(run, "crees.json", [])
    if not made:
        print("{}")
        return
    site = ((CFG.get("jira") or {}).get("site") or "").rstrip("/")
    k0 = made[0]["key"]
    print(json.dumps({"key": k0, "url": f"{site}/browse/{k0}" if site else "", "title": made[0]["title"] if len(made) == 1 else f"{len(made)} tickets créés",
                      "meta": ", ".join(m["key"] for m in made),
                      # chaque ticket créé, pour le fil et la fiche de l'agent (le premier seul ne suffit pas quand l'intention est découpée)
                      "keys": [{"key": m["key"], "title": str(m.get("title") or "")[:120]} for m in made[:MAX_TICKETS]]}, ensure_ascii=False))
    refresh("redaction_bilan")  # la page « Rédaction · bilan » à jour tout de suite, sans attendre le cron (stderr, jamais d'échec)


if __name__ == "__main__":
    cmd, a = sys.argv[1], sys.argv[2:] + [""] * 9
    if cmd == "apercu":
        apercu(*a[:7])
    elif cmd == "champs":
        champs(*a[:8])
    elif cmd == "resultat":
        resultat(*a[:7])
    elif cmd == "dossier":
        dossier(*a[:9])
    elif cmd == "poste":
        poste(a[0], a[1], a[2])
    elif cmd == "modele_cle":
        modele_cle(a[0])
    elif cmd == "modele_jira":
        modele_jira(a[0], a[1])
    elif cmd == "parent_cle":
        parent_cle(a[0])
    elif cmd == "parent_check":
        parent_check(a[0], a[1])
    elif cmd == "doublons_jql":
        doublons_jql(a[0])
    elif cmd == "doublons":
        doublons(a[0], a[1])
    elif cmd == "apercus":
        apercus(a[0])
    elif cmd == "rapport":
        rapport(a[0], a[1], sys.stdin.read())
    elif cmd == "aiguillage":
        aiguillage(a[0])
    elif cmd == "lot":
        lot(a[0], a[1])
    elif cmd == "bilan":
        bilan(a[0])
    else:
        sys.exit(f"commande inconnue : {cmd}")
