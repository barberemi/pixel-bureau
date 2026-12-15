// Le HUD, panneau Récap (86-hud-recap.js) : écran de fin de niveau sur recapData (69-recap.js), moments forts du fil en
// « Important », ce qui reste à faire ; chaque reste mène où il se règle.
'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const {load} = require('./helpers/page.js');

function page() {
  const p = load(), J = c => JSON.parse(p.run('JSON.stringify(' + c + ')'));
  p.run(`T = DAY0 + 11 * 36e5; setMode('pause'); renderFeed();
    var BODY = {innerHTML: '', scrollTop: 0, firstElementChild: {}, querySelector: () => null, querySelectorAll: () => [], contains: () => false};
    var CALLS = []; select = k => CALLS.push(['select', k]); openKanban = () => CALLS.push(['kanban']); delete HUD.panels.kanban; // la fenêtre de la page (sans panneau Kanban du HUD)
    var clickOn = data => { const el = {dataset: data, hasAttribute: () => false};
      BODY.firstElementChild.onclick({target: {closest: s => s === '.lk' ? null : el}, preventDefault() {}, stopPropagation() {}}); };`);
  return {p, J};
}

test('enregistré (R, menu pause), il se dessine sur la démo : six compteurs, étoiles, moments forts, reste à faire', () => {
  const {p, J} = page();
  assert.equal(J('HUD_KEYS.r'), 'recap');
  assert.ok(J('hudMenuItems().some(x => x[0] === "recap")'));
  p.run(`HUD.panel = 'recap'; HUD.panels.recap.render(BODY);`);
  const h = J('BODY.innerHTML'), d = J('recapData(T)');
  assert.equal((h.match(/class="rc-t /g) || []).length, 6);
  assert.match(h, new RegExp(`<b>${d.merged.length}</b><span>PR mergées</span>`));
  assert.match(h, /Ta journée jusqu(&#39;|')à 11:00/);
  assert.equal((h.match(/<i class="(off)?">⭐<\/i>/g) || []).length, 3);
  assert.equal((h.match(/class="rc-r[ "]/g) || []).length, J('HRC.moments.length'));
  assert.ok(J('HRC.moments.length') > 0 && J('HRC.moments.length') <= 7);
  assert.match(h, /✋<\/span><span><b>\d+ validations? t(&#39;|')attend/);
  assert.match(h, /échecs à regarder<\/b><small>Creed ×11/);
  assert.doesNotMatch(h, /—|✕|role="dialog"/);
  p.run('HUD.panels.recap.close();');
  assert.equal(J('HRC.body'), null);
});

test('« Voir » ouvre la fiche de l\'agent qui échoue le plus, « Décider » déplie « À toi », « Kanban » ouvre le Mur', () => {
  const {p, J} = page();
  const todo = () => J('HRC.todo.map(q => q.go)');
  p.run(`HUD.panel = 'recap'; HUD.panels.recap.render(BODY);`);
  p.run(`clickOn({rcq: '${todo().indexOf('Voir')}'});`);
  assert.deepEqual(J('CALLS'), [['select', J('chars.find(c => c.name === "Creed" && !c.person).key')]]);
  assert.equal(J('HUD.panel'), null);
  p.run(`HUD.collapsed.add('toi'); HUD.panel = 'recap'; HUD.panels.recap.render(BODY);`);
  p.run(`clickOn({rcq: '${todo().indexOf('Décider')}'});`);
  assert.equal(J('HUD.collapsed.has("toi")'), false);
  p.run(`CALLS.length = 0; HUD.panel = 'recap'; HUD.panels.recap.render(BODY);`);
  p.run(`clickOn({rcq: '${todo().indexOf('Kanban')}'});`);
  assert.deepEqual(J('CALLS'), [['kanban']]);
  p.run(`immB.register('kanban', {render(){}}); HUD.panel = 'recap'; HUD.panels.recap.render(BODY);`);
  p.run(`clickOn({rcq: '${todo().indexOf('Kanban')}'});`);
  assert.equal(J('HUD.panel'), 'kanban', 'avec le panneau Kanban du HUD : il s\'ouvre');
});
