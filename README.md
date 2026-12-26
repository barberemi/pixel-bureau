<p align="center"><img src="guide/img/readme/bandeau.png" width="830" alt="Le Bureau. Tes agents IA travaillent. Tu vois tout. Tu décides."></p>

<p align="center">
  <a href="https://barberemi.github.io/pixel-bureau/demo/"><img src="guide/img/readme/demo.png" width="330" alt="Essayer la démo"></a>
  <a href="#installer"><img src="guide/img/readme/installer.png" width="190" alt="Installer"></a>
  <a href="guide/README.md"><img src="guide/img/readme/guide.png" width="180" alt="Le guide"></a>
</p>

Le Bureau est une page Live pour [Kronn](https://github.com/DocRoms/Kronn), façon *The Office* : la journée de l'équipe et de ses agents IA dans un open space en pixel art, d'un coup d'œil.

[![Un ticket choisi au Kanban, le plan de l'agent validé d'un clic, puis les agents qui codent](guide/img/demo.gif)](https://barberemi.github.io/pixel-bureau/demo/)

<p align="center"><em>Clique pour essayer, sur ordinateur ou téléphone, sans rien installer : une équipe fictive, un ticket, huit étapes jusqu'à la prod.</em><br>
  <a href="https://barberemi.github.io/pixel-bureau/video.mp4"><strong>▶ Voir la vidéo (58 s)</strong></a></p>

<p align="center">
  <a href="guide/fonctionnalites/01-plan.md"><img src="guide/img/readme/vois.png" width="270" alt="Vois qui fait quoi, collègues et agents, en un coup d'œil"></a>
  <a href="guide/fonctionnalites/23-atelier.md"><img src="guide/img/readme/decide.png" width="270" alt="Décide du plan, de la PR et de la mise en prod, avant qu'ils partent"></a>
  <a href="guide/fonctionnalites/24-chaine-bilan.md"><img src="guide/img/readme/mesure.png" width="270" alt="Mesure le coût réel de chaque ticket et de chaque PR"></a>
</p>

Tu choisis à l'installation jusqu'où aller :

| | Ce que tu as | Jetons |
| --- | --- | --- |
| **Voir l'équipe** | Le plan et tout ce qui se lit dans Jira et GitHub, par des crons sans IA | 0 |
| **Faire travailler des agents** | [Implémenter un ticket](guide/fonctionnalites/23-atelier.md) jusqu'à la PR, [rédiger des tickets et relire des PR](guide/fonctionnalites/28-redaction.md), [corriger les retours de review](guide/fonctionnalites/27-retours.md), [répondre au Support](guide/fonctionnalites/25-caserne.md) | à chaque run |

La page est celle de la personne qui l'installe : elle en est « le boss » et reçoit les décisions ; l'équipe la voit sur l'[écran mural](guide/fonctionnalites/06-mode-tv.md), ou chacun installe la sienne. Rien ne part sans elle, sauf la revue de PR, qui poste son avis directement.

**[Toutes les fonctionnalités, une page chacune →](guide/README.md#toutes-les-fonctionnalités)**

## Installer

### Prérequis

À préparer avant de lancer l'installateur. Ces deux-là sont obligatoires :

| Prérequis | Pour quoi | Sans lui |
| --- | --- | --- |
| Kronn 0.15.2 ou plus, lancé sur ta machine | La page, ses datasets, les workflows | Rien ne s'installe |
| Python 3.9 ou plus (`python3`, celui que Kronn trouve dans son `PATH`) | L'installateur et les scripts des crons | Rien ne s'installe |

<details>
<summary><b>Prérequis facultatifs (8)</b> : sans eux, Le Bureau tourne, sans la partie indiquée</summary>

| Prérequis | Pour quoi | Sans lui |
| --- | --- | --- |
| Une connexion Atlassian dans Kronn (Kronn > MCP > Atlassian), créée avant l'installation | Sprint, tickets, Kanban, daily | Pas de Jira : blocs masqués |
| `gh` connecté (`gh auth login`, droits `repo` et `read:org`) et accès aux dépôts suivis | PR, mises en prod ; un profil d'équipe réservé à une organisation GitHub | Pas de PR ni de MEP ; profils réservés refusés |
| Le venv du dépôt avec Pillow : `python3 -m venv .venv && .venv/bin/pip install pillow` | Miniatures de l'écran mural « Mes pages Kronn », cartes GitFut, affiches des Top 3, sprite LPC de l'installateur | Cartes sans image (sauf sur macOS : repli sur `sips`) |
| Chrome ou Chromium | Miniatures de l'écran mural « Mes pages Kronn » | Cartes sans miniature |
| Un agent IA installé dans Kronn (Claude Code, par exemple) | « Lui poser une question », plan depuis un croquis | Boutons masqués |
| suno.com autorisé dans Kronn (Configuration > Artifacts) | Le lecteur Suno de la carte « [Son écoute](guide/fonctionnalites/07-fiches.md#son-écoute) » | Lien vers Suno seulement |
| Azure CLI connecté (`az login --allow-no-subscriptions`), la connexion Kronn « Microsoft 365 » (globale) et le planning Excel de l'équipe sur SharePoint | Absences et télétravail, calendrier de l'équipe | Tout le monde au bureau, pas de calendrier |
| La CLI `claude` connectée à claude.ai, avec le connecteur Microsoft 365, et Azure CLI connecté | Console Support : lire le canal Teams des demandes et répondre en fil | Ordinateur du boss normal, pas de console |

</details>

macOS ou Linux (Windows n'est pas testé). Pour développer : Node 20 ou plus (tests) et la CLI `claude` (plan depuis un croquis en local).

```sh
git clone https://github.com/barberemi/pixel-bureau.git && cd pixel-bureau
python3 tools/install.py --dry-run   # voir ce qui serait créé
python3 tools/install.py             # installation interactive, relançable sans doublon
python3 tools/install.py --rattacher # refaire seulement les agents (personnages du pack) et les pages de l'écran mural
```

L'installateur demande ton équipe (une équipe neuve avec le plan type par défaut, ou un profil de `teams/`, ou le dossier de ton équipe hors du dépôt, un « pack d'équipe », réservés aux membres de leur organisation GitHub quand ils en nomment une), qui tu es (tu prends le bureau du boss), le plan du bureau (les [habillages](guide/habillages.md) Darkmode et Newsroom, ou celui de ton pack) et le thème de la page, ton board Jira (il en lit les colonnes et te propose comment classer chaque statut), tes dépôts et workflows de déploiement, à quel workflow de ton Kronn rattacher chaque agent et, si tu veux, quels workflows mettre sur les boutons des fiches ([Brancher tes workflows](guide/equipe.md#7-brancher-tes-workflows)), les pages Kronn à montrer sur l'écran mural et, si tu veux, ton courrier (comptes de l'appli Mail du Mac, Gmail ou autre par IMAP), et sur Mac une notification quand une décision t'attend, puis crée la page, ses datasets, ses workflows (sans ceux de Jira, de Microsoft 365 ou du courrier si tu ne les branches pas) et, si tu les acceptes, des modèles d'agents (revue de PR à la demande ou en cron, réestimer, issue GitHub, créer un ticket Jira, m'affecter un ticket, env de branche d'une PR), plus deux Quick Prompts dans **ton** Kronn, écrit `bureau.config.json` (jamais commité) et lance un premier rafraîchissement. Ouvre ensuite Kronn > Pages > « Le Bureau ». Aucun secret n'est stocké : les connexions sont référencées par leur id Kronn.

| Action | Commande |
| --- | --- |
| Mettre à jour | `git pull && python3 tools/upgrade.py` (sans question : sauvegarde la config, crée ce qui manque, publie les workflows puis la page ; `--dry-run` pour voir avant) |
| Ajouter un modèle facultatif | `python3 tools/install.py` (il propose ceux pas encore installés) |
| Désinstaller | `python3 tools/uninstall.py --dry-run`, puis sans `--dry-run` |
| Tester | `sh tools/test.sh` (Node 20+, aucune dépendance npm) |

Pour modifier la page ou les workflows : [guide/developpement.md](guide/developpement.md).

## Ton équipe

Le Bureau de ton équipe, dans tes bureaux : ses collègues, leur apparence, le plan de l'étage depuis un croquis ou une photo, les couleurs de ton entreprise, le tout dans un dossier privé à ton équipe, hors de ce dépôt. Pas à pas, avec l'équipe de la démo en exemple, jusqu'à brancher tes workflows : [guide/equipe.md](guide/equipe.md). Les habillages publics (thème et plan du même nom : Darkmode, Newsroom), leur galerie et comment en proposer un : [guide/habillages.md](guide/habillages.md).

## Contribuer

Bug, idée ou dette : ouvre une issue avec son formulaire. Pour proposer un changement : une branche, une PR avec le modèle proposé, la CI verte, puis un merge en squash. Le circuit et les règles du dépôt sont dans [CONTRIBUTING.md](CONTRIBUTING.md), le code de conduite dans [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md). Une faille de sécurité : jamais dans une issue, voir [SECURITY.md](SECURITY.md). Les changements de chaque version : [CHANGELOG.md](CHANGELOG.md).

## Licence et crédits

Le code est sous licence [GNU AGPL 3.0](LICENSE), comme Kronn. Les sprites viennent du [Universal LPC Spritesheet Character Generator](https://liberatedpixelcup.github.io/Universal-LPC-Spritesheet-Character-Generator) (CC-BY-SA 3.0 / GPL 3.0 / OGA-BY 3.0 selon les calques) et la police pixel est [Press Start 2P](https://fonts.google.com/specimen/Press+Start+2P) de CodeMan38 (SIL Open Font License 1.1) : chaque artiste, calque par calque, est crédité dans [CREDITS.md](CREDITS.md), généré par `python3 sprites/credits.py`. Captures : page de démo.

Personnages : la démo et les agents sont un clin d'œil de fan à *The Office* (Dunder Mifflin, Michael, Dwight, Jim…), les hérauts à Yoda (*Star Wars*) et à Gandalf (*Le Seigneur des anneaux*). Ces noms et ces personnages appartiennent à leurs ayants droit (NBCUniversal, Lucasfilm, Tolkien Estate) ; Le Bureau n'a aucun lien avec eux, ni leur approbation, et n'en fait aucun usage commercial.
