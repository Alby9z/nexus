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

 await send('Runtime.enable');await send('Page.enable');await send('Page.navigate',{url:'http://127.0.0.1:8771/?v=collective-smoke'});
 await until(()=>evaluate("!!window.nexusState?.collective && !!document.querySelector('.qn-sync-panel') && !!document.querySelector('.neural-stage')"),45000);
 assert.equal(await evaluate("document.querySelectorAll('.qn-sync-core').length"),3);
 // Isolated UI-only event from archived message; does not inject a backend message.
 const archived=await evaluate("window.nexusState.collective.recent.find(x=>x.source&&x.destination)");
 assert.ok(archived);
 await evaluate("window.dispatchEvent(new CustomEvent('nexus:agent-transfer',{detail:"+JSON.stringify(archived)+"}))");
 await until(()=>evaluate("document.querySelector('.neural-stage').dataset.lastAgentSeq==="+JSON.stringify(String(archived.seq))),8000);
 await evaluate("[...document.querySelectorAll('#nav button')].find(x=>x.dataset.page==='Mémoire').click()");
 await until(()=>evaluate("!!document.querySelector('.qn-collective') && document.querySelectorAll('.qn-collective .qn-sync-core').length===3"),10000);
 assert.equal(await evaluate("document.querySelectorAll('.qn-collective .qn-sync-market').length"),4);
 assert.equal(await evaluate("document.querySelectorAll('.qn-collective .qn-transfer-row').length===window.nexusState.collective.recent.length"),true);
 const ready=await evaluate("Object.values(window.nexusState.markets||{}).filter(x=>x.historical_learning?.comparison).length");
 if(ready===4)assert.equal(await evaluate("document.querySelectorAll('.qn-collective .qn-sync-strategies').length"),8);
 console.log('UI OK: 3 core states; archived route animation handler; collective counters; 4 memory cards; journal; historical analyses currently available:',ready);
 console.log('Browser errors:',errors.length);if(errors.length){console.log(errors.slice(0,3));throw Error('Browser errors')}
}finally{try{socket?.close()}catch{}proc.kill()}
