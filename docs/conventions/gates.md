# Les gates : une carte de décision

> Module `workflows/_gate.py` (`carte`, `diff`), rendu dans la page par `gateFmt` (`page/src/55-actions.js`). Relevé le 2026-11-29.

## Pourquoi

Kronn 0.15.1 affiche le message d'une gate en **texte brut**, dans une boîte de 240 px de haut (`GatePanel`, `.wf-gate-message`) : pas de markdown, une dizaine de lignes visibles. Une gate de 10 000 caractères, la décision à la fin, se valide sans être lue, et la mémoire du soir apprend alors d'un « Approuvé » qui ne veut rien dire. Tout ce qui sert à décider tient donc dans les dix premières lignes, en texte lisible tel quel.

## Le format

```
🟠 À REGARDER · <référence>
<le verdict en une phrase, les comptes>

⚠ <alerte, une par ligne, s'il y en a>

▶ <la question posée>
  ✅ Approuver : <ce qui se passe vraiment>
  ✏️ Changements : <…>
  ⛔ Rejeter : <…>

── L'essentiel ──
<une ligne par élément, ce qui demande l'attention d'abord, cinq au plus>
+ N autre(s), dans les détails

── <titre de section> ──
<texte ; une ligne indentée de deux espaces est du diff : « + », « - », « @@ »>
```

- **La pastille** : 🟢 (prêt), 🟠 (à regarder), 🔴 (risqué). Le libellé est libre (« 2 LEÇONS », « RÉPONSE PRÊTE ») ; la page colore d'après l'emoji.
- **Le verdict** dit ce que l'agent propose et ce qui doit faire hésiter, sans chemin complet ni commande.
- **Les boutons** disent la conséquence réelle (« postée en fil sous ton nom », « rien n'est créé dans Jira »).
- **L'essentiel** : une icône par nature (⚠ à trancher, 💬 réponse, ⏭ hors périmètre, ✅ fait…), triée par attention.
- **Les sections** suivent l'essentiel : dans la page du Bureau, l'essentiel est ouvert et les autres sections sont repliées.

## Écrire une gate

Un script écrit la carte avec `_gate.carte(etat, ref, verdict, question, boutons, essentiel, sections, alertes, libelle)`, à partir de champs (ceux d'un agent, ou calculés) ; le `gate_message` du modèle se réduit à `{{steps.<étape>.data.stdout}}`. Un agent ne rédige pas la gate. `_gate.diff(avant, après)` donne un diff unifié déjà indenté.

Gates passées à ce format, écrites par un script : « Corriger » (`pr_update.fix_diff`), la mémoire du soir (`memoire.propose`, `propose_rejeu`), les cinq de la mise en prod (`mep.mep_carte`, la sortie habituelle de l'étape dans « Détails »), « Créer un ticket » (`ticket.apercus`), le Support (`support.draft` ; `post` poste la réponse gardée, jamais la carte).

Écrites dans le modèle, pastille fixe : les trois gates de la chaîne (`impl_chain.json` : `gate_plan`, `gate_escalade`, `gate_pr`). `impl_chain` a déjà 20 étapes, le plafond de Kronn, et `chaine.py` est au bord de sa limite de taille : pas d'étape « carte » en plus.
