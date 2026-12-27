#!/bin/sh
# Tests de la page : logique JS (node --test, sans dépendance npm), tests Python (tools/unittests.py) puis contrôle de fumée de la page assemblée.
#   sh tools/test.sh                  # tests + smoke statique
#   sh tools/test.sh --chrome         # + chargement dans Chrome headless et régression visuelle (websocket-client et pillow : .venv/bin/python)
#   sh tools/test.sh --partie=code    # seulement les tests JS et Python ; --partie=page : seulement la page
#                                     # la CI lance en parallèle page, code-1 (JS et une moitié des tests Python) et code-2 (l'autre moitié)
set -e
cd "$(dirname "$0")/.."
PARTIE=tout CHROME= PART=
for a in "$@"; do
  case "$a" in
    --chrome) CHROME=--chrome ;;
    --partie=code|--partie=page) PARTIE=${a#--partie=} ;;
    --partie=code-1|--partie=code-2) PARTIE=code PART=${a#--partie=code-} ;;
    *) echo "option inconnue : $a" >&2; exit 2 ;;
  esac
done
if [ "$PARTIE" != page ]; then
  if [ "$PART" != 2 ]; then node --test tests/*.test.js; fi
  python3 -W error::ResourceWarning tools/unittests.py ${PART:+--part=$PART/2}   # tous les tests/test_*.py, en parallèle (un processus par cœur)
fi
[ "$PARTIE" = code ] && exit 0
PY=python3
[ -x .venv/bin/python ] && PY=.venv/bin/python
"$PY" tools/smoke.py $CHROME
"$PY" tools/smoke.py --empty $CHROME   # installation neuve : équipe neuve, plan type, sans démo
"$PY" tools/demo.py $CHROME   # la démo publique guidée ; --chrome : la visite jouée au clic, sur trois tailles d'écran
if [ -n "$CHROME" ]; then "$PY" tools/visual.py; fi   # régression visuelle (KT-57) : stricte sur la plateforme des références
