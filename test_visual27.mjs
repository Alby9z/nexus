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
let socket,seq=0,pending=new Map(),errors=[];
async function until(fn,ms=30000){const stop=Date.now()+ms;while(Date.now()<stop){try{const v=await fn();if(v)return v}catch{}await sleep(250)}throw Error('Timed out waiting for condition')}
try{
 const raw=await until(()=>fs.existsSync(path.join(profile,'DevToolsActivePort'))&&fs.readFileSync(path.join(profile,'DevToolsActivePort'),'utf8'),15000);
 const port=raw.split('\n')[0].trim();
 const target=await until(async()=>{const r=await fetch('http://127.0.0.1:'+port+'/json/list');return (await r.json()).find(t=>t.type==='page')});
 socket=new WebSocket(target.webSocketDebuggerUrl);
 await new Promise((ok,fail)=>{socket.onopen=ok;socket.onerror=fail});
 socket.onmessage=e=>{const m=JSON.parse(e.data);if(m.id&&pending.has(m.id)){const f=pending.get(m.id);pending.delete(m.id);m.error?f.reject(Error(m.error.message)):f.resolve(m.result)}else if(m.method==='Runtime.exceptionThrown'){errors.push(m.params.exceptionDetails.text+' '+(m.params.exceptionDetails.exception?.description||''))}};
 function send(method,params={}){return new Promise((resolve,reject)=>{const id=++seq;pending.set(id,{resolve,reject});socket.send(JSON.stringify({id,method,params}))})}
 async function evaluate(expression){const r=await send('Runtime.evaluate',{expression,returnByValue:true,awaitPromise:true});if(r.exceptionDetails)throw Error(r.exceptionDetails.exception?.description||r.exceptionDetails.text);return r.result.value}
 await send('Runtime.enable');await send('Page.enable');await send('Page.navigate',{url:'http://127.0.0.1:8771/?v=visual27'});
 await until(()=>evaluate("!!document.querySelector('#nav button[data-page]') && !!document.querySelector('#nav-edit') && getComputedStyle(document.querySelector('#nav')).display==='grid'"),30000);
 // Wait for module to attach rather than just CSS.
 await sleep(3500);console.log("DIAGNOSTIC",await evaluate("({ready:document.readyState,modules:[...document.scripts].map(x=>x.src),slots:[...document.querySelectorAll('#nav button')].map(x=>[x.dataset.page,x.dataset.slot]),resources:performance.getEntriesByType('resource').map(x=>x.name).filter(x=>x.includes('27'))})"),errors);
 await until(()=>evaluate("document.querySelector('[data-page=Backtest]')?.dataset.slot!==undefined"));
 let result=await evaluate("(()=>{const n=document.querySelector('#nav'), b=n.querySelector('[data-page=Backtest]'); const old=b.dataset.slot;document.querySelector('#nav-edit').click();const free=n.querySelector('.nav-slot'); const target=free.dataset.slot;const dt=new DataTransfer();b.dispatchEvent(new DragEvent('dragstart',{bubbles:true,dataTransfer:dt}));free.dispatchEvent(new DragEvent('drop',{bubbles:true,cancelable:true,dataTransfer:dt}));b.dispatchEvent(new DragEvent('dragend',{bubbles:true,dataTransfer:dt}));document.querySelector('#nav-edit').click();return {old,target,actual:b.dataset.slot,saved:JSON.parse(localStorage.getItem('qn-nav-slots-v27')).Backtest}})()");
 assert.notEqual(result.old,result.target);assert.equal(result.actual,result.target);assert.equal(String(result.saved),result.target);console.log('Drag and save OK',result);
 await send('Page.reload',{ignoreCache:true});await until(()=>evaluate("document.querySelector('[data-page=Backtest]')?.dataset.slot!==undefined"));
 assert.equal(await evaluate("document.querySelector('[data-page=Backtest]').dataset.slot"),result.target);console.log('Layout persistence after reload OK');
 await evaluate("document.querySelector('[data-page=Stratégies]').click()");
 await until(()=>evaluate("document.querySelectorAll('.qn-strategy-card').length===8"),50000);assert.equal(await evaluate("document.querySelectorAll('.qn-mini-chart').length"),8);console.log('Strategies: 8 cards, 8 canvas charts');
 await evaluate("document.querySelector('[data-page=Backtest]').click()");
 await until(()=>evaluate("document.querySelectorAll('.qn-result-card').length===8"),60000);
 await evaluate("document.querySelector('[data-period=validation]').click()");
 assert.equal(await evaluate("document.querySelector('[data-period=validation]').classList.contains('active')"),true);
 console.log('Backtest: 8 cards and 30% block switch OK');
 await evaluate("document.querySelector('[data-page=Calculatrices]').click()");
 assert.equal(await evaluate("!!document.querySelector('#page #calculator-card')"),true);
 await evaluate("[...document.querySelectorAll('#nav button[data-page]')].find(x=>x.dataset.page==='Agents IA').click()");
 assert.equal(await evaluate("!!document.querySelector('#financial-agents-local')"),true);
 console.log('Calculator and agents navigation OK after reorder');
 console.log('Browser exceptions:',errors.length);if(errors.length)console.log(errors.slice(0,3));
}finally{try{socket?.close()}catch{}proc.kill()}
