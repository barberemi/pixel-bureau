// tour UI, lot B (2026-12) : le fil avec les têtes (comme le journal de l'appli de poche), la mini-frise des tuiles Prod et
// Agents, les décisions d'une gate l'une sous l'autre, la frise du temps et « Replier »
'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const path = require('path');
const {load} = require('./helpers/page.js');

const SRC = path.join(__dirname, '..', 'page', 'src');
const read = f => fs.readFileSync(path.join(SRC, f), 'utf8');
const p = load(), J = c => JSON.parse(p.run('JSON.stringify(' + c + ')'));

test('fil : la tête de qui agit, sinon l\'icône ou le signe qui ouvre la ligne passe dans le cadre', () => {
  p.run(`globalThis.__pu=portraitUrl;portraitUrl=c=>c.key==='pam'?'data:image/png;base64,pam':'';`);
  try {
    const pam = J(`feedAv({c:{key:'pam',name:'Pam'},txt:'⇡ <b>Pam</b> merge'})`);
    assert.match(pam.av, /^<img class="fav" src="data:image\/png;base64,pam" alt="Pam">$/);
    assert.equal(pam.txt, '⇡ <b>Pam</b> merge', 'avec une tête, le texte garde son icône');
    const mep = J(`feedAv({txt:'🚀 <code>17.107.1</code> part en prod'})`);
    assert.equal(mep.av, '<span class="fav ic" aria-hidden="true">🚀</span>');
    assert.equal(mep.txt, '<code>17.107.1</code> part en prod');
    const pr = J(`feedAv({txt:'<span class="up">⇡</span> deangelovickers merge'})`);
    assert.equal(pr.av, '<span class="fav ic" aria-hidden="true"><span class="up">⇡</span></span>');
    assert.equal(pr.txt, 'deangelovickers merge');
    const vide = J(`feedAv({txt:'<b>Rien</b> devant'})`);
    assert.equal(vide.av, '<span class="fav ic" aria-hidden="true"></span>');
    J('FEED_WAIT=false');
    J(`feedAv({c:{key:'jim',name:'Jim'},txt:'✅ Jim'})`);
    assert.equal(J('FEED_WAIT'), true, 'portrait pas prêt : le fil se redessinera');
  } finally { p.run('portraitUrl=__pu;FEED_WAIT=false;'); }
});

test('mini-frise des agents : runs lancés par heure, 7 h à 21 h élargie au besoin, rouge pour une heure avec échec', () => {
  const H = h => `parisMidnight(Date.UTC(2026,9,1,12))+${h}*3600e3`;
  p.run(`globalThis.__D=DATA;DATA={runs:[{_s:${H(8.2)},_e:${H(8.3)},status:'Success'},{_s:${H(8.5)},_e:${H(8.6)},status:'Failed'},
    {_s:${H(10.1)},_e:${H(10.2)},status:'Success'},{_s:${H(22.5)},status:'Running'}]};`);
  try {
    const all = J(`agentDay(${H(23)})`);
    const bars = all.match(/<i[^>]*>/g);
    assert.equal(bars.length, 23 - 7, 'de 7 h à 23 h : un run à 22 h élargit la frise');
    assert.match(bars[1], /class="ko"/, '8 h : un échec');
    assert.match(bars[1], /height:100%/, '8 h : deux runs, la plus haute');
    assert.match(bars[3], /class="" style="height:50%"/, '10 h : un run réussi');
    assert.match(bars[0], /class="z"/, '7 h : rien');
    assert.match(all, /<span>7h<\/span><span>15h<\/span><span>23h<\/span>/);
    assert.equal((J(`agentDay(${H(9)})`).match(/class="ko"/g) || []).length, 1, 'rejouée à 9 h : seulement ce qui avait commencé');
    p.run('DATA={runs:[]};');
    assert.equal(J(`agentDay(${H(9)})`), '', 'aucun run : pas de frise');
  } finally { p.run('DATA=__D;'); }
});

test('mini-frise de la prod : chaque MEP posée à son heure, verte en prod, rouge en échec', () => {
  const iso = h => new Date(J(`parisMidnight(Date.UTC(2026,9,1,12))`) + h * 3600e3).toISOString();
  const html = J(`prodDay([{phase:'done',m:{tag:'1.0',prod:{start:'${iso(10.4)}',end:'${iso(10.7)}'}}},
    {phase:'failed',m:{tag:'1.1',prod:{start:'${iso(14)}'}}},{phase:'released',m:{tag:'1.2'}}])`);
  const b = html.match(/<b[^>]*>/g);
  assert.equal(b.length, 2, 'une MEP sans prod (seulement publiée) n\'a pas encore d\'heure');
  assert.match(b[0], /class="ok" style="left:26\.4%"/);
  assert.match(b[1], /class="ko" style="left:50\.0%"/);
  assert.equal(J('prodDay([])'), '');
});

test('styles : décisions l\'une sous l\'autre, désactivé hachuré, frise remplie, « Replier » à droite, portraits cadrés', () => {
  const css = read('styles.css'), pix = read('pixel.css');
  assert.match(css, /\.gatecard \.gq\{display:grid;grid-template-columns:1fr;/);
  assert.match(css, /\.sp-act\{display:flex;flex-direction:column;align-items:stretch/);
  assert.match(css, /#feed \.ev\[data-i\] \.fav\{[^}]*border:2px solid #000;background:var\(--chip\)/);
  assert.match(css, /#feed \.ev\[data-i\]::before\{[^}]*background:var\(--rule\)/);
  assert.match(pix, /button\[data-px\]:disabled[^{]*\{[^}]*opacity:1;[^}]*repeating-linear-gradient/);
  assert.match(pix, /#slider\{[^}]*var\(--p,0%\)/);
  assert.match(read('80-input.js'), /slider\.style\.setProperty\('--p'/);
  assert.match(pix, /button\.sidefold-btn\{margin:[^}]*auto\}/);
  assert.doesNotMatch(pix, /sidefold-btn\{width:calc\(100%/, '« Replier » ne prend plus toute la largeur');
  assert.match(pix, /\.who canvas\{box-shadow:0 0 0 2px var\(--btn-line\)/);
});
