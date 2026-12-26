import * as T from './node_modules/three/build/three.module.js';
const old=document.getElementById('neural'), host=old.parentElement;
const canvas=document.createElement('canvas');canvas.id='quantum3d';
const renderer=new T.WebGLRenderer({canvas,alpha:true,antialias:true});
old.style.display='none';const stage=document.createElement("div");stage.className="neural-stage";old.after(stage);stage.append(canvas);
const scene=new T.Scene(), camera=new T.PerspectiveCamera(42,1,.1,100);camera.position.set(0,0,18);camera.lookAt(0,0,0);
const core=new T.Group();scene.add(core);
const mat=(color)=>new T.MeshBasicMaterial({color,wireframe:true,transparent:true,opacity:.75});
core.add(new T.Mesh(new T.IcosahedronGeometry(1.35,3),mat(0x43dfff)));
core.add(new T.Mesh(new T.IcosahedronGeometry(.85,1),mat(0xc29aff)));
for(let i=0;i<5;i++){const ring=new T.Mesh(new T.TorusGeometry(1.8+i*.13,.012,8,128),new T.MeshBasicMaterial({color:i%2?0xa77aff:0x50eaff}));ring.rotation.set(i*.65,i*.8,0);core.add(ring)}
const colors=[0x52dfff,0x328bff,0xffb454,0xff79c6,0xff7043,0xba83ff,0x48f5a0,0xff5470,0xf5e663,0x91a7ff,0x20e3b2,0xe5f7ff];const nodes=[], pulses=[];
for(let i=0;i<12;i++){const a=(i%6)*Math.PI/3;const p=new T.Vector3(Math.cos(a)*3.9,Math.sin(a)*3.0,Math.sin(i*2)*.4);const n=new T.Mesh(new T.IcosahedronGeometry(.24,1),mat(i%2?0xb47cff:0x5dffff));n.position.copy(p);scene.add(n);nodes.push(n);const line=new T.Line(new T.BufferGeometry().setFromPoints([new T.Vector3(),p]),new T.LineBasicMaterial({color:colors[i],transparent:true,opacity:.65}));scene.add(line);for(let j=0;j<4;j++){const q=new T.Mesh(new T.SphereGeometry(.055,8,8),new T.MeshBasicMaterial({color:colors[i]}));scene.add(q);pulses.push({q,p,phase:j/4+i*.13})}}
const coords=[];for(let i=0;i<1500;i++){const a=i*2.39996,r=2.6+(i%97)/45;coords.push(Math.cos(a)*r,Math.sin(i*1.7)*1.6,Math.sin(a)*r)}const geo=new T.BufferGeometry();geo.setAttribute('position',new T.Float32BufferAttribute(coords,3));const stars=new T.Points(geo,new T.PointsMaterial({color:0x569bff,size:.025,transparent:true,opacity:.65}));scene.add(stars);
const detail=document.createElement('div');detail.id='agent-detail';detail.textContent='Sélectionner un agent. Orbites décoratives ; impulsions entre agents issues du journal du serveur.';document.getElementById('agents').after(detail);
document.querySelectorAll('.chip').forEach((el,i)=>{el.tabIndex=0;el.setAttribute('role','button');const select=()=>{detail.textContent=window.nexusAgentDetail?.(el.textContent.toUpperCase().normalize('NFD').replace(/[\u0300-\u036f]/g,''))||'Cycle en attente';nodes.forEach((n,j)=>n.scale.setScalar(i===j?1.8:1))};el.onclick=select;el.onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();select()}}});
const names=["TECHNIQUE","TENDANCE","MACRO","SENTIMENT","VOLATILITE","QUANT","STRATEGIE","RISQUE","EXECUTION","AUDIT","GUARDIAN","CORE"];const labels=names.map((name,i)=>{const b=document.createElement("button");b.className="orbit-label";b.textContent=name;const c="#"+colors[i].toString(16).padStart(6,"0");b.style.setProperty("--agent-color",c);b.style.borderColor=c;b.style.color=c;b.style.boxShadow="0 0 12px "+c+"88";stage.append(b);b.onclick=()=>{detail.textContent=window.nexusAgentDetail?.(name)||"Cycle en attente";nodes.forEach((n,j)=>n.scale.setScalar(i===j?1.8:1))};return b});const orbit=new T.Group(),orbit2=new T.Group();scene.add(orbit,orbit2);const core2=core.clone(true);scene.add(core2);core.position.x=-6.2;core2.position.x=6.2;core.scale.setScalar(1.25);core2.scale.setScalar(1.25);orbit.position.x=-6.2;orbit2.position.x=6.2;orbit.scale.setScalar(1.05);orbit2.scale.setScalar(1.05);const links=scene.children.filter(n=>n.isLine);nodes.forEach((n,i)=>{const g=i<6?orbit:orbit2;g.add(n,links[i]);n.material.color.setHex(colors[i]);n.material.opacity=.85});pulses.forEach((p,i)=>(i<24?orbit:orbit2).add(p.q));const bridges=[];for(let i=0;i<3;i++){const curve=new T.QuadraticBezierCurve3(new T.Vector3(-6.2,0,0),new T.Vector3(0,(i-1)*2.1,0),new T.Vector3(6.2,0,0));scene.add(new T.Line(new T.BufferGeometry().setFromPoints(curve.getPoints(80)),new T.LineBasicMaterial({color:i===1?0xba83ff:0x52dfff,transparent:true,opacity:.6})));for(let k=0;k<5;k++){const q=new T.Mesh(new T.SphereGeometry(.13,12,12),new T.MeshBasicMaterial({color:i===1?0xba83ff:0x52dfff}));scene.add(q);bridges.push({q,curve,phase:k/5,dir:i===1?-1:1,source:i===1?"B":"A",destination:i===1?"A":"B"})}}const headings=["A · ANALYSE & INTELLIGENCE","B · DÉCISION & CONTRÔLE"].map((s,i)=>{const b=document.createElement("div");b.textContent=s;b.style.cssText="position:absolute;top:7%;left:"+(i?75:25)+"%;transform:translateX(-50%);color:"+(i?"#ba83ff":"#52dfff")+";letter-spacing:2px;font-size:12px;white-space:nowrap;pointer-events:none";stage.append(b);return b});const core3=core.clone(true);scene.add(core3);core3.position.set(0,5.25,0);core3.scale.setScalar(1.15);
core.position.y=-2.8;core2.position.y=-2.8;orbit.position.y=-2.8;orbit2.position.y=-2.8;
for(const b of bridges){b.curve.v0.y=b.curve.v2.y=-2.8;b.curve.v1.y-=2.8;}
const oldBridgeLines=scene.children.filter(n=>n.isLine);oldBridgeLines.forEach(l=>l.position.y=-2.8);
const aiNames=['OPENAI','CLAUDE','GROK','OLLAMA'],aiNodes=[],aiOrbit=new T.Group();scene.add(aiOrbit);aiOrbit.position.copy(core3.position);
aiNames.forEach((name,i)=>{const a=i*Math.PI/2+.5,c=[0x48f5a0,0xffb454,0xe5f7ff,0xba83ff][i],p=new T.Vector3(Math.cos(a)*3.6,Math.sin(a)*2.45,0);const n=new T.Mesh(new T.SphereGeometry(.09,12,12),new T.MeshBasicMaterial({color:c}));n.position.copy(p);aiOrbit.add(n,new T.Line(new T.BufferGeometry().setFromPoints([new T.Vector3(),p]),new T.LineBasicMaterial({color:c})));const b=document.createElement('button');b.className='orbit-label';b.textContent=name;b.style.color=b.style.borderColor='#'+c.toString(16).padStart(6,'0');b.style.setProperty('--agent-color',b.style.color);stage.append(b);b.onclick=()=>{detail.textContent=window.nexusAgentDetail?.(name)||'Cycle en attente';};aiNodes.push({n,b});});
for(const dest of [core.position,core2.position]){for(let i=0;i<2;i++){const a=core3.position.clone(),b=dest.clone(),mid=a.clone().lerp(b,.5);mid.x+=(i?-.35:.35);const curve=new T.QuadraticBezierCurve3(a,mid,b);scene.add(new T.Line(new T.BufferGeometry().setFromPoints(curve.getPoints(60)),new T.LineBasicMaterial({color:i?0xba83ff:0x52dfff,transparent:true,opacity:.65})));for(let k=0;k<4;k++){const q=new T.Mesh(new T.SphereGeometry(.07,10,10),new T.MeshBasicMaterial({color:i?0xba83ff:0x52dfff}));scene.add(q);bridges.push({q,curve,phase:k/4,dir:i?-1:1,source:i?(dest===core.position?"A":"B"):"C",destination:i?"C":(dest===core.position?"A":"B")});}}}
headings.forEach((b,i)=>{b.style.top='94%';b.style.left=i?'77%':'23%';b.style.fontSize='10px';b.style.letterSpacing='1px'});const title3=document.createElement('div');title3.textContent='C · ORCHESTRATION IA';title3.className='v3-core-heading';title3.style.cssText='position:absolute;top:3%;left:50%;transform:translateX(-50%);color:#48f5a0;font-size:12px;letter-spacing:2px;white-space:nowrap';stage.append(title3);

// V3 ornamental spiral fields. These are local visuals, not agent messages.
for(const [nucleus, tint] of [[core,0x55dff8],[core2,0xbc8df6],[core3,0x65efbd]]){
 const spiral=new T.Group();
 for(let arm=0;arm<3;arm++){
  const pts=[],cols=[];
  for(let i=0;i<130;i++){
   const u=i/129,r=.7+u*1.67,a=arm*2*Math.PI/3+u*2*Math.PI*1.25;
   pts.push(new T.Vector3(Math.cos(a)*r,Math.sin(a)*r,Math.sin(u*Math.PI*2)*.34));
   const c=new T.Color(tint).lerp(new T.Color(0x7387fa),u*.62);cols.push(c.r,c.g,c.b);
  }
  const geo=new T.BufferGeometry().setFromPoints(pts);geo.setAttribute('color',new T.Float32BufferAttribute(cols,3));
  spiral.add(new T.Line(geo,new T.LineBasicMaterial({vertexColors:true,transparent:true,opacity:.27,blending:T.AdditiveBlending,depthWrite:false})));
 }
 spiral.rotation.set(.28,.36,.25);nucleus.add(spiral);
}
const activeTransfers=new Map();
// Individual routes are driven exclusively by committed server messages.
const routeQueue=[],routeSeen=new Set();
const routeSlots=Array.from({length:2},()=>{
 const g=new T.BufferGeometry();g.setAttribute('position',new T.BufferAttribute(new Float32Array(33*3),3));
 const line=new T.Line(g,new T.LineBasicMaterial({color:0xffffff,transparent:true,opacity:.85,depthTest:false}));
 const pulse=new T.Mesh(new T.SphereGeometry(.14,12,12),new T.MeshBasicMaterial({color:0xffffff,depthTest:false}));
 line.frustumCulled=false;line.renderOrder=8;pulse.renderOrder=9;line.visible=pulse.visible=false;scene.add(line,pulse);
 return {line,pulse,route:null,started:0}
});
window.addEventListener('nexus:agent-transfer',e=>{
 const r=e.detail,a=names.indexOf(r?.source),b=names.indexOf(r?.destination);
 if(a<0||b<0||a===b||!Number.isFinite(r.seq)||routeSeen.has(r.seq))return;
 routeSeen.add(r.seq);if(routeSeen.size>1000)routeSeen.delete(routeSeen.values().next().value);
 if(r.symbol!==window.quantumMarkets?.active)return;
 routeQueue.push({a,b,seq:r.seq,count:r.count,source:r.source,destination:r.destination,symbol:r.symbol});
 if(routeQueue.length>28)routeQueue.shift();
});
document.addEventListener('qn-pair',()=>{routeQueue.length=0;for(const slot of routeSlots){slot.route=null;slot.line.visible=slot.pulse.visible=false}delete stage.dataset.lastAgentSymbol;delete stage.dataset.lastAgentSeq;delete stage.dataset.lastAgentTransfer;});
function renderPeerTransfers(now){
 scene.updateMatrixWorld(true);
 for(const slot of routeSlots){
   if(slot.route&&now-slot.started>2600){slot.route=null;slot.line.visible=slot.pulse.visible=false}
   if(!slot.route&&routeQueue.length){
     slot.route=routeQueue.shift();slot.started=now;
     slot.line.material.color.setHex(colors[slot.route.a]);slot.pulse.material.color.setHex(colors[slot.route.a]);
     slot.line.visible=slot.pulse.visible=true;stage.dataset.lastAgentTransfer=slot.route.source+'>'+slot.route.destination;
     stage.dataset.lastAgentSeq=String(slot.route.seq);stage.dataset.lastAgentSymbol=slot.route.symbol;
   }
   if(!slot.route)continue;
   const a=nodes[slot.route.a].getWorldPosition(new T.Vector3()),b=nodes[slot.route.b].getWorldPosition(new T.Vector3());
   const mid=a.clone().lerp(b,.5);mid.y+=slot.route.a<6?1.2:-1.2;mid.z+=.6;
   const curve=new T.QuadraticBezierCurve3(a,mid,b),pos=slot.line.geometry.attributes.position;
   for(let i=0;i<33;i++){const p=curve.getPoint(i/32);pos.setXYZ(i,p.x,p.y,p.z)}pos.needsUpdate=true;
   const f=Math.min(1,(now-slot.started)/2600);slot.pulse.position.copy(curve.getPoint(f));
 }
}
window.addEventListener("nexus:transfer",e=>{const x=e.detail;if(x&&x.source&&x.destination){activeTransfers.set(x.source+">"+x.destination,performance.now()+12000);stage.dataset.lastTransfer=x.source+">"+x.destination}});
bridges.forEach(({q})=>q.visible=false);
let paused=false;document.getElementById('stop').addEventListener('click',()=>paused=!paused);
function placeLabel(b,v,w,h){const pad=8,hw=b.offsetWidth/2+pad,hh=b.offsetHeight/2+pad;let x=Math.max(hw,Math.min(w-hw,(v.x+1)*w/2)),y=Math.max(hh+30,Math.min(h-hh-32,(1-v.y)*h/2));const clock=stage.querySelector('.qn-center-clock');if(clock){const r=clock.getBoundingClientRect(),s=stage.getBoundingClientRect(),left=r.left-s.left-hw-16,right=r.right-s.left+hw+16,top=r.top-s.top-hh-16,bottom=r.bottom-s.top+hh+16;if(x>left&&x<right&&y>top&&y<bottom){const options=[[left,y],[right,y],[x,top],[x,bottom]].filter(([a,b])=>a>=hw&&a<=w-hw&&b>=hh+30&&b<=h-hh-32);options.sort((a,b)=>Math.hypot(a[0]-x,a[1]-y)-Math.hypot(b[0]-x,b[1]-y));if(options.length)[x,y]=options[0]}}b.style.left=x+"px";b.style.top=y+"px";}let time=0,last=performance.now();function animate(now){requestAnimationFrame(animate);const dt=Math.min(.05,(now-last)/1000);last=now;if(paused)return;time+=dt;const w=canvas.clientWidth,h=canvas.clientHeight;if(!w||!h)return;if(canvas.width!==Math.round(w*renderer.getPixelRatio())||canvas.height!==Math.round(h*renderer.getPixelRatio())){renderer.setPixelRatio(Math.min(devicePixelRatio,2));renderer.setSize(w,h,false);camera.aspect=w/h;camera.position.z=Math.max(19.5,31/camera.aspect);camera.updateProjectionMatrix()}core.rotation.y=time*.085;core.rotation.x=time*.018;stars.rotation.y=time*.015;orbit.rotation.z=time*.16;orbit2.rotation.z=-time*.16;orbit.rotation.y=Math.sin(time*.12)*.24;orbit2.rotation.y=-Math.sin(time*.12)*.24;core2.rotation.y=-time*.085;core2.rotation.x=time*.018;bridges.forEach(({q,curve,phase,dir,source,destination})=>{q.visible=(activeTransfers.get(source+">"+destination)||0)>now;if(q.visible){const f=(time*.32+phase)%1;q.position.copy(curve.getPoint(dir===1?f:1-f))}});pulses.forEach(({q,p,phase})=>q.position.copy(p).multiplyScalar((time*.65+phase)%1));nodes.forEach(n=>n.rotation.y=time*.15);core3.rotation.y=time*.085;aiOrbit.rotation.z=time*.16;renderPeerTransfers(now);renderer.render(scene,camera);aiNodes.forEach(({n,b})=>{const v=n.getWorldPosition(new T.Vector3()).project(camera);placeLabel(b,v,w,h);});nodes.forEach((n,i)=>{const v=n.getWorldPosition(new T.Vector3()).project(camera);placeLabel(labels[i],v,w,h);labels[i].style.opacity=v.z>1?0:1})}requestAnimationFrame(animate);







