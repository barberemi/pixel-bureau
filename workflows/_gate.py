"""La validation (gate) en carte de décision, commune aux workflows du Bureau. Kronn affiche une gate en texte brut, dans
une boîte de 240 px : ce qui sert à décider tient dans les dix premières lignes (pastille, verdict, ce que fait chaque
bouton, l'essentiel), le reste suit en sections « ── titre ── ». La page du Bureau reconnaît ce format (gateFmt,
page/src/55-actions.js) : pastille colorée, l'essentiel ouvert, le reste replié, les lignes indentées en diff."""
import difflib

PASTILLE = {"pret": "🟢", "regarder": "🟠", "risque": "🔴"}
LIBELLE = {"pret": "PRÊT", "regarder": "À REGARDER", "risque": "RISQUÉ"}
VUS = 5  # lignes de l'essentiel visibles, le reste dans les détails


def carte(etat, ref, verdict, question, boutons, essentiel=(), sections=(), alertes=(), libelle=None, vus=VUS, puces=()):
    """La gate en texte. etat : pret, regarder ou risque ; boutons : [(icône, nom, conséquence)] ; essentiel : lignes déjà
    dans l'ordre (l'attention d'abord) ; sections : [(titre, texte)], une section vide est sautée ; libelle remplace
    PRÊT, À REGARDER ou RISQUÉ (« 2 LEÇONS ») ; puces : les tags sous le verdict, [(ton, texte)], ton ok, warn ou None
    (ligne « ◦ ✓ a · ⚠ b · c », colorée par la page), une puce vide est sautée, un « · » dans une puce devient une espace."""
    out = [f"{PASTILLE[etat]} {libelle or LIBELLE[etat]} · {ref}", verdict]
    tags = [{"ok": "✓ ", "warn": "⚠ "}.get(t, "") + str(x).strip().replace(" · ", " ") for t, x in puces if str(x or "").strip()]  # « · » sépare les puces
    if tags:
        out.append("◦ " + " · ".join(tags))
    if alertes:
        out += [""] + list(alertes)
    out += ["", "▶ " + question] + [f"  {i} {n} : {c}" for i, n, c in boutons]
    ess = [x for x in essentiel if x]
    if ess:
        out += ["", "── L'essentiel ──"] + ess[:vus] + ([f"+ {len(ess) - vus} autre(s), dans les détails"] if len(ess) > vus else [])
    for titre, texte in sections:
        if str(texte or "").strip():
            out += ["", f"── {titre} ──", str(texte).rstrip()]
    return "\n".join(out)


def diff(avant, apres, n=1):
    """Un diff unifié de deux textes, chaque ligne indentée de deux espaces (la page le colore), sans en-têtes de fichier."""
    return "\n".join("  " + ln for ln in difflib.unified_diff(str(avant or "").splitlines(), str(apres or "").splitlines(), lineterm="", n=n)
                     if not ln.startswith(("---", "+++")))
