/*
Modified from Pocket City by April Zhu; PolyForm Noncommercial 1.0.0
https://polyformproject.org/licenses/noncommercial/1.0.0/
Required Notice: Copyright (c) 2026 April Zhu (Pocket City and Pocket Nature: the engines, page, scripts, references and examples;
Colorfigures and iso-glow, on which the drawing kit is based). https://april-zhu.com/pocketcity
*/
'use strict';
const $=id=>document.getElementById(id);
const campus=JSON.parse($('campusData').textContent), style=JSON.parse($('styleData').textContent);
const params=new URLSearchParams(location.search), still=params.has('still') || matchMedia('(prefers-reduced-motion:reduce)').matches;
const stage=$('stage'), canvas=$('fig'), overlay=$('overlay'), labels=overlay.getContext('2d');
const ctx=canvas.getContext('2d'), buildings=campus.buildings, places=new Map(buildings.map(b=>[b.id,b]));
const dining=new Set(campus.restaurants.map(r=>r.building));
for(const s of campus.shapes){
  if(!places.has(s.owner))places.set(s.owner,{id:s.owner,name:'이름 미확인 건물',osm:[s.key.replace('w','way/')],unknown:true});
}
const phoneView=matchMedia('(max-width:760px)');
// Fit all known ground and roof vertices in the same orthographic basis as
// the worker. Leave space above for the title and below for the controls.
function homeView(bird=false){
  const w=stage.clientWidth,h=stage.clientHeight;
  const yaw=phoneView.matches?-15:-24, pitch=bird?72:36, rad=Math.PI/180;
  const sin=Math.sin(yaw*rad),cos=Math.cos(yaw*rad),sp=Math.sin(pitch*rad),cp=Math.cos(pitch*rad);
  let left=Infinity,right=-Infinity,top=Infinity,bottom=-Infinity;
  for(const s of campus.shapes){
    if(places.get(s.owner).unknown)continue;
    for(const part of s.parts)for(const [x,y] of part.ring){
      const u=-sin*x+cos*y,v=sp*(cos*x+sin*y);
      left=Math.min(left,u);right=Math.max(right,u);top=Math.min(top,v-cp*part.h);bottom=Math.max(bottom,v);
    }
  }
  const padX=Math.min(46,w*.065),padTop=Math.min(phoneView.matches?82:138,h*.23),padBottom=Math.min(phoneView.matches?76:55,h*.20);
  const scale=Math.min((w-2*padX)/(right-left),(h-padTop-padBottom)/(bottom-top));
  const u=(left+right)/2, depth=((top+bottom)/2-(padTop-padBottom)/(2*scale))/sp;
  return {yaw,pitch,x:cos*depth-sin*u,y:sin*depth+cos*u,z:0,zoom:scale/(Math.sqrt(1.5)*Math.min(w/302,h/202))};
}
const iso=homeView(),minZoom=.055,maxZoom=1.45;
let camera={...iso}, goal={...iso}, season=style.months[Number(new Intl.DateTimeFormat('en',{month:'numeric',timeZone:'Asia/Seoul'}).format(new Date()))-1];
let active=null, openIds=null, shown=0, lastDraw=0, busy=false, projection=null, markers=[], faces=[], version=0, displayed=-1;
let worker=null, renderLocal=null, inFlight=null, started=performance.now();
let pendingFrame=null, raf=0, idleTimer=0;
const matrixCode="function campusFrame(m){const frame=renderFrame(m),k=Math.min(m.width/302,m.height/202)*m.camera.zoom;return {...frame,basis:[[0,0,0],[1,0,0],[0,1,0],[0,0,1]].map(p=>P(...p).map(v=>v*k))}}";
const engine=['projection','models','streetFigures','data','landmarks','city','foliage','painter'].map(id=>$(id).textContent).join('\n')+'\n'+matrixCode;
const config='self.PHONE_PROFILE='+matchMedia('(max-width:760px)').matches+';self.PAGE_SEARCH="";\n';
function fail(error){$('loading').hidden=false;$('loading').textContent='지도 그림을 열 수 없습니다. 아래 목록에서 건물을 찾을 수 있습니다.';console.error(error)}
function fallback(){
  worker?.terminate();worker=null;busy=false;
  try{renderLocal=new Function(config+engine+'\nreturn campusFrame')();redraw()}catch(e){fail(e)}
}
function initMap(){
  try{
    const code=config+engine+'\nself.onmessage=({data:m})=>{try{const r=campusFrame(m);postMessage(r,[r.bitmap])}catch(e){postMessage({error:String(e.stack||e)})}}';
    const url=URL.createObjectURL(new Blob([code],{type:'text/javascript'}));
    worker=new Worker(url);URL.revokeObjectURL(url);
    worker.onmessage=({data})=>{
      if(data.error){console.warn(data.error);fallback();return}
      const canPrefetch=!pendingFrame;
      pendingFrame?.frame.bitmap.close?.();
      pendingFrame={frame:data,request:inFlight};busy=false;
      scheduleFrame();
      // Start the next changing camera immediately. Chrome can present the
      // previous bitmap on vsync while the worker draws the next orientation.
      if(canPrefetch && !document.hidden && cameraMoving())requestMap(performance.now());
    };
    worker.onerror=()=>fallback();
  }catch{fallback()}
}
function scheduleFrame(){
  if(!raf && !document.hidden)raf=requestAnimationFrame(tick);
}
function redraw(){version++;clearTimeout(idleTimer);scheduleFrame()}
function setView(view){
  const current=active && centerFor(active);
  goal=homeView(view==='bird');
  if(view.startsWith('yaw'))goal.yaw=Number(view.slice(3));
  if(view.startsWith('close-')){const [,id,yaw]=view.split('-');focusBuilding(id);if(yaw==='bird')goal.pitch=72;else if(yaw)goal.yaw=Number(yaw)}
  if(view==='selected' && current)focusBuilding(active);
  $('bird').setAttribute('aria-pressed',String(view==='bird'));redraw();
}
function outlineOwner(id){return places.get(id)?.outlineOwner??id}
function centerFor(id){const owner=outlineOwner(id);return campus.shapes.find(s=>s.owner===owner)?.center}
function focusBuilding(id){
  const p=centerFor(id);if(!p)return;
  goal={...goal,x:p[0],y:p[1],z:8,zoom:Math.max(.62,Math.min(goal.zoom,1.05))};
  redraw();
}
function zoomBy(factor){goal.zoom=Math.min(maxZoom,Math.max(minZoom,goal.zoom*factor));redraw()}
function selectSeason(id){
  if(![...style.seasons,...style.occasions].some(s=>s.id===id))return;
  season=id;$('season').value=id;redraw();
}
function project([x,y],z=0){
  const [o,a,b,c]=projection;
  return [0,1].map(i=>o[i]+(a[i]-o[i])*x+(b[i]-o[i])*y+(c[i]-o[i])*z);
}
function contains(p,ring){
  let inside=false;
  for(let i=0,j=ring.length-1;i<ring.length;j=i++){
    const [x,y]=ring[i],[u,v]=ring[j];
    if((y>p[1])!==(v>p[1]) && p[0]<(u-x)*(p[1]-y)/(v-y)+x)inside=!inside;
  }
  return inside;
}
function traceFace(outline,points){
  // All faces wind the same way, so a compound fill gives the silhouette
  // without drawing the short wing's roof through the tower in front.
  const area=points.reduce((s,p,i)=>{const q=points[(i+1)%points.length];return s+p[0]*q[1]-p[1]*q[0]},0);
  const winding=area<0?[...points].reverse():points;
  winding.forEach(([x,y],i)=>i?outline.lineTo(x,y):outline.moveTo(x,y));outline.closePath();
}
const highlight=document.createElement('canvas'), tint=highlight.getContext('2d');
const labelWidths=new Map(),labelOffsets=[];
for(let row=-8;row<=8;row++)for(let col=-8;col<=8;col++)labelOffsets.push([col,row]);
labelOffsets.sort(([a,b],[c,d])=>a*a+b*b-c*c-d*d);
const overlap=(a,b)=>a.x<b.x+b.w+2 && a.x+a.w>b.x-2 && a.y<b.y+b.h+2 && a.y+a.h>b.y-2;
function reservedLabels(){
  const stageRect=stage.getBoundingClientRect();
  return [...stage.querySelectorAll('.map-title,.north,.map-tools,.map-foot')].map(el=>{
    const r=el.getBoundingClientRect();return {x:r.left-stageRect.left,y:r.top-stageRect.top,w:r.width,h:r.height};
  }).filter(r=>r.w && r.h);
}
function overlayFrame(){
  if(!projection)return;
  const w=stage.clientWidth,h=stage.clientHeight,d=overlay.width/w;
  labels.setTransform(d,0,0,d,0,0);labels.clearRect(0,0,w,h);faces=[];markers=[];
  const selectedOwner=outlineOwner(active);
  const candidates=[];
  for(const s of campus.shapes){
    const special=s.owner && (selectedOwner===s.owner || openIds?.has(s.owner));
    const outline=special?new Path2D():null;
    for(const part of s.parts){
      const top=part.ring.map(p=>project(p,part.h)),base=part.ring.map(p=>project(p));
      faces.push({id:s.owner,ring:top,height:part.h});
      if(outline)traceFace(outline,top);
      for(let i=0;i<base.length;i++){
        const j=(i+1)%base.length;
        const wall=[base[i],base[j],top[j],top[i]];
        faces.push({id:s.owner,ring:wall,height:part.h,wall:true});
        if(outline)traceFace(outline,wall);
      }
    }
    if(outline){
      if(highlight.width!==overlay.width||highlight.height!==overlay.height){highlight.width=overlay.width;highlight.height=overlay.height}
      tint.setTransform(d,0,0,d,0,0);tint.clearRect(0,0,w,h);tint.lineJoin='round';tint.lineWidth=4;
      tint.strokeStyle=selectedOwner===s.owner?'#a45432':'#356e48';tint.stroke(outline);
      tint.globalCompositeOperation='destination-out';tint.fillStyle='#000';tint.fill(outline);tint.globalCompositeOperation='source-over';
      tint.fillStyle=selectedOwner===s.owner?'#c5743b25':'#6aa36555';tint.fill(outline);labels.drawImage(highlight,0,0,w,h);
    }
    if(!s.owner || candidates.some(c=>c.id===s.owner))continue;
    const b=places.get(s.owner),food=dining.has(b.id);
    if(b.unknown && selectedOwner!==b.id)continue;
    const score=selectedOwner===b.id?100:openIds?.has(b.id)?90:food?70:b.id==='baeknyeon'?60:b.no!=null?40:20;
    candidates.push({id:b.id,name:b.name,food,score,p:project(s.center,Math.max(...s.parts.map(p=>p.h)))});
  }
  labels.font='600 '+(w<500?10:12)+'px "Malgun Gothic",sans-serif';labels.textBaseline='middle';
  const blocked=reservedLabels();
  for(const c of candidates.sort((a,b)=>b.score-a.score)){
    const important=c.id===selectedOwner || openIds?.has(c.id);
    if((active||openIds) && !important)continue;
    const [x,y]=c.p,bh=w<500?19:23,key=bh+c.name;
    if(!labelWidths.has(key))labelWidths.set(key,Math.ceil(labels.measureText(c.name).width)+14);
    const bw=labelWidths.get(key);
    if(x<0||x>w||y<0||y>h)continue;
    for(const [dx,dy] of labelOffsets){
      const rect={x:Math.max(3,Math.min(w-bw-3,x-bw/2+dx*22)),y:y-bh-5+dy*(bh+4),w:bw,h:bh};
      if(rect.y<3 || rect.y+bh>h-3 || blocked.some(b=>overlap(rect,b)) || markers.some(m=>overlap(rect,m)))continue;
      markers.push({...rect,...c});break;
    }
  }
  // Paint leaders underneath all labels. Hit testing uses their final boxes.
  for(const m of markers){
    const [x,y]=m.p;
    labels.strokeStyle='#697768';labels.lineWidth=.85;labels.beginPath();labels.moveTo(x,y);
    labels.lineTo(Math.max(m.x,Math.min(x,m.x+m.w)),Math.max(m.y,Math.min(y,m.y+m.h)));labels.stroke();
  }
  for(const m of markers){
    const selected=m.id===selectedOwner,open=openIds?.has(m.id);
    labels.strokeStyle=selected?'#84482f':open?'#365d43':m.food?'#975335':'#788470';
    labels.fillStyle=selected?'#9c5235':open?'#365d43':m.food?'#fae5ce':'#faf9ed';
    labels.lineWidth=1;labels.beginPath();labels.roundRect(m.x,m.y,m.w,m.h,4);labels.fill();labels.stroke();
    labels.fillStyle=selected||open?'#fffbea':m.food?'#88452d':'#385144';labels.fillText(m.name,m.x+7,m.y+m.h/2+1);
  }
}
// Along an orthographic ray the foremost face has the greatest world z.
// Recover wall height from the two screen-space edge vectors.
function pick(x,y){
  const marker=markers.find(m=>x>=m.x&&x<=m.x+m.w&&y>=m.y&&y<=m.y+m.h);
  if(marker)return marker.id;
  let nearest=-Infinity,id=null;
  for(const f of faces){
    if(!contains([x,y],f.ring))continue;
    let z=f.height;
    if(f.wall){const [a,b,,t]=f.ring,dx=b[0]-a[0],dy=b[1]-a[1],vx=t[0]-a[0],vy=t[1]-a[1];
      const det=dx*vy-dy*vx;if(Math.abs(det)<1e-7)continue;
      z*=((y-a[1])*dx-(x-a[0])*dy)/det;}
    if(z>nearest){nearest=z;id=f.id}
  }
  return id;
}
function display(frame,m){
  if(!m||m.width!==stage.clientWidth||m.height!==stage.clientHeight||m.season!==season){frame.bitmap.close?.();redraw();return}
  if(canvas.width!==frame.bitmap.width)canvas.width=frame.bitmap.width;
  if(canvas.height!==frame.bitmap.height)canvas.height=frame.bitmap.height;
  const d=Math.min(devicePixelRatio,2),ow=Math.round(m.width*d),oh=Math.round(m.height*d);
  if(overlay.width!==ow)overlay.width=ow;if(overlay.height!==oh)overlay.height=oh;
  ctx.clearRect(0,0,canvas.width,canvas.height);ctx.drawImage(frame.bitmap,0,0);frame.bitmap.close?.();
  shown++;displayed=m.version;projection=frame.basis;overlayFrame();
  $('needle').setAttribute('transform','rotate('+frame.angle+' 16 16)');$('loading').hidden=true;
}
function cameraMoving(){return Object.keys(goal).some(k=>Math.abs(goal[k]-camera[k])>.0001)}
function requestMap(t){
  if(busy||document.hidden||(!worker&&!renderLocal))return;
  const moving=cameraMoving(),factor=still?1:1-Math.exp(-Math.max(1,t-lastDraw)/22);
  const idleDelay=phoneView.matches?1000:240;
  if(!moving && displayed===version && (still || t-lastDraw<idleDelay)){
    if(!still){clearTimeout(idleTimer);idleTimer=setTimeout(scheduleFrame,Math.ceil(idleDelay-(t-lastDraw)))}
    return;
  }
  for(const k of Object.keys(goal)){const delta=goal[k]-camera[k];camera[k]=Math.abs(delta)>.0001?camera[k]+delta*factor:goal[k]}
  const width=stage.clientWidth,height=stage.clientHeight;if(!width||!height)return;
  busy=true;lastDraw=t;
  const m=inFlight={width,height,dpr:Math.min(devicePixelRatio,phoneView.matches&&moving&&!still?1:1.5),camera:{...camera},time:still?0:(t-started)/1000,wobble:0,finish:'wash',season,version};
  if(worker)worker.postMessage(m);else try{display(renderLocal(m),m);busy=false;scheduleFrame()}catch(e){busy=false;renderLocal=null;fail(e)}
}
function tick(t){
  raf=0;if(document.hidden)return;
  if(pendingFrame){const {frame,request}=pendingFrame;pendingFrame=null;display(frame,request)}
  requestMap(t);
}
document.addEventListener('visibilitychange',()=>{
  clearTimeout(idleTimer);cancelAnimationFrame(raf);raf=0;
  if(!document.hidden)redraw();
});
const pointers=new Map();let start=null,dragged=false,middlePan=false;
function gesture(){
  const [a,b]=pointers.values();
  return b?{x:(a[0]+b[0])/2,y:(a[1]+b[1])/2,dist:Math.hypot(a[0]-b[0],a[1]-b[1])}:{x:a[0],y:a[1],dist:0};
}
function baseline(){start=pointers.size?{...gesture(),cam:{...camera}}:null}
function panTo(pt){
  const cam=start.cam,rad=Math.PI/180,yaw=cam.yaw*rad;
  const rect=canvas.getBoundingClientRect(),cx=rect.left+rect.width/2,cy=rect.top+rect.height/2;
  const scale=Math.sqrt(1.5)*Math.min(rect.width/302,rect.height/202);
  const zoom=start.dist?Math.max(minZoom,Math.min(maxZoom,cam.zoom*pt.dist/start.dist)):cam.zoom;
  // Invert the ground-plane projection at both gesture midpoints. This also
  // keeps an off-centre pinch anchored when its scale and position change.
  const u=((start.x-cx)/cam.zoom-(pt.x-cx)/zoom)/scale;
  const v=((start.y-cy)/cam.zoom-(pt.y-cy)/zoom)/(scale*Math.sin(cam.pitch*rad));
  const bound=n=>Math.max(-campus.half,Math.min(campus.half,n));
  goal={...cam,zoom,x:bound(cam.x-Math.sin(yaw)*u+Math.cos(yaw)*v),y:bound(cam.y+Math.cos(yaw)*u+Math.sin(yaw)*v)};
  redraw();
}
canvas.onpointerdown=e=>{
  if((e.button!==0 && e.button!==1)||pointers.size>=2)return;
  if(!pointers.size){middlePan=e.button===1;dragged=middlePan}
  if(middlePan)e.preventDefault();
  canvas.setPointerCapture(e.pointerId);pointers.set(e.pointerId,[e.clientX,e.clientY]);
  if(pointers.size===2)dragged=true;baseline();
};
canvas.onmousedown=canvas.onauxclick=e=>{if(e.button===1)e.preventDefault()};
canvas.onpointermove=e=>{
  if(!pointers.has(e.pointerId))return;
  pointers.set(e.pointerId,[e.clientX,e.clientY]);const pt=gesture();
  if(middlePan||pointers.size===2){panTo(pt);return}
  const dx=pt.x-start.x,dy=pt.y-start.y;
  if(Math.hypot(dx,dy)>4){dragged=true;goal.yaw=start.cam.yaw-dx*.36;goal.pitch=Math.max(14,Math.min(75,start.cam.pitch+dy*.22));redraw()}
};
canvas.onpointerup=e=>{if(!pointers.delete(e.pointerId))return;
  if(!dragged){const rect=canvas.getBoundingClientRect(),id=pick(e.clientX-rect.left,e.clientY-rect.top);if(id)showBuilding(id)}
  baseline()};
canvas.onpointercancel=canvas.onlostpointercapture=e=>{if(pointers.delete(e.pointerId)){dragged=true;baseline()}};
canvas.addEventListener('wheel',e=>{e.preventDefault();zoomBy(Math.exp(-Math.max(-140,Math.min(140,e.deltaY))*.002))},{passive:false});
canvas.onkeydown=e=>{if(['ArrowLeft','ArrowRight','ArrowUp','ArrowDown','+','=','-','Home'].includes(e.key)){e.preventDefault();
  if(e.key==='Home')setView('iso');else if('+=-'.includes(e.key))zoomBy(e.key==='-'?.8:1.25);
  else if(e.key==='ArrowLeft'||e.key==='ArrowRight')goal.yaw+=e.key==='ArrowRight'?10:-10;
  else goal.pitch=Math.max(14,Math.min(75,goal.pitch+(e.key==='ArrowUp'?5:-5)));redraw()}};
$('home').onclick=()=>setView('iso');$('bird').onclick=()=>setView($('bird').getAttribute('aria-pressed')==='true'?'iso':'bird');
$('zoomIn').onclick=()=>zoomBy(1.4);$('zoomOut').onclick=()=>zoomBy(1/1.4);
if(matchMedia('(max-width:760px)').matches)$('interactionHint').textContent='한 손가락 회전 · 두 손가락 이동·확대';
new ResizeObserver(()=>{
  const wasHome=Object.keys(iso).every(k=>goal[k]===iso[k]);
  Object.assign(iso,homeView());if(wasHome)goal={...iso};redraw();
}).observe(stage);initMap();scheduleFrame();

