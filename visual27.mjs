/* V2.7 – navigation libre, fiches visuelles, backtest de recherche */
const $=id=>document.getElementById(id);
const make=(tag,cls,text)=>{const e=document.createElement(tag);if(cls)e.className=cls;if(text!==undefined)e.textContent=text;return e};
const nav=$('nav'), buttons=[...nav.querySelectorAll('button[data-page]')], navKey='qn-nav-slots-v27';
let slots={}, editing=false, selected=null, columns=8, extraRows=1;
function defaults(){return Object.fromEntries(buttons.map((b,i)=>[b.dataset.page,i]))}
function readSlots(){
 const base=defaults();try{const saved=JSON.parse(localStorage.getItem(navKey)||'{}');const used=new Set();for(const b of buttons){const n=saved[b.dataset.page];if(Number.isInteger(n)&&n>=0&&n<80&&!used.has(n)){base[b.dataset.page]=n;used.add(n)}else{let x=0;while(used.has(x))x++;base[b.dataset.page]=x;used.add(x)}}}catch{}return base
}
slots=readSlots();
function persist(){try{localStorage.setItem(navKey,JSON.stringify(slots))}catch{}}
function coords(e,i){e.dataset.slot=String(i);e.style.gridColumn=String(i%columns+1);e.style.gridRow=String(Math.floor(i/columns)+1)}
function moveSlot(name,to){
 if(!Object.hasOwn(slots,name)||!Number.isInteger(to)||to<0||to>=80)return;
 const from=slots[name],other=Object.keys(slots).find(k=>slots[k]===to);if(other)slots[other]=from;slots[name]=to;selected=null;persist();renderNav();
 $('nav-edit-hint').textContent=name+' déplacé · disposition enregistrée';
}
function renderNav(){
 columns=Math.max(2,Math.min(9,Math.floor((nav.clientWidth-24)/126)||2));
 nav.style.setProperty('--nav-cols',columns);nav.classList.toggle('editing',editing);
 nav.querySelectorAll('.nav-slot').forEach(e=>e.remove());
 nav.append(...buttons.slice().sort((a,b)=>slots[a.dataset.page]-slots[b.dataset.page]));
 for(const b of buttons){coords(b,slots[b.dataset.page]);b.draggable=editing;b.classList.toggle('nav-selected',editing&&selected===b.dataset.page);b.title=editing?'Déplacer : glisser ou sélectionner puis choisir une case. Flèches clavier.':b.dataset.page;}
 if(editing){
  const max=Math.min(80,(Math.ceil((Math.max(...Object.values(slots))+1)/columns)+extraRows)*columns);
  for(let i=0;i<max;i++){if(Object.values(slots).includes(i))continue;const cell=make('button','nav-slot','+');cell.type='button';cell.setAttribute('aria-label','Case libre '+(Math.floor(i/columns)+1)+', '+(i%columns+1));coords(cell,i);nav.append(cell)}
 }
}
function setEditing(v){editing=v;selected=null;extraRows=1;$('nav-edit').setAttribute('aria-pressed',String(v));$('nav-edit').textContent=v?'✓ Terminer':'✥ Organiser le menu';$('nav-reset').hidden=!v;$('nav-edit-hint').textContent=v?'Glisse un bouton dans une case (ou sélectionne-le puis clique sur une case).':'Menu personnalisable · disposition mémorisée';renderNav()}
$('nav-edit').onclick=()=>setEditing(!editing);$('nav-reset').onclick=()=>{slots=defaults();selected=null;persist();renderNav();$('nav-edit-hint').textContent='Disposition initiale restaurée'};
nav.addEventListener('click',e=>{if(!editing)return;const b=e.target.closest('button');if(!b)return;e.preventDefault();e.stopImmediatePropagation();
 if(b.dataset.page){if(selected&&selected!==b.dataset.page){moveSlot(selected,Number(b.dataset.slot));return}selected=selected===b.dataset.page?null:b.dataset.page;renderNav()}
 else if(b.classList.contains('nav-slot')&&selected)moveSlot(selected,Number(b.dataset.slot));
},true);
nav.addEventListener('dragstart',e=>{const b=e.target.closest('button[data-page]');if(!editing||!b){e.preventDefault();return}selected=b.dataset.page;e.dataTransfer.setData('text/plain',selected);e.dataTransfer.effectAllowed='move';b.classList.add('nav-selected')});
nav.addEventListener('dragover',e=>{if(editing&&e.target.closest('[data-slot]')){e.preventDefault();e.dataTransfer.dropEffect='move'}});
nav.addEventListener('drop',e=>{if(!editing)return;const target=e.target.closest('[data-slot]');if(!target)return;e.preventDefault();const name=e.dataTransfer.getData('text/plain');moveSlot(name,Number(target.dataset.slot))});
nav.addEventListener('dragend',()=>{selected=null;renderNav()});
nav.addEventListener('keydown',e=>{const b=e.target.closest('button[data-page]');if(!editing||!b)return;const delta={ArrowLeft:-1,ArrowRight:1,ArrowUp:-columns,ArrowDown:columns}[e.key];if(delta===undefined)return;e.preventDefault();moveSlot(b.dataset.page,slots[b.dataset.page]+delta);b.focus()});
new ResizeObserver(()=>renderNav()).observe(nav);renderNav();

const defs={
Q01:{title:'Suivi de tendance',family:'Tendance',short:'Les moyennes mobiles indiquent le sens du marché.',rule:'EMA 20 > 50 > 200 : haussier. Ordre inverse : baissier.',legend:['EMA 20','EMA 50','EMA 200'],keys:['ema20','ema50','ema200'],kind:'price'},
Q02:{title:'Retournement RSI',family:'Contrariant',short:'Détecte les zones de surachat et de survente.',rule:'RSI 14 simple : sous 30 = signal haussier ; au-dessus de 70 = baissier.',legend:['RSI 14','Seuils 30 / 70'],keys:['rsi'],kind:'rsi'},
Q03:{title:'Momentum MACD',family:'Momentum',short:'Mesure la force et la direction du mouvement.',rule:'MACD et histogramme tous deux positifs ou tous deux négatifs.',legend:['MACD','Histogramme'],keys:['macd','histogram'],kind:'macd'},
Q04:{title:'Bandes de Bollinger',family:'Retour à la moyenne',short:'Repère une clôture hors de son enveloppe statistique.',rule:'Clôture sous la bande basse ou au-dessus de la haute. 20 périodes, 2 écarts-types.',legend:['Bande basse','Bande haute'],keys:['lower','upper'],kind:'price'},
Q05:{title:'Cassure Donchian',family:'Breakout',short:'Repère la sortie du canal des 20 bougies précédentes.',rule:'Clôture au-dessus du plus haut précédent ou sous le plus bas.',legend:['Plus haut 20','Plus bas 20'],keys:['high','low'],kind:'price'},
Q06:{title:'Régime de volatilité',family:'Filtre de risque',short:'Compare l’amplitude récente au régime de référence.',rule:'ATR 14 / amplitude vraie moyenne 50. Aucun signal directionnel.',legend:['Ratio ATR','Référence 1'],keys:['ratio'],kind:'vol'},
Q07:{title:'SMC • Structure',family:'Smart Money',short:'Observe une cassure de structure confirmée.',rule:'Prototype BOS sur pivots confirmés. Les blocs et CHoCH/MSS sont descriptifs.',legend:['Pivot haut','Pivot bas'],keys:['swing_high','swing_low'],kind:'price'},
Q09:{title:'Ichimoku Kinko Hyo',family:'Tendance',short:'Prix et nuage Kumo',rule:'9/26/52, decalage 26, confirmation Tenkan/Kijun et Chikou.',legend:['Senkou A','Senkou B'],keys:['span_a','span_b'],kind:'price'},
Q08:{title:'ICT • Liquidité',family:'Liquidité',short:'Recherche un balayage des niveaux de liquidité.',rule:'Balayage du plus haut/bas des 20 bougies précédentes ; FVG détecté séparément.',legend:['Liquidité haute','Liquidité basse'],keys:['previous_high','previous_low'],kind:'price'}
};
const palette=['#66c9ff','#f3c970','#bca2ff'];
const fmt=(n,d=2)=>Number.isFinite(n)?n.toLocaleString('fr-FR',{maximumFractionDigits:d}):'—';
const pct=n=>Number.isFinite(n)?(n>0?'+':'')+fmt(n,2)+' %':'—';
const instrument=s=>s.length===6?s.slice(0,3)+' / '+s.slice(3):s;
function time(t){return Number.isFinite(t)?new Date(t*1000).toISOString().slice(0,16).replace('T',' '):'—'}
function graph(points,def,id){
 const canvas=make('canvas','qn-mini-chart');canvas.width=640;canvas.height=212;canvas.setAttribute('role','img');canvas.setAttribute('aria-label',def.title+' : historique réel des indicateurs');
 const x=canvas.getContext('2d'),W=640,H=212,L=12,R=72,T=12,B=20;
 x.fillStyle='#0a1524';x.fillRect(0,0,W,H);const n=points.length;
 const vals=def.keys.map(k=>points.map(p=>p.metrics[id]?.[k]??null));
 let all=vals.flat().filter(Number.isFinite);if(def.kind==='price')all.push(...points.flatMap(p=>[p.low,p.high]));
 if(def.kind==='rsi')all.push(0,100);if(def.kind==='macd')all.push(0);if(def.kind==='vol')all.push(1,0);
 if(!all.length||!n){x.fillStyle='#aac1d2';x.font='20px Segoe UI';x.fillText('Historique indisponible',20,90);return canvas}
 let min=Math.min(...all),max=Math.max(...all);if(max===min){max+=Math.max(Math.abs(min)*.002,.00001);min-=Math.max(Math.abs(min)*.002,.00001)}
 const pad=(max-min)*.045;min-=pad;max+=pad;
 const xx=i=>L+(i+.5)*(W-L-R)/n,yy=v=>T+(max-v)*(H-T-B)/(max-min);
 for(let i=0;i<4;i++){const v=max-(max-min)*i/3,y=yy(v);x.strokeStyle='#203548';x.lineWidth=1;x.beginPath();x.moveTo(L,y);x.lineTo(W-R,y);x.stroke();x.fillStyle='#8ba5b6';x.font='17px Segoe UI';x.fillText(fmt(v,def.kind==='price'?5:def.kind==='macd'?6:2),W-R+5,y+5)}
 function line(values,color,dash=[]){x.strokeStyle=color;x.lineWidth=2.7;x.setLineDash(dash);x.beginPath();let started=false;for(let i=0;i<n;i++){const v=values[i];if(!Number.isFinite(v)){started=false;continue}if(started)x.lineTo(xx(i),yy(v));else{x.moveTo(xx(i),yy(v));started=true}}x.stroke();x.setLineDash([])}
 function horizontal(v,color){line(Array(n).fill(v),color,[7,5])}
 if(def.kind==='price'){
  if(id==='Q09'){for(let i=1;i<n;i++){const a=vals[0][i-1],b=vals[1][i-1],c=vals[0][i],d=vals[1][i];if(![a,b,c,d].every(Number.isFinite))continue;x.fillStyle=(a+b*0+c>=b+d)?'#38dca544':'#f0647844';x.beginPath();x.moveTo(xx(i-1),yy(a));x.lineTo(xx(i),yy(c));x.lineTo(xx(i),yy(d));x.lineTo(xx(i-1),yy(b));x.closePath();x.fill()}}
  const cw=Math.max(2,(W-L-R)/n*.52);
  points.forEach((p,i)=>{const color=p.close>=p.open?'#60dca4':'#e98ba1';x.strokeStyle=color;x.fillStyle=color;x.lineWidth=1.6;x.beginPath();x.moveTo(xx(i),yy(p.high));x.lineTo(xx(i),yy(p.low));x.stroke();x.fillRect(xx(i)-cw/2,Math.min(yy(p.open),yy(p.close)),cw,Math.max(1.7,Math.abs(yy(p.open)-yy(p.close))))});
  vals.forEach((v,i)=>line(v,palette[i]));
 }else if(def.kind==='macd'){
  horizontal(0,'#8294a8');vals[1].forEach((v,i)=>{if(!Number.isFinite(v))return;x.fillStyle=v>=0?'#60dca4':'#e98ba1';x.fillRect(xx(i)-3,Math.min(yy(0),yy(v)),6,Math.max(1,Math.abs(yy(v)-yy(0))))});line(vals[0],palette[0]);
 }else{if(def.kind==='rsi'){horizontal(30,'#f3c970');horizontal(70,'#f3c970')}if(def.kind==='vol')horizontal(1,'#f3c970');line(vals[0],palette[0])}
 x.fillStyle='#8ba5b6';x.font='15px Segoe UI';x.fillText('Historique',L,H-4);x.textAlign='right';x.fillText('Dernière bougie',W-R,H-4);return canvas
}
function metricText(row){const m=row.metrics||{};switch(row.id){
 case 'Q01':return 'EMA 20 '+fmt(m.ema20,5)+' · 50 '+fmt(m.ema50,5)+' · 200 '+fmt(m.ema200,5);
 case 'Q02':return 'RSI '+fmt(m.rsi,1)+' / 100';
 case 'Q03':return 'MACD '+fmt(m.macd,6)+' · Hist. '+fmt(m.histogram,6);
 case 'Q04':return 'Basse '+fmt(m.lower,5)+' · Haute '+fmt(m.upper,5);
 case 'Q05':return 'Haut '+fmt(m.high,5)+' · Bas '+fmt(m.low,5);
 case 'Q06':return 'Ratio '+fmt(m.ratio,2)+' × · ATR '+fmt(m.atr14,5);
 case 'Q07':return 'BOS '+(m.bos===1?'haussier':m.bos===-1?'baissier':'non détecté')+' · '+(m.premium_discount||'—');
 case 'Q08':return 'Sweep '+(m.sweep===1?'bas':m.sweep===-1?'haut':'absent')+' · FVG '+(m.fvg===1?'haussier':m.fvg===-1?'baissier':'absent');
 default:return '';
}}
function strategyCard(row,points){
 const def=defs[row.id];if(!def)return;
 const card=make('article','qn-strategy-card'),heading=make('div','qn-card-title'),title=make('div');
 title.append(make('small','qn-family',row.id+' · '+def.family),make('h2','',def.title));
 const dir=row.id==='Q06'?'filter':row.signal==='HAUSSIER'?'up':row.signal==='BAISSIER'?'down':'neutral';
 heading.append(title,make('span','qn-signal '+dir,dir==='up'?'↑ Haussier':dir==='down'?'↓ Baissier':dir==='filter'?'Filtre':'— Neutre'));
 card.append(heading,make('p','qn-short',def.short),graph(points,def,row.id));
 const legend=make('div','qn-legend');def.legend.forEach((l,i)=>{const item=make('span','',l);item.style.setProperty('--legend-color',palette[i]);legend.append(item)});card.append(legend,make('strong','qn-reading',metricText(row)));
 const details=make('details','qn-details');details.append(make('summary','','Comment ça marche ?'),make('p','',def.rule));
 if(row.id==='Q07'){const last=row.metrics.structure?.at(-1);details.append(make('p','',last?'Dernière structure : '+last.type+' · blocs actifs : '+(row.metrics.order_blocks?.length||0)+' · Breakers : '+(row.metrics.breaker_blocks?.length||0):'Pas de structure détectée dans la fenêtre.'));details.append(make('p','qn-subtle','Prototype : le signal ne représente pas une stratégie SMC complète.'))}
 if(row.id==='Q08')details.append(make('p','', 'IFVG : '+(row.metrics.ifvg?.length||0)+' · AMD : '+(row.metrics.amd||'—')),make('p','qn-subtle','Prototype : les zones horaires MT5 ne sont pas corrigées ; aucune validation Kill Zone.'));
 card.append(details);return card
}
function field(label,control){const wrap=make('label','qn-field',label);wrap.append(control);return wrap}
function optionSelect(items,val){const s=make('select');for(const [v,t] of items)s.add(new Option(t,v));s.value=val;return s}
function marketControls(){
 const syms=window.quantumMarkets?.symbols||['EURUSD','GBPUSD','XAUUSD','BTCUSD','USDJPY'];
 const s=optionSelect(syms.map(s=>[s,instrument(s)]),window.quantumMarkets?.active||'EURUSD'),f=optionSelect(['M1','M5','M15','M30','H1','H4','D1'].map(x=>[x,x]),'M15');
 return {s,f}
}
async function request(path,params,signal){const r=await fetch(path+'?'+new URLSearchParams(params),{cache:'no-store',signal});const d=await r.json();if(!d.ok)throw Error(d.error||'Données indisponibles');return d}
let pending=null;
function pageShell(title,subtitle){
 const shell=make('section','qn-research');shell.append(make('h1','',title),make('p','qn-lead',subtitle));$('page').replaceChildren(shell);return shell
}
function showStrategies(){
 const shell=pageShell('Les 9 stratégies','Un graphique par méthode. Clique sur « Comment ça marche ? » pour la règle exacte.');
 const {s,f}=marketControls(),bar=make('div','qn-controls'),go=make('button','qn-primary','Analyser');bar.append(field('Instrument',s),field('Unité de temps',f),go);shell.append(bar);
 const status=make('p','qn-status','Chargement…'),overview=make('div','qn-overview'),grid=make('div','qn-strategy-grid');shell.append(status,overview,grid);
 async function load(){pending?.abort();const ctrl=new AbortController();pending=ctrl;go.disabled=true;status.textContent='Lecture des bougies MT5 et calcul des 9 stratégies…';try{
 const d=await request('/api/strategies',{symbol:s.value,frame:f.value},ctrl.signal);if(!shell.isConnected||ctrl.signal.aborted)return;
 status.textContent=instrument(d.symbol)+' · '+d.frame+' · '+d.closed_bars+' bougies clôturées · dernière : '+time(d.last_bar)+' (horodatage MT5 brut)';
 overview.replaceChildren();grid.replaceChildren(); const counts=[['↑ Haussier','up',d.strategies.filter(r=>r.signal==='HAUSSIER').length],['↓ Baissier','down',d.strategies.filter(r=>r.signal==='BAISSIER').length],['— Neutre','neutral',d.strategies.filter(r=>r.signal==='NEUTRE'&&r.id!=='Q06').length],['Filtre','filter',1]];
 for(const [label,cls,n] of counts){const box=make('div','qn-count '+cls);box.append(make('strong','',String(n)),make('span','',label));overview.append(box)}
 for(const row of d.strategies)grid.append(strategyCard(row,d.visual));
 const age=Date.now()/1000-d.last_bar; status.append(make("span","qn-subtle"," | Actualise "+new Date().toLocaleTimeString("fr-FR")+" | "+(age< -5?"Horloge MT5 a verifier":age>({M1:60,M5:300,M15:900,M30:1800,H1:3600,H4:14400,D1:86400}[d.frame]||900)*2?"Historique ancien / session non verifiee":"Bougie recente"))); status.append(make('span','qn-subtle',' · Signaux historiques expérimentaux, pas des ordres.'));
 }catch(e){if(!ctrl.signal.aborted&&shell.isConnected)status.textContent='Analyse indisponible : '+e.message}finally{if(!ctrl.signal.aborted)go.disabled=false}}
 go.onclick=load;s.onchange=f.onchange=load;const timer=setInterval(()=>{if(!shell.isConnected){clearInterval(timer);return}if(!go.disabled&&!shell.closest("[hidden]"))load()},180000);load()
}
function capitalGraph(values){
 const c=make('canvas','qn-equity-chart');c.width=640;c.height=172;c.setAttribute('role','img');c.setAttribute('aria-label','Courbe du capital simulé indexé');const x=c.getContext('2d'),w=640,h=172,L=12,R=68,T=10,B=16;
 x.fillStyle='#0a1524';x.fillRect(0,0,w,h);if(!values?.length)return c;let a=Math.min(100,...values),b=Math.max(100,...values);if(a===b){a-=1;b+=1}let p=(b-a)*.08;a-=p;b+=p;
 const xx=i=>L+i*(w-L-R)/Math.max(1,values.length-1),yy=v=>T+(b-v)*(h-T-B)/(b-a);
 x.strokeStyle='#405365';x.setLineDash([6,5]);x.beginPath();x.moveTo(L,yy(100));x.lineTo(w-R,yy(100));x.stroke();x.setLineDash([]);
 x.strokeStyle=values.at(-1)>=100?'#65d6aa':'#e18da4';x.lineWidth=3;x.beginPath();values.forEach((v,i)=>i?x.lineTo(xx(i),yy(v)):x.moveTo(xx(i),yy(v)));x.stroke();
 x.fillStyle='#abc1d0';x.font='17px Segoe UI';x.fillText(fmt(b,2),w-R+5,18);x.fillText(fmt(a,2),w-R+5,h-10);return c
}
function resultCard(row,period){
 const m=row[period],def=defs[row.id],c=make('article','qn-strategy-card qn-result-card'),head=make('div','qn-card-title'),title=make('div');title.append(make('small','qn-family',row.id+' · '+def.family),make('h2','',def.title));
 const tag=!row.directional?'Filtre non directionnel':!m.trades?'Aucun signal':m.trades<30?'Échantillon limité':'Résultat historique';
 head.append(title,make('span','qn-signal '+(!m.trades?'neutral':'filter'),tag));c.append(head);
 if(!m.trades){c.append(make('p','qn-short',row.directional?'Aucun trade simulé dans ce bloc.':'ATR : observation uniquement ; aucune transaction simulée.'));return c}
 const stats=make('div','qn-result-stats');
 for(const [label,value,cls] of [['Rendement net',pct(m.net_return),m.net_return>=0?'up':'down'],['Rendement brut',pct(m.gross_return),''],['Trades',String(m.trades),''],['Trades gagnants',fmt(m.win_rate,1)+' %',''],['Drawdown max.',fmt(m.max_drawdown,2)+' %',''],['Profit factor*',fmt(m.profit_factor,2),'']]){const e=make('div','qn-stat');e.append(make('small','',label),make('strong',cls,value));stats.append(e)}
 c.append(stats,capitalGraph(m.curve),make('small','qn-subtle','Capital indexé 100 · simulation indépendante · frais inclus'));return c
}
function numberInput(v){const e=make('input');e.type='number';e.min='0';e.max='1000';e.step='0.1';e.value=String(v);e.required=true;return e}
function showBacktest(){
 const shell=pageShell('Backtest des 9 stratégies','Teste les mêmes règles sur l’historique MT5, sans ordre réel.');
 const ctrl=make('form','qn-controls'),{s,f}=marketControls(),count=optionSelect([['500','500 bougies'],['1000','1 000 bougies'],['2000','2 000 bougies']],'500'),spread=numberInput(2),commission=numberInput(1),slippage=numberInput(1),go=make('button','qn-primary','Lancer le backtest');go.type='submit';
 ctrl.append(field('Instrument',s),field('Unité',f),field('Historique',count),field('Spread (pb)',spread),field('Commission (pb)',commission),field('Glissement (pb)',slippage),go);shell.append(ctrl,make('p','qn-subtle','Hypothèses modifiables, non mesurées chez le courtier : 1 pb = 0,01 % de coût aller-retour.'));
 const status=make('p','qn-status','Prêt'),switcher=make('div','qn-period-tabs'),grid=make('div','qn-strategy-grid');shell.append(status,switcher,grid);
 let data=null,period='all';
 function render(){if(!data)return;grid.replaceChildren(...data.strategies.map(x=>resultCard(x,period)));const w=data.walk_forward;if(w){const c=make("article","qn-strategy-card");c.append(make("h2","","Walk-Forward | Hors echantillon"),make("p","",w.folds.length+" cycles | "+w.train+" observations entrainement / "+w.test+" test"),make("p","","Trades : "+w.aggregate.trades+" | Rendement net : "+(w.aggregate.net_return?.toFixed(2)??"N/A")+" % | Drawdown : "+(w.aggregate.max_drawdown?.toFixed(2)??"N/A")+" %"),make("p","","Recherche historique, pas une garantie de rentabilite"));for(const f of w.folds)c.append(make("p","", "Test "+f.test_start+"-"+f.test_end+" | "+(f.selected||"Neutre")+" | "+(f.metrics.net_return?.toFixed(2)??"N/A")+" %"));grid.prepend(c)}[...switcher.children].forEach(b=>b.classList.toggle('active',b.dataset.period===period))}
 for(const [key,label] of [['all','Tout l’historique'],['first_block','70 % initial'],['validation','30 % final']]){const b=make('button','',label);b.dataset.period=key;b.onclick=()=>{period=key;render()};switcher.append(b)}switcher.hidden=true;
 const expl=make('details','qn-details qn-method');expl.append(make('summary','','Méthode et limites'),make('p','','300 bougies d’amorçage. Signal sur clôture, entrée à l’ouverture suivante, sortie à sa clôture. Capital indexé à 100, sans levier, sans SL/TP, frais fixes aller-retour. Bloc final 30 % distinct temporellement, sans optimisation ni validation de rentabilité future.'),make('p','','* Profit factor : somme des rendements nets positifs / valeur absolue des négatifs ; non défini sans perte. Pas de spread historique exact, de swap, d’exécution réelle ou de conformité FTMO.'));shell.append(expl);
 async function load(){pending?.abort();const job=new AbortController();pending=job;go.disabled=true;switcher.hidden=true;grid.replaceChildren();status.textContent='Calcul chronologique des 8 moteurs…';try{const d=await request('/api/backtest',{symbol:s.value,frame:f.value,count:count.value,spread:spread.value,commission:commission.value,slippage:slippage.value},job.signal);
 if(!shell.isConnected||job.signal.aborted)return;data=d;period='all';switcher.hidden=false;status.textContent=instrument(d.symbol)+' · '+d.frame+' · '+d.bars+'/'+d.requested+' bougies reçues · '+d.opportunities+' opportunités après amorçage · '+d.validation_opportunities+' dans le bloc final · '+time(d.first)+' → '+time(d.last)+' (MT5 brut)';render()
 }catch(e){if(!job.signal.aborted&&shell.isConnected)status.textContent='Backtest indisponible : '+e.message}finally{if(!job.signal.aborted)go.disabled=false}}
 ctrl.addEventListener('input',()=>{pending?.abort();go.disabled=false;data=null;switcher.hidden=true;grid.replaceChildren();status.textContent='Paramètres modifiés · relancer le backtest.'});ctrl.onsubmit=e=>{e.preventDefault();load()};load()
}
nav.addEventListener('click',e=>{const name=e.target.closest('button')?.dataset.page;if(!name||editing)return;pending?.abort();pending=null;if(name==='Stratégies')showStrategies();if(name==='Backtest')showBacktest()});
if(new URLSearchParams(location.search).get('page')==='strategies')buttons.find(b=>b.dataset.page==='Stratégies')?.click();
else if(new URLSearchParams(location.search).get('page')==='backtest')buttons.find(b=>b.dataset.page==='Backtest')?.click();

if(new URLSearchParams(location.search).get('page')==='calculator')buttons.find(b=>b.dataset.page==='Calculatrices')?.click();
