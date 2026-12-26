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

 await send('Runtime.enable');await send('Page.enable');await send('Page.navigate',{url:'http://127.0.0.1:8771/?v=sync28test'});
 await until(()=>evaluate("!!window.nexusState && !!document.querySelector('.qn-sync-panel') && document.querySelectorAll('.market-card').length===4"),45000);
 assert.equal(await evaluate("document.querySelectorAll('.qn-sync-core').length"),3);
 assert.equal(await evaluate("document.querySelectorAll('.market-controls button').length"),0);
 assert.equal(await evaluate("!!document.querySelector('[data-page=Marchés]')"),false);
 await until(()=>evaluate("document.querySelectorAll('.qn-transfer-row').length>0 && !!window.nexusState.events?.length"),45000);
 assert.equal(await evaluate("document.querySelectorAll('.qn-sync-history .qn-transfer-row').length===window.nexusState.events.length"),true);
 // Isolated UI test event: no backend mutation, no order.
 await evaluate("window.dispatchEvent(new CustomEvent('nexus:transfer',{detail:{source:'A',destination:'B',seq:-1}}))");
 assert.equal(await evaluate("document.querySelector('.neural-stage').dataset.lastTransfer"),'A>B');
 await evaluate("[...document.querySelectorAll('#nav button')].find(x=>x.dataset.page==='Agents IA').click()");
 await until(()=>evaluate("document.querySelectorAll('.qn-sync-market').length===4 && document.querySelectorAll('.qn-sync-strategy').length===32"),60000);
 assert.equal(await evaluate("document.querySelectorAll('.qn-sync-strategy').length"),32);
 await evaluate("[...document.querySelectorAll('#nav button')].find(x=>x.dataset.page==='Mémoire').click()");
 assert.equal(await evaluate("document.querySelectorAll('.qn-sync-market').length"),4);
 await evaluate("document.querySelector('[data-page=Risque]').click()");
 assert.equal(await evaluate("!!document.querySelector('#page #risk-card .qn-primary')"),true);
 await evaluate("document.querySelector('[data-page=Calculatrices]').click()");
 assert.equal(await evaluate("!!document.querySelector('#page #calculator-card')"),true);
 console.log('UI OK: 3 core states, real transfer log, 4 charts, no refresh buttons, 4 markets x 8 strategies, memory, risk and calculator.');
 console.log('Browser exceptions:',errors.length);if(errors.length){console.log(errors.slice(0,3));throw Error('Browser errors')}
}finally{try{socket?.close()}catch{}proc.kill()}
