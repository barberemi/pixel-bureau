// 💬 Demander : la fiche prend le Quick Prompt qui a le droit de lire le workflow de l'agent (by, posé par gates_snapshot.py)
const test = require('node:test');
const assert = require('node:assert/strict');
const {load} = require('./helpers/page.js');
const {withDom} = require('./helpers/fakedom.js');

test('« Demander » : l\'action du projet du workflow, aucun bouton sans droit de lecture', () => {
  const p = load();
  const actions = (by, on) => JSON.parse(withDom(p, () => p.run(`(() => {
    ACTIONS.ask = ${on.ask}; ACTIONS.ask_repo = ${on.repo};
    ASKABLE = [{wf: 'aaaaaaaa-1111', name: 'Agent', ${by ? `by: '${by}'` : ''}}];
    const side = document.createElement('div'), out = [], set = kronnModal;
    kronnModal = (host, b) => out.push(b.getAttribute('data-kronn-action'));
    try { askBlock(side, {name: 'Dwight', wf: ['aaaaaaaa']}); } finally { kronnModal = set; }
    return JSON.stringify(out);
  })()`)));
  const both = {ask: true, repo: true};
  assert.deepEqual(actions('ask', both), ['bureau-ask']);
  assert.deepEqual(actions('ask_repo', both), ['bureau-ask-repo']);
  assert.deepEqual(actions('', both), []);
  assert.deepEqual(actions('ask_repo', {ask: true, repo: false}), []);
});
