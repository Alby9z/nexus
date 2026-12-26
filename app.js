'use strict';const $=id=>document.getElementById(id);const names=['Technique','Tendance','Macro','Sentiment','Volatilité','Quant','Stratégie','Risque','Exécution','Audit','Guardian','Core'];const sources=['TradingView','MetaTrader 5','OpenAI','Claude','Grok','Ollama','FED / BCE','FRED / BLS'];let running=true,period=Number(localStorage.getItem('qn-period'))||180,left=period;const log=s=>{const d=document.createElement('div');d.textContent=new Date().toLocaleTimeString('fr-FR')+' • '+s;$('log').prepend(d);while($('log').children.length>60)$('log').lastChild.remove()};$('interval').value=String(period);$('metrics').innerHTML=[['SOLDE MT5','—'],['EQUITY MT5','—'],['P&L LATENT','—'],['MARGE LIBRE','—'],['MARGE UTILISÉE','—'],['POSITIONS','—']].map(([a,b])=>`<div class="metric"><small>${a}</small><strong>${b}</strong></div>`).join('');$('markets').innerHTML=['BTC/USD','EUR/USD','XAU/USD','GBP/USD'].map(x=>`<div class="line">${x}<span class="off">Hors ligne</span></div>`).join('');$('connections').innerHTML=sources.map(x=>`<div class="line">${x}<span class="off">○</span></div>`).join('');$('agents').className='chips';$('agents').innerHTML=names.map(x=>`<span class="chip">${x}</span>`).join('');$('matrix').innerHTML=names.slice(0,6).map(x=>`<div class="line">${x}<span>— NON ÉVALUÉ</span></div>`).join('');const pages=['Cockpit','Agents IA','Macro radar','Stratégies','Backtest','Transactions','Mémoire','Connexions','Calculatrices'];pages.forEach((name,i)=>{const b=document.createElement('button');b.textContent=name;b.dataset.page=name;b.setAttribute('type','button');b.onclick=()=>{document.querySelectorAll('nav button').forEach(x=>x.classList.remove('active'));b.classList.add('active');$('dashboard').hidden=i!==0;$('page').hidden=i===0;if(i){$('page').replaceChildren();const a=document.createElement('article');const h=document.createElement('h3');h.textContent=name;const p=document.createElement('p');p.textContent='Module non encore intégré.';a.append(h,p);if(name==='Connexions')sources.forEach(s=>{const d=document.createElement('div');d.className='line';d.textContent=s+' — non configuré';a.append(d)});$('page').append(a)}};$('nav').append(b);if(!i)b.classList.add('active')});function context(c){const r=c.getBoundingClientRect(),d=Math.min(devicePixelRatio||1,2);if(c.width!==Math.round(r.width*d)||c.height!==Math.round(r.height*d)){c.width=Math.round(r.width*d);c.height=Math.round(r.height*d)}const x=c.getContext('2d');x.setTransform(d,0,0,d,0,0);return [x,r.width,r.height]}function neural(t){const c=$('neural');if(!c.clientWidth)return;const [x,w,h]=context(c);x.clearRect(0,0,w,h);const cx=w/2,cy=h/2,r=Math.min(w*.32,h*.34);const g=x.createRadialGradient(cx,cy,0,cx,cy,r*1.7);g.addColorStop(0,'#1c5f8c88');g.addColorStop(1,'#00000000');x.fillStyle=g;x.fillRect(0,0,w,h);x.strokeStyle='#23445c';for(let j=0;j<w;j+=24){x.beginPath();x.moveTo(j,0);x.lineTo(j,h);x.stroke()}for(let j=0;j<h;j+=24){x.beginPath();x.moveTo(0,j);x.lineTo(w,j);x.stroke()}for(let j=0;j<12;j++){const a=j*Math.PI/6+t*.00012,px=cx+Math.cos(a)*r*1.5,py=cy+Math.sin(a)*r; x.strokeStyle=j%2?'#aa7bff88':'#56dcff88';x.beginPath();x.moveTo(cx,cy);x.lineTo(px,py);x.stroke();const f=(t*.0004+j*.13)%1;x.fillStyle='#b9faff';x.shadowColor='#65dfff';x.shadowBlur=12;x.beginPath();x.arc(cx+(px-cx)*f,cy+(py-cy)*f,2.5,0,7);x.fill();x.beginPath();x.arc(px,py,6,0,7);x.fill();x.shadowBlur=0;x.font='10px Segoe UI';x.textAlign='center';x.fillText(names[j],px,py+17)}for(let j=0;j<6;j++){x.save();x.translate(cx,cy);x.rotate(j*Math.PI/6+t*.0003);x.strokeStyle=j%2?'#b38aff':'#64e5ff';x.shadowColor=x.strokeStyle;x.shadowBlur=9;x.beginPath();x.ellipse(0,0,r*.7,r*.24,0,0,7);x.stroke();x.restore()}x.fillStyle='#e3faff';x.font='bold 14px Segoe UI';x.textAlign='center';x.fillText('QUANTUM',cx,cy+5)}let last=0;function frame(t){if(running)last=t;neural(last);requestAnimationFrame(frame)}requestAnimationFrame(frame);$('stop').onclick=()=>{running=!running;$('stop').textContent=running?'■ PAUSE VISUELLE':'▶ REPRENDRE';log(running?'Animation reprise':'Animation suspendue')};$('interval').onchange=()=>{period=Number($('interval').value);left=period;localStorage.setItem('qn-period',period);log('Intervalle visuel modifié')};$('reset').onclick=()=>{left=period;log('Cycle visuel réinitialisé')};setInterval(()=>{$('clock').textContent=new Date().toLocaleTimeString('fr-FR');if(running&&--left<=0){left=period;log('Cycle visuel terminé')}$('cycle').textContent=left+' s'},1000);log('Interface locale initialisée');log('Mode réel verrouillé');

let mt5State='Verification...',mt5OK=false,mt5Busy=false;
function renderMT5Status(){
 for(const row of document.querySelectorAll('#connections .line,#page .line')){
  if(!row.textContent.startsWith('MetaTrader 5'))continue;
  const badge=document.createElement('span');badge.textContent=mt5State;badge.style.color=mt5OK?'#48f5a0':'#ffb454';row.replaceChildren(document.createTextNode('MetaTrader 5 '),badge);
 }
 const page=document.getElementById('page');
 if(page.querySelector('h3')?.textContent==='Connexions'){
  const p=page.querySelector('p');if(p)p.textContent='Etat des connecteurs. MT5 en lecture seule; autres services non configures.';
 }
}
async function checkMT5Status(){
 if(mt5Busy)return;mt5Busy=true;
 try{const r=await fetch('/api/candles?symbol=EURUSD&frame=H1',{cache:'no-store',signal:AbortSignal.timeout(20000)});const d=await r.json();mt5OK=r.ok&&d.ok&&d.bars.length>0;mt5State=mt5OK?'Connecte - lecture seule':'Indisponible';}
 catch(e){mt5OK=false;mt5State='Indisponible';}
 finally{mt5Busy=false;renderMT5Status();}
}
document.getElementById('nav').addEventListener('click',renderMT5Status);
checkMT5Status();setInterval(checkMT5Status,30000);

let macroState={};
function renderMacro(){
 const target=document.getElementById('macro-live');
 const page=document.getElementById('page');
 const macroPage=page.querySelector('h3')?.textContent==='Macro radar';
 function fill(el,full){el.replaceChildren();for(const name of ['FED','BCE','FRED','BLS']){
 const d=macroState[name];const row=document.createElement('div');row.className='line';row.textContent=name+' - '+(d?.ok?'Connecte':d?.checked?'Indisponible':'Verification');row.style.color=d?.ok?'#48f5a0':'#ffb454';el.append(row);
 for(const item of (d?.items||[]).slice(0,full?5:1)){const p=document.createElement('p');p.style.fontSize='12px';p.textContent=item.title+' | '+(item.date||'');el.append(p)}
 if(full&&d?.error){const p=document.createElement('p');p.textContent=d.error;el.append(p)}
 }}
 if(target)fill(target,false);
 if(macroPage){const a=page.querySelector('article');let el=a.querySelector('.macro-details');if(!el){a.querySelector('p')?.remove();el=document.createElement('div');el.className='macro-details';a.append(el)}fill(el,true)}
 for(const row of document.querySelectorAll('#connections .line,#page .line')){for(const pair of [['FED','BCE'],['FRED','BLS']]){const label=pair.join(' / ');if(row.textContent.startsWith(label)){row.textContent=label+' - '+pair.map(n=>n+': '+(macroState[n]?.ok?'OK':'indisponible')).join(' | ');}}}
}
async function checkMacro(){try{const r=await fetch('/api/macro',{cache:'no-store'});if(!r.ok)throw Error();macroState=await r.json()}catch{macroState={}}renderMacro()}
document.getElementById('nav').addEventListener('click',renderMacro);checkMacro();setInterval(checkMacro,15000);

