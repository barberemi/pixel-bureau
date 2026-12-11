"""💬 Discuter le plan d'un ticket à sa gate (gate_plan de la chaîne) : une discussion Kronn ouverte depuis la page, puis la
décision de la gate emporte ce qui a été dit. Commun à gate_decide.py (ouvrir, reprendre, conclure) et gates_snapshot.py
(état de la discussion sur la fiche de la gate).

La discussion est liée au run par son titre (« 💬 Plan <ticket> · <8 premiers caractères du run> ») : rien à garder
ailleurs. Kronn la crée en mode Isolated, partie de la branche du ticket : l'agent a sa propre copie (branche
kronn/<titre en slug>), il voit le code et les tests rouges de la Reproduction, mais ne touche pas au dossier de travail
du run. Le titre ne doit jamais donner le slug de la branche du ticket (Kronn réutiliserait alors la copie du run).

Conclure : le résumé de Kronn (POST /discussions/{id}/summarize) et les derniers messages, ajoutés au commentaire de la
décision. Kronn garde le commentaire d'une gate approuvée ou renvoyée et le donne au poste suivant (state.last_human_feedback :
le Code après Approuver, le Plan après Changements) ; la chaîne le range dans retours.md, d'où « Ce qu'on s'est dit »
revient en tête de la gate suivante (chaine_repro.py compris)."""
import json, os, re, subprocess, urllib.error, urllib.request, uuid
from _lib import API, CFG, get, send

TITRE = "💬 Plan "
GATE = "gate_plan"
MARQUE = "### 💬 Ce qu'on s'est dit"  # en tête du commentaire de la décision ; relu dans retours.md (gate suivante, bilan)
DERNIERS = 6  # messages recopiés en plus du résumé : une décision ne se perd pas dans le résumé
CAP_MSG = 1500  # caractères par message recopié
CAP_DOSSIER = 24000  # rapport du poste Plan dans le premier message


def chaines():
    """Les workflows de la chaîne d'implémentation (modèle impl_chain) : seule leur gate du plan se discute."""
    return {w for w in ((CFG.get("models") or {}).get("impl_chain"),) if w}


def discutable(g):
    return g.get("gate") == GATE and g.get("wf") in chaines()


def suffixe(run):
    return f"· {str(run)[:8]}"


def ticket_de(message):
    """Le ticket, lu dans la première ligne du message de la gate du plan (« 🟠 TON PLAN · DM-7305 · mode complet »)."""
    m = re.search(r"TON PLAN · ([^·\n]+?) · ", message or "")
    return m.group(1).strip() if m else ""


def titre(run, ticket):
    return f"{TITRE}{ticket or 'ticket'} {suffixe(run)}"


def trouve(discs, run):
    """La discussion de ce run (titre), la plus récente si plusieurs ; None sinon."""
    mine = [d for d in discs or [] if str(d.get("title") or "").startswith(TITRE) and str(d.get("title") or "").endswith(suffixe(run))
            and not d.get("archived")]
    return max(mine, key=lambda d: str(d.get("updated_at") or ""), default=None)


def etat(d, running=()):
    """Ce que la fiche de la gate montre : id, nombre de messages, dernier passage, l'agent est-il en train de répondre."""
    return {"id": d["id"], "n": int(d.get("non_system_message_count") or d.get("message_count") or 0), "last": d.get("updated_at"),
            "writing": bool(d.get("awaiting_agent")) or d["id"] in set(running or ())}


def ecrit(did):
    """L'agent répond-il encore ? (un tour en file ou en cours) : la décision attend la fin de sa réponse."""
    d = get(f"/discussions/{did}")
    if d.get("awaiting_agent"):
        return True
    try:
        return did in set(get("/discussions/running") or [])
    except Exception:
        return False


def _flux(path, body):
    """POST qui répond en flux SSE (/run, /messages) : Kronn met le tour de l'agent en file (durable) avant de répondre ;
    on n'attend que les en-têtes, l'agent continue sans nous (comme open_duck)."""
    req = urllib.request.Request(API + path, method="POST", headers={"content-type": "application/json"}, data=json.dumps(body).encode())
    try:
        with urllib.request.urlopen(req, timeout=30):
            pass
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"Kronn a refusé {path} ({e.code}) : {e.read()[:300].decode(errors='replace')}")
    except OSError as e:
        raise RuntimeError(f"Kronn injoignable ({path}) : {e}")


def _lit(path, cap):
    try:
        with open(path, encoding="utf-8") as f:
            return f.read()[:cap]
    except OSError:
        return ""


def _branche(wp, ticket):
    """La branche du ticket : celle de la copie de travail du run (reprise comprise), sinon kronn/<ticket>."""
    if wp and os.path.isdir(wp):
        r = subprocess.run(["git", "-C", wp, "rev-parse", "--abbrev-ref", "HEAD"], capture_output=True, text=True, timeout=20)
        if r.returncode == 0 and r.stdout.strip() not in ("", "HEAD"):
            return r.stdout.strip()
    return f"kronn/{ticket}" if ticket else "main"


def premier_message(ticket, message, wp, question):
    """Le contexte de la discussion : le rôle de l'agent, la gate telle que tu la vois, le ticket et le rapport du Plan."""
    d = os.path.join(wp or "", ".kronn", "chaine")
    cad = _lit(os.path.join(d, "cadrage.json"), 400000)
    try:
        cad = json.dumps(json.loads(cad).get("resultat") or {}, ensure_ascii=False, indent=1)[:CAP_DOSSIER] if cad else ""
    except ValueError:
        cad = cad[:CAP_DOSSIER]
    parts = [
        f"Tu discutes avec l'humain du plan d'implémentation du ticket {ticket or '(inconnu)'}, avant que le code commence. "
        "La chaîne attend sa décision à la gate du plan. Ton rôle : répondre à ses questions, vérifier dans le code ce qu'il "
        "avance (tu as une copie de la branche du ticket, avec les tests de reproduction déjà commités), dire franchement si "
        "le plan a un défaut. Tu ne modifies aucun fichier et ne commites rien : la décision et le code se font ailleurs.",
        "Quand une conclusion se dégage, résume-la en quelques puces (ce qu'on garde, ce qu'on change, la réponse aux "
        "questions) et dis à l'humain qu'il peut décider sur la gate. Réponds en français, court.",
        "## La gate du plan, telle que l'humain la voit\n" + (message or "(absente)")[:12000],
    ]
    tk = _lit(os.path.join(d, "ticket.md"), 12000)
    if tk:
        parts.append("## Le ticket\n" + tk)
    if cad:
        parts.append("## Rapport du poste Plan (cadrage.json)\n" + cad)
    if question:
        parts.append("## Ce que l'humain demande\n" + question.strip())
    return "\n\n".join(parts)


def ouvre(row, run_detail, question=""):
    """Crée la discussion de cette gate et lance l'agent ; renvoie son id."""
    ticket = ticket_de(row.get("message"))
    wp = run_detail.get("workspace_path") or ""
    body = {"project_id": run_detail.get("project_id"), "title": titre(row["run"], ticket), "agent": "ClaudeCode", "language": "fr",
            "initial_prompt": premier_message(ticket, row.get("message"), wp, question)[:90000],
            "workspace_mode": "Isolated", "base_branch": _branche(wp, ticket)}
    res = send("POST", "/discussions", body, timeout=60)
    if not isinstance(res, dict) or not res.get("id"):
        raise RuntimeError("Kronn n'a pas créé la discussion : " + str(res)[:200])
    _flux(f"/discussions/{res['id']}/run", {"idempotency_key": str(uuid.uuid4())})
    return res["id"]


def reprend(did, row, question=""):
    """Rouvre la même discussion au tour suivant : l'agent garde ce qui a été dit et reçoit le nouveau plan."""
    txt = ("Le plan a été refait après notre discussion. Le voici tel que l'humain le voit maintenant à la gate :\n\n"
           + (row.get("message") or "(absent)")[:12000])
    if question:
        txt += "\n\n## Ce que l'humain demande\n" + question.strip()
    _flux(f"/discussions/{did}/messages", {"content": txt, "client_message_id": str(uuid.uuid4())})


def _texte(m):
    return re.sub(r"\n{3,}", "\n\n", str(m.get("content") or "").strip())


def conclusion(did):
    """« Ce qu'on s'est dit » : le résumé de Kronn et les derniers messages (hors notes et messages système), ou "" sans
    échange de l'humain. Le résumé manque (Kronn en panne, discussion trop courte) : les messages suffisent."""
    d = get(f"/discussions/{did}")
    ms = [m for m in d.get("messages") or [] if m.get("role") in ("User", "Agent") and (m.get("channel") or "main") == "main" and _texte(m)]
    if len(ms) < 2:
        return ""
    resume = ""
    try:
        r = send("POST", f"/discussions/{did}/summarize", {}, timeout=90)
        resume = str((r or {}).get("summary") or "").strip()
    except Exception:
        pass
    out = [MARQUE, f"(discussion Kronn {did}, {len(ms)} messages)"]
    if resume:
        out += ["", "Résumé :", resume[:4000]]
    out += ["", f"Les {min(DERNIERS, len(ms))} derniers messages :"]
    for m in ms[-DERNIERS:]:
        qui = "Humain" if m.get("role") == "User" else "Agent"
        t = _texte(m)
        out.append(f"- {qui} : " + (t if len(t) <= CAP_MSG else t[:CAP_MSG].rstrip() + " […]"))
    return "\n".join(out)


def range_copie(did):
    """La copie de la discussion ne sert plus une fois la décision prise : Kronn la retire et garde sa branche
    (POST /discussions/{id}/worktree-unlock). « Reprendre la discussion » la refait au message suivant. Un échec ne
    bloque pas la décision, déjà appliquée : renvoie le motif, ou "" si c'est fait."""
    try:
        send("POST", f"/discussions/{did}/worktree-unlock", None, timeout=30)
        return ""
    except Exception as e:
        return str(e)[:200]
