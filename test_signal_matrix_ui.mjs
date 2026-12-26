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

 await send('Runtime.enable');await send('Page.enable');await send('Page.navigate',{url:'http://127.0.0.1:8771/?v=matrix-test'});
 await until(()=>evaluate("window.nexusState?.markets?.EURUSD?.ok && document.querySelectorAll('#matrix .qn-matrix-row').length===6"),90000);
 const expected=await evaluate("(async()=>{const {matrixRows}=await import('./nexus28.mjs?v=chartsync2');return matrixRows(window.nexusState.markets.EURUSD).map(r=>r.text)})()");
 const actual=await evaluate("[...document.querySelectorAll('#matrix .qn-matrix-row span:last-child')].map(e=>e.textContent)");
 assert.deepEqual(actual,expected);
 // A real partial cycle can legitimately have unavailable rows; exact equality above forbids fabricated results.
 assert.ok(actual.every(x=>x!=='NON ÉVALUÉ'));
 const stamp=await evaluate("document.querySelector('#matrix .qn-matrix-context').textContent");assert.match(stamp,/EURUSD.*M15/);
 await until(()=>evaluate("window.nexusState?.markets?.GBPJPY?.ok && !!window.quantumMarkets"),90000);
 await evaluate("window.quantumMarkets.select('GBPJPY')");
 await until(()=>evaluate("document.querySelector('#matrix .qn-matrix-context').textContent.includes('GBPJPY')"),2000);
 const actual2=await evaluate("[...document.querySelectorAll('#matrix .qn-matrix-row span:last-child')].map(e=>e.textContent)");
 const expected2=await evaluate("(async()=>{const {matrixRows}=await import('./nexus28.mjs?v=chartsync2');return matrixRows(window.nexusState.markets.GBPJPY).map(r=>r.text)})()");
 assert.deepEqual(actual2,expected2);
 await evaluate("window.quantumMarkets.select('AUDCAD')");
 assert.equal(await evaluate("[...document.querySelectorAll('#matrix .qn-matrix-row span:last-child')].every(e=>e.textContent==='HORS CYCLE')"),true);
 // UI-only test: a temporarily empty or failed cycle must not replace real cached rows with fabricated results.
 const fallback=await evaluate("(async()=>{const {attachSignalMatrix}=await import('./nexus28.mjs?v=chartsync2');const host=document.createElement('div');const a=attachSignalMatrix(host);window.quantumMarkets.active='EURUSD';a.update(window.nexusState);a.update({markets:{}},false);return {context:host.querySelector('p').textContent,rows:[...host.querySelectorAll('.qn-matrix-row span:last-child')].map(e=>e.textContent)}})()");
 assert.match(fallback.context,/Serveur indisponible/);assert.deepEqual(fallback.rows,expected);
 await evaluate("window.quantumMarkets.select('EURUSD')");
 console.log(JSON.stringify({EURUSD:actual,GBPJPY:actual2,context:stamp,errors:errors.length}));
 if(errors.length){console.log(errors.slice(0,3));throw Error('Browser errors')}
}finally{try{socket?.close()}catch{}proc.kill()}
