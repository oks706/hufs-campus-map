// All footprints come from the build-time OSM partitions. Finishes and the
// placement of bays are illustrative. Draw the closed roofs after each wall.
const campusFinishes = {
  colonnade: {facade:'glass', wall:'#759da5', roofColour:'#d4cbb6', trim:'#ede4ce'},
  tower:     {facade:'glass', wall:'#7c9da9', roofColour:'#aab7b9', trim:'#d8e0de'},
  wing:      {facade:'office', wall:'#dccfb6', roofColour:'#aab7a8'},
  glazing:   {facade:'glass', wall:'#608e9b', roofColour:'#8eaaa8'},
  zinc:      {facade:'office', wall:'#9fa6a4', roofColour:'#b5bab2'},
  louvres:   {facade:'office', wall:'#bcc2b9', roofColour:'#b5bab2'}
};
function campusTrim(ring, height, style) {
  if(PHONE && UPX>1.1)return ''; // The main facade already shows the window bands.
  let ink = '';
  for (let i=0; i<ring.length; i++) {
    const a=ring[i], b=ring[(i+1)%ring.length], dx=b[0]-a[0], dy=b[1]-a[1];
    const len=Math.hypot(dx,dy);
    if (!vis([dy,-dx,0]) || len<4) continue;
    const point=(t,z)=>[a[0]+t*dx,a[1]+t*dy,z];
    if (style==='colonnade' || style==='tower' || style==='glazing') {
      const bays=Math.max(1,Math.round(len/(style==='tower'?5:6)));
      for(let j=0;j<bays;j++) {
        const t=(j+.18)/bays, width=(style==='colonnade'?1.15:.5)/len;
        ink+=shape([point(t,0),point(t+width,0),point(t+width,height),point(t,height)],'#dce0d3',0);
      }
    }
    const tiers=style==='louvres'?8:style==='tower'?11:style==='glazing'?5:2;
    for(let j=1;j<=tiers;j++){
      const z=height*j/tiers;
      ink+=shape([point(0,z-.35),point(1,z-.35),point(1,z),point(0,z)],style==='louvres'?'#687d80':'#d9d9cf',0);
    }
  }
  return ink;
}
const LANDMARKS = Object.entries(CITY.buildings).filter(([,s])=>s.landmark).map(([id,s])=>({
  name:s.landmark, ids:[id],
  build(){
    const b=findBuilding(id);
    const parts=s.parts.map(p=>{
      const ring=ccw(p.ring), model=block(ring,0,p.h,{...campusFinishes[p.style],bay:4,floor:3.6});
      return {fp:ring,z1:p.h,draw:()=>model.draw()+campusTrim(ring,p.h,p.style)};
    });
    return obj(ccw(b.ring),s.height,()=>planOrder(parts.map(p=>({fp:p.fp,z1:p.z1,svg:p.draw()}))));
  }
}));


// Open-sided field-survey roofs. The survey supplies the eave outline only.
// Illustrative supports and roof details do not create selectable buildings.
function shelterModel(roof) {
  const ring=ccw(roof.ring), stage=roof.style==='stage', top=roof.h;
  const center=roof.supports.reduce((p,q)=>[p[0]+q[0]/4,p[1]+q[1]/4],[0,0]);
  const inset=(scale)=>ccw(roof.rim).map(([x,y])=>[center[0]+(x-center[0])*scale,center[1]+(y-center[1])*scale]);
  function prism(base,lower,upper,side,lid) {
    let ink='';
    for(let i=0;i<base.length;i++){
      const a=base[i],b=base[(i+1)%base.length],normal=[b[1]-a[1],a[0]-b[0],0];
      if(vis(normal))ink+=shape([[...a,lower],[...b,lower],[...b,upper],[...a,upper]],side,0);
    }
    return ink+shape(atZ(base,upper),lid,0);
  }
  return obj(ring,top,()=>{
    let ink='';
    const eave=stage?top-.65:top;
    for(const [x,y] of roof.supports){
      ink+=prism(rect(x,y,.58,.58),0,eave,'#5e7271','#c5cac0');
      ink+=prism(rect(x,y,.83,.83),0,.28,'#9d9c8f','#c6c4af');
    }
    ink+=prism(ring,eave-.35,eave,stage?'#526e78':'#476c6c',stage?'#a8bcbc':'#99b7b1');
    if(stage){
      // Shallow raised metal cap, within the surveyed drip line.
      const cap=inset(.94), crown=inset(.24);
      const facets=cap.map((a,i)=>{
        const j=(i+1)%cap.length, b=cap[j];
        const normal=vNewell([[...a,eave],[...b,eave],[...crown[j],top]]);
        return shape([[...a,eave],[...b,eave],[...crown[j],top],[...crown[i],top]],tone(normal,soft('#b2c7c7')),0);
      });
      ink+=facets.join('')+shape(atZ(crown,top),'#c2d2cf',0);
    }else{
      // Standing seams follow the canopy's long axis.
      let [a,b,c,d]=roof.supports;
      if(Math.hypot(b[0]-a[0],b[1]-a[1])<Math.hypot(c[0]-b[0],c[1]-b[1]))[a,b,c,d]=[b,c,d,a];
      const along=(p,q,t)=>[p[0]+(q[0]-p[0])*t,p[1]+(q[1]-p[1])*t,top+.02];
      for(const t of [.15,.38,.62,.85])ink+=edge(along(a,d,t),along(b,c,t),'#7f9e99',.13);
      const post=roof.supports[0];
      const x=post[0]+.45*(post[0]-center[0]),y=post[1]+.45*(post[1]-center[1]);
      ink+=prism(rect(x,y,.16,.16),0,3.35,'#405957','#405957');
      ink+=prism(rect(x,y,1.35,.68),2.55,3.65,'#326267','#457b79');
      ink+=prism(rect(x,y,1.12,.72),3.13,3.42,'#e8ecdc','#e8ecdc');
    }
    return ink;
  });
}
for(const roof of SCENE.campusRoofs||[]){
  LANDMARKS.push({name:roof.name,ids:[],build:()=>shelterModel(roof)});
}
