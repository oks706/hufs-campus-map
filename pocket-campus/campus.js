const panel=$('panel'),query=$('query'),esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const fl=n=>n<0?'지하 '+(-n)+'층':n+'층';
const days='일월화수목금토';
const clockFormat=new Intl.DateTimeFormat('en-US',{timeZone:'Asia/Seoul',weekday:'short',hour:'2-digit',minute:'2-digit',hourCycle:'h23'});
function clock(){
  const p=Object.fromEntries(clockFormat.formatToParts(new Date()).map(i=>[i.type,i.value]));
  const time=/^(?:[01]\d|2[0-3]):[0-5]\d$/.test(params.get('time'))?params.get('time'):p.hour+':'+p.minute;
  const day=/^[0-6]$/.test(params.get('day'))?+params.get('day'):['Sun','Mon','Tue','Wed','Thu','Fri','Sat'].indexOf(p.weekday);
  return {day,time,label:days[day]+'요일 '+time+' · 한국 시간'};
}
function status(r,c){
  const h=r.hours,slots=(c.day===0||c.day===6)?h.weekend:(c.day===5&&h.friday?h.friday:h.weekday);
  if(slots==null)return {text:'운영 미확인'};
  if(!slots.length)return {text:'오늘 휴무'};
  const current=slots.find(([a,b])=>c.time>=a&&c.time<b);
  if(current)return {open:true,text:'영업 중 · '+current[1]+'까지'};
  const next=slots.find(([a])=>a>c.time);
  return {text:next?'다음 운영 '+next[0]:'오늘 영업 종료'};
}
const schedule=slots=>slots==null?'미확인':slots.length?slots.map(x=>x.join('–')).join(' / '):'휴무';
const term='2026년 2학기 정규 운영시간 기준입니다. 방학·공휴일에는 달라질 수 있습니다.';
const allDayStores=buildings.flatMap(b=>(b.services||[]).filter(s=>s.kind==='store' && s.hours.includes('24시간')).map(s=>({b,s})));
let mode='all', selectedFloor=1, hitText='', termQuery='';
function setMode(m){
  mode=m;document.body.classList.toggle('detail',m==='detail');
  $('allBtn').setAttribute('aria-pressed',m==='all');$('openBtn').setAttribute('aria-pressed',m==='open');
}
function numberBadge(b){return '<span class="num">'+(b.no??'◇')+'</span>'}
function row(b, label, sub='', floor='', tag=''){
  return '<button class="row" data-id="'+esc(b.id)+'" data-floor="'+floor+'">'+numberBadge(b)+'<span><strong>'+esc(label)+'</strong>'+
    (sub?'<small>'+esc(sub)+'</small>':'')+'</span><span class="row-end"><span class="food">'+esc(tag)+'</span>›</span></button>';
}
function heading(title,count){return '<div class="section-head"><span>'+esc(title)+'</span><b>'+esc(count)+'</b></div>'}
function listAll(){
  active=null;openIds=null;hitText='';termQuery='';query.value='';setMode('all');
  panel.innerHTML=heading('건물 목록',buildings.length+'곳')+buildings.map(b=>row(b,b.name,'','',dining.has(b.id)?'식당':'')).join('');
  const notice=$('projectNotice').cloneNode(true);notice.removeAttribute('id');panel.append(notice);
  panel.scrollTop=0;setView('iso');overlayFrame();
}
function openList(reset=true){
  const c=clock(), rows=campus.restaurants.filter(r=>status(r,c).open);
  active=null;openIds=new Set([...rows.map(r=>r.building),...allDayStores.map(({b})=>b.id)].map(outlineOwner));query.value='';setMode('open');
  panel.innerHTML=heading('지금 영업 중인 식당',rows.length+'곳')+'<p class="hint">'+c.label+'</p>'+
    (rows.map(r=>row(places.get(r.building),r.name,places.get(r.building).name+' · '+fl(r.floor),r.floor,status(r,c).text)).join('')||'<p class="message">정규 운영시간에 해당하는 식당이 없습니다.</p>')+
    heading('24시간 편의점',allDayStores.length+'곳')+
    allDayStores.map(({b,s})=>row(b,s.name,b.name+' · '+fl(s.floor),s.floor,'24시간')).join('')+'<p class="fine">'+term+'</p>';
  if(reset){panel.scrollTop=0;setView('iso')}overlayFrame();
}
function restaurant(r,c){
  const s=status(r,c),h=r.hours;
  return '<article class="entry"><div class="entry-head"><strong>'+esc(r.name)+'</strong><span class="status '+(s.open?'on':'')+'">'+esc(s.text)+'</span></div>'+
    '<p>'+esc(r.entrance||'가까운 입구 미확인')+'</p><p class="hours">평일 '+schedule(h.weekday)+(h.friday?' · 금요일 '+schedule(h.friday):'')+
    '<br>주말 '+schedule(h.weekend)+'</p><p class="sub">'+esc(r.note)+'</p></article>';
}
function showBuilding(id,floor=null,text=''){
  const b=places.get(id);if(!b)return;
  active=id;openIds=null;selectedFloor=floor??(campus.restaurants.find(r=>r.building===id)?.floor||1);
  hitText=text;setMode('detail');focusBuilding(id);overlayFrame();detail();panel.scrollTop=0;
}
function detail(){
  const b=places.get(active),c=clock(),n=selectedFloor;
  if(b.unknown){
    panel.innerHTML='<button class="back" data-back>‹ 건물 목록</button><h2 class="detail-title">'+b.name+'</h2><p class="building-meta">OSM '+esc(b.osm[0])+'</p><p class="fine">이 외곽선의 건물번호, 지상·지하 층수와 식당·시설 정보는 미확인입니다.</p>';
    return;
  }
  const floors=[];
  const ground=Math.max(b.floors,parseInt(b.groundText?.split('~').pop())||0);
  const below=Math.max(b.basement||0,parseInt(b.belowText?.split('~').pop())||0);
  for(let i=-below;i<=ground;i++)if(i)floors.push(i);
  const rs=campus.restaurants.filter(r=>r.building===b.id&&r.floor===n);
  const units=v=>v==='미확인'?v:v+'층';
  const facility=b.facilities[n]||[];
  const services=(b.services||[]).filter(s=>s.floor===n);
  panel.innerHTML='<button class="back" data-back>‹ 건물 목록</button><h2 class="detail-title">'+esc(b.name)+'</h2>'+
    '<p class="building-meta">건물번호 '+(b.no??'미확인')+' · 지상 '+units(b.groundText)+' · 지하 '+(b.belowText==='0'?'없음':units(b.belowText))+'</p>'+
    (b.estimated?'<p class="hint">도면의 지상 층수는 추정입니다.</p>':'')+
    (b.summary?'<p class="hint">'+esc(b.summary)+'</p>':'')+
    (b.id==='dorm2'?'<p class="hint">선택 표시는 기숙사 단지 기준입니다. 식당동의 정확한 외곽선은 미확인입니다.</p>':'')+
    (hitText?'<p class="message">'+esc(hitText)+'</p>':'')+
    '<nav class="floor-tabs" aria-label="층 선택">'+floors.map(i=>'<button aria-pressed="'+(i===n)+'" data-level="'+i+'">'+fl(i)+'</button>').join('')+'</nav>'+
    '<h3 class="floor-heading">'+fl(n)+' 식당·시설</h3><p class="hint">'+c.label+'</p>'+
    rs.map(r=>restaurant(r,c)).join('')+
    services.map(s=>{
      const allDay=s.hours.includes('24시간');
      return '<article class="entry"><div class="entry-head"><strong>'+esc(s.name)+'</strong><span class="status '+(allDay?'on':'')+'">'+(allDay?'영업 중':'요일별 운영 미확인')+'</span></div><p class="hours">'+esc(s.hours)+' · 가까운 입구 미확인</p></article>';
    }).join('')+
    (facility.length?'<ul class="facility">'+facility.map(s=>'<li>'+esc(s)+'</li>').join('')+'</ul>':'')+
    (facility.length?'<p class="fine">별도 표기가 없는 시설은 입구·운영시간 미확인입니다.</p>':'')+
    (!rs.length&&!facility.length&&!services.length?'<p class="fine">이 층에 등록된 상세 정보가 없습니다.</p>':'')+
    (rs.length?'<p class="fine">'+term+'</p>':'');
}
function roomSearch(raw){
  let q=raw.toUpperCase().replace(/\s+/g,'').replace(/호$/,'');
  // A three-character room needs its building name or the selected building.
  const named=buildings.find(b=>q.startsWith(b.name));
  if(named && named.no!=null && /^[B\d]\d{2}(-\d+)?$/.test(q.slice(named.name.length)))q=named.no+q.slice(named.name.length);
  else if(active && places.get(active).no!=null && /^[B\d]\d{2}(-\d+)?$/.test(q))q=places.get(active).no+q;
  const m=q.match(/^([0-7])([B\d])(\d{2})(-\d+)?$/);
  if(!m)return null;
  const b=buildings.find(b=>b.no===+m[1]),floor=m[2]==='B'?-1:+m[2];
  if(!b||floor===0||floor>b.floors||floor<-(b.basement||0))return {error:'해당 건물에 등록된 층이 없습니다.'};
  return {b,floor,text:q+'호 → '+b.name+' '+fl(floor)+' · 번호 규칙으로 찾은 위치'};
}
function search(raw,submit=true){
  const q=raw.trim();if(!q){listAll();return}
  const room=roomSearch(q);let rows=[];
  if(room&&!room.error)rows.push(room);
  if(!room){
    const norm=v=>v.toLowerCase().replace(/\s+/g,'');
    const key=norm(q);
    if(submit){
      const building=buildings.find(b=>[b.name,b.en||''].some(name=>norm(name)===key));
      if(building){showBuilding(building.id);return}
      const restaurant=campus.restaurants.find(r=>norm(r.name)===key);
      if(restaurant){showBuilding(restaurant.building,restaurant.floor,restaurant.name);return}
    }
    for(const b of buildings)if(norm(b.name).includes(key)||norm(b.en||'').includes(key))rows.push({b,text:b.name});
    for(const r of campus.restaurants)if(norm(r.name).includes(key))rows.push({b:places.get(r.building),floor:r.floor,text:r.name});
    for(const b of buildings)for(const s of b.services||[])if(norm(s.name).includes(key))rows.push({b,floor:s.floor,text:s.name});
    for(const b of buildings)for(const [n,entries] of Object.entries(b.facilities)){
      const match=entries.find(s=>norm(s).includes(key));if(match)rows.push({b,floor:+n,text:match});
    }
  }
  if(submit && rows.length===1){const r=rows[0];showBuilding(r.b.id,r.floor,r.text);return}
  setMode('search');active=null;openIds=null;termQuery=q;overlayFrame();
  panel.innerHTML=heading('검색 결과',rows.length+'건')+
    (rows.map(r=>row(r.b,r.text,r.b.name+(r.floor?' · '+fl(r.floor):''),r.floor??'')).join('')||
    '<p class="message">'+esc(room?.error||'일치하는 결과가 없습니다. 건물 이름이나 강의실 번호(예: 4207)를 입력하세요.')+'</p>');
  panel.scrollTop=0;
}
panel.onclick=e=>{
  const el=e.target.closest('button');if(!el)return;
  if(el.hasAttribute('data-back'))listAll();
  else if(el.dataset.level){selectedFloor=+el.dataset.level;hitText='';detail();panel.querySelector('[aria-pressed="true"]')?.focus({preventScroll:true})}
  else if(el.dataset.id)showBuilding(el.dataset.id,el.dataset.floor?+el.dataset.floor:null,mode==='search'?el.querySelector('strong').textContent:'');
};
$('allBtn').onclick=listAll;$('openBtn').onclick=()=>openList();
$('sheetToggle').onclick=()=>{
  const expanded=document.body.classList.toggle('sheet-expanded');
  $('sheetToggle').setAttribute('aria-expanded',expanded);
  $('sheetToggle').setAttribute('aria-label',expanded?'안내 패널 축소':'안내 패널 확대');
};
$('searchForm').onsubmit=e=>{e.preventDefault();search(query.value);query.blur()};
query.oninput=e=>{if(!e.isComposing && !document.body.classList.contains('detail'))search(query.value,false)};
query.addEventListener('search',()=>{if(!query.value)listAll()});
for(const item of [...style.seasons,...style.occasions])$('season').add(new Option(item.label,item.id));
$('season').value=season;$('season').onchange=e=>{
  selectSeason(e.target.value);
  if(season==='graduation')showBuilding('baeknyeon',1,style.occasions.find(s=>s.id===season).note.text);
};
const link=(label,url)=>'<a href="'+esc(url)+'" target="_blank" rel="noopener">'+esc(label)+'</a>';
$('notesBtn').onclick=()=>{
  const item=[...style.seasons,...style.occasions].find(x=>x.id===season),n=item.note;
  $('fields').innerHTML='<h3>'+esc(item.label)+'</h3><p>'+esc(n.text)+' '+link(n.source,n.url)+'</p>'+
    style.notes.map(x=>'<h3>'+esc(x.title)+'</h3><p>'+esc(x.text)+' '+x.links.map(l=>link(l.label,l.url)).join(' · ')+'</p>').join('')+
    '<h3>그림으로 보완한 부분</h3><p>지형은 평지로 펼쳤습니다. 건물 부분 높이와 열주·루버의 간격, 지붕과 외벽 색, 나무·보행자·날씨는 일러스트입니다. 식당 운영 여부는 정규 시간표로 계산합니다.</p>';
  $('notes').showModal();$('notes').scrollTop=0;
};
$('closeNotes').onclick=()=>$('notes').close();
let lastClock=clock().label;
setInterval(()=>{const next=clock().label;if(lastClock!==next){lastClock=next;if(mode==='detail')detail();if(mode==='open')openList(false)}},10000);
listAll();
if(params.has('select')&&places.has(params.get('select')))showBuilding(params.get('select'));
else if(params.get('q')){query.value=params.get('q');search(query.value)}
else if(params.has('open'))openList();

