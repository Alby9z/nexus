// Isolated browser smoke test: no profile, login or account changes.
import {spawn} from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import assert from 'node:assert/strict';
const chrome=['C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe','C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe','C:\\Program Files\\Microsoft\\Edge\\Application\\msedge.exe'].find(fs.existsSync);
if(!chrome)throw Error('Chromium executable not found');
const profile=fs.mkdtempSync(path.join(os.tmpdir(),'qn27-smoke-'));
const proc=spawn(chrome,['--headless=new','--remote-debugging-port=0','--user-data-dir='+profile,'--window-size=1440,1000','--disable-background-networking','--enable-unsafe-swiftshader','about:blank'],{stdio:'ignore'});
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
let socket,seq=0,pending=new Map(),errors=[],requests=[];
async function until(fn,ms=30000){const stop=Date.now()+ms;while(Date.now()<stop){try{const v=await fn();if(v)return v}catch{}await sleep(250)}throw Error('Timed out waiting for condition')}
try{
 const raw=await until(()=>fs.existsSync(path.join(profile,'DevToolsActivePort'))&&fs.readFileSync(path.join(profile,'DevToolsActivePort'),'utf8'),15000);
 const port=raw.split('\n')[0].trim();
 const target=await until(async()=>{const r=await fetch('http://127.0.0.1:'+port+'/json/list');return (await r.json()).find(t=>t.type==='page')});
 socket=new WebSocket(target.webSocketDebuggerUrl);
 await new Promise((ok,fail)=>{socket.onopen=ok;socket.onerror=fail});
 socket.onmessage=e=>{const m=JSON.parse(e.data);if(m.id&&pending.has(m.id)){const f=pending.get(m.id);pending.delete(m.id);m.error?f.reject(Error(m.error.message)):f.resolve(m.result)}else if(m.method==='Network.requestWillBeSent'){requests.push([m.params.request.method,m.params.request.url])}else if(m.method==='Runtime.exceptionThrown'){errors.push(m.params.exceptionDetails.text+' '+(m.params.exceptionDetails.exception?.description||''))}};
 function send(method,params={}){return new Promise((resolve,reject)=>{const id=++seq;pending.set(id,{resolve,reject});socket.send(JSON.stringify({id,method,params}))})}
 async function evaluate(expression){const r=await send('Runtime.evaluate',{expression,returnByValue:true,awaitPromise:true});if(r.exceptionDetails)throw Error(r.exceptionDetails.exception?.description||r.exceptionDetails.text);return r.result.value}


 await send('Runtime.enable');await send('Page.enable');await send('Network.enable');await send('Page.navigate',{url:'http://127.0.0.1:8771/?v=chart-sync-test'});
 await until(()=>evaluate("document.querySelectorAll('.market-trade').length===8 && window.nexusOnline && window.quantumMarkets?.quotes?.GBPJPY?.ok && !!document.querySelector('#calc-entry')"),85000);
 assert.equal(await evaluate("document.querySelectorAll('.market-card').length"),4);
 await evaluate("document.querySelectorAll('.market-card')[1].querySelector('.market-trade.buy').click()");
 await until(()=>evaluate("document.querySelector('#calc-symbol').value==='GBPJPY' && document.querySelector('#calc-entry').value && document.querySelector('.hs-symbol').value==='GBPJPY' && document.querySelector('.hs-link-context').textContent.includes('GBP / JPY')"),15000);
 let state=await evaluate("({active:quantumMarkets.active,frame:quantumMarkets.activeFrame,side:quantumMarkets.intent?.side,entry:document.querySelector('#calc-entry').value,ask:document.querySelector('#calc-ask').textContent,news:document.querySelector('#news-pair').value,matrix:document.querySelector('.qn-matrix-context').textContent,button:document.querySelectorAll('.market-card')[1].querySelector('.market-trade.buy').getAttribute('aria-pressed')})");
 assert.equal(state.active,'GBPJPY');assert.equal(state.side,'BUY');assert.equal(state.entry,state.ask);assert.equal(state.news,'GBPJPY');assert.equal(state.button,'true');assert.match(state.matrix,/GBPJPY.*M15/);
 await evaluate("document.querySelectorAll('.market-card')[3].querySelector('.market-trade.sell').click()");
 await until(()=>evaluate("document.querySelector('#calc-symbol').value==='XAUEUR' && document.querySelector('#calc-entry').value && document.querySelector('.hs-symbol').value==='XAUEUR'"),15000);
 state=await evaluate("({active:quantumMarkets.active,side:quantumMarkets.intent.side,entry:document.querySelector('#calc-entry').value,bid:document.querySelector('#calc-bid').textContent,route:document.querySelector('.hs-link-route').textContent,expected:window.nexusState.collective.recent.find(e=>e.symbol==='XAUEUR')})");
 assert.equal(state.active,'XAUEUR');assert.equal(state.side,'SELL');assert.equal(state.entry,state.bid);
 if(state.expected)assert.ok(state.route.includes(state.expected.source+' → '+state.expected.destination));
 await evaluate("(()=>{const e=document.querySelector('.hs-frame');e.value='H1';e.dispatchEvent(new Event('change'));})()");
 assert.equal(await evaluate("quantumMarkets.activeFrame==='H1' && document.querySelectorAll('.market-card')[3].dataset.frame==='H1' && quantumMarkets.intent===null"),true);
 assert.match(await evaluate("document.querySelector('.qn-matrix-context').textContent"),/Graphique H1 \/ cycle M15/);
 await evaluate("(()=>{const e=document.querySelector('.hs-symbol');e.value='AUDCAD';e.dispatchEvent(new Event('change'));})()");
 assert.equal(await evaluate("quantumMarkets.active==='AUDCAD' && document.querySelectorAll('.market-card')[3].dataset.symbol==='AUDCAD' && document.querySelector('#news-pair').value==='AUDCAD' && document.querySelector('#calc-symbol').value==='AUDCAD'"),true);
 assert.match(await evaluate("document.querySelector('.qn-matrix-context').textContent"),/hors cycle/i);
 assert.ok(requests.every(([m,u])=>m==='GET'||m==='OPTIONS'),JSON.stringify(requests.filter(([m])=>m!=='GET'&&m!=='OPTIONS')));
 assert.ok(!requests.some(([m,u])=>/\/api\/.*(?:order|trade|execute|risk)(?:\/|\?|$)/i.test(u)&&m!=='GET'));
 console.log(JSON.stringify({cards:4,buttons:8,prepared:'GBPJPY BUY / XAUEUR SELL',synchronized:'scanner / chart / calculator / calendar / matrix',route:state.route,requests:requests.length,nonReadRequests:requests.filter(([m])=>m!=='GET'&&m!=='OPTIONS').length,errors}));
 if(errors.length)throw Error('Browser errors');
}finally{try{socket?.close()}catch{}proc.kill()}
