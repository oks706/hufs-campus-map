/*
Modified from Pocket City by April Zhu; PolyForm Noncommercial 1.0.0
https://polyformproject.org/licenses/noncommercial/1.0.0/
Required Notice: Copyright (c) 2026 April Zhu (Pocket City and Pocket Nature: the engines, page, scripts, references and examples;
Colorfigures and iso-glow, on which the drawing kit is based). https://april-zhu.com/pocketcity
*/
// World-space ink paths from the offline OSM build. Reuse the street print
// while turning the overview, and paint the same paths as vectors up close.
const streets=SCENE.streets;
function streetPath(lines,closed=false){
  const path=new Path2D();
  for(const line of lines){
    path.moveTo(...line[0]);for(const p of line.slice(1))path.lineTo(...p);
    if(closed)path.closePath();
  }
  return path;
}
const streetFills=Object.fromEntries(Object.entries(streets.surfaces).map(([k,polys])=>[k,streetPath(polys.flat(),true)]));
const bayLines=streetPath(streets.stripes), streetDashes=streetPath(streets.centers);
const carPaint=['#b97056','#6e8e90','#ddd6bc','#777985'];
function drawStreets(g){
  const colours={earth:'#b7a084',dirt:'#bea68a',unpaved:'#b79e7c',concrete:'#c4c0ac',footway:'#dbcfb2',
    path:'#bca889',track:'#b3a288',sidewalk:'#e4d5b9',curb:'#918b7b',parking:'#aaa99e',parking_aisle:'#aaa99e',
    alley:'#b3aea1',service:'#afa99c',residential:'#a29e95',tertiary:'#938f88'};
  for(const [kind,colour] of Object.entries(colours)){
    if(!streetFills[kind])continue;
    g.fillStyle=SEASON.wet?mix(colour,'#6b7681',.16):SEASON.snow?snowy(colour,.26):colour;
    g.fill(streetFills[kind],'evenodd');
  }
  g.strokeStyle='#f4e4b1';g.lineWidth=.26;g.setLineDash([3.3,4]);g.stroke(streetDashes);g.setLineDash([]);
  g.strokeStyle='#f7efda';g.lineWidth=.19;g.stroke(bayLines);
  for(const [x,y,dx,dy,colour] of streets.cars){
    g.save();g.transform(dx,dy,-dy,dx,x,y);
    g.fillStyle='#827f75';g.fillRect(-1.99,-.78,4.32,1.83);
    g.fillStyle=carPaint[colour];g.beginPath();g.roundRect(-2.1,-.89,4.2,1.78,.34);g.fill();
    g.fillStyle='#576971';g.beginPath();g.roundRect(-1.27,-.69,2.34,1.38,.29);g.fill();
    g.fillStyle=carPaint[colour];g.fillRect(-.76,-.53,1.19,1.06);
    g.fillStyle='#f8e7bd';g.fillRect(1.83,-.64,.17,.37);g.fillRect(1.83,.27,.17,.37);g.restore();
  }
}
let streetPrint=null,printSeason=null;
function drawParkingSigns(ctx){
  // OSM parking nodes identify locations only. An arrow distinguishes the
  // underground node without implying any surface parking there.
  ctx.save();ctx.font='bold '+(9*UPX)+'px sans-serif';ctx.textAlign='center';
  for(const [x,y,underground] of streets.signs){
    const [sx,sy]=P(x,y,0),w=(underground?20:13)*UPX;
    ctx.fillStyle='#405e6d';ctx.fillRect(sx-w/2,sy-13*UPX,w,12*UPX);
    ctx.fillStyle='#fff7e6';ctx.fillText(underground?'P↓':'P',sx,sy-3.5*UPX);
  }
  ctx.restore();
}
function paintStreets(ctx){
  if(UPX<1.6){drawStreets(ctx);return}
  if(printSeason!==SEASON_ID){
    const px=1536;
    streetPrint=makeSurface(px,px);
    const g=streetPrint.getContext('2d'),scale=px/(2*HALF);
    g.setTransform(scale,0,0,scale,px/2,px/2);drawStreets(g);printSeason=SEASON_ID;
  }
  ctx.drawImage(streetPrint,-HALF,-HALF,2*HALF,2*HALF);
}
