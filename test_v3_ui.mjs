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



 await send('Runtime.enable');await send('Page.enable');await send('Network.enable');await send('Page.navigate',{url:'http://127.0.0.1:8771/?v=quant3-test'});
 await until(()=>evaluate("document.querySelectorAll('.market-trade').length===8 && window.nexusOnline && window.quantumV3?.histories.size===4 && !!document.querySelector('#calc-entry')"),85000);
 const maths=await evaluate(`(()=>{
 const v=quantumV3;
 const fixture=(direction,frame='M15')=>{let close=1;return {frame,bars:Array.from({length:80},(_,i)=>({time:i*900,close:close*=Math.exp(direction*(.001+.002*Math.sin(i)))}))}};
 const a=fixture(1),b=fixture(-1),c=fixture(1,'H1');
 const gap={frame:'M15',bars:a.bars.filter((_,i)=>i!==3)};
 return {positive:v.correlation(a,a).r,negative:v.correlation(a,b).r,other:v.correlation(a,c),gap:v.returns(gap).some(x=>x.value===null),std:v.std([0,.01]),surface:v.surface(a).values.length};
 })()`);
 assert.ok(maths.positive>.999999);assert.ok(maths.negative<-.999999);assert.equal(maths.other,null);assert.ok(maths.gap);assert.ok(Math.abs(maths.std-.70710678118)<1e-8);assert.equal(maths.surface,6);
 const data=await evaluate(`(()=>{const v=quantumV3;const rows=[...document.querySelectorAll('#v3-corr tbody tr')];const display=rows.flatMap(r=>[...r.querySelectorAll('td')].map(e=>e.textContent));const expected=Array.from({length:4},(_,i)=>Array.from({length:4},(_,j)=>{const a=v.correlation(v.histories.get(i),v.histories.get(j));return a?a.r.toFixed(2):'N/D'})).flat();return {display,expected,history:[...v.histories.values()].map(r=>[r.symbol,r.bars.length]),vol:document.querySelector('#v3-vol').textContent,canvas:document.querySelector('#v3-vol-canvas').width,empty:document.querySelector('#v3-surface-empty').hidden,context:document.querySelector('#v3-active').textContent,memory:document.querySelectorAll('.v3-memory-stat').length,locked:window.nexusState.execution,overflow:document.documentElement.scrollWidth-innerWidth}})()`);
 assert.equal(data.display.length,16);assert.deepEqual(data.display,data.expected);assert.ok(data.history.every(h=>h[1]>20));assert.ok(data.canvas>0);assert.equal(data.empty,true,'Surface WebGL absente');assert.equal(data.locked,'locked');assert.equal(data.memory,4);assert.ok(data.overflow<=2, 'Desktop overflow '+data.overflow);
 const rot=await evaluate("(()=>{const b=document.querySelector('#v3-rotate'),p=b.getAttribute('aria-pressed');b.click();const a=b.getAttribute('aria-pressed');b.click();document.querySelector('#v3-reset-view').click();return p!==a})()");assert.ok(rot);
 const search=await evaluate("(()=>{const i=document.querySelector('#v3-market-search');i.value='EUR / USD';i.dispatchEvent(new Event('input'));const r=[...document.querySelectorAll('.radar-row strong:first-child')].map(e=>e.textContent);i.value='';i.dispatchEvent(new Event('input'));return r})()");assert.ok(search.includes('EUR / USD'));assert.equal(search.filter(s=>s.includes(' / ')).length,1);
 await evaluate("document.querySelectorAll('.market-card')[1].querySelector('.market-trade.buy').click()");
 await until(()=>evaluate("document.querySelector('#calc-symbol').value==='GBPJPY' && document.querySelector('.hs-symbol').value==='GBPJPY' && document.querySelector('#v3-active').textContent.includes('GBP / JPY')"),15000);
 assert.equal(await evaluate("document.querySelector('#news-pair').value"),'GBPJPY');
 assert.equal(await evaluate("quantumMarkets.intent.side"),'BUY');
 await send('Emulation.setDeviceMetricsOverride',{width:390,height:844,deviceScaleFactor:1,mobile:true});await sleep(1300);
 const mobile=await evaluate("({width:innerWidth,scroll:document.documentElement.scrollWidth,offending:[...document.querySelectorAll('body *')].filter(e=>e.getBoundingClientRect().right>innerWidth+3 && e.getBoundingClientRect().width>0).slice(0,12).map(e=>[e.tagName,e.id,e.className?.baseVal||String(e.className),Math.round(e.getBoundingClientRect().right)])})");
 console.log(JSON.stringify({data,maths,search,mobile,requests:requests.length,nonRead:requests.filter(([m])=>m!=='GET'&&m!=='OPTIONS'),errors}));
 assert.ok(mobile.scroll<=mobile.width+2,'Mobile overflow '+JSON.stringify(mobile));assert.ok(requests.every(([m])=>m==='GET'||m==='OPTIONS'));assert.equal(errors.length,0);
}finally{try{socket?.close()}catch{}proc.kill()}
