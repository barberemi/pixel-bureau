# Le Balrog

Quand il n'y a plus de jetons, les agents s'arrêtent sans rien dire. Le Balrog le dit pour eux : tant que le quota du fournisseur est épuisé, il se tient dans l'allée du RDC et son fouet de feu tient tout le cadre.

![Le Balrog sorti de sa faille, son fouet de feu autour du cadre du RDC](../img/balrog.png)

## Ce qu'on voit

- **Il arrive** (25 secondes) : le fouet de feu fait le tour du cadre, le sol de l'allée se fend, il sort de la faille.
- **Tant que le quota est épuisé** : il reste là, les lumières baissées, la corde de feu sur tout le pourtour. Un coup de fouet toutes les quatre minutes. Le bandeau du haut dit quel fournisseur est bloqué et l'heure de retour qu'il a annoncée : « 🔥 Plus de jetons · Claude Code · retour annoncé à 18:00 ».
- **Les jetons reviennent** : le canard quitte sa promenade avec un jeton dans le bec, vient le poser devant lui (« Coin. »). Le Balrog regarde la pièce, la ramasse, hoche la tête (« Le compte est bon. ») et redescend. Le fouet se retire du cadre, la faille se referme, le canard repart d'où il venait.

![Le canard pose son jeton devant le Balrog](../img/balrog-canard.png)

L'arrivée et le départ ont chacun leur ligne dans le [fil](04-fil-et-recap.md) et leur passage dans la loupe, qui le cadre en entier (au départ, avec le canard). La galerie des scènes a les deux (« ▶ voir », voir [Rejouer la journée](05-rejouer.md)) : « Le Balrog · plus de jetons » pour son arrivée, « Le canard paye le Balrog » pour son départ. Comme les autres scènes, il se rejoue à son heure.

## Sa fiche

![La fiche du Balrog pendant un blocage](../img/balrog-fiche.png)

Tant qu'il est sorti, il a sa ligne dans « Et aussi », en bas du panneau de droite. Sa fiche s'ouvre de là, d'un clic sur lui dans le plan, ou depuis son nom dans le fil. Elle dit quel fournisseur est bloqué, depuis quelle heure, depuis combien de temps, et l'heure de retour annoncée. Dessous, les blocages du jour, avec l'heure où le canard l'a payé. Une fois reparti, la fiche reste ouvrable depuis le fil.

Avec « réduire les animations » : seulement le bandeau et un cadre fixe, sans le Balrog ni le canard. Sans canard dans le bureau, il redescend seul.

## Régler

Par défaut, seul Claude Code le fait venir. Pour suivre d'autres fournisseurs, ou le retirer, dans le `settings.json` du pack (toute l'équipe) ou dans ton `bureau.config.json` (toi seul, il passe devant le pack) :

```json
"scenes": {
  "balrog": {"fournisseurs": ["ClaudeCode", "Codex"]}
}
```

- Les noms sont ceux de Kronn : `ClaudeCode`, `Codex`, `GeminiCli`, `OpenCode`, `Kiro`, `CopilotCli`, `Vibe`, `Ollama`, `LiteLlm`, `Nvidia`. Il vient dès que l'un de ceux de la liste est bloqué.
- `"balrog": false` : pas de Balrog.

Le quota est celui de ton Kronn : un collègue qui tourne avec un autre fournisseur le règle dans sa propre config.

## D'où viennent les données

Le cron `live` (toutes les minutes, 0 jeton) demande à Kronn l'état du quota de chaque fournisseur : bloqué ou non, et l'heure de retour quand le fournisseur l'a annoncée. Kronn ne dit que l'état du moment : le relevé date lui-même le début et la fin d'un blocage, d'un passage à l'autre.

Kronn ne sait pas combien de jetons il reste, seulement qu'il n'y en a plus : pas de jauge, pas d'alerte avant le blocage.
