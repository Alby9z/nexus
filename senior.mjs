const $=id=>document.getElementById(id);
const desk=window.quantumMarkets;
const pair=s=>s.length===6?s.slice(0,3)+' / '+s.slice(3):s;
const money=(n,c)=>Number.isFinite(n)?new Intl.NumberFormat('fr-FR',{style:'currency',currency:c||'USD',maximumFractionDigits:2}).format(n):'—';
const localTime=t=>new Date(t).toLocaleTimeString('fr-FR',{hour:'2-digit',minute:'2-digit',timeZone:'Europe/Paris'});
const text=(id,v)=>{const e=$(id);if(e)e.textContent=v};
const make=(tag,cls,t)=>{const e=document.createElement(tag);if(cls)e.className=cls;if(t!==undefined)e.textContent=t;return e};
async function get(path,params){const r=await fetch(path+(params?'?'+new URLSearchParams(params):''),{cache:'no-store',signal:AbortSignal.timeout(25000)});const d=await r.json();if(!d.ok)throw Error(d.error||'API indisponible');return d}
function addSymbols(select){for(const s of desk.symbols)select.add(new Option(pair(s),s))}
let account=null,calendar=null,accountBusy=false,calendarBusy=false;
const risk=$('risk-panel');
risk.innerHTML='<div class="risk-status"><strong id="risk-connection">MT5 · vérification</strong><span class="state-badge warn">ORDRES BLOQUÉS</span></div><div class="risk-minis"><div><small>Equity</small><strong id="risk-equity">—</strong></div><div><small>P&L latent</small><strong id="risk-profit">—</strong></div><div><small>Positions</small><strong id="risk-count">—</strong></div><div><small>Risque jusqu’aux SL</small><strong id="risk-stops">—</strong></div></div><div class="risk-config"><label>Plancher journalier FTMO<input id="daily-floor" type="number" min="0" step="0.01" placeholder="Montant du tableau FTMO"></label><label>Plancher de perte totale FTMO<input id="total-floor" type="number" min="0" step="0.01" placeholder="Montant du tableau FTMO"></label></div><div id="risk-verdict" class="notice">Seuils à confirmer dans ton tableau FTMO.</div><details><summary>Positions et limites du contrôle</summary><div id="risk-positions"></div><p class="muted">Planchers absolus d’equity dans la devise du compte, à actualiser selon ton programme FTMO. Estimation au SL hors glissement, commissions futures et gaps. Aucun ordre exécuté.</p></details>';
function riskVerdict(){
 const box=$('risk-verdict');box.className='notice';
 if(!account){box.textContent='Compte indisponible : contrôle bloqué.';box.classList.add('danger');return}
 if(account.unquantified_positions){box.textContent=account.unquantified_positions+' position(s) avec risque inconnu (SL absent ou cotation ancienne). Contrôle incomplet.';box.classList.add('danger');return}
 const a=$('daily-floor').value,b=$('total-floor').value;
 if(!a||!b||!Number.isFinite(+a)||!Number.isFinite(+b)||+a<0||+b<0){box.textContent='Renseigner les deux planchers d’equity exacts affichés dans FTMO, en '+account.currency+'. Conformité non validée.';return}
 const projected=account.equity-(account.additional_stop_loss||0),limit=Math.max(+a,+b),remaining=projected-limit;
 box.textContent='Marge journalière : '+money(projected-(+a),account.currency)+' · Marge totale : '+money(projected-(+b),account.currency)+' après SL estimés. '+(remaining<=0?'SEUIL ATTEINT / DÉPASSÉ.':'Au-dessus des seuils saisis ; contrôle indicatif uniquement.');
 box.classList.add(remaining<=0?'danger':'ok');
}
$('daily-floor').oninput=riskVerdict;$('total-floor').oninput=riskVerdict;
async function refreshAccount(){
 if(accountBusy)return;accountBusy=true;
 try{const a=await get('/api/desk/account');account=a;const c=a.currency;
 const metrics=[['SOLDE MT5',money(a.balance,c)],['EQUITY MT5',money(a.equity,c)],['P&L LATENT',money(a.profit,c)],['MARGE LIBRE',money(a.margin_free,c)],['MARGE UTILISÉE',money(a.margin,c)],['POSITIONS',String(a.positions.length)]];
 const row=$('metrics');row.replaceChildren(...metrics.map(([label,value])=>{const box=make('div','metric');box.append(make('small','',label),make('strong','',value));return box}));
 text('risk-connection',(a.demo?'MT5 DÉMO':'MT5 · compte connecté')+' · '+c);
 text('risk-equity',money(a.equity,c));text('risk-profit',money(a.profit,c));text('risk-count',String(a.positions.length));text('risk-stops',money(a.additional_stop_loss,c));
 const pos=$('risk-positions');pos.replaceChildren();if(!a.positions.length)pos.append(make('p','muted','Aucune position ouverte.'));
 for(const x of a.positions)pos.append(make('div','line',pair(x.symbol)+' '+x.side+' · '+x.volume+' lot(s) · SL : '+(x.sl||'absent')+' · P&L '+money(x.profit,c)+' · risque résiduel '+money(x.additional_loss,c)));
 }catch(e){account=null;text('risk-connection','MT5 indisponible');for(const id of ['risk-equity','risk-profit','risk-count','risk-stops'])text(id,'—');for(const e of $('metrics').querySelectorAll('strong'))e.textContent='—';text('risk-positions',e.message)}
 finally{accountBusy=false;riskVerdict()}
}
const daily=$('daily-calendar');
daily.innerHTML='<div class="calendar-controls"><label>Instrument <select id="news-pair"></select></label><span id="calendar-date" class="muted"></span></div><div id="calendar-events"></div><p id="calendar-coverage" class="muted"></p>';
addSymbols($('news-pair'));$('news-pair').value=desk.active;$('news-pair').onchange=()=>desk.select($('news-pair').value);
function relevant(s){return [s.slice(0,3),s.slice(3,6)].filter(c=>c!=='XAU'&&c!=='BTC')}
function renderCalendar(){
 const s=desk.active,currencies=relevant(s),events=$('calendar-events');$('news-pair').value=s;events.replaceChildren();
 if(!calendar){events.append(make('p','off','Calendrier indisponible ou en chargement.'));return}
 text('calendar-date',calendar.date);
 const records=calendar.events.filter(e=>currencies.includes(e.currency));
 for(const r of records.sort((a,b)=>a.time-b.time)){
   const item=make('div','event-row'),when=make('div','event-time',localTime(r.time));when.append(make('small','',r.currency));
   const desc=make('div','event-desc');desc.append(make('small','',r.source+' · '+(r.kind==='scheduled'?'PROGRAMMÉ':'PUBLIÉ')));
   const link=make('a','',r.title);try{const u=new URL(r.url);if(u.protocol==='https:'){link.href=u.href;link.target='_blank';link.rel='noopener noreferrer'}}catch{}
   desc.append(link);const t=r.title.toLowerCase();const impact=/interest rate|fomc|nonfarm|employment situation|consumer price|\bcpi\b|\bgdp\b|monetary policy|payroll/.test(t)?'high':/retail sales|producer price|\bpmi\b|jobless|industrial production|personal income|trade balance/.test(t)?'medium':/auction|weekly petroleum|consumer credit/.test(t)?'low':'unknown';const folder=make('span','macro-folder '+impact,'');folder.title=({high:'Impact fort estime',medium:'Impact moyen estime',low:'Impact faible estime',unknown:'Impact non classe'})[impact];folder.setAttribute('aria-label',folder.title);item.append(when,folder,desc);events.append(item)
 }
 const selected=Object.entries(calendar.sources).filter(([_,v])=>currencies.includes(v.currency));
 if(!records.length)events.append(make('p','notice','Aucune annonce détectée aujourd’hui dans les sources accessibles pour '+pair(s)+'.'));
 const scheduled=selected.filter(([_,v])=>v.kind!=='published'&&v.ok).map(([k])=>k);
 const unavailable=selected.filter(([_,v])=>!v.ok).map(([k])=>k);
 const missing=currencies.filter(c=>!selected.some(([_,v])=>v.currency===c&&v.kind!=='published'&&v.ok));
 text('calendar-coverage','Calendrier programmé : '+(scheduled.join(', ')||'non disponible')+' · publications : '+(selected.filter(([_,v])=>v.kind==='published'&&v.ok).map(([k])=>k).join(', ')||'aucune source active')+(unavailable.length?' · indisponibles : '+unavailable.join(', '):'')+(missing.length?' · couverture calendrier manquante : '+missing.join(', '):'')+'. Couverture partielle ; aucune garantie d’exhaustivité.');
}
async function refreshCalendar(){if(calendarBusy)return;calendarBusy=true;try{calendar=await get('/api/desk/calendar')}catch{calendar=null}finally{calendarBusy=false;renderCalendar()}}
const calc=$('calculator');
calc.innerHTML='<form id="calc-form" class="eur-calc"><div class="eur-currency"><span>Devise de calcul</span><strong>🇪🇺 &nbsp; EUR · Euro</strong></div><div class="eur-fields"><label>Symbole / Instrument<select id="calc-symbol" required></select></label><label>Perte maximale (€)<input id="calc-budget" type="text" inputmode="decimal" placeholder="Montant en euros" autocomplete="off" required></label><label>Prix d’entrée<input id="calc-entry" type="text" inputmode="decimal" placeholder="Prix d’entrée" autocomplete="off" required></label><label>Prix du stop loss<input id="calc-sl" type="text" inputmode="decimal" placeholder="Prix du stop loss" autocomplete="off" required></label></div><button id="calc-submit" type="submit" class="eur-submit">Calculer</button><div id="calc-result" class="eur-result" role="status" aria-live="polite" hidden></div></form>';
const calcSelect=$('calc-symbol');addSymbols(calcSelect);calcSelect.value=desk.active||'EURUSD';
let calcRevision=0,loadedCatalog=false,catalogBusy=false;
const core=document.querySelector('article.core');
const quoteBox=make('div','core-quote-strip');
quoteBox.innerHTML='<button type="button" id="calc-sell">SELL / BID <strong id="calc-bid">--</strong></button><small id="calc-quote-status">MT5</small><button type="button" id="calc-buy">BUY / ASK <strong id="calc-ask">--</strong></button>';
core.querySelector('h3').after(quoteBox);
let quoteRevision=0,quoteBusy=false,quoteSide='buy',currentQuote=null;
const entryField=$('calc-entry');const prep=make('p','calc-preparation','');prep.hidden=true;calc.querySelector('.eur-currency').after(prep);
let explicitSide=false;
entryField.readOnly=true;
function useQuote(){if(!currentQuote||currentQuote.symbol!==calcSelect.value)return;const q=currentQuote.data;const stop=Number($('calc-sl').value.replace(',','.'));const bid=stop>q.ask||(stop>q.bid&&quoteSide==='sell');const next=(explicitSide?(quoteSide==='sell'?q.bid:q.ask):stop>0?bid?q.bid:q.ask:quoteSide==='sell'?q.bid:q.ask).toFixed(q.digits);if(entryField.value!==next){entryField.value=next;resetCalc()}entryField.title=(Date.now()/1000-q.time>120||Date.now()/1000-q.time< -5?'Dernier tick MT5, non temps reel':'Dernier tick MT5');}
$('calc-sl').addEventListener('input',useQuote);
$('calc-buy').onclick=()=>desk.prepare('BUY');
$('calc-sell').onclick=()=>desk.prepare('SELL');
async function refreshCalcQuote(force=false){
 if(quoteBusy&&!force)return;
 const rev=++quoteRevision,symbol=calcSelect.value;quoteBusy=true;
 try{const q=await get('/api/quote',{symbol});if(rev!==quoteRevision||symbol!==calcSelect.value)return;
 if(!q.ok||!Number.isFinite(q.bid)||!Number.isFinite(q.ask)||!Number.isFinite(q.time))throw Error('Cotation indisponible');
 currentQuote={symbol,data:q};$('calc-bid').textContent=q.bid.toFixed(q.digits);$('calc-ask').textContent=q.ask.toFixed(q.digits);
 const age=Date.now()/1000-q.time;const recent=age>=-5&&age<=120;
 $('calc-quote-status').textContent=symbol+' | '+(recent?'MT5':'Dernier tick');
 $('calc-quote-status').title=new Date(q.time*1000).toISOString();
 $('calc-buy').disabled=$('calc-sell').disabled=false;
 useQuote();
 }catch(e){if(rev===quoteRevision){currentQuote=null;entryField.value='';resetCalc();$('calc-bid').textContent='--';$('calc-ask').textContent='--';$('calc-quote-status').textContent='MT5 indisponible';$('calc-buy').disabled=$('calc-sell').disabled=true}}
 finally{if(rev===quoteRevision)quoteBusy=false}
}
function syncCalc(){
 const symbol=desk.active,changed=calcSelect.value!==symbol;
 if(![...calcSelect.options].some(o=>o.value===symbol))calcSelect.add(new Option(pair(symbol),symbol));
 calcSelect.value=symbol;explicitSide=!!desk.intent;quoteSide=desk.intent?.side==='SELL'?'sell':'buy';
 prep.hidden=!desk.intent;prep.textContent=desk.intent?desk.intent.side+' · '+pair(symbol)+' · '+desk.activeFrame+' · préparation uniquement':'';
 if(changed){$('calc-sl').value='';currentQuote=null;entryField.value='';$('calc-bid').textContent='--';$('calc-ask').textContent='--';}
 resetCalc();
 if(!currentQuote||currentQuote.symbol!==symbol)refreshCalcQuote(true);else useQuote();
}
calcSelect.addEventListener('change',()=>{const symbol=calcSelect.value;currentQuote=null;entryField.value='';$('calc-sl').value='';$('calc-bid').textContent='--';$('calc-ask').textContent='--';desk.select(symbol);syncCalc()});
document.addEventListener('qn-pair',syncCalc);
document.addEventListener('qn-intent',syncCalc);
setInterval(refreshCalcQuote,5000);
refreshCalcQuote();
async function loadCalcSymbols(){
 if(loadedCatalog||catalogBusy)return;catalogBusy=true;
 try{
  const data=await get('/api/desk/symbols');const old=calcSelect.value;const groups=new Map();
  for(const x of data.symbols){if(!groups.has(x.group))groups.set(x.group,[]);groups.get(x.group).push(x.symbol)}
  calcSelect.replaceChildren();
  for(const [name,items] of [...groups].sort((a,b)=>{const rank=x=>x==='Forex'?0:x==='Exotics'?1:2;return rank(a[0])-rank(b[0])||a[0].localeCompare(b[0])})){const g=document.createElement('optgroup');g.label=name;for(const symbol of items)g.append(new Option(/^[A-Z]{6}$/.test(symbol)&&["Forex","Exotics"].includes(name)?pair(symbol):symbol,symbol));calcSelect.append(g)}
  calcSelect.value=[...calcSelect.options].some(o=>o.value===old)?old:[...calcSelect.options].some(o=>o.value==='EURUSD')?'EURUSD':calcSelect.options[0]?.value;
  loadedCatalog=true;
 }catch{}finally{catalogBusy=false}
}
function decimal(id){
 const raw=$(id).value.trim().replace(/[ \u00a0\u202f]/g,'').replace(',','.');
 if(!/^\d+(?:\.\d+)?$/.test(raw)||!Number.isFinite(Number(raw))||Number(raw)<=0)throw Error('Saisis un montant et deux prix valides, supérieurs à zéro.');
 return raw
}
function resetCalc(){calcRevision++;$('calc-result').hidden=true;$('calc-result').replaceChildren();$('calc-submit').disabled=false}
$('calc-form').addEventListener('input',resetCalc);
$('calc-form').addEventListener('change',resetCalc);
$('calc-form').onsubmit=async e=>{
 e.preventDefault();const rev=++calcRevision,box=$('calc-result'),btn=$('calc-submit');box.hidden=false;box.className='eur-result';box.textContent='Calcul en cours…';btn.disabled=true;
 try{
  const entry=decimal('calc-entry'),stop=decimal('calc-sl'),budget=decimal('calc-budget');
  if(Number(entry)===Number(stop))throw Error('Le stop loss doit être différent du prix d’entrée.');
  if(explicitSide&&(quoteSide==='buy'?Number(stop)>=Number(entry):Number(stop)<=Number(entry)))throw Error('Le stop loss doit être '+(quoteSide==='buy'?'sous':'au-dessus de')+' l’entrée pour '+quoteSide.toUpperCase()+'.');
  const result=await get('/api/desk/calculate-eur',{symbol:calcSelect.value,entry,stop,budget});
  if(rev!==calcRevision)return;
  box.replaceChildren();
  box.append(make('small','','Taille de position'),make('strong','eur-lots',new Intl.NumberFormat('fr-FR',{maximumFractionDigits:8}).format(result.lots)+' lot(s)'));
  box.append(make('p','eur-loss',result.message||('Perte estimée au stop : '+money(result.loss,'EUR'))));
  const conversion=result.account_currency==='EUR'?'Compte MT5 en EUR.':'Compte MT5 en '+result.account_currency+' · conversion '+result.conversion_symbol+(result.conversion_stale?' (dernière cotation ancienne)':'');
  box.append(make('small','eur-note',conversion+' · hors frais et glissement.'));
 }catch(err){if(rev===calcRevision){box.className='eur-result err';box.textContent=err.message}}
 finally{if(rev===calcRevision)btn.disabled=false}
};
document.addEventListener('qn-pair',()=>renderCalendar());
const home=$('desk-tools'),chartHome=$('dashboard'),panels=[$('risk-card'),$('calendar-card'),$('calculator-card')],charts=$('charts');
$('nav').addEventListener('click',e=>{
 const b=e.target.closest('button[data-page]');if(!b||$('nav').classList.contains('editing'))return;
 // Restore actual components home before moving one onto its dedicated page.
 home.insertBefore(panels[0],$('desk-center'));$('desk-center').prepend(panels[1]);home.append(panels[2]);chartHome.insertBefore(charts,home);
 const map={'Marchés':charts,'Macro radar':panels[1],'Risque':panels[0],'Calculatrices':panels[2]};
 const p=map[b.textContent];if(p){$('page').replaceChildren(p);refreshAccount();renderCalendar();loadCalcSymbols()}
},true);
// The legacy nav constructs the page during the target click; move after it has done so.
$('nav').addEventListener('click',e=>{
 const b=e.target.closest('button[data-page]');if(!b||$('nav').classList.contains('editing'))return;
 const map={'Marchés':charts,'Macro radar':panels[1],'Risque':panels[0],'Calculatrices':panels[2]};
 const p=map[b.textContent];if(p)$('page').replaceChildren(p);
});
refreshAccount();refreshCalendar();loadCalcSymbols();setInterval(refreshAccount,10000);setInterval(refreshCalendar,60000);

// MT5 transaction panel: independent read-only snapshot, no order actions.
const txn=$('transactions-panel');
let txnBusy=false;
function txDate(t){return Number.isFinite(t)?new Date(t*1000).toLocaleString('fr-FR',{day:'2-digit',month:'2-digit',hour:'2-digit',minute:'2-digit',timeZone:'Europe/Paris'}):'—'}
function txTable(headers,rows){
 const wrap=make('div','tx-scroll');const table=make('table','tx-table');
 const head=make('thead'),hr=make('tr');headers.forEach(h=>{const th=make('th','',h);th.scope='col';hr.append(th)});head.append(hr);table.append(head);
 const body=make('tbody');for(const r of rows){const tr=make('tr');r.forEach(x=>tr.append(make('td',x?.cls||'',x?.text??String(x??'—'))));body.append(tr)}table.append(body);wrap.append(table);return wrap
}
function txAmount(n,c){return {text:money(n,c),cls:Number.isFinite(n)?n>0?'positive':n<0?'negative':'':''}}
function renderTransactions(a){
 txn.replaceChildren();
 const c=a.currency, top=make('div','tx-top');top.append(make('strong','',a.demo?'MT5 DÉMO':'MT5 · compte connecté'),make('span','state-badge good',c+' · LECTURE SEULE'));txn.append(top);
 const stats=make('div','risk-minis');for(const [k,v] of [['Positions ouvertes',String(a.positions.length)],['Exécutions · 30 j',a.history_count===null?'—':String(a.history_count)]]){const e=make('div');e.append(make('small','',k),make('strong','',v));stats.append(e)}txn.append(stats);
 const pos=make('section','tx-section');pos.append(make('h4','','Positions ouvertes'));
 if(a.positions.length)pos.append(txTable(['Instrument','Sens','Lots','Entrée','SL','P&L latent'],a.positions.map(x=>[pair(x.symbol),x.side,x.volume,x.entry,x.sl||'—',txAmount(x.profit,c)])));else pos.append(make('p','muted','Aucune position ouverte.'));
 txn.append(pos);
 const hist=make('section','tx-section');hist.append(make('h4','','Dernières exécutions · 30 jours'));
 if(a.history===null)hist.append(make('p','off','Historique MT5 indisponible.'));
 else if(!a.history.length)hist.append(make('p','muted','Aucune exécution sur les 30 derniers jours.'));
 else hist.append(txTable(['Date Paris','Instrument','Sens','Type','Lots','Net'],a.history.map(x=>[txDate(x.time),pair(x.symbol),x.side,x.entry,x.volume,txAmount(x.net,c)])));
 txn.append(hist,make('p','muted tx-note','Mis à jour '+txDate(a.updated)+' · 20 dernières exécutions max. Net = profit + commission + swap + frais de l’exécution. Hors opérations de solde. Horodatage MT5 brut. Aucun ordre.'));
}
async function refreshTransactions(){
 if(txnBusy)return;txnBusy=true;
 try{const a=await get('/api/desk/transactions');renderTransactions(a)}
 catch(e){txn.replaceChildren(make('p','off','Transactions MT5 indisponibles : '+e.message))}
 finally{txnBusy=false}
}
refreshTransactions();setInterval(refreshTransactions,30000);
