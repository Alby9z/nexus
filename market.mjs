import {createChart,CandlestickSeries,HistogramSeries} from './node_modules/lightweight-charts/dist/lightweight-charts.standalone.production.mjs';
const root=document.getElementById('charts');
const forex=["AUDCAD","AUDCHF","AUDJPY","AUDNZD","AUDUSD","CADCHF","CADJPY","CHFJPY","EURAUD","EURCAD","EURCHF","EURCZK","EURGBP","EURHUF","EURJPY","EURNOK","EURNZD","EURPLN","EURUSD","GBPAUD","GBPCAD","GBPCHF","GBPJPY","GBPNZD","GBPUSD","NZDCAD","NZDCHF","NZDJPY","NZDUSD","USDCAD","USDCHF","USDCNH","USDCZK","USDHKD","USDHUF","USDILS","USDMXN","USDNOK","USDPLN","USDSEK","USDSGD","USDZAR","XAUUSD","BTCUSD"];
const frames=['M1','M5','M15','M30','H1','H4','D1'];
const pair=s=>s.length===6?s.slice(0,3)+' / '+s.slice(3):s;
const cards=[];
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
 const chart=createChart(host,{autoSize:true,layout:{background:{color:'#080f20'},textColor:'#b9dcef',attributionLogo:true,fontSize:10},grid:{vertLines:{color:'#152b40'},horzLines:{color:'#152b40'}},timeScale:{timeVisible:true},rightPriceScale:{borderColor:'#32617b'}});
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
   status.textContent=bars.length+' bougies · '+new Date(bars.at(-1).time*1000).toLocaleString('fr-FR')+' · MT5';
   }catch(e){if(rev===revision){series.setData([]);volume.setData([]);loadedKey='';status.textContent='MT5 : '+e.message}}finally{busy=false;if(queued){queued=false;load()}}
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
   symbol.value=s;tf.value=f;configuredSymbol=s;configuredFrame=f;revision++;series.setData([]);volume.setData([]);status.textContent='Chargement…';load();
 }
 symbol.onchange=activate;tf.onchange=activate;
 cards.push({symbol,tf,render,load,configure});load();setInterval(()=>{if(!root.closest('[hidden]'))load()},20000);
}
function renderRadar(){
 const radar=document.getElementById('markets');if(!radar)return;const scroll=radar.scrollTop;radar.classList.add("radar-scroll");radar.replaceChildren();
 for(const s of radarSymbols()){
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
renderRadar();pollQuotes();setInterval(pollQuotes,5000);

;(()=>{
const host=document.querySelector('.desk-side');if(!host||document.getElementById('holo-scanner'))return;
const card=document.createElement('article');card.id='holo-scanner';
card.innerHTML=`<h3>QUANTUM HOLO SCANNER</h3><div class="hs-controls"><select class="hs-symbol" aria-label="Paire Forex"></select><select class="hs-frame" aria-label="Temporalite"><option>M1</option><option>M5</option><option selected>M15</option><option>M30</option><option>H1</option><option>H4</option><option>D1</option></select></div><div class="hs-pair">EUR/USD</div><svg viewBox="0 0 340 310" aria-label="Consensus directionnel"><defs><radialGradient id="hs-glow"><stop stop-color="#fff"/><stop offset=".25" stop-color="#9efbff"/><stop offset="1" stop-color="#17caff" stop-opacity="0"/></radialGradient><filter id="hs-light"><feGaussianBlur stdDeviation="3" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter></defs><g class="hs-rings"></g><g class="hs-ticks"></g><g fill="none" stroke="#38dfff" opacity=".2"><path d="M170 8V290 M15 155H325"/><ellipse cx="170" cy="155" rx="145" ry="48" transform="rotate(35 170 155)"/><ellipse cx="170" cy="155" rx="145" ry="48" transform="rotate(-35 170 155)"/></g><g fill="none" stroke-width="5" filter="url(#hs-light)"><path d="M47 155 A123 123 0 0 1 108.5 48.5" stroke="#ff4268"/><path d="M108.5 48.5 A123 123 0 0 1 231.5 48.5" stroke="#ffc65b"/><path d="M231.5 48.5 A123 123 0 0 1 293 155" stroke="#22ffab"/></g><g font-size="12" font-weight="bold" text-anchor="middle"><text x="78" y="111" fill="#ff4268">SELL</text><text x="170" y="61" fill="#ffc65b">NEUTRE</text><text x="262" y="111" fill="#22ffab">BUY</text></g><g class="hs-sweep"><path d="M170 155 L170 18 A137 137 0 0 1 238.5 36.4 Z" fill="#25dcff" opacity=".10"/></g><g class="hs-needle" filter="url(#hs-light)"><path d="M165 133 L170 65 L175 133 Z" fill="currentColor"/></g><circle cx="170" cy="155" r="42" fill="#071624" stroke="currentColor" stroke-opacity=".5"/><circle class="hs-orbit" cx="170" cy="155" r="35" fill="none" stroke="currentColor" stroke-dasharray="14 5 2 5"/><circle class="hs-pulse" cx="170" cy="155" r="30" fill="url(#hs-glow)"/><g class="hs-orbit" fill="none" stroke="currentColor" filter="url(#hs-light)"><ellipse cx="170" cy="155" rx="29" ry="10"/><ellipse cx="170" cy="155" rx="29" ry="10" transform="rotate(60 170 155)"/><ellipse cx="170" cy="155" rx="29" ry="10" transform="rotate(120 170 155)"/><circle cx="199" cy="155" r="2" fill="#fff"/></g><text class="hs-state" x="170" y="230" fill="currentColor" text-anchor="middle" font-size="23" font-weight="bold">ATTENTE</text><text class="hs-percent" x="170" y="255" fill="currentColor" text-anchor="middle" font-size="18">—</text><text x="170" y="275" fill="#819db5" text-anchor="middle" font-size="10">CONSENSUS DIRECTIONNEL</text></svg><div class="hs-counts">—</div><div class="hs-status">Chargement MT5</div>`;
host.append(card);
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