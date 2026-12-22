// ---------- Phyllis : le temps gagné par l'IA sur un ticket (modèle ai_time), au RDC ----------
// L'agent qui incarne ai_time (team/agents.json, model « ai_time » ; CFG.action_wf.ai_time), que tu le lances ou que la
// mise en prod le fasse à sa fin. Sa fiche liste tes tickets terminés du sprint pas encore estimés (label de suivi
// absent : ai_fb, cron équipe), chacun avec son bouton : le même lancement que sur la fiche du ticket (62-ticket.js).
const AIT_MAX=6;
const aitIs=c=>{const w=String((CFG.action_wf||{}).ai_time||'').slice(0,8);
  return !!c&&!c.person&&!c.visitor&&!c.temp&&!!w&&(c.wf||[]).includes(w);};
// tes tickets terminés : {todo: à estimer (seulement ceux que le bouton sait lancer, dataset actions), done: déjà estimés}
function aitTickets(){
  const me=chars.find(c=>c.boss), l=((me&&me.team&&me.team.tickets)||[]).filter(t=>t.cat==='done');
  const known=new Set(((ACTS&&ACTS.tickets)||[]).map(t=>t.key));
  return {todo:l.filter(t=>!t.ai_fb&&known.has(t.key)),done:l.filter(t=>t.ai_fb).length};
}
function aitBlock(side,c){
  if(!aitIs(c)||!ACTIONS.ai_time||TV)return;
  const {todo,done}=aitTickets(), box=foldSection(side,'aitime','⏱ À estimer',todo.length,true);
  const p=document.createElement('div');p.className='note';
  p.textContent=(todo.length?'Tes tickets terminés du sprint, sans leur temps gagné par l\'IA.':'Rien à estimer : aucun ticket terminé sans son temps gagné par l\'IA.')+
    (done?' '+plural(done,'déjà estimé','déjà estimés')+'.':'');
  box.appendChild(p);
  for(const t of todo.slice(0,AIT_MAX)){
    const host=launchBlock(box,{action:'bureau-aitime',bind:{key:t.key},name:t.key,sub:t.summary||'',label:'⏱ Estimer',title:'Temps gagné IA sur '+t.key});
    if(!host)continue;
    host.className+=' rl-card'; // en carte de l'appli, comme ▶ Lancer (55-actions.js)
    const n=host.querySelector('.note');if(n)n.textContent=''; // une seule note, en bas
  }
  if(todo.length>AIT_MAX)box.insertAdjacentHTML('beforeend',`<div class="note">Et ${plural(todo.length-AIT_MAX,'autre','autres')} : depuis la fiche du ticket, au Mur Kanban.</div>`);
  if(todo.length)box.insertAdjacentHTML('beforeend',`<div class="note">${KM_NOTE}</div>`);
}
