// Real orchestration data, separate from decorative orbital animation.
const $=id=>document.getElementById(id);
const mk=(tag,cls,txt)=>{const e=document.createElement(tag);if(cls)e.className=cls;if(txt!==undefined)e.textContent=txt;return e};
const fmt=s=>s?.length===6?s.slice(0,3)+' / '+s.slice(3):s;
const when=t=>t?new Date(t*1000).toLocaleTimeString('fr-FR'):'—';
const pct=v=>Number.isFinite(v)?v.toLocaleString('fr-FR',{maximumFractionDigits:2})+' %':'—';
const cash=(v,c)=>Number.isFinite(v)?new Intl.NumberFormat('fr-FR',{style:'currency',currency:c||'USD'}).format(v):'—';
const labels={ready:'Opérationnel',running:'En cours',waiting:'En attente',locked:'Ordres verrouillés',degraded:'Partiel',error:'Erreur',starting:'Initialisation',done:'Analyse terminée',not_validated:'Non validé',above_confirmed_floors:'Au-dessus des seuils saisis',breach:'Seuil atteint',incomplete:'Contrôle incomplet',unavailable:'Indisponible',stale:'Ancien',fresh:'Récent',clock_offset:'Horloge décalée'};
const pretty=k=>labels[k]||k||'En attente';
const sym=()=>Object.keys(data?.markets||{}).length?Object.keys(data.markets):['EURUSD','GBPJPY','GER40.cash','XAUEUR'];
let data=null,seen=null,agentSeen=null,busy=false,view=null,renderKey='',credentialLoaded=false;
const core=$('neural').closest('article');
const panel=mk('section','qn-sync-panel');
const title=mk('div','qn-sync-head');title.append(mk('strong','','CYCLE DES NOYAUX'),mk('span','state-badge','INITIALISATION'));panel.append(title);
const statuses=mk('div','qn-sync-cores'),events=mk('div','qn-sync-events');
const next=mk('p','muted','Attente du serveur...');
const history=mk('details','qn-sync-details'),historyBody=mk('div','qn-sync-history');history.append(mk('summary','','Historique des transferts'),historyBody);
panel.append(statuses,next,events,history);core.append(panel);
const riskBox=$('risk-panel'),riskBackend=mk('div','notice','Risk Master : initialisation'),save=mk('button','qn-primary','Confirmer les seuils FTMO du jour');
save.type='button';riskBox.append(save,riskBackend);
save.onclick=async()=>{
 const daily=Number($('daily-floor').value),total=Number($('total-floor').value);
 if(!Number.isFinite(daily)||!Number.isFinite(total)||daily<=0||total<=0){riskBackend.textContent='Renseigne les deux planchers exacts dans la devise du compte.';return}
 save.disabled=true;
 try{const r=await fetch('/api/nexus/risk',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({daily,total}),signal:AbortSignal.timeout(25000)});const d=await r.json();if(!r.ok||!d.ok)throw Error(d.error||'Échec');riskBackend.textContent='Seuils confirmés pour '+d.day+' en '+d.currency+'.';await refresh()}
 catch(e){riskBackend.textContent=e.message}
 finally{save.disabled=false}
};
function renderRisk(){
 const risk=data?.risk;if(!risk)return;
 const l=risk.limits;
 if(l&&!credentialLoaded){credentialLoaded=true;const dt=Object.fromEntries(new Intl.DateTimeFormat('fr-FR',{year:'numeric',month:'2-digit',day:'2-digit',timeZone:'Europe/Paris'}).formatToParts(new Date()).map(x=>[x.type,x.value]));const today=dt.year+'-'+dt.month+'-'+dt.day;if(l.day===today){$('daily-floor').value=l.daily;$('total-floor').value=l.total;$('daily-floor').dispatchEvent(new Event('input'))}}
 riskBackend.className='notice '+(risk.status==='breach'?'danger':risk.status==='above_confirmed_floors'?'ok':'');
 riskBackend.replaceChildren(mk('strong','','Risk Master · '+pretty(risk.status)),mk('p','muted','Exécution verrouillée · contrôle indicatif, hors gaps et frais futurs. Dernier contrôle : '+when(risk.checked)+''));
 if(Number.isFinite(risk.projected_equity)){riskBackend.append(mk('p','','Marge journalière : '+cash(risk.daily_headroom,risk.currency)+' · Marge totale : '+cash(risk.total_headroom,risk.currency)))}
 for(const reason of risk.reasons||[])riskBackend.append(mk('div','muted',reason))
}
function renderCore(){
 if(!data)return;
 const badge=title.lastChild;badge.textContent=pretty(data.status)+' · '+(data.stage||'');badge.className='state-badge '+(data.status==='ready'?'positive':'warn');
 statuses.replaceChildren(...[['A','Analyse'],['B','Contrôle'],['C','Orchestration']].map(([key,label])=>{const box=mk('div','qn-sync-core');box.append(mk('small','',key+' · '+label),mk('strong','',pretty(data.cores?.[key])));return box}));
 next.textContent=data.status==='running'?'Cycle en cours · '+(data.stage||''):('Dernier cycle : '+when(data.updated)+' · Prochain contrôle : '+when(data.next_check));
 const transferRow=e=>{const row=mk('div','qn-transfer-row');row.append(mk('b','',e.source+' → '+e.destination),mk('span','',e.label),mk('small','',when(e.at)));return row};
 events.replaceChildren(...(data.events||[]).slice(-4).reverse().map(transferRow));historyBody.replaceChildren(...(data.events||[]).slice().reverse().map(transferRow));
 if(!events.children.length)events.append(mk('p','muted','En attente du premier transfert journalisé.'));
 const recent=data.events||[];
 if(seen!==null)for(const e of recent.filter(x=>x.seq>seen&&Date.now()/1000-x.at<15))window.dispatchEvent(new CustomEvent('nexus:transfer',{detail:e}));
 if(recent.length)seen=Math.max(seen||0,...recent.map(x=>x.seq));else if(seen===null)seen=0;
 const collective=data.collective;
 if(collective?.status==='ready'){
   if(agentSeen!==null)for(const route of collective.routes||[])if(route.seq>agentSeen&&Date.now()/1000-route.at<=45)window.dispatchEvent(new CustomEvent('nexus:agent-transfer',{detail:route}));
   agentSeen=collective.last_seq;
 }
}
function details(label,body){const d=mk('details','qn-sync-details');d.append(mk('summary','',label),body);return d}
function marketCard(s,r){
 const c=mk('article','qn-sync-market');const row=mk('div','qn-sync-head');row.append(mk('h3','',fmt(s)),mk('span','state-badge',r?.ok?pretty(r.quote_state):'En attente'));c.append(row);
 if(!r?.ok){c.append(mk('p','muted',r?.error||'Analyse en cours.'));return c}
 const f=r.features;
 c.append(mk('div','qn-sync-price',String(f.close)),mk('small','muted','M15 · '+f.count+' bougies clôturées · '+new Date(f.last_bar*1000).toLocaleString('fr-FR',{timeZone:'UTC'})+' UTC brut MT5'));
 if(r.ai){c.append(mk('p','','Tendance : '+r.ai.tendance),mk('p','','Volatilité : '+r.ai.volatilite),mk('p','muted',r.ai.limites))}
 else c.append(mk('p','muted','Synthèse Qwen3 en attente ou indisponible.'));
 const indicators=mk('div','qn-sync-strategies');
 for(const a of r.strategies||[]){const item=mk('div','qn-sync-strategy');const bt=r.backtest?.[a.id]?.validation;item.append(mk('span','',a.name),mk('strong',a.signal==='HAUSSIER'?'positive':a.signal==='BAISSIER'?'bid':'muted',a.signal),mk('small','muted',bt?.trades?pct(bt.win_rate)+' gagnants historiques · '+bt.trades+' tests':'Pas de test directionnel'));indicators.append(item)}
 c.append(details('9 stratégies · résultats historiques nets',indicators));
 const macro=mk('div','');
 const m=r.macro||{},sent=m.sentiment||{};macro.append(mk('p','','FinBERT : '+pretty(m.finbert_status)+' · '+(sent.positive||0)+' positif(s), '+(sent.neutral||0)+' neutre(s), '+(sent.negative||0)+' négatif(s)'));
 macro.append(mk('p','muted','Titres ≤72 h · sentiment du texte, pas direction du marché.'));
 for(const e of m.events||[])macro.append(mk('p','',new Date(e.time).toLocaleTimeString('fr-FR',{hour:'2-digit',minute:'2-digit',timeZone:'Europe/Paris'})+' · '+e.currency+' · '+e.title));
 if(!m.events?.length)macro.append(mk('p','muted','Aucune annonce détectée aujourd’hui dans les sources disponibles.'));
 if(m.missing_currencies?.length)macro.append(mk('p','off','Couverture manquante : '+m.missing_currencies.join(', ')));
 for(const h of (m.headlines||[]).slice(0,4))macro.append(mk('p','muted',h.source+' · '+h.label+' · '+h.title));
 c.append(details('FinBERT et annonces',macro));
 const mry=r.memory||{};c.append(mk('small','muted','BGE-M3 : '+pretty(mry.status)+' · '+(mry.indexed||0)+' en mémoire · '+(mry.historical?.length||0)+' antérieur(s) retrouvé(s)'));
 return c;
}
function collectiveView(){
 const block=mk('section','qn-collective');
 block.append(mk('h2','','Mémoire collective & adaptation'));
 const c=data?.collective;
 if(!c){block.append(mk('p','muted','Attente du premier cycle collectif.'));return block}
 const counts=mk('div','qn-sync-cores');
 for(const [label,value] of [['Échanges enregistrés',c.total_messages],['Bougies évaluées',c.evaluated],['Recherches historiques',c.historical_runs]]){
   const b=mk('div','qn-sync-core');b.append(mk('small','',label),mk('strong','',String(value??'—')));counts.append(b)
 }
 block.append(counts,mk('p','muted',(c.pending??0)+' observation(s) sans résultat · aucune bougie inventée · ordres verrouillés.'));
 const grid=mk('div','qn-sync-grid');
 const status={candidate_for_review:'Candidat à examiner',candidate_rejected:'Candidat rejeté',no_positive_training_candidate:'Aucun candidat positif',insufficient_history:'Historique insuffisant'};
 for(const s of sym()){
   const r=data?.markets?.[s],h=r?.historical_learning,o=r?.collective_memory?.observations||{};
   const card=mk('article','qn-sync-market');
   card.append(mk('h3','',fmt(s)),mk('strong','',status[h?.status]||'En attente'));
   const total=Object.values(o).reduce((a,v)=>a+v.count,0),losses=Object.values(o).reduce((a,v)=>a+v.losses,0);
   card.append(mk('p','muted',total+' signaux observés · '+losses+' non gagnants (hors backtest)'));
   if(h?.comparison){
     const rows=mk('div','qn-sync-strategies');
     for(const [k,l] of [['train','Apprentissage'],['validation','Validation'],['holdout','Test final']]){
       const z=h.comparison[k],row=mk('div','qn-sync-strategy');
       row.append(mk('span','',l),mk('strong','',pct(z?.baseline?.net_pct)),mk('small','muted','Candidat : '+pct(z?.candidate?.net_pct)));rows.append(row)
     }
     card.append(mk('p','muted','Rendement net historique · référence / candidat'),rows,
       mk('p','muted','Candidat : '+(Object.keys(h.candidate_weights||{}).join(', ')||'aucun')+' · '+h.opportunities+' opportunités · '+h.cost_bps+' pb de coûts hypothétiques'));
     const detail=mk('div','qn-sync-strategies');
     for(const [key,v] of Object.entries(h.training||{})){const item=mk('div','qn-sync-strategy');item.append(mk('span','',key),mk('strong',v.net_pct>=0?'positive':'bid',pct(v.net_pct)),mk('small','muted',v.wins+' gagnants / '+v.losses+' non gagnants'));detail.append(item)}
     card.append(details('Erreurs par stratégie · apprentissage',detail))
   }
   grid.append(card)
 }
 block.append(grid,mk('p','muted','Comparaison de portefeuilles de stratégies à exposition fractionnée, pas une probabilité ni un ordre. Les poids opérationnels ne sont pas modifiés.'));
 const journal=mk('div','qn-sync-history');
 for(const e of c.recent||[]){const row=mk('div','qn-transfer-row');row.append(mk('b','',e.source+' → '+e.destination),mk('span','',fmt(e.symbol||'')+' · '+e.summary),mk('small','',when(e.at)));journal.append(row)}
 block.append(details('Journal des échanges individuels',journal));
 return block
}
function renderView(force=false){
 if(!view||!view.isConnected)return;
 const key=[data?.cycle_id,data?.stage,data?.updated,data?.status,data?.collective?.last_seq,data?.error,JSON.stringify(data?.risk?.limits)].join('|');
 if(!force&&renderKey===key)return;renderKey=key;
 const open=[...view.querySelectorAll('details')].map(e=>e.open);
 const kind=view.dataset.kind;
 view.replaceChildren();
 if(kind==='agents'){
   view.append(mk('h1','','Agents financiers · Qwen3'),mk('p','qn-lead','4 marchés · 9 stratégies · cycle commun de 180 secondes'));
   const state=mk('div','qn-sync-head');state.append(mk('strong','','Qwen3 : '+pretty(data?.ai?.status)),mk('span','state-badge',pretty(data?.status)));
   view.append(state);
   if(data?.ai?.error)view.append(mk('p','off',data.ai.error));
   const cards=mk('div','qn-sync-grid');for(const s of sym())cards.append(marketCard(s,data?.markets?.[s]));view.append(cards);
   view.append(mk('p','muted','Les taux de réussite sont observés sur le bloc final du backtest, avec des coûts hypothétiques de 4 pb. Ils ne prédisent pas un gain futur. Aucun ordre exécuté.'));
 }else{
   view.append(mk('h1','','Mémoire collective · BGE-M3'),mk('p','qn-lead',(data?.stored_cycles??'—')+' cycles journalisés dans SQLite'),collectiveView());
   const cards=mk('div','qn-sync-grid');for(const s of sym()){const m=data?.markets?.[s]?.memory||{};const c=mk('article','qn-sync-market');c.append(mk('h3','',fmt(s)),mk('strong','',pretty(m.status)),mk('p','', (m.indexed||0)+' vecteur(s) · '+(m.dimensions||'—')+' dimensions'),mk('p','muted',m.current_indexed?'Cycle courant indexé':'Indexation non confirmée'));for(const x of m.historical||[])c.append(mk('p','muted','Antérieur : '+new Date(x.bar*1000).toLocaleString('fr-FR')+' · similarité '+x.score));if(m.error)c.append(mk('p','off',m.error));cards.append(c)}view.append(cards);
 }
 [...view.querySelectorAll('details')].forEach((e,i)=>e.open=open[i]||false);
}
$('nav').addEventListener('click',e=>{
 const name=e.target.closest('button[data-page]')?.dataset.page;if($('nav').classList.contains('editing'))return;
 if(name==='Agents IA'||name==='Mémoire'){view=mk('section','qn-research');view.dataset.kind=name==='Agents IA'?'agents':'memory';$('page').replaceChildren(view);renderView(true)}else view=null;
});
function connection(){
 const a=data?.ai;
 for(const row of document.querySelectorAll('#connections .line,#page .line')){
   if(row.textContent.startsWith('Ollama')){const b=mk('span',a?.connected?'positive':'off',a?.connected?'Qwen3 · '+pretty(a.status):'Vérification / indisponible');row.replaceChildren(document.createTextNode('Ollama '),b)}
 }
}
window.nexusAgentDetail=(name)=>{
 const m=data?.markets?.[window.quantumMarkets?.active]||data?.markets?.EURUSD;
 if(!data)return 'Cycle Nexus en cours de chargement.';
 const peer=(data.collective?.recent||[]).find(e=>e.source===name||e.destination===name);
 if(peer)return name+' · '+fmt(peer.symbol||'')+' · '+peer.source+' → '+peer.destination+' · '+peer.summary+' · '+when(peer.at);
 if(name==='OLLAMA')return 'Qwen3 : '+pretty(data.ai?.status)+' · '+(Object.keys(data.ai?.results||{}).length)+' synthèse(s)';
 if(['OPENAI','CLAUDE','GROK'].includes(name))return name+' : non utilisé dans le cycle local.';
 if(['RISQUE','GUARDIAN','EXECUTION','AUDIT','CORE'].includes(name))return name+' · '+pretty(data.risk?.status)+' · ordres verrouillés · cycle '+(data.cycle_id||'').slice(0,8);
 if(name==='MACRO'||name==='SENTIMENT')return name+' · '+fmt(m?.symbol)+' · '+(m?.macro?.events?.length||0)+' annonce(s) · FinBERT '+pretty(m?.macro?.finbert_status);
 if(name==='STRATEGIE')return 'Stratégies · '+fmt(m?.symbol)+' · '+(m?.strategies?.length||0)+' règles évaluées';
 return name+' · '+fmt(m?.symbol)+' · '+(m?.features?.count||0)+' bougies · '+pretty(m?.quote_state);
};
async function refresh(){
 if(busy)return;busy=true;
 try{const r=await fetch('/api/nexus',{cache:'no-store',signal:AbortSignal.timeout(7000)});if(!r.ok)throw Error('API indisponible');data=await r.json();window.nexusState=data;renderCore();renderRisk();renderView();connection()}
 catch(e){title.lastChild.textContent='SERVEUR INDISPONIBLE';next.textContent='Impossible de vérifier le cycle. Les derniers résultats ne sont pas actualisés.';statuses.replaceChildren();if(view?.isConnected&&!view.querySelector('.qn-offline'))view.prepend(mk('p','off qn-offline','Connexion au cycle indisponible.'))}
 finally{busy=false}
}
refresh();setInterval(refresh,3000);
