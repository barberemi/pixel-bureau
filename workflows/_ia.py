"""Co-auteur IA des commits et marque de la PR, pour les scripts qui commitent ou squashent (recopié au rendu, comme _lib).

Réglage github.ai_coauthor à false : les lignes « Co-Authored-By » d'un assistant IA sortent des messages de commit
écrits par le Bureau (corriger, squash de la chaîne, squash de la mise en prod), et « Generated with Claude Code » de la
description de la PR. Ce qu'elles disaient n'est pas perdu : une marque invisible par outil et modèle reste dans la
description (« <!-- bureau-ia:outil|modèle --> »), relue par le temps gagné par l'IA (ai_time.py). Les co-auteurs
humains et les « Signed-off-by » ne bougent pas. Absent ou à true : rien ne change.
"""
import re
from _lib import CFG

# un assistant IA se reconnaît à son adresse, jamais au nom : un collègue prénommé Claude (ou claude.x@…) reste un humain
# (front_ai #5, 2026-12-03). L'adresse d'un outil : son domaine, ou un compte GitHub d'outil (Copilot, un *[bot] d'IA)
DOMAINES_IA = {"anthropic.com": "Claude Code", "openai.com": "Codex", "cursor.com": "Cursor"}
COMPTE_GITHUB = re.compile(r"^(?:\d+\+)?([\w.\[\]-]+)@users\.noreply\.github\.com$", re.I)
OUTILS = [(re.compile(r"claude|anthropic", re.I), "Claude Code"), (re.compile(r"copilot", re.I), "GitHub Copilot"),
          (re.compile(r"codex|openai|chatgpt", re.I), "Codex"), (re.compile(r"cursor", re.I), "Cursor"),
          (re.compile(r"gemini", re.I), "Gemini")]
COAUTEUR = re.compile(r"^[ \t]*co-authored-by[ \t]*:[ \t]*(.+?)[ \t]*<([^>\n]*)>[ \t]*(?:\n|$)", re.I | re.M)
GENERE = re.compile(r"^.*generated with \[?claude code.*(?:\n|$)", re.I | re.M)
MARQUE_IA = re.compile(r"<!-- bureau-ia:([^|>\n]*)\|([^>\n]*?) -->")


def coauteur_ia():
    """Faux seulement quand le réglage github.ai_coauthor vaut false : les co-auteurs IA sont alors retirés."""
    return (CFG.get("github") or {}).get("ai_coauthor") is not False


def outil_ia(mail):
    """L'outil IA d'une adresse de co-auteur (« Claude Code », « GitHub Copilot »…), None pour une personne : un domaine
    d'outil (l'adresse noreply d'Anthropic), ou un compte GitHub d'outil (Copilot, ou un *[bot] au nom d'un outil IA)."""
    mail = (mail or "").strip().lower()
    dom = mail.rsplit("@", 1)[-1] if "@" in mail else ""
    if any(dom == d or dom.endswith("." + d) for d in DOMAINES_IA):
        return next(t for d, t in DOMAINES_IA.items() if dom == d or dom.endswith("." + d))
    m = COMPTE_GITHUB.match(mail)
    if m and (m.group(1) == "copilot" or m.group(1).endswith("[bot]")):
        return next((t for rx, t in OUTILS if rx.search(m.group(1))), None)
    return None


def sans_coauteur_ia(msg):
    """(le message sans ses « Co-Authored-By » d'une IA, [(outil, modèle)] de ce qui a été retiré : le nom du co-auteur
    sert de modèle, l'outil se déduit du nom à la lecture)."""
    vus = []

    def retire(m):
        if not outil_ia(m.group(2)):
            return m.group(0)  # un collègue en co-auteur
        vus.append(("", m.group(1).strip()))
        return ""
    return COAUTEUR.sub(retire, msg or "").rstrip() + "\n", vus


def marque_ia(body, vus=()):
    """La description de la PR sans « Generated with Claude Code », avec une marque par (outil, modèle) de vus qui n'y est
    pas encore ; rejouable sans empiler."""
    body, n = GENERE.subn("", body or "")
    net = lambda x: re.sub(r"[|>\n]|--", " ", str(x or "")).strip()  # noqa: E731
    paires = [(net(a), net(b)) for a, b in list(vus) + ([("Claude Code", "")] if n else [])]
    deja = set(MARQUE_IA.findall(body))
    neuves = [p for p in dict.fromkeys(paires) if any(p) and p not in deja]
    if not neuves:
        return body
    return body.rstrip() + "\n\n" + "\n".join(f"<!-- bureau-ia:{a}|{b} -->" for a, b in neuves) + "\n"
