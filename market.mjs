import {createChart,CandlestickSeries,HistogramSeries} from './node_modules/lightweight-charts/dist/lightweight-charts.standalone.production.mjs';
const root=document.getElementById('charts');
const forex=["AUDCAD","AUDCHF","AUDJPY","AUDNZD","AUDUSD","CADCHF","CADJPY","CHFJPY","EURAUD","EURCAD","EURCHF","EURCZK","EURGBP","EURHUF","EURJPY","EURNOK","EURNZD","EURPLN","EURUSD","GBPAUD","GBPCAD","GBPCHF","GBPJPY","GBPNZD","GBPUSD","NZDCAD","NZDCHF","NZDJPY","NZDUSD","USDCAD","USDCHF","USDCNH","USDCZK","USDHKD","USDHUF","USDILS","USDMXN","USDNOK","USDPLN","USDSEK","USDSGD","USDZAR","XAUUSD","BTCUSD"];
const frames=['M1','M5','M15','M30','H1','H4','D1'];
const pair=s=>s.length===6?s.slice(0,3)+' / '+s.slice(3):s;
import * as T from './node_modules/three/build/three.module.js';
const cards=[];
const histories=new Map();
const desk=window.quantumMarkets={symbols:forex,active:'EURUSD',activeFrame:'M15',activeCard:0,quotes:{},marketStats:{},intent:null,
 select(s,f,cardIndex){
   if(!forex.includes(s))return;
   const i=Number.isInteger(cardIndex)&&cards[cardIndex]?cardIndex:cards.findIndex(c=>c.symbol.value===s);
   const target=cards[i>=0?i:this.activeCard]||cards[0];
   if(!target)return;
   f=frames.includes(f)?f:target.tf.value;
   const nextCard=cards.indexOf(target);
   const changed=this.active!==s||this.activeFrame!==f||this.activeCard!==nextCard;
   if(changed)this.intent=null;
   this.active=s;this.activeFrame=f;this.activeCard=nextCard;
   target.configure(s,f);renderRadar();
   if(changed)document.dispatchEvent(new CustomEvent('qn-pair',{detail:s}));
 },
 prepare(side,cardIndex=this.activeCard){
   const c=cards[cardIndex];if(!c||!['BUY','SELL'].includes(side))return;
   this.select(c.symbol.value,c.tf.value,cardIndex);
   this.intent={symbol:this.active,frame:this.activeFrame,side,at:Date.now(),card:cardIndex};
   renderRadar();document.dispatchEvent(new CustomEvent('qn-intent',{detail:{...this.intent}}));
 }
};
function el(tag,cls,text){const e=document.createElement(tag);if(cls)e.className=cls;if(text)e.textContent=text;return e}
function makeOptions(select){for(const s of forex)select.add(new Option(pair(s),s))}
const request=async url=>{const r=await fetch(url,{cache:'no-store',signal:AbortSignal.timeout(25000)});const d=await r.json();if(!d.ok)throw Error(d.error||'Données indisponibles');return d};
const catalog=await request("/api/desk/symbols").catch(()=>null); if(catalog?.symbols) forex.splice(0,forex.length,...catalog.symbols.map(x=>x.symbol));
for(const initial of ['EURUSD','GBPJPY','GER40.cash','XAUEUR'])if(!forex.includes(initial))forex.push(initial);
const radarForex=(catalog?.symbols||[]).filter(x=>/^(Forex|Exotics)$/i.test(x.group)).map(x=>x.symbol); const radarSymbols=()=>[...new Set(cards.map(c=>c.symbol.value).concat(desk.active,radarForex))]; root.replaceChildren();
for(const initial of ['EURUSD','GBPJPY','GER40.cash','XAUEUR']){
 const panel=el('article','chart market-card');root.append(panel);
 const top=el('div','market-top');panel.append(top);
 const instrument=el('button','instrument',pair(initial));instrument.title='Sélectionner cette paire pour les annonces et les calculatrices';top.append(instrument);
 const badge=el('span','state-badge','CHARGEMENT');top.append(badge);
 const price=el('div','market-price','—');panel.append(price);
 const bidAsk=el('div','bid-ask');panel.append(bidAsk);
 const bid=el('span','bid','BID —'),ask=el('span','ask','ASK —'),spread=el('span','muted','Spread —');bidAsk.append(bid,ask,spread);
 const controls=el('div','market-controls');panel.append(controls);const symbol=el('select');symbol.setAttribute('aria-label','Instrument');makeOptions(symbol);symbol.value=initial;controls.append(symbol);
 const tf=el('select');tf.setAttribute('aria-label','Temporalité');for(const f of frames)tf.add(new Option(f,f));tf.value='M15';controls.append(tf);

 const cardIndex=cards.length;
 const actions=el('div','market-actions');const sellBtn=el('button','market-trade sell','SELL —'),buyBtn=el('button','market-trade buy','BUY —');
 for(const b of [sellBtn,buyBtn]){b.type='button';b.title='Préparer un calcul, sans envoi d’ordre';b.setAttribute('aria-pressed','false')}
 sellBtn.onclick=()=>desk.prepare('SELL',cardIndex);buyBtn.onclick=()=>desk.prepare('BUY',cardIndex);actions.append(sellBtn,buyBtn);panel.append(actions);
 const draft=el('div','market-draft','Préparation manuelle · aucun ordre');draft.setAttribute('role','status');panel.append(draft);
 const host=el('div','chart-host');panel.append(host);
 const status=el('div','market-status','Connexion MT5...');panel.append(status);
 const chart=createChart(host,{autoSize:true,layout:{background:{color:'#070d16'},textColor:'#aabdd2',attributionLogo:true,fontSize:10},grid:{vertLines:{color:'#172333'},horzLines:{color:'#172333'}},timeScale:{timeVisible:true},rightPriceScale:{borderColor:'#32617b'}});
 const series=chart.addSeries(CandlestickSeries,{upColor:'#48f5a0',downColor:'#ff5470',borderVisible:false,wickUpColor:'#48f5a0',wickDownColor:'#ff5470'});
 const volume=chart.addSeries(HistogramSeries,{priceScaleId:'',priceFormat:{type:'volume'}});volume.priceScale().applyOptions({scaleMargins:{top:.84,bottom:0}});
 let revision=0,loadedKey='',busy=false,queued=false,configuredSymbol=initial,configuredFrame='M15';
 async function load(){
   if(busy){queued=true;return}busy=true;const s=symbol.value,f=tf.value,rev=revision;
   try{const d=await request('/api/candles?symbol='+encodeURIComponent(s)+'&frame='+f);if(rev!==revision)return;
   const bars=d.bars.sort((a,b)=>a.time-b.time);if(!bars.length)throw Error('Aucun chandelier');
   const q=desk.quotes[s];const digits=q?.ok?q.digits:Math.max(...bars.slice(-20).map(b=>(String(b.close).split('.')[1]||'').length));
   if(digits>=0&&digits<=8)series.applyOptions({priceFormat:{type:'price',precision:digits,minMove:10**(-digits)}});
   series.setData(bars.map(({time,open,high,low,close})=>({time,open,high,low,close})));volume.setData(bars.map(b=>({time:b.time,value:b.tick_volume,color:b.close>=b.open?'#48f5a055':'#ff547055'})));if(loadedKey!==s+f){chart.timeScale().fitContent();loadedKey=s+f}
   if(bars.length>=25){const end=bars.at(-2),start=bars.at(-25);desk.marketStats[s]={frame:f,change:(end.close/start.close-1)*100,stamp:end.time};renderRadar()}
   histories.set(cardIndex,{symbol:s,frame:f,bars:bars.slice(0,-1)});document.dispatchEvent(new CustomEvent('qn-v3-bars'));
   status.textContent=bars.length+' bougies · '+new Date(bars.at(-1).time*1000).toLocaleString('fr-FR')+' · MT5';
   }catch(e){if(rev===revision){histories.delete(cardIndex);document.dispatchEvent(new CustomEvent('qn-v3-bars'));series.setData([]);volume.setData([]);loadedKey='';status.textContent='MT5 : '+e.message}}finally{busy=false;if(queued){queued=false;load()}}
 }
 function render(){
   const s=symbol.value,q=desk.quotes[s],selected=desk.activeCard===cardIndex;instrument.textContent=pair(s);panel.classList.toggle('linked',selected);panel.dataset.symbol=s;panel.dataset.frame=tf.value;panel.dataset.active=String(selected);
   const intent=selected?desk.intent:null,valid=!!q?.ok&&Number.isFinite(q.bid)&&Number.isFinite(q.ask)&&Number.isFinite(q.digits);
   sellBtn.textContent='SELL '+(valid?q.bid.toFixed(q.digits):'—');buyBtn.textContent='BUY '+(valid?q.ask.toFixed(q.digits):'—');
   sellBtn.setAttribute('aria-pressed',String(intent?.side==='SELL'));buyBtn.setAttribute('aria-pressed',String(intent?.side==='BUY'));
   const recent=valid&&Date.now()/1000-q.time>=-5&&Date.now()/1000-q.time<=120;
   draft.textContent=intent?intent.side+' préparé · '+(valid?(recent?'tick récent':'dernier tick ancien / décalé'):'prix indisponible')+' · aucun ordre':'Préparation manuelle · aucun ordre';draft.classList.toggle('chosen',!!intent);
   if(!q?.ok){price.textContent='—';badge.textContent='INDISPONIBLE';badge.className='state-badge warn';bid.textContent='BID —';ask.textContent='ASK —';spread.textContent=q?.error||'En attente';return}
   const age=Date.now()/1000-q.time, fresh=age>=-5&&age<=120;
   price.textContent=q.bid.toFixed(q.digits)+( /^[A-Z]{6}$/.test(s)?' '+s.slice(3):'');
   bid.textContent='BID '+q.bid.toFixed(q.digits);ask.textContent='ASK '+q.ask.toFixed(q.digits);
   spread.textContent='Spread '+q.spread.toFixed(2)+' '+q.unit_label;
   badge.textContent=fresh?'TICK RÉCENT':age < -5?'HEURE COURTIER DÉCALÉE':'DERNIER TICK';badge.className='state-badge '+(fresh?'good':'warn');badge.title=new Date(q.time*1000).toLocaleString('fr-FR')+' · '+(q.demo?'Compte démo':'Compte connecté')+' · '+(fresh?'moins de 2 min':'ancien ou horloge incohérente');
 }
 const activate=()=>desk.select(symbol.value,tf.value,cardIndex);instrument.onclick=activate;chart.subscribeClick(activate);
 function configure(s,f){
   if(s===configuredSymbol&&f===configuredFrame)return;
   symbol.value=s;tf.value=f;configuredSymbol=s;configuredFrame=f;revision++;histories.delete(cardIndex);document.dispatchEvent(new CustomEvent('qn-v3-bars'));series.setData([]);volume.setData([]);status.textContent='Chargement…';load();
 }
 symbol.onchange=activate;tf.onchange=activate;
 cards.push({symbol,tf,render,load,configure});load();setInterval(()=>{if(!root.closest('[hidden]'))load()},20000);
}
function renderRadar(){
 const radar=document.getElementById('markets');if(!radar)return;const scroll=radar.scrollTop;radar.classList.add("radar-scroll");radar.replaceChildren();
 const filter=(document.getElementById('v3-market-search')?.value||'').toUpperCase().replace(/\s|\//g,'');
 for(const s of radarSymbols()){
   if(filter&&!s.toUpperCase().includes(filter))continue;
   const q=desk.quotes[s],button=el('button','radar-row'+(desk.active===s?' selected':''));
   const left=el('span'),right=el('span','radar-value');left.append(el('strong','',pair(s)),el('small','',q?.ok?'Spread '+q.spread.toFixed(2)+' '+q.unit_label:'Flux indisponible'));
   if(q?.ok){const age=Date.now()/1000-q.time;right.append(el('strong','',q.bid.toFixed(q.digits)),el('small',age>=-5&&age<=120?'positive':'off',age>=-5&&age<=120?'Tick récent':age < -5?'Horloge décalée':'Ancien · '+new Date(q.time*1000).toLocaleDateString('fr-FR')))}
   else right.append(el('strong','','—'),el('small','off','Indisponible'));
   const stats=desk.marketStats[s];if(stats)left.append(el('small',stats.change>=0?'positive':'bid',(stats.change>=0?'+':'')+stats.change.toFixed(2)+' % · 24 bougies '+stats.frame));button.append(left,right);button.onclick=()=>desk.select(s);radar.append(button)
 }
 radar.scrollTop=scroll;cards.forEach(c=>c.render())
}
let quoteBusy=false,quoteAgain=false;
async function pollQuotes(){
 if(quoteBusy){quoteAgain=true;return}quoteBusy=true;
 const symbols=[...radarSymbols()];
 try{const quotes={};for(let i=0;i<symbols.length;i+=12){const d=await request('/api/desk/markets?symbols='+encodeURIComponent(symbols.slice(i,i+12).join(',')));Object.assign(quotes,d.quotes)}desk.quotes=quotes}
 catch(e){desk.quotes=Object.fromEntries(symbols.map(s=>[s,{ok:false,error:e.message}]))}
 finally{quoteBusy=false;renderRadar();document.dispatchEvent(new CustomEvent('qn-quotes'));if(quoteAgain){quoteAgain=false;pollQuotes()}}
}
document.addEventListener('qn-pair',()=>pollQuotes());
document.getElementById('v3-market-search')?.addEventListener('input',renderRadar);
renderRadar();pollQuotes();setInterval(pollQuotes,5000);

;(()=>{
const host=document.querySelector('.desk-side');if(!host||document.getElementById('holo-scanner'))return;
const card=document.createElement('article');card.id='holo-scanner';
card.innerHTML=`<h3>QUANTUM HOLO SCANNER</h3><div class="hs-controls"><select class="hs-symbol" aria-label="Paire Forex"></select><select class="hs-frame" aria-label="Temporalite"><option>M1</option><option>M5</option><option selected>M15</option><option>M30</option><option>H1</option><option>H4</option><option>D1</option></select></div><div class="hs-pair">EUR/USD</div><svg viewBox="0 0 340 310" aria-label="Consensus directionnel"><defs><radialGradient id="hs-glow"><stop stop-color="#fff"/><stop offset=".25" stop-color="#9efbff"/><stop offset="1" stop-color="#17caff" stop-opacity="0"/></radialGradient><filter id="hs-light"><feGaussianBlur stdDeviation="3" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter></defs><g class="hs-rings"></g><g class="hs-ticks"></g><g fill="none" stroke="#38dfff" opacity=".2"><path d="M170 8V290 M15 155H325"/><ellipse cx="170" cy="155" rx="145" ry="48" transform="rotate(35 170 155)"/><ellipse cx="170" cy="155" rx="145" ry="48" transform="rotate(-35 170 155)"/></g><g fill="none" stroke-width="5" filter="url(#hs-light)"><path d="M47 155 A123 123 0 0 1 108.5 48.5" stroke="#ff4268"/><path d="M108.5 48.5 A123 123 0 0 1 231.5 48.5" stroke="#ffc65b"/><path d="M231.5 48.5 A123 123 0 0 1 293 155" stroke="#22ffab"/></g><g font-size="12" font-weight="bold" text-anchor="middle"><text x="78" y="111" fill="#ff4268">SELL</text><text x="170" y="61" fill="#ffc65b">NEUTRE</text><text x="262" y="111" fill="#22ffab">BUY</text></g><g class="hs-sweep"><path d="M170 155 L170 18 A137 137 0 0 1 238.5 36.4 Z" fill="#25dcff" opacity=".10"/></g><g class="hs-needle" filter="url(#hs-light)"><path d="M165 133 L170 65 L175 133 Z" fill="currentColor"/></g><circle cx="170" cy="155" r="42" fill="#071624" stroke="currentColor" stroke-opacity=".5"/><circle class="hs-orbit" cx="170" cy="155" r="35" fill="none" stroke="currentColor" stroke-dasharray="14 5 2 5"/><circle class="hs-pulse" cx="170" cy="155" r="30" fill="url(#hs-glow)"/><g class="hs-orbit" fill="none" stroke="currentColor" filter="url(#hs-light)"><ellipse cx="170" cy="155" rx="29" ry="10"/><ellipse cx="170" cy="155" rx="29" ry="10" transform="rotate(60 170 155)"/><ellipse cx="170" cy="155" rx="29" ry="10" transform="rotate(120 170 155)"/><circle cx="199" cy="155" r="2" fill="#fff"/></g><text class="hs-state" x="170" y="230" fill="currentColor" text-anchor="middle" font-size="23" font-weight="bold">ATTENTE</text><text class="hs-percent" x="170" y="255" fill="currentColor" text-anchor="middle" font-size="18">—</text><text x="170" y="275" fill="#819db5" text-anchor="middle" font-size="10">CONSENSUS DIRECTIONNEL</text></svg><div class="hs-counts">—</div><div class="hs-status">Chargement MT5</div>`;
host.prepend(card);
const q=s=>card.querySelector(s),ns='http://www.w3.org/2000/svg';
const link=el('div','hs-link');link.innerHTML='<div class="hs-link-head"><strong>FLUX DES AGENTS</strong><span class="hs-link-state">—</span></div><div class="hs-link-context"></div><div class="hs-link-route"></div><div class="hs-link-global"></div><div class="hs-link-intent"></div>';card.append(link);
function renderLink(){
 const state=window.nexusState,s=desk.active,f=desk.activeFrame,m=state?.markets?.[s],online=window.nexusOnline===true;
 const c=state?.collective,peers=(c?.recent_by_symbol?.[s]||c?.recent||[]).filter(e=>e.symbol===s).sort((a,b)=>b.seq-a.seq),lastPeer=peers[0];
 q('.hs-link-state').textContent=online?'JOURNAL CONNECTÉ':'JOURNAL INDISPONIBLE';
 q('.hs-link-context').textContent=pair(s)+' · '+f+' · '+(m?.ok?(f==='M15'?'cycle M15 disponible':'cycle agents M15 distinct'):'hors cycle ou en attente');
 q('.hs-link-route').textContent=lastPeer?lastPeer.source+' → '+lastPeer.destination+' · '+new Date(lastPeer.at*1000).toLocaleTimeString('fr-FR')+' · M15 · '+peers.length+' échange(s) visibles'+(online?'':' (archive)'):'Aucun échange récent de cet instrument dans le journal visible.';
 q('.hs-link-global').textContent='Cycle global · '+(Number.isFinite(c?.total_messages)?c.total_messages+' échanges enregistrés':'—')+' · '+(online?'source Nexus':'non actualisé');
 q('.hs-link-intent').textContent=desk.intent?desk.intent.side+' préparé · '+pair(s)+' · aucun ordre envoyé':'Lecture seule · aucune préparation';
}
document.addEventListener('qn-nexus',renderLink);document.addEventListener('qn-intent',renderLink);
function add(p,t,a){const e=document.createElementNS(ns,t);for(const [k,v] of Object.entries(a))e.setAttribute(k,v);p.append(e)}
for(const r of [145,137,110,95,65])add(q('.hs-rings'),'circle',{cx:170,cy:155,r,fill:'none',stroke:'#36d8ff','stroke-opacity':.25,'stroke-dasharray':'4 5'});
for(let i=0;i<72;i++){const a=i*Math.PI/36,r=i%6===0?153:145;add(q('.hs-ticks'),'line',{x1:170+139*Math.cos(a),y1:155+139*Math.sin(a),x2:170+r*Math.cos(a),y2:155+r*Math.sin(a),stroke:'#55dcff','stroke-opacity':i%6===0?.9:.3})}
for(const s of window.quantumMarkets.symbols)q(".hs-symbol").add(new Option(s,s)); q(".hs-symbol").value=window.quantumMarkets.active; q(".hs-symbol").onchange=()=>desk.select(q(".hs-symbol").value,q(".hs-frame").value); q(".hs-frame").onchange=()=>desk.select(desk.active,q(".hs-frame").value,desk.activeCard); let revision=0,last='';
function offline(msg){card.style.color='#819db5';q('.hs-state').textContent='INDISPONIBLE';q('.hs-percent').textContent='—';q('.hs-counts').textContent='—';q('.hs-needle').style.opacity='0';q('.hs-status').textContent=msg}
async function update(){const s=window.quantumMarkets?.active||'EURUSD',id=++revision,f=q('.hs-frame').value; if(!Array.from(q('.hs-symbol').options).some(o=>o.value===s))q('.hs-symbol').add(new Option(s,s));q('.hs-symbol').value=s;q('.hs-pair').textContent=s.length===6?s.slice(0,3)+'/'+s.slice(3):s;offline('Analyse '+f+' en cours');try{const res=await fetch('/api/strategies?symbol='+encodeURIComponent(s)+'&frame='+encodeURIComponent(f),{cache:'no-store',signal:AbortSignal.timeout(20000)});const d=await res.json();if(id!==revision)return;const rows=d.strategies||d.results;if(!res.ok||!d.ok||!Array.isArray(rows))throw Error('Analyse indisponible');const a=rows.filter(x=>x.id!=='Q06');if(a.length!==8)throw Error('Signaux incomplets');const buy=a.filter(x=>x.signal==='HAUSSIER').length,sell=a.filter(x=>x.signal==='BAISSIER').length,neutral=8-buy-sell;const weights={Q01:1,Q02:1,Q03:1,Q04:1,Q05:1,Q07:1.5,Q08:1.5,Q09:1};if(new Set(a.map(x=>x.id)).size!==8||a.some(x=>!weights[x.id]||!['HAUSSIER','BAISSIER','NEUTRE'].includes(x.signal)))throw Error('Signaux invalides');const score=a.reduce((sum,x)=>sum+weights[x.id]*(x.signal==='HAUSSIER'?1:x.signal==='BAISSIER'?-1:0),0)/9;const direction=score>=.5?'BUY':score<=-.5?'SELL':'NEUTRE';card.style.color=direction==='BUY'?'#22ffab':direction==='SELL'?'#ff4268':'#ffc65b';q('.hs-state').textContent=direction;q('.hs-percent').textContent=(score>=0?'+':'')+(score*100).toFixed(1)+' % score';q('.hs-counts').textContent='SELL '+sell+'  |  NEUTRE '+neutral+'  |  BUY '+buy;q('.hs-needle').style.opacity='1';q('.hs-needle').style.transform='rotate('+(score*70)+'deg)';q('.hs-status').textContent='Historique MT5 '+f+' | '+new Date(d.last_bar*1000).toLocaleString('fr-FR')+' | score heuristique, pas une probabilite';const key=s+f+JSON.stringify(a.map(x=>x.signal));if(key!==last){last=key;card.classList.remove('hs-flash');requestAnimationFrame(()=>card.classList.add('hs-flash'))}}catch(e){if(id===revision)offline('MT5 / analyse indisponible')}}
document.addEventListener('qn-pair',()=>{q('.hs-frame').value=desk.activeFrame;renderLink();update()});setInterval(update,180000);renderLink();update();
})();

;(()=>{const scanner=document.getElementById('holo-scanner');if(!scanner)return;const host=scanner.parentElement;const connection=[...host.children].find(e=>e!==scanner&&e.querySelector('h2,h3,h4')?.textContent.trim().toUpperCase()==='CONNEXIONS');if(connection)host.insertBefore(scanner,connection)})();

/* V3 analytics: read-only views of the closed MT5 bars already loaded by each card. */
const seconds={M1:60,M5:300,M15:900,M30:1800,H1:3600,H4:14400,D1:86400};
function returns(record){
 if(!record||!seconds[record.frame])return [];
 const b=[...new Map(record.bars.filter(x=>Number.isFinite(x.time)&&Number.isFinite(x.close)&&x.close>0).map(x=>[x.time,x])).values()].sort((a,b)=>a.time-b.time);
 return b.slice(1).map((x,i)=>({time:x.time,value:x.time-b[i].time===seconds[record.frame]?Math.log(x.close/b[i].close):null}));
}
function std(values){
 if(values.length<2||values.some(v=>!Number.isFinite(v)))return null;
 const mean=values.reduce((a,b)=>a+b,0)/values.length;
 return Math.sqrt(values.reduce((a,b)=>a+(b-mean)**2,0)/(values.length-1))*100;
}
function correlation(a,b){
 if(!a||!b||a.frame!==b.frame)return null;
 const aa=returns(a),bb=new Map(returns(b).map(x=>[x.time,x.value]));
 const pairs=aa.filter(x=>Number.isFinite(x.value)&&Number.isFinite(bb.get(x.time))).slice(-120).map(x=>[x.value,bb.get(x.time)]);
 const n=pairs.length;if(n<20)return null;
 const x=pairs.reduce((s,p)=>s+p[0],0)/n,y=pairs.reduce((s,p)=>s+p[1],0)/n;
 let cov=0,vx=0,vy=0;for(const [a,b] of pairs){cov+=(a-x)*(b-y);vx+=(a-x)**2;vy+=(b-y)**2}
 return vx>0&&vy>0?{r:Math.max(-1,Math.min(1,cov/Math.sqrt(vx*vy))),n}:null;
}
const windows=[5,10,20,30,40,60];
function surface(record){
 const r=returns(record),endpoints=r.slice(-44);
 const base=r.length-endpoints.length;
 const values=windows.map(w=>endpoints.map((_,j)=>{const end=base+j+1;return end>=w?std(r.slice(end-w,end).map(x=>x.value)):null}));
 return {times:endpoints.map(x=>x.time),values,vol:std(r.slice(-20).length===20?r.slice(-20).map(x=>x.value):[])};
}
window.quantumV3={returns,std,correlation,surface,histories}; // Test and diagnostics; no broker calls.
const byId=id=>document.getElementById(id);
const fmtPct=n=>Number.isFinite(n)?n.toLocaleString('fr-FR',{minimumFractionDigits:3,maximumFractionDigits:3})+' %':'—';
const rawDate=t=>Number.isFinite(t)?new Date(t*1000).toISOString().slice(0,16).replace('T',' ')+' UTC brut MT5':'—';
const volCanvas=byId('v3-vol-canvas'),stage=volCanvas?.parentElement,empty=byId('v3-surface-empty');
let renderer3,scene3,camera3,model3,mesh3,wire3,grid3,shown=false,rotation=!matchMedia('(prefers-reduced-motion: reduce)').matches,angle=-.24,tilt=.02,lastRender=0,drag=null,dirty=true,lastSurfaceKey='';
try{
 renderer3=new T.WebGLRenderer({canvas:volCanvas,alpha:true,antialias:true});
 renderer3.setPixelRatio(Math.min(devicePixelRatio,1.6));scene3=new T.Scene();camera3=new T.PerspectiveCamera(36,1,.1,100);camera3.position.set(5.5,4.9,8.35);camera3.lookAt(0,.7,0);
 model3=new T.Group();scene3.add(model3);grid3=new T.GridHelper(8,12,0x446172,0x213040);grid3.position.y=-.12;grid3.scale.z=.59;model3.add(grid3);
}catch(e){renderer3=null;empty.textContent='Surface WebGL indisponible sur cet appareil.'}
function setSurface(record){
 const v=surface(record),key=JSON.stringify([record?.symbol,record?.frame,v.times,v.values]);if(key===lastSurfaceKey)return;lastSurfaceKey=key;
 byId('v3-vol').textContent=fmtPct(v.vol);
 byId('v3-vol-source').textContent=record?record.symbol+' · '+record.frame+' · '+rawDate(v.times.at(-1))+' · écart-type par bougie, non annualisé; historique, pas une prévision.':'Aucune série MT5 clôturée pour la sélection.';
 const points=v.values.flat().filter(Number.isFinite),min=points.length?Math.min(...points):0,max=points.length?Math.max(...points):0;
 byId('v3-vol-scale').textContent=points.length?fmtPct(min)+' — '+fmtPct(max):'—';
 if(mesh3){model3.remove(mesh3,wire3);mesh3.geometry.dispose();mesh3.material.dispose();wire3.material.dispose();mesh3=wire3=null;}
 if(!renderer3){empty.hidden=false;return}
 if(v.times.length<2||!points.length){empty.hidden=false;empty.textContent='Historique insuffisant ou indisponible';shown=false;dirty=true;return}
 const cols=v.times.length,positions=[],colors=[],indices=[];
 for(let i=0;i<windows.length;i++)for(let j=0;j<cols;j++){
   const val=v.values[i][j],ratio=Number.isFinite(val)?(max>0?val/max:0):0;
   positions.push((j/(cols-1)-.5)*7.5,ratio*2.7,(i/(windows.length-1)-.5)*4.4);
   const c=new T.Color().setHSL(.52+ratio*.28,.86,.27+ratio*.27);colors.push(c.r,c.g,c.b);
 }
 for(let i=0;i<windows.length-1;i++)for(let j=0;j<cols-1;j++){
   if(![v.values[i][j],v.values[i+1][j],v.values[i][j+1],v.values[i+1][j+1]].every(Number.isFinite))continue;
   const a=i*cols+j,b=a+1,c=a+cols,d=c+1;indices.push(a,c,b,b,c,d);
 }
 if(!indices.length){empty.hidden=false;empty.textContent='Pas assez de fenêtres continues';shown=false;dirty=true;return}
 const geometry=new T.BufferGeometry();geometry.setAttribute('position',new T.Float32BufferAttribute(positions,3));geometry.setAttribute('color',new T.Float32BufferAttribute(colors,3));geometry.setIndex(indices);geometry.computeVertexNormals();
 mesh3=new T.Mesh(geometry,new T.MeshBasicMaterial({vertexColors:true,side:T.DoubleSide,transparent:true,opacity:.88}));
 wire3=new T.Mesh(geometry,new T.MeshBasicMaterial({wireframe:true,color:0x9fe5ff,transparent:true,opacity:.19}));wire3.position.y=.008;model3.add(mesh3,wire3);
 empty.hidden=true;shown=true;dirty=true;
}
if(renderer3){
 const observer=new ResizeObserver(()=>{const w=stage.clientWidth,h=stage.clientHeight;if(!w||!h)return;renderer3.setSize(w,h,false);camera3.aspect=w/h;camera3.updateProjectionMatrix();dirty=true});observer.observe(stage);
 let visible=true;new IntersectionObserver(es=>{visible=es[0].isIntersecting;dirty=true}).observe(stage);
 volCanvas.addEventListener('pointerdown',e=>{drag={x:e.clientX,y:e.clientY,a:angle,t:tilt};volCanvas.setPointerCapture(e.pointerId)});
 volCanvas.addEventListener('pointermove',e=>{if(!drag)return;angle=drag.a+(e.clientX-drag.x)*.009;tilt=Math.max(-.35,Math.min(.4,drag.t+(e.clientY-drag.y)*.006));dirty=true});
 for(const type of ['pointerup','pointercancel','lostpointercapture'])volCanvas.addEventListener(type,()=>{drag=null});
 function frame(now){requestAnimationFrame(frame);if(!visible||document.hidden||stage.closest('[hidden]'))return;
   if(now-lastRender<65)return;lastRender=now;
   const paused=/REPRENDRE/i.test(byId('stop')?.textContent||'');
   if(shown&&rotation&&!drag&&!paused){angle+=.004;dirty=true}
   if(dirty){model3.rotation.set(tilt,angle,0);renderer3.render(scene3,camera3);dirty=false}
 }requestAnimationFrame(frame);
}
byId('v3-rotate')?.setAttribute('aria-pressed',String(rotation));
byId('v3-rotate')?.addEventListener('click',()=>{rotation=!rotation;byId('v3-rotate').setAttribute('aria-pressed',String(rotation));dirty=true});
byId('v3-reset-view')?.addEventListener('click',()=>{angle=-.24;tilt=.02;dirty=true});
function renderContext(){
 byId('v3-active').textContent=pair(desk.active)+' · '+desk.activeFrame;
 const q=desk.quotes[desk.active];let freshness='Indisponible';
 if(q?.ok){const age=Date.now()/1000-q.time;freshness=age>=-5&&age<=120?'Tick récent':age< -5?'Horloge décalée':'Dernier tick ancien';}
 const title=byId('v3-tick');title.textContent=freshness;title.dataset.state=freshness==='Tick récent'?'good':'warn';title.title=q?.ok?rawDate(q.time):'';
 const n=window.nexusState;byId('v3-cycle').textContent=window.nexusOnline&&n?(n.status==='ready'&&n.stage==='WAITING'?'En attente du prochain cycle':({ready:'Terminé',running:'En cours',error:'Erreur',degraded:'Partiel'}[n.status]||n.status)+' · '+(n.stage||'')):'Indisponible';
}
let memoryKey='';
function renderMemory(){
 const n=window.nexusState,c=n?.collective,market=n?.markets?.[desk.active],list=c?.recent_by_symbol?.[desk.active]||[],mem=market?.memory;
 const key=JSON.stringify([desk.active,window.nexusOnline,c?.total_messages,c?.evaluated,list,mem?.indexed,mem?.status]);if(key===memoryKey)return;memoryKey=key;
 const cells=byId('v3-memory-numbers');cells.replaceChildren();
 for(const [label,value] of [['Échanges globaux',c?.total_messages],['Observations évaluées',c?.evaluated],['Vecteurs · paire',mem?.indexed],['Messages · paire',c?.recent_by_symbol?list.length:null]]){const box=el('div','v3-memory-stat');box.append(el('small','',label),el('strong','',Number.isFinite(value)?String(value):'—'));cells.append(box)}
 const rows=byId('v3-peer-list');rows.replaceChildren();
 const groups=new Map();for(const e of list){const k=e.source+' → '+e.destination;groups.set(k,(groups.get(k)||0)+1)}
 for(const [label,value] of [...groups].slice(0,6)){const row=el('div','v3-peer-row');row.append(el('span','',label));const meter=el('div','v3-peer-track'),bar=el('i');bar.style.width=(100*value/Math.max(1,...groups.values()))+'%';meter.append(bar);row.append(meter,el('b','',String(value)));rows.append(row)}
 if(!rows.children.length)rows.append(el('p','muted','Aucun échange disponible pour cet instrument.'));
 byId('v3-memory-source').textContent=pair(desk.active)+' · journal M15 distinct du timeframe graphique. '+(window.nexusOnline?'Dernier cycle enregistré.':'Serveur non confirmé · dernière donnée reçue.')+' '+(mem?.status?'Mémoire BGE-M3 : '+mem.status+'.':'');
}
function renderAnalytics(){
 renderContext();const a=histories.get(desk.activeCard);
 setSurface(a?.symbol===desk.active&&a?.frame===desk.activeFrame?a:null);renderMemory();
}
for(const event of ['qn-v3-bars','qn-pair'])document.addEventListener(event,renderAnalytics);
document.addEventListener('qn-quotes',renderContext);
document.addEventListener('qn-nexus',()=>{renderContext();renderMemory()});
renderAnalytics();

/* V4 : Monte-Carlo et tableau des corrélations, calculés par le moteur quantitatif du serveur. */
{
const n2=(v,d=2)=>Number.isFinite(v)?v.toLocaleString('fr-FR',{minimumFractionDigits:d,maximumFractionDigits:d}):'—',sg=(v,d=2)=>(v>0?'+':'')+n2(v,d)+' %';
const visible=()=>!document.hidden&&!byId('dashboard').hidden;
/* --- Monte-Carlo : suit l'instrument et la temporalité du cockpit --- */
const cv=byId('v4-mc-canvas'),note=byId('v4-mc-empty');let mc=null,want='',hover=null,mcAt=0;
function drawMc(){
 const w=cv.clientWidth,h=cv.clientHeight;if(!mc||!w||!h)return;const r=Math.min(devicePixelRatio||1,2);cv.width=w*r;cv.height=h*r;const g=cv.getContext('2d');g.scale(r,r);
 const B=mc.bands,all=[...B.p95,...B.p5].concat(...mc.samples),hi=Math.max(...all)*100,lo=Math.min(...all)*100,L=8,R=54,T=10,Q=10,n=mc.horizon,X=i=>L+i/n*(w-L-R),Y=v=>T+(hi-v)/((hi-lo)||1)*(h-T-Q);
 g.font='10px Consolas,monospace';g.textBaseline='middle';for(let i=0;i<=4;i++){const v=lo+(hi-lo)*i/4;g.strokeStyle='#2a2745';g.beginPath();g.moveTo(L,Y(v));g.lineTo(w-R,Y(v));g.stroke();g.fillStyle='#a9b5c5';g.fillText(sg(v,1),w-R+5,Y(v))}
 const band=(a,b,c)=>{g.fillStyle=c;g.beginPath();a.forEach((v,i)=>g[i?'lineTo':'moveTo'](X(i),Y(v*100)));for(let i=b.length-1;i>=0;i--)g.lineTo(X(i),Y(b[i]*100));g.fill()},line=(a,c,lw)=>{g.strokeStyle=c;g.lineWidth=lw;g.beginPath();a.forEach((v,i)=>g[i?'lineTo':'moveTo'](X(i),Y(v*100)));g.stroke()};
 band(B.p95,B.p5,'#8f6bff2e');band(B.p75,B.p25,'#8f6bff4d');for(const s of mc.samples)line(s,'#5fe3ff3d',1);line(B.p95,'#59efb4',1.2);line(B.p5,'#ff6b8c',1.2);line(B.p50,'#f2ecff',2);
 g.setLineDash([3,4]);line(B.p50.map(()=>0),'#8294a8',1);g.setLineDash([]);
 if(hover!==null){const i=Math.max(0,Math.min(n,Math.round((hover-L)/(w-L-R)*n)));g.strokeStyle='#9fe5ff';g.lineWidth=1;g.beginPath();g.moveTo(X(i),T);g.lineTo(X(i),h-Q);g.stroke();byId('v4-mc-read').textContent='+'+i+' bougies : '+sg(B.p5[i]*100)+' / '+sg(B.p50[i]*100)+' / '+sg(B.p95[i]*100)}else byId('v4-mc-read').textContent='Survole pour lire les valeurs';
}
cv.addEventListener('pointermove',e=>{hover=e.offsetX;drawMc()});cv.addEventListener('pointerleave',()=>{hover=null;drawMc()});new ResizeObserver(drawMc).observe(cv.parentElement);
async function loadMc(){
 const s=desk.active,f=desk.activeFrame,k=s+f;if(want===k&&Date.now()-mcAt<55000)return;if(want!==k){mc=null;note.hidden=false;note.textContent='Calcul des scénarios…';cv.getContext('2d').clearRect(0,0,cv.width,cv.height)}want=k;mcAt=Date.now();byId('v4-mc-title').textContent=pair(s)+' · '+f;
 try{const d=await request('/api/lab/analytics?symbol='+encodeURIComponent(s)+'&frame='+f+'&count=1000');if(want!==k)return;mc=d.monte_carlo;note.hidden=true;drawMc();
  byId('v4-mc-loss').textContent='−'+n2(mc.terminal_var95*100)+' %';byId('v4-mc-end').textContent='+'+mc.horizon+' bougies';byId('v4-mc-source').textContent=mc.sims.toLocaleString('fr-FR')+' scénarios tirés dans '+d.bars+' bougies MT5. Fin en perte : '+n2(mc.probability_loss*100,0)+' %. Repli médian : '+n2(mc.median_drawdown*100)+' %. Sans position ni frais ; ce n’est pas une prévision.';
 }catch(e){if(want===k){mc=null;mcAt=0;note.hidden=false;note.textContent='Monte-Carlo indisponible : '+e.message;byId('v4-mc-loss').textContent='—'}}
}
document.addEventListener('qn-pair',loadMc);
/* --- corrélations : panier libre de 2 à 10 instruments --- */
const box=byId('v3-corr'),input=byId('v4-basket'),KEY='qn-v4-basket';let basket=['EURUSD','GBPUSD','USDJPY','XAUUSD','GER40.cash','US500.cash','BTCUSD'],turn=0;
try{const v=JSON.parse(localStorage.getItem(KEY));if(Array.isArray(v)&&v.length>1)basket=v}catch{}input.value=basket.join(', ');
input.addEventListener('change',()=>{const known=new Map(forex.map(s=>[s.toUpperCase(),s])),v=[...new Set(input.value.split(/[\s,;]+/).filter(Boolean).map(s=>known.get(s.toUpperCase())||s))].slice(0,10);if(v.length<2){input.value=basket.join(', ');return}basket=v;input.value=v.join(', ');try{localStorage.setItem(KEY,JSON.stringify(v))}catch{}loadCorr()});
async function loadCorr(){
 const id=++turn;try{const d=await request('/api/lab/portfolio?frame=M15&count=2000&symbols='+encodeURIComponent(basket.join(',')));if(id!==turn)return;
  const short=s=>s.replace('.cash',''),t=el('table','v3-heat v4-heat'),h=el('tr');t.setAttribute('aria-label','Corrélations de rendements M15');h.append(el('th'));d.names.forEach(s=>h.append(el('th','',short(s))));const top=el('thead');top.append(h);t.append(top);const body=el('tbody');
  d.correlation.forEach((r,i)=>{const tr=el('tr');tr.append(el('th','',short(d.names[i])));r.forEach((v,j)=>{const td=el('td','',v.toFixed(2)),a=.15+.58*Math.abs(v);td.style.background=v<0?'rgba(234,84,135,'+a+')':'rgba(24,181,198,'+a+')';td.title=d.names[i]+' / '+d.names[j]+' : '+v.toFixed(3);tr.append(td)});body.append(tr)});t.append(body);box.replaceChildren(t);
  byId('v3-corr-source').textContent=d.n+' rendements M15 aux dates communes. Une corrélation passée peut changer.'}catch(e){if(id===turn)box.replaceChildren(el('p','muted',e.message))}
}
/* --- état réel des connexions --- */
const setLine=(name,ok,text)=>{for(const r of document.querySelectorAll('#connections .line'))if(r.dataset.name===name||r.textContent.startsWith(name)){r.dataset.name=name;r.replaceChildren(document.createTextNode(name+' '),el('span',ok?'positive':'off',text))}};
async function links(){
 try{const c=(await request('/api/health')).clock;setLine('Horloge courtier',c.confirmed,c.confirmed?'UTC+'+c.offset_hours+' mesuré':'Mesure en cours')}catch{setLine('Horloge courtier',false,'Indisponible')}
 try{const v=await request('/api/lab/health');setLine('Moteur quantitatif',true,'Connecté · scipy '+v.scipy)}catch{setLine('Moteur quantitatif',false,'Indisponible')}
 const m=Object.values(window.nexusState?.markets||{}),fin=m[0]?.macro?.finbert_status,mem=m.some(x=>x.memory?.current_indexed);setLine('FinBERT',fin==='ready',fin==='ready'?'Connecté · local':'En attente');setLine('BGE-M3',mem,mem?'Connecté · mémoire active':'En attente');
}
loadMc();loadCorr();links();setInterval(()=>{if(visible()){loadMc();links()}},20000);setInterval(()=>{if(visible())loadCorr()},300000);
}

/* V4.1 : noyau apprenant et sources de données. Affichage seul ; tout le calcul est fait par le serveur. */
{
const f=(v,d=1)=>Number.isFinite(v)?v.toLocaleString('fr-FR',{minimumFractionDigits:d,maximumFractionDigits:d}):'—',when=t=>new Date(t*1000).toLocaleString('fr-FR',{day:'2-digit',month:'2-digit',hour:'2-digit',minute:'2-digit'}),day=t=>new Date(t*1000).toLocaleDateString('fr-FR',{day:'2-digit',month:'2-digit',year:'2-digit'});
const EXP={temoin:'Témoin sans modèle',lineaire_prix:'Linéaire, prix seuls',lineaire_complet:'Linéaire, prix et macro',arbres_prix:'Arbres, prix seuls',arbres_complet:'Arbres, prix et macro'};
const FEAT={tendance_20_80:'Tendance courte',tendance_80_320:'Tendance longue',rsi:'RSI',position_canal:'Position dans le canal',volatilite_relative:'Volatilité récente',asymetrie:'Asymétrie',volume_relatif:'Volume relatif',heure_sin:'Heure du jour',heure_cos:'Heure du jour',positions_speculateurs:'Positions des spéculateurs (CFTC)',vix:'VIX',vix_5j:'Variation du VIX',courbe_us:'Courbe des taux US',taux_us_2ans_1m:'Taux US 2 ans, 1 mois',inflation_1m:'Inflation anticipée',petrole_1m:'Pétrole, 1 mois',usd_dollar_1m:'Dollar, 1 mois',usd_taux_us_2ans_1m:'Dollar et taux US',usd_ecart_us_eu:'Écart de taux US/Europe',usd_vix_5j:'Dollar et VIX',peur_crypto:'Peur et avidité crypto'};
const name=k=>FEAT[k]||(k.startsWith('rendement_')?'Mouvement sur '+k.slice(10):k);let curve=null,seen=0,proven=false;
function meter(label,v,max,txt){const r=el('div','v3-peer-row v4-row');r.append(el('span','',label));const t=el('div','v3-peer-track'),b=el('i');b.style.width=100*v/(max||1)+'%';t.append(b);r.append(t,el('b','',txt));return r}
const cv=byId('v4-curve');function draw(){const w=cv.clientWidth,h=cv.clientHeight;if(!curve||curve.length<2||!w||!h)return;const r=Math.min(devicePixelRatio||1,2);cv.width=w*r;cv.height=h*r;const g=cv.getContext('2d');g.scale(r,r);const ys=curve.map(z=>z[1]*100),hi=Math.max(0,...ys),lo=Math.min(0,...ys),X=i=>8+i/(ys.length-1)*(w-58),Y=v=>10+(hi-v)/((hi-lo)||1)*(h-32);g.font='10px Consolas,monospace';g.fillStyle='#a9b5c5';g.textBaseline='middle';g.strokeStyle='#8294a8';g.setLineDash([3,4]);g.beginPath();g.moveTo(8,Y(0));g.lineTo(w-50,Y(0));g.stroke();g.setLineDash([]);g.fillText('témoin',w-46,Y(0));const last=ys.at(-1),c=last<0?'#ff6b8c':proven?'#59efb4':'#ffc65b';g.strokeStyle=c;g.lineWidth=1.8;g.beginPath();ys.forEach((v,i)=>g[i?'lineTo':'moveTo'](X(i),Y(v)));g.stroke();if(Math.abs(Y(last)-Y(0))>12){g.fillStyle=c;g.fillText('noyau',w-46,Y(last))}g.fillStyle='#a9b5c5';g.fillText(day(curve[0][0]),8,h-8);g.textAlign='right';g.fillText(day(curve.at(-1)[0]),w-50,h-8);g.textAlign='left'}
new ResizeObserver(draw).observe(cv.parentElement);
function paint(d){const m=d.model,j=d.journal,v=m?.validation;byId('v4-learn-state').textContent=({ready:'EN VEILLE, PROCHAINE BOUGIE M15',training:'EN TRAIN D’APPRENDRE',running:'MISE À JOUR',error:'ERREUR',starting:'DÉMARRAGE'}[d.status]||d.status)+(m?' · MODÈLE '+m.id.slice(0,6).toUpperCase():'');
 const V=byId('v4-verdict'),W=byId('v4-verdict-why');if(!m){V.textContent=d.status==='error'?'Apprentissage impossible':d.status==='training'?'Premier entraînement en cours':'En attente du premier entraînement';V.dataset.s='wait';W.textContent=d.error||d.stage||'';return}
 V.dataset.s=m.proven?'yes':'no';V.textContent=m.proven?'Avantage prouvé dans le passé':'Il apprend, mais aucun avantage prouvé';W.textContent=(m.proven?'Il a fait mieux que le témoin de façon statistiquement solide sur ':'Il ne fait pas mieux que le témoin de façon fiable sur ')+v.days+' jours jamais vus à l’entraînement. Ne pas s’en servir pour trader'+(m.proven?' sans confirmation en direct.':'.')+(d.error?' '+d.error:'');
 const S=byId('v4-stats');S.replaceChildren();for(const [a,b] of [['Exemples étudiés',m.examples.toLocaleString('fr-FR')],['Entraînements',d.trainings],['Bonne direction, validation',f(v.hit_mix*100)+' %'],['Témoin, validation',f(v.hit_base*100)+' %'],['Prédictions en direct',j.total],['Vérifiées en direct',j.checked?j.checked+' · '+f(j.hit*100)+' % justes':'0'],['Signaux forts, passé',v.net_bps===null?'Trop peu':(v.net_bps>0?'+':'')+f(v.net_bps)+' pb net'],['Dernier apprentissage',when(m.trained)]]){const x=el('div','v3-memory-stat');x.append(el('small','',a),el('strong','',String(b)));S.append(x)}
 byId('v4-weights').replaceChildren(...Object.entries(m.weights).sort((a,b)=>b[1]-a[1]).map(([k,x])=>meter(EXP[k]||k,x,1,f(x*100,0)+' %')));
 const imp={};for(const [k,x] of m.importance)imp[name(k)]=(imp[name(k)]||0)+x;const top=Object.entries(imp).sort((a,b)=>b[1]-a[1]).slice(0,6);byId('v4-importance').replaceChildren(...top.map(([k,x])=>meter(k,x,top[0][1],f(x*100,0)+' %')));
 curve=v.curve;proven=m.proven;byId('v4-curve-empty').hidden=true;draw();byId('v4-curve-source').textContent='Du '+day(v.start)+' au '+day(v.end)+', '+v.predictions.toLocaleString('fr-FR')+' prédictions. Si la courbe monte, le noyau est utile ; plate ou en baisse, il ne l’est pas.';
 const t=el('table'),h=el('tr');for(const x of ['Instrument','Hausse','Témoin'])h.append(el('th','',x));t.append(h);for(const x of [...(d.current||[])].sort((a,b)=>Math.abs(b.p-b.base)-Math.abs(a.p-a.base))){const r=el('tr');r.tabIndex=0;r.append(el('td','',pair(x.symbol)),el('td',x.night?'muted':!m.proven?'':x.p>.53?'positive':x.p<.47?'negative':'',x.night?'pause nuit':f(x.p*100)+' %'),el('td','muted',f(x.base*100)+' %'));r.onclick=()=>desk.select(x.symbol,desk.activeFrame);r.onkeydown=e=>{if(e.key==='Enter')r.onclick()};t.append(r)}byId('v4-pred').replaceChildren(d.current?.length?t:el('p','muted','Prédictions en attente.'))}
const SRC={FRED:'FRED, Réserve fédérale de St. Louis',BCE:'Banque centrale européenne',CFTC:'CFTC, positions des spéculateurs',ALTERNATIVE:'Alternative.me, sentiment crypto'};
function sources(d){byId('v4-sources').replaceChildren(...d.sources.map(s=>{const x=el('details','v4-src'),a=el('summary','',SRC[s.id]||s.id);a.append(el('span',s.ok?'positive':'off',s.ok?s.series.length+' séries':s.series.length?'Ancien':'Indisponible'));x.append(a);x.open=s.id==='FRED'||!s.ok&&!!s.error;if(!s.ok&&s.error)x.append(el('p','muted',s.error));const t=el('table');for(const q of s.series){const r=el('tr'),p=s.id==='CFTC'?q.value*100:q.value,o=s.id==='CFTC'?q.previous*100:q.previous;r.append(el('td','',q.label),el('td','',f(p,s.id==='ALTERNATIVE'?0:2)+(s.id==='CFTC'?' %':'')),el('td',p>o?'positive':p<o?'negative':'',q.previous===null?'':(p>o?'+':'')+f(p-o,s.id==='ALTERNATIVE'?0:2)),el('td','muted',q.day.slice(8)+'/'+q.day.slice(5,7)));t.append(r)}x.append(t);return x}))}
async function load(){try{paint(await request('/api/learner'))}catch(e){byId('v4-learn-state').textContent='INDISPONIBLE';if(!curve)byId('v4-verdict-why').textContent='Relance Ouvrir-Nexus-V4.cmd pour activer le noyau. '+e.message}}
async function src(){try{const d=await request('/api/sources');const k=JSON.stringify(d);if(k!==seen){seen=k;sources(d)}}catch(e){byId('v4-sources').replaceChildren(el('p','muted',e.message))}}
load();src();setInterval(()=>{if(!document.hidden&&!byId('dashboard').hidden)load()},15000);setInterval(()=>{if(!document.hidden)src()},60000);
}
