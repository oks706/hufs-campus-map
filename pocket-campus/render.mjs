#!/usr/bin/env node
/*
Modified from Pocket City by April Zhu; PolyForm Noncommercial 1.0.0
https://polyformproject.org/licenses/noncommercial/1.0.0/
Required Notice: Copyright (c) 2026 April Zhu (Pocket City and Pocket Nature: the engines, page, scripts, references and examples;
Colorfigures and iso-glow, on which the drawing kit is based). https://april-zhu.com/pocketcity
*/
// Screenshot a built Pocket City in headless Chrome, to check it without opening a browser.
//   node render.mjs pocket-city.html --out shots/ [--season winter] [--view iso,bird] [--size 1440x900] [--zoom 3]
//   node render.mjs pocket-campus/index.html --og-image
// Writes one PNG per view (and per season if you give several, comma separated) and prints any page errors.
// Needs Google Chrome or Chromium (set CHROME=/path/to/chrome if it is somewhere unusual). Node 18+ (built-in WebSocket
// from Node 22; on older Node it falls back to the "ws" package if installed).
import { fileURLToPath, pathToFileURL } from 'node:url';
import { spawn } from 'node:child_process'; import fs from 'node:fs'; import path from 'node:path';
const args = process.argv.slice(2), file = args.find(a => !a.startsWith('--') && /\.html?$/.test(a));
const opt = k => { const i = args.indexOf('--' + k); return i >= 0 ? args[i + 1] : null; };
if (!file) { console.log('usage: node render.mjs page.html --out shots/ [--season id,id] [--view id,id] [--size WxH] [--zoom k] [--at east_m,north_m] [--pitch degrees]'); process.exit(1); }
const out = opt('out') || 'shots', [W, H] = (opt('size') || '1440x900').split('x').map(Number);
const ogImage = args.includes('--og-image');
const seasons = (opt('season') || '').split(',').filter(Boolean), views = ogImage ? [] : (opt('view') || 'iso').split(',');
const pitch=opt('pitch')===null?null:Number(opt('pitch'));
if(pitch!==null && !(pitch>0 && pitch<=90))throw Error('--pitch expects degrees in (0,90]');
const at=opt('at')?.split(',').map(Number);
if(at && (at.length!==2 || !at.every(Number.isFinite)))throw Error('--at expects east_m,north_m');
const zoom = opt('zoom') ? +opt('zoom') : null;
if (!ogImage) fs.mkdirSync(out, { recursive: true });
const candidates = [process.env.CHROME, '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', '/Applications/Chromium.app/Contents/MacOS/Chromium',
  '/usr/bin/google-chrome', '/usr/bin/google-chrome-stable', '/usr/bin/chromium', '/usr/bin/chromium-browser', '/snap/bin/chromium',
  'C:/Program Files/Google/Chrome/Application/chrome.exe'].filter(Boolean);
const chromePath = candidates.find(p => { try { return fs.statSync(p).isFile(); } catch { return false; } });
if (!chromePath) { console.log('No Chrome found. Set CHROME=/path/to/chrome, or open the page in a browser to check it.'); process.exit(2); }
const localTemp=fileURLToPath(new URL('./work/tmp/',import.meta.url));
fs.mkdirSync(localTemp,{recursive:true});
process.env.TEMP=process.env.TMP=localTemp;
const dir = fs.mkdtempSync(path.join(localTemp, 'pc-'));
const chrome = spawn(chromePath, ['--headless=new', '--remote-debugging-port=0', `--user-data-dir=${dir}`, '--no-first-run', '--disable-gpu', '--disable-breakpad', ...(process.platform==='win32'?['--no-sandbox']:[]), '--hide-scrollbars', `--window-size=${W},${H}`, 'about:blank'], { stdio: 'ignore' });
const sleep = ms => new Promise(r => setTimeout(r, ms));
let WS = globalThis.WebSocket; if (!WS) { try { WS = (await import('ws')).default; } catch { console.log('Node 22+ needed (or npm i ws).'); process.exit(2); } }
let ws; for (let i = 0; i < 100 && !ws; i++) { await sleep(150); try { const port = fs.readFileSync(path.join(dir,'DevToolsActivePort'),'utf8').split('\n')[0].trim(); const t = (await (await fetch(`http://127.0.0.1:${port}/json/list`)).json()).find(t => t.type === 'page'); if (t) ws = new WS(t.webSocketDebuggerUrl); } catch {} }
if (!ws) { console.log('Chrome did not start.'); chrome.kill(); process.exit(2); }
await new Promise(r => ws.addEventListener ? ws.addEventListener('open', r, { once: true }) : ws.on('open', r));
let id = 0; const pend = new Map(), errors = [];
const onMsg = e => { const m = JSON.parse(e.data ?? e); if (m.id && pend.has(m.id)) { pend.get(m.id)(m); pend.delete(m.id); }
  if (m.method === 'Runtime.exceptionThrown') errors.push(m.params.exceptionDetails.exception?.description || m.params.exceptionDetails.text);
  if (m.method === 'Runtime.consoleAPICalled' && ['error', 'warning'].includes(m.params.type)) errors.push(m.params.args.map(a => a.value ?? a.description).join(' ')); };
ws.addEventListener ? ws.addEventListener('message', onMsg) : ws.on('message', onMsg);
const send = (method, params = {}) => new Promise(r => { const i = ++id; pend.set(i, r); ws.send(JSON.stringify({ id: i, method, params })); });
const ev = async x => {
  const m=await send('Runtime.evaluate',{expression:x,awaitPromise:true,returnByValue:true});
  if(m.result?.exceptionDetails)throw new Error(m.result.exceptionDetails.exception?.description||m.result.exceptionDetails.text);
  return m.result?.result?.value;
};
process.on('exit',()=>chrome.kill());

await send('Runtime.enable'); await send('Page.enable');
await send('Emulation.setDeviceMetricsOverride', { width: W, height: H, deviceScaleFactor: Number(opt('dpr')||1), mobile: W < 700 });
const url=pathToFileURL(path.resolve(file)); url.search=opt('query')||'';
await send('Network.enable');await send('Network.emulateNetworkConditions',{offline:true,latency:0,downloadThroughput:0,uploadThroughput:0});
await send('Page.navigate', { url: url.href });
const ready = async () => { for (let i = 0; i < 240; i++) { await sleep(250); if (await ev(`document.getElementById('loading')?.hidden`)) return true; } return false; };
if (!await ready()) {console.error('The drawing did not appear within 60 s.', errors);chrome.kill();process.exit(1)}
if(args.includes('--verify')) {
  const homeCheck=()=>ev(`campus.shapes.filter(s=>!places.get(s.owner).unknown).every(s=>s.parts.every(part=>part.ring.every(p=>[0,part.h].every(z=>{
    const [x,y]=project(p,z);return x>=0 && x<=stage.clientWidth && y>=0 && y<=stage.clientHeight
  })))) && goal.zoom>.118`);
  const settle=async()=>{for(let i=0;i<100;i++){await sleep(50);if(await ev('displayed===version && !cameraMoving()'))return true}return false};
  if(!await settle() || !await homeCheck())errors.push('Initial mapped buildings outside viewport');
  const labelCheck=await ev(`markers.length===buildings.length && buildings.every(b=>markers.some(m=>m.id===b.id))
    && markers.every((m,i)=>!markers.slice(i+1).some(other=>overlap(m,other)) && !reservedLabels().some(other=>overlap(m,other)))`);
  if(!labelCheck)errors.push('Missing or overlapping home labels');
  const stageSize=await ev(`(()=>{const r=canvas.getBoundingClientRect();return {x:r.left+r.width*.51,y:r.top+r.height*.51}})()`);
  const mouse=async(type,x,y,button,buttons)=>send('Input.dispatchMouseEvent',{type,x,y,button,buttons,clickCount:1});
  const drag=async(button,dx,dy)=>{
    const {x,y}=stageSize,mask=button==='middle'?4:1;
    await mouse('mousePressed',x,y,button,mask);await mouse('mouseMoved',x+dx,y+dy,button,mask);
    await mouse('mouseReleased',x+dx,y+dy,button,0);await settle();
  };
  await drag('left',-45,18);
  if(!await ev('camera.yaw!==iso.yaw && camera.pitch!==iso.pitch'))errors.push('Left drag did not rotate');
  const point=()=>ev('project([0,0])');
  const follows=async(before,dx,dy)=>{const after=await point();return Math.hypot(after[0]-before[0]-dx,after[1]-before[1]-dy)<1};
  const beforeMouse=await point(),angle=await ev('camera.yaw');
  await drag('middle',37,-24);
  if(!await follows(beforeMouse,37,-24)||await ev('camera.yaw')!==angle||await ev('!!active'))errors.push('Middle pan did not follow pointer');
  await drag('middle',5000,3000);
  if(!await ev('Math.max(Math.abs(camera.x),Math.abs(camera.y))===campus.half'))errors.push('Pan did not stop at plot edge');
  await ev("$('home').click()");await settle();
  const initialZoom=await ev('camera.zoom');
  await send('Input.dispatchMouseEvent',{type:'mouseWheel',...stageSize,deltaX:0,deltaY:-100});await settle();
  if(await ev('camera.zoom')<=initialZoom)errors.push('Wheel did not zoom');
  if(W<700){
    await send('Emulation.setTouchEmulationEnabled',{enabled:true,maxTouchPoints:5});
    const {x,y}=stageSize, start=await point(), zoom=await ev('camera.zoom');
    const touch=(type,points)=>send('Input.dispatchTouchEvent',{type,touchPoints:points.map(([x,y],i)=>({x,y,id:i+1}))});
    await touch('touchStart',[[x-32,y],[x+32,y]]);
    await touch('touchMove',[[x-12,y+18],[x+52,y+18]]);await settle();
    if(!await follows(start,20,18)||Math.abs(await ev('camera.zoom')-zoom)>.001)errors.push('Two-finger pan failed');
    await touch('touchMove',[[x-28,y+18],[x+68,y+18]]);await settle();
    if(Math.abs(await ev('camera.zoom')/zoom-1.5)>.02)errors.push('Two-finger pinch failed');
    await touch('touchEnd',[]);await send('Emulation.setTouchEmulationEnabled',{enabled:false});
  }
  await ev("$('home').click()");await settle();
  if(!await ev('Object.keys(iso).every(k=>Math.abs(camera[k]-iso[k])<.0001)'))errors.push('Home did not reset pan/rotation');
  await ev("zoomBy(.001)");
  if(!await settle() || !await ev(`[-725,725].every(x=>[-725,725].every(y=>{const [a,b]=project([x,y]);return a>=0&&a<=stage.clientWidth&&b>=0&&b<=stage.clientHeight}))`))errors.push('Plot corners outside zoomed-out viewport');
  await ev("$('home').click()");
  if(!await settle() || !await homeCheck() || !await ev('Object.keys(iso).every(k=>Math.abs(camera[k]-iso[k])<.0001)'))errors.push('Home did not restore initial framing');
  const checks=await ev(`(()=>{
    const assert=(v,s)=>{if(!v)throw Error(s)};
    for(const [room,id,f] of [['4207','inmun',2],['0212','baeknyeon',2],['6B01','haksaeng',-1],['2214-1','gyoyang',2]]){
      search(room);assert(active===id && selectedFloor===f,room)
    }
    search(places.get('library').name);assert(active==='library','exact building name');
    assert(roomSearch('1012').error,'zero floor');
    search(campus.restaurants[0].name);assert(active===campus.restaurants[0].building,'restaurant search');
    const r=campus.restaurants.find(r=>r.building==='dorm2');
    assert(status(r,{day:5,time:'18:29'}).open&&!status(r,{day:5,time:'18:30'}).open,'Friday closing');
    assert(status(r,{day:6,time:'12:00'}).open&&!status(r,{day:0,time:'08:00'}).open,'weekend');
    openList();
    const expected=new Set([...campus.restaurants.filter(r=>status(r,clock()).open).map(r=>r.building),...allDayStores.map(({b})=>b.id)]);
    assert(expected.size===openIds.size && [...expected].every(id=>openIds.has(id)),'open filter');
    listAll();return 'room, restaurant, floor, weekday/weekend and filter checks passed'
  })()`); console.log(checks);
}
// Frame illustrated bays near the OSM surface-parking node.
const parkingView=()=>ev(`(()=>{const streetData=new Function($('data').textContent+';return SCENE.streets')();
        const sign=streetData.signs.find(p=>!p[2]),dist=p=>Math.hypot(p[0]-sign[0],p[1]-sign[1]);
        const [x,y]=streetData.cars.reduce((a,b)=>dist(a)<dist(b)?a:b);
        goal={...goal,x,y,z:0,zoom:maxZoom,pitch:63,yaw:20};camera={...goal};redraw()})()`);
if(args.includes('--fps')){
  if(seasons[0])await ev('selectSeason('+JSON.stringify(seasons[0])+')');
  await ev('listAll()');
  if(views[0]==='parking')await parkingView();
  console.log(await ev(`(async()=>{
    const timer=setInterval(()=>{goal.yaw+=2;redraw()},32);
    await new Promise(r=>setTimeout(r,1500));const n=shown,t=performance.now();
    await new Promise(r=>setTimeout(r,7000));clearInterval(timer);
    return JSON.stringify({fps:+((shown-n)*1000/(performance.now()-t)).toFixed(1),frames:shown-n,width:innerWidth,height:innerHeight,dpr:devicePixelRatio,season})
  })()`));
}
const shots = [];
if (ogImage) {
  // Use the built page's scene painter directly, before the UI and label layers.
  function springCard() {
    const width=1200, height=630, yaw=-106, pitch=37, rad=Math.PI/180;
    const cs=Math.cos(yaw*rad), sn=Math.sin(yaw*rad), sp=Math.sin(pitch*rad), cp=Math.cos(pitch*rad);
    // Fit both ground and roof vertices in the orthographic camera's horizontal and vertical axes.
    let left=Infinity, right=-Infinity, top=Infinity, bottom=-Infinity;
    for(const shape of campus.shapes){
      for(const part of shape.parts){
        for(const [x,y] of part.ring){
          const u=-sn*x+cs*y, v=sp*(cs*x+sn*y);
          left=Math.min(left,u);right=Math.max(right,u);
          top=Math.min(top,v-cp*part.h);bottom=Math.max(bottom,v);
        }
      }
    }
    const scale=Math.min((width-128)/(right-left),(height-92)/(bottom-top));
    const u=(right+left)/2, v=(top+bottom)/(2*sp);
    const zoom=scale/(Math.sqrt(1.5)*Math.min(width/302,height/202));
    const camera={yaw,pitch,zoom,x:cs*v-sn*u,y:sn*v+cs*u,z:0};
    const paint=new Function(config+engine+'\nstreets.signs=[]; wallText=()=>{}; return renderFrame;')();
    const {bitmap}=paint({width,height,dpr:2,camera,
                         time:0,wobble:0,finish:'wash',season:'spring'});
    const card=document.createElement('canvas');
    card.width=width;card.height=height;
    const g=card.getContext('2d');
    g.fillStyle='#f7f4e9';g.fillRect(0,0,width,height);
    g.imageSmoothingQuality='high';g.drawImage(bitmap,0,0,width,height);
    bitmap.close?.();
    return card.toDataURL('image/jpeg',.90).split(',')[1];
  }
  const jpeg=Buffer.from(await ev('('+springCard.toString()+')()'),'base64');
  if(jpeg.length>300000) throw Error('Preview JPEG exceeds 300 KB');
  const name=path.join(path.dirname(file),'og-image.jpg');
  fs.writeFileSync(name,jpeg);shots.push(name);
}
for (const s of seasons.length ? seasons : [null]) {
  if (s) { await ev(`$('season').value=${JSON.stringify(s)};$('season').dispatchEvent(new Event('change'))`); await sleep(1500); }
  for (const v of views) {
    await ev("if($('notes').open)$('notes').close();panel.scrollTop=0");
    const n=await ev('shown');
    await ev(`setView(${JSON.stringify(v)});camera={...goal}${zoom ? `;goal.zoom=camera.zoom=iso.zoom*${zoom}` : ''};redraw()`);
    if(v==='parking')await parkingView();
    if(pitch!==null)await ev(`goal.pitch=${pitch};camera={...goal};redraw()`);
    if(at)await ev(`goal.x=${at[0]};goal.y=${at[1]};camera={...goal};redraw()`);
    let settled=false;
    for(let i=0;i<100;i++){await sleep(80);if(await ev('shown>'+n+' && displayed===version')){settled=true;break}}
    if(!settled)errors.push('Render timeout: '+v);
    if(args.includes('--verify')){
      const valid=await ev(`(()=>{const s=campus.shapes.find(s=>s.owner==='baeknyeon'), p=s.parts[0];
        const point=p.ring.reduce((a,v)=>[a[0]+v[0]/p.ring.length,a[1]+v[1]/p.ring.length],[0,0]);
        const xy=project(point,p.h), saved=markers;markers=[];const id=pick(...xy);markers=saved;return id==='baeknyeon'})()`);
      if(!valid)errors.push('Rotated roof picking failed: '+v)
    }
    if(v==='notes')await ev("$('notesBtn').click()");
    if(v==='list-end')await ev("panel.scrollTop=panel.scrollHeight");
    if(W<=760){
      const fits=await ev(`(()=>{
        const title=document.querySelector('.brand strong').getBoundingClientRect();
        const actions=document.querySelector('.head-actions').getBoundingClientRect();
        return title.right<=actions.left && actions.right<=innerWidth && document.documentElement.scrollWidth<=innerWidth
          && $('interactionHint').textContent==='한 손가락 회전 · 두 손가락 이동·확대'
          && document.querySelector('.map-foot a').href==='https://www.openstreetmap.org/copyright';
      })()`);
      if(!fits)errors.push('Mobile header, gesture hint or attribution check failed');
    }
    if(v==='notes' && !await ev(`$('notes').open && $('notes').scrollWidth<=$('notes').clientWidth
      && $('notes').querySelector('a[href="https://polyformproject.org/licenses/noncommercial/1.0.0/"]')!==null`))
      errors.push('Mobile notes or licence link failed');
    if(v==='list-end' && !await ev(`panel.lastElementChild.textContent===$('projectNotice').textContent
      && panel.lastElementChild.getBoundingClientRect().bottom<=panel.getBoundingClientRect().bottom+1`))
      errors.push('Notice missing from the end of the list');
    const shot = await send('Page.captureScreenshot', { format: 'png' });
    const name = path.join(out, `${opt('prefix')||path.basename(file, '.html')}${s ? '-' + s : ''}-${v}${zoom ? '-x' + zoom : ''}.png`);
    fs.writeFileSync(name, Buffer.from(shot.result.data, 'base64')); shots.push(name);
  }
}
if(args.includes('--verify')){
  for(const [params,test] of [
    ['q=1203&still',"active==='eomun' && selectedFloor===2"],
    ['q=6B01&still',"active==='haksaeng' && selectedFloor===-1"],
    ['open&time=12:00&day=0&still',"mode==='open' && openIds.has('dorm2') && allDayStores.every(({b})=>openIds.has(b.id))"],
    ['open&time=23:59&day=0&still',`(()=>{const headings=[...panel.querySelectorAll('.section-head')].map(el=>el.textContent);
      if(mode!=='open'||headings[0]!=='지금 영업 중인 식당0곳'||headings[1]!=='24시간 편의점5곳'||panel.querySelectorAll('.row').length!==5)return false;
      panel.querySelector('[data-id="baeknyeon"][data-floor="3"]').click();return active==='baeknyeon'&&selectedFloor===3})()`],
    ['select=husaeng&time=12:00&day=3&still',"active==='husaeng' && clock().day===3 && clock().time==='12:00'"]
  ]){
    url.search=params;await send('Page.navigate',{url:url.href});
    for(let i=0;i<100;i++){await sleep(50);if(await ev('location.search==='+JSON.stringify(url.search)))break}
    if(!await ready()||!await ev(test))errors.push('Deep link failed: '+params);
  }
  const n=await ev("listAll();goal.yaw=112;focusBuilding('inmun');goal.zoom=iso.zoom*6;redraw();shown");
  for(let i=0;i<80;i++){await sleep(80);if(await ev('shown>'+n+' && displayed===version'))break}
  const pt=await ev(`(()=>{const s=campus.shapes.find(s=>s.owner==='inmun'),part=s.parts[1];
    const p=part.ring.reduce((a,v)=>[a[0]+v[0]/part.ring.length,a[1]+v[1]/part.ring.length],[0,0]);
    const [x,y]=project(p,part.h),r=canvas.getBoundingClientRect();return {x:x+r.left,y:y+r.top}})()`);
  for(const type of ['mousePressed','mouseReleased'])await send('Input.dispatchMouseEvent',{type,...pt,button:'left',clickCount:1});
  if(!await ev("active==='inmun'"))errors.push('Pointer selection after rotation and zoom failed');
  else console.log('Offline URL and rotated pointer checks passed.');
}
console.log('Saved', shots.join(', '));
if (errors.length) { console.log('Page errors:'); for (const e of [...new Set(errors)].slice(0, 12)) console.log('  ' + String(e).slice(0, 400)); }
await Promise.race([send('Browser.close'),sleep(1000)]);
for(let i=0;i<30 && chrome.exitCode===null;i++)await sleep(100);
if(chrome.exitCode===null)chrome.kill();
if(path.dirname(dir)===path.resolve(localTemp)){
  try{fs.rmSync(dir,{recursive:true,force:true,maxRetries:5,retryDelay:250})}
  catch(e){console.warn('Temporary Chrome profile retained:',dir,e.code)}
}
process.exit(errors.length ? 1 : 0);
