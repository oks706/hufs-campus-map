"""Generate a north-up field sheet or import its painted road, parking and building corrections."""
import argparse
from collections import Counter
import hashlib
import json
import math
import os
from pathlib import Path
import sys
from uuid import uuid4

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from shapely import affinity
from shapely.geometry import LineString, Point, Polygon, box, mapping, shape
from shapely.geometry.polygon import orient
from shapely.ops import substring, unary_union

sys.dont_write_bytecode = True
from paint_geometry import COLOURS, areas, connected_roads, rectify, roads
from paint_roads import reference_roads, match_roads, clean_additions
from field_edits import apply_edits, building_removals, covered_ids, edited_buildings, local_line, road_way
from road_segments import sections, choose_section
from build import HERE, ROOT, WORK, DEFAULT_SKILL, catalog, ground_from_osm
from parking import Projection, osm_parking, polygons
from streets import prepare_streets

PAINT = HERE/"paint"
OUTPUT = ROOT/"data/campus-overrides.geojson"
DIRECTIVES = ROOT/"data/paint-directives.json"
SMALL_MARK = 10
GRID = 50
MIN_AREA = 50
SIZE = (3000, 3000)
FRAME = (108, 108, 2892, 2892)  # pixel edges, right and bottom exclusive
def column(n):
    label = ""
    while n:
        n, r = divmod(n-1, 26)
        label = chr(65+r)+label
    return label


class Sheet:
    def __init__(self, meta):
        self.projection = Projection(**meta["origin_wgs84"])
        self.l,self.t,self.r,self.b = meta["map_pixel_edges"]
        self.size = tuple(meta["image_size"])
        self.mpp = meta["metres_per_pixel"]
        self.half = (self.r-self.l)*self.mpp/2

    def px(self, x, y):
        return (self.l+(x+self.half)/self.mpp, self.t+(self.half-y)/self.mpp)

    def geometry(self, geom):
        """Map a mask in cropped pixel-edge coordinates to local metres."""
        return affinity.affine_transform(geom,[self.mpp,0,0,-self.mpp,-self.half,self.half])

    def cells(self, geom):
        cells = []
        xmin,ymin,xmax,ymax = geom.bounds
        count = math.ceil(2*self.half/GRID)
        for row in range(max(0,math.floor((self.half-ymax)/GRID)),min(count,math.floor((self.half-ymin)/GRID)+1)):
            y = self.half-row*GRID
            for col in range(max(0,math.floor((xmin+self.half)/GRID)),min(count,math.floor((xmax+self.half)/GRID)+1)):
                x = -self.half+col*GRID
                if geom.intersects(box(x,y-GRID,x+GRID,y)):
                    cells.append(f"{column(col+1)}{row+1}")
        return cells


def font(size, bold=False):
    name = "malgunbd.ttf" if bold else "malgun.ttf"
    return ImageFont.truetype(str(Path(os.environ.get("WINDIR","C:/Windows"))/"Fonts"/name),size)


def fill_layer(img, sheet, shapes, colour):
    mask = Image.new("L",sheet.size)
    brush = ImageDraw.Draw(mask)
    parts = sorted((p for geom in shapes for p in polygons(geom)),key=lambda p:-p.area)
    for poly in parts:
        for ring,ink in [(poly.exterior,255),*((r,0) for r in poly.interiors)]:
            brush.polygon([sheet.px(x,y) for x,y in ring.coords],fill=ink)
    img.paste(colour,mask=mask)


def sheet_roads(osm,projection,plot):
    network = (local_line(w,projection) for w in osm["elements"] if road_way(w))
    nearby = plot.buffer(8)
    return [list(line.coords) for line in network if line.intersects(nearby)]


def make_sheet():
    osm,scene,_ = ground_from_osm(DEFAULT_SKILL,WORK/"paint-prep")
    loc = scene["meta"]
    if loc["rotation"] != 0:
        raise ValueError("북쪽 정렬 플롯이 필요합니다.")
    projection = Projection(loc["lon"],loc["lat"])
    half = loc["half"]
    area = box(-half,-half,half,half)
    metadata = dict(version=2, projection="WGS84 lon/lat to local metres: x=(lon-lon0)*kx, y=(lat-lat0)*ky",
                    origin_wgs84={"lon":projection.lon,"lat":projection.lat}, kx=projection.kx,ky=projection.ky,
                    map_pixel_edges=FRAME, image_size=SIZE, metres_per_pixel=2*half/(FRAME[2]-FRAME[0]),
                    pixel_axes="x east, y south; pixel centers are at (column+0.5, row+0.5)",
                    bbox_wgs84=projection.geographic(area).bounds,grid_metres=GRID,
                    bbox_order=["west","south","east","north"],grid_origin="A1 at northwest",
                    colour_test="HSV hue in degrees, S/V in 0..255. Seeds S>=112,V>=85 grow through same-hue pixels S>=36,V>=60.",
                    colour_rules=COLOURS,area_min_m2={"red":MIN_AREA,"yellow_road_segment":SMALL_MARK,"yellow_remove_highway":MIN_AREA,"purple":1},
                    simplify_metres={"red":1,"yellow":1,"purple":.75,"blue":1.25,"green":1.25},
                    attribution="© OpenStreetMap contributors, ODbL 1.0",osm_base=loc["osm_base"])
    sheet = Sheet(metadata)
    buildings = scene["buildings"]
    ways = {f"w{w['id']}":w for w in osm["elements"] if w["type"]=="way"}
    for b in buildings:
        way = ways.get(b["id"])
        if way and not b.get("cut"):
            coords = way["geometry"]
            if coords[0]==coords[-1]:
                b["ring"] = [[round((p["lon"]-projection.lon)*projection.kx,2),
                              round((p["lat"]-projection.lat)*projection.ky,2)] for p in coords[:-1]]
    footprints = [Polygon(b["ring"]) for b in buildings]
    water = [Polygon(rs[0],rs[1:]) for rs in scene["water"]]
    names = {"w"+w.split("/")[1]:b["name"] for b in catalog()["buildings"] for w in b["osm"]}
    metadata["buildings"] = [dict(id=b["id"],name=names.get(b["id"],b.get("n","")),ring=b["ring"]) for b in buildings]
    metadata["road_lines"] = sheet_roads(osm,projection,area)
    prepare_streets(scene,osm["elements"],[p.buffer(1) for p in footprints],water)
    streets = scene["streets"]
    img = Image.new("RGB",SIZE,"#fafaf4")
    draw = ImageDraw.Draw(img)
    draw.rectangle(FRAME,fill="#f5f5ec")
    for kind,colour in (("wood","#e7eddf"),("forest","#e7eddf"),("park","#e8eee2"),("pitch","#d4e4cf")):
        fill_layer(img,sheet,[Polygon(l["r"][0],l["r"][1:]) for l in scene["lawns"] if l["kind"]==kind],colour)
    fill_layer(img,sheet,water,"#cfdfdf")
    surfaces = streets["surfaces"]
    for k,colour in (("sidewalk","#e1dfd5"),("earth","#d6d1bf"),("dirt","#d6d1bf"),("unpaved","#d4d0c1"),
                     ("concrete","#d3d5cc"),("path","#d7d7c9"),("footway","#d7d7c9"),("track","#d3d2c4"),
                     ("alley","#c3c6c3"),("service","#c5c7c3"),("residential","#b8bfbb"),("tertiary","#abb5b2")):
        fill_layer(img,sheet,[Polygon(rs[0],rs[1:]) for rs in surfaces.get(k,[])],colour)
    _,mapped_lots = osm_parking(osm["elements"],projection)
    fill_layer(img,sheet,[mapped_lots.intersection(area)],"#c0d8db")
    fill_layer(img,sheet,[Polygon(bay) for bay in streets["stripes"]],"#d1ccd9")
    fill_layer(img,sheet,[Polygon(rs[0],rs[1:]) for rs in surfaces.get("parking_aisle",[])],"#a8b6bd")
    for x,y,underground in streets["signs"]:
        draw.text(sheet.px(x,y),"P↓" if underground else "P",anchor="mm",font=font(15,True),fill="#526776")
    draw_grid(draw,sheet)
    fill_layer(img,sheet,footprints,"#c0cacb")
    label_font = font(20,True)
    labels = []
    for item,poly in zip(metadata["buildings"],footprints):
        draw.line([sheet.px(x,y) for x,y in poly.exterior.coords],fill="#829195",width=2)
        name = item["name"]
        if not name:
            continue
        x,y = sheet.px(*poly.representative_point().coords[0])
        for dy in (0,-27,27,-54,54):
            rect = box(*draw.textbbox((x,y+dy),name,font=label_font,anchor="mm",stroke_width=2))
            if not any(rect.intersects(old) for old in labels):
                break
        labels.append(rect)
        if dy:
            draw.line((x,y,x,y+dy),fill="#859496",width=2)
        draw.text((x,y+dy),name,anchor="mm",font=label_font,fill="#435559",stroke_width=2,stroke_fill="#fafaf4")
    draw_margins(draw,sheet)
    PAINT.mkdir(parents=True,exist_ok=True)
    img.save(PAINT/"sheet.png")
    metadata["sheet_sha256"] = hashlib.sha256((PAINT/"sheet.png").read_bytes()).hexdigest()
    (PAINT/"sheet.json").write_text(json.dumps(metadata,ensure_ascii=False,indent=2),encoding="utf8")
    print(f"{PAINT/'sheet.png'} · {SIZE[0]} × {SIZE[1]} px · {sheet.mpp:.4f} m/px · 격자 {GRID} m")


def draw_grid(draw,sheet):
    pitch = GRID/sheet.mpp
    label = font(20,True)
    for i in range(round(2*sheet.half/GRID)):
        x,y = sheet.l+i*pitch,sheet.t+i*pitch
        draw.line((x,sheet.t,x,sheet.b),fill="#c8d2c8")
        draw.line((sheet.l,y,sheet.r,y),fill="#c8d2c8")
        for edge in (sheet.t-17,sheet.b+16):
            draw.text((x+pitch/2,edge),column(i+1),font=label,anchor="mm",fill="#63736b")
        for edge in (sheet.l-25,sheet.r+25):
            draw.text((edge,y+pitch/2),str(i+1),font=label,anchor="mm",fill="#63736b")
    draw.rectangle((sheet.l,sheet.t,sheet.r,sheet.b),outline="#9eafa4",width=2)


def draw_margins(draw,sheet):
    ink = "#455f57"
    draw.text((sheet.l,44),"한국외대 글로벌캠퍼스  ·  비공식 현장 보정 지도",font=font(34,True),anchor="lm",fill=ink)
    draw.text((1040,25),"빨강 주차장   ·   파랑 차도   ·   초록 보행로   ·   노랑 도로·건물 지우기   ·   보라 건물",font=font(29,True),anchor="lm",fill=ink)
    draw.text((1040,62),"건물은 그림판의 사각형·다각형을 채우기로 그리세요. 완성한 지도는 painted.png로 저장하세요.",font=font(24),anchor="lm",fill=ink)
    draw.polygon([(2860,20),(2847,54),(2860,48),(2873,54)],fill=ink)
    draw.text((2822,43),"북",font=font(25,True),anchor="mm",fill=ink)
    y = sheet.b+62
    scale = 100/sheet.mpp
    draw.rectangle((sheet.l,y,sheet.l+scale,y+8),outline=ink,width=2)
    draw.rectangle((sheet.l,y,sheet.l+scale/2,y+8),fill=ink)
    draw.text((sheet.l+scale+12,y+3),"100 m",font=font(23),anchor="lm",fill=ink)
    for x,colour,label in [(575,"#c0d8db","OSM 주차장 면"),(955,"#a8b6bd","주차 통로"),
                           (1250,"#d1ccd9","일러스트 주차칸"),(1660,"#d4e4cf","운동장")]:
        draw.rectangle((x,y-7,x+29,y+14),fill=colour)
        draw.text((x+40,y+3),label,font=font(23),anchor="lm",fill=ink)
    draw.text((sheet.r,y+3),"© OpenStreetMap contributors, ODbL 1.0",anchor="rm",font=font(24),fill=ink)


def draw_check(img,sheet,records,buildings):
    from field_edits import lines
    draw = ImageDraw.Draw(img)
    colours = {"purple":"#802682","yellow":"#976200","red":"#bb202a","blue":"#254bba","green":"#137243"}
    labels = []
    for colour,g,props in records:
        ink = colours[colour]
        target = props.get("osm_id")
        for old_id in ([target] if colour=="purple" and target else [])+props.get("also_replaces",[]):
            old, name = buildings[old_id]
            if old_id!=target:
                label = f"함께 대체 · {name or '이름 미확인'} ({old_id})"
                labels.append((sheet.px(*old.representative_point().coords[0]),label,ink))
            boundary = old.exterior
            for start in np.arange(0,boundary.length,5):
                dash = substring(boundary,start,min(start+2.5,boundary.length))
                draw.line([sheet.px(*c) for c in dash.coords],fill="#45404a",width=3)
        if props.get("override")=="remove_highway":
            x0,y0,x1,y1 = g.bounds
            height=y1-y0
            for x in np.arange(x0-height,x1,5):
                diagonal=LineString([(x,y0),(x+height,y1)])
                for segment in lines(g.intersection(diagonal)):
                    draw.line([sheet.px(*p) for p in segment.coords],fill=ink,width=2)
        if g.geom_type=="LineString":
            rings=[g]
            anchor=g.interpolate(.5,normalized=True)
        else:
            rings=[r for p in polygons(g) for r in (p.exterior,*p.interiors)]
            anchor=g.representative_point()
        for ring in rings:
            draw.line([sheet.px(*p) for p in ring.coords],fill=ink,width=4)
        title = props["id"]
        if colour=="purple":
            title += " · "+(f"{buildings[target][1] or '이름 미확인'} ({target})" if target else props.get("note","새 건물"))
        elif props.get("override")=="remove_highway_segment":
            title += " · 연결로 삭제"
        elif props.get("override")=="cut_building":
            title += f" · 중정·빈 공간 · {buildings[target][1]}"
        elif props.get("override")=="remove_building":
            title += f" · 건물 삭제 · {buildings[target][1] or '이름 미확인'} ({target})"
        labels.append((sheet.px(*anchor.coords[0]),title,ink))
    label_font = font(22,True)
    occupied = []
    for (x,y),title,ink in labels:
        width = draw.textlength(title,font=label_font)
        for radius in range(24,sheet.size[1],32):
            for dx,dy in ((0,-1),(0,1),(1,0),(-1,0),(1,-1),(-1,1)):
                tx = min(sheet.r-width/2-6,max(sheet.l+width/2+6,x+dx*radius))
                ty = min(sheet.b-17,max(sheet.t+17,y+dy*radius))
                rect = box(*draw.textbbox((tx,ty),title,font=label_font,anchor="mm",stroke_width=4))
                if not any(rect.intersects(old) for old in occupied):
                    break
            else:
                continue
            break
        occupied.append(rect)
        draw.line([(x,y),(tx,ty)],fill=ink,width=2)
        draw.text((tx,ty),title,font=label_font,anchor="mm",fill=ink,stroke_width=3,stroke_fill="white")


def fit_image(img,size):
    if img.size==size:
        return img
    if abs(img.width*size[1]/(img.height*size[0])-1)>.0100000001:
        raise ValueError(f"이미지 비율이 원본 {size}과 1% 넘게 다릅니다. 받은 크기: {img.size}")
    print(f"경고: 입력 {img.size} → 원본 지도 {size} 크기로 NEAREST 재표본화합니다.")
    return img.resize(size,Image.Resampling.NEAREST)


def import_painted(links):
    candidates = [PAINT/("painted."+ext) for ext in ("png","jpg","jpeg")]
    painted = next((p for p in candidates if p.is_file()),None)
    if not painted:
        raise ValueError("먼저 python pocket-campus/paint.py sheet 를 실행하고 sheet.png에 범례의 색으로 칠해 pocket-campus/paint/painted.png로 저장하세요.")
    meta = json.loads((PAINT/"sheet.json").read_text(encoding="utf8"))
    if meta["version"] not in (1,2):
        raise ValueError("paint.py sheet로 다섯 색용 sheet.png와 sheet.json을 다시 만드세요.")
    sheet = Sheet(meta)
    base = PAINT/"sheet.png"
    if hashlib.sha256(base.read_bytes()).hexdigest() != meta["sheet_sha256"]:
        raise ValueError("sheet.png와 sheet.json이 일치하지 않습니다. 같은 원본 쌍을 사용하세요.")
    with Image.open(painted) as img:
        img = fit_image(img,sheet.size)
        crop = img.crop((sheet.l,sheet.t,sheet.r,sheet.b)).convert("RGBA")
        white = Image.new("RGB",crop.size,"white")
        white.paste(crop,mask=crop.getchannel("A"))
        hsv = np.asarray(white.convert("HSV"))
    buildings = {"way/"+b["id"][1:]:(Polygon(b["ring"]),b["name"]) for b in meta["buildings"]}
    footprints = {key:poly for key,(poly,_) in buildings.items()}
    campus = catalog()["buildings"]
    features = []
    records = []
    manual = {}
    for assignment in links:
        key,sep,value = assignment.partition("=")
        target = "way/"+value.removeprefix("way/").removeprefix("w")
        if not sep or target not in buildings or key in manual:
            raise ValueError(f"건물 연결을 확인하세요: {assignment}")
        manual[key] = target

    config = json.loads(DIRECTIVES.read_text(encoding="utf8"))
    if config.get("version")!=1:
        raise ValueError("지원하지 않는 좌표 지정 버전입니다.")
    rules = config["rules"]
    matched = set()
    def directive(colour, footprint):
        hits = [(i,r) for i,r in enumerate(rules) if r["colour"]==colour
                and footprint.covers(sheet.projection.local(Point(r["point"])))]
        if len(hits)>1:
            raise ValueError(f"{colour} 영역에 지정 좌표가 여러 개 있습니다. data/paint-directives.json을 확인하세요.")
        if hits:
            i,r=hits[0]
            matched.add(i)
            return r
        return {}

    stats = Counter()
    def record(colour, geom, identifier=None, **extra):
        rule = COLOURS[colour]
        operation = extra.get("override",rule["tags"].get("override"))
        index = 1+sum(old==colour and p.get("override")==operation for old,_,p in records)
        prefix = "paint-d" if operation=="remove_building" else rule["prefix"]
        if operation=="cut_building":
            prefix = "paint-c"
        if operation=="remove_highway_segment":
            prefix = "paint-s"
        identifier = identifier or prefix+str(index)
        measure = ({"length_m":round(geom.length,2)} if geom.geom_type=="LineString"
                   else {"area_m2":round(geom.area,2)})
        props = dict(rule["tags"],id=identifier,source="local_knowledge",**measure,**extra)
        geo = sheet.projection.geographic(geom)
        if geo.geom_type=="Polygon":
            geo = orient(geo,1)
        records.append((colour,geom,props))
        features.append(dict(type="Feature",id=identifier,properties=props,geometry=mapping(geo)))
        return identifier

    strokes = [p for p in areas(hsv,"purple",sheet,raw=True) if p.area>=1]
    for i,raw in enumerate(strokes,1):
        key = f"paint-b{i}"
        rule = directive("purple",raw)
        if key in manual:
            if rule and rule["action"]!="link":
                raise ValueError(f"{key}에 현장 구조물 지정이 있습니다. 먼저 좌표 지정을 확인하세요.")
            if not rule:
                anchor = sheet.projection.geographic(raw.representative_point())
                rule = dict(colour="purple",point=list(anchor.coords[0]),action="link")
                matched.add(len(rules))
                rules.append(rule)
            rule["osm_id"] = manual.pop(key)
        action = rule.get("action")
        if action=="ignore":
            print(f"{key} · {rule['note']}")
            stats["purple ignored"]+=1
            continue
        if action=="roof":
            style = rule["style"]
            if style not in ("stage","bus"):
                raise ValueError(f"알 수 없는 지붕 지정: {style}")
            roof = raw.simplify(0) if style=="stage" else rectify(raw)
            tags = dict(building="roof",roof_style=style,height=rule["height"],note=rule["note"])
            if style=="bus":
                tags.update(highway="bus_stop",shelter="yes")
            record("purple",roof,identifier=key,**tags)
            stats["purple roofs"]+=1
            print(f"{key} · {rule['note']} · {roof.area:.1f} m²")
            continue
        if action not in (None,"link"):
            raise ValueError(f"알 수 없는 보라 지정: {action}")
        footprint = rectify(raw).intersection(box(-sheet.half,-sheet.half,sheet.half,sheet.half))
        target = rule.get("osm_id")
        if target and target not in buildings:
            raise ValueError(f"{key}의 지정 건물이 지도에 없습니다: {target}")
        if not target and buildings:
            target = max(buildings,key=lambda k:footprint.intersection(buildings[k][0]).area)
            if footprint.intersection(buildings[target][0]).area<=0:
                target = min(buildings,key=lambda k:footprint.centroid.distance(buildings[k][0].centroid))
                if footprint.centroid.distance(buildings[target][0].centroid)>80:
                    target = None
        extra = {}
        if target:
            old=footprints[target]
            ratio=footprint.intersection(old).area/old.area
            if ratio<.5 and old.covers(footprint):
                stats["purple skipped"]+=1
                print(f"경고: {key} · {buildings[target][1]} 안쪽만 {ratio:.1%} 칠해 외곽선을 유지합니다.")
                continue
            action="replace" if ratio>=.5 else "extend"
            stats["purple "+action]+=1
            others = sorted(covered_ids(footprint,footprints)-{target})
            extra = dict(osm_id=target,also_replaces=others,building_action=action)
            if footprint.disjoint(old):
                stats["purple detached"]+=1
                print(f"경고: {key}는 {buildings[target][1]}에서 떨어진 별동입니다. 가장 가까운 건물 연결을 확인하세요.")
            print(f"{key} → {buildings[target][1] or '이름 미확인'} ({target}) · {action} · 원래 면적의 {ratio:.1%}")
            for old_id in others:
                print(f"  함께 대체 · {buildings[old_id][1] or '이름 미확인'} ({old_id})")
        else:
            extra["building_action"]="new"
            stats["purple new"]+=1
            print(f"{key} → 이름 미확인 새 건물")
        record("purple",footprint,identifier=key,**extra)
    if manual:
        raise ValueError(f"이미지에서 찾지 못한 건물 id: {', '.join(manual)}")
    yellow = [p for p in areas(hsv,"yellow",sheet,raw=True) if p.area>=SMALL_MARK]
    removed = [p.simplify(1) for p in yellow if p.area>=MIN_AREA]
    purple = [p for _,_,p in records]
    merged, erased = building_removals(purple,campus,covered_ids(unary_union(yellow),footprints))
    painted_area=unary_union(yellow)
    operations=[(p,g) for _,g,p in records]
    corrected=edited_buildings(operations,footprints)
    visible={k:g for k,g in footprints.items() if k not in merged and k not in erased}
    visible.update(corrected)
    for key,poly in list(visible.items()):
        if key not in footprints or not painted_area.intersects(footprints[key]):
            continue
        old=footprints[key]
        marked=old.intersection(painted_area)
        if not 0<marked.area<.5*old.area:
            continue
        # A purple stroke can already contain the yellow hole. Store the full
        # yellow mask inside the old/new extent so the same cut is reproducible.
        void=painted_area.intersection(old.union(poly)).simplify(.35)
        if poly.difference(void).area<.01:
            print(f"경고: {key}의 마지막 면을 유지합니다.")
            continue
        record("yellow",void,override="cut_building",osm_id=key)
        visible[key]=poly.difference(void)
        stats["yellow cuts"]+=1
    retained = footprints.keys()-corrected.keys()-merged.keys()-erased
    retained -= {p["osm_id"] for _,_,p in records if p.get("override")=="cut_building"}
    canonical = json.loads((ROOT/"data/osm-buildings.geojson").read_text(encoding="utf-8-sig"))
    mask = unary_union(list(visible.values())+[
        sheet.projection.local(shape(f["geometry"])) for f in canonical["features"]
        if f["properties"]["osm_id"] in retained]).buffer(.00001,join_style="mitre")
    small_lots=0
    masked_lots=0
    for patch in areas(hsv,"red",sheet,raw=True):
        if patch.area<MIN_AREA:
            small_lots+=1
            continue
        parts=[p for p in polygons(patch.simplify(1).difference(mask)) if p.area>=MIN_AREA]
        if not parts:
            masked_lots+=1
        for p in parts:
            record("red",p)
    print(f"주차장 제외 · 작은 면 {small_lots}개 · 건물 제외 후 유효 면적 부족 {masked_lots}개")
    for area in removed:
        record("yellow",area)
    for target in sorted(erased):
        old, name = buildings[target]
        key = record("yellow",old,override="remove_building",osm_id=target)
        print(f"{key} · 건물 삭제 · {name or '이름 미확인'} ({target})")
    osm=json.loads((WORK/"osm.json").read_text(encoding="utf8"))
    area=box(-sheet.half,-sheet.half,sheet.half,sheet.half).buffer(10)
    refs=reference_roads(osm["elements"],sheet.projection,area,unary_union(removed))
    network=unary_union([r.line for r in refs])
    layers = {colour:roads(hsv,colour,sheet) for colour in ("blue","green")}
    paths=list(connected_roads(layers,network,stats))
    for colour,line,props in clean_additions(list(match_roads(paths,refs,stats)),refs,stats):
        record(colour,line,**props)
        stats[colour+" "+props["road_action"]]+=1
    # Rank each dot against the final, noded street network, including the new roads.
    apply_edits(osm,dict(features=features),sheet.projection)
    network_sections = list(sections(osm["elements"],sheet.projection))
    ways = {w["id"]:w for w in osm["elements"] if road_way(w)}
    selected = set()
    for mark in (p for p in yellow if p.area<MIN_AREA):
        rule = directive("yellow",mark)
        section, overlap = choose_section(mark,network_sections)
        ids = sorted(section.ways) if section else []
        expected = rule.get("osm_id")
        confirmed = not expected or (ids==[int(expected[4:])] and
                    (not rule.get("end_nodes") or set(section.end_nodes)==set(rule["end_nodes"])))
        if not section or not confirmed:
            print(f"경고: 작은 노랑 {mark.area:.1f} m² · 최대 겹침 {overlap:.2f} m {ids} · 지정 {expected or '없음'} · 삭제 생략")
            stats["yellow warnings"]+=1
            continue
        signature=frozenset(section.edges)
        if signature in selected:
            continue
        selected.add(signature)
        tags = dict(override="remove_highway_segment",way_ids=ids)
        if all(ways[k]["tags"].get("service")=="parking_aisle" for k in ids):
            from streets import WIDTH
            tags.update(keep_parking_surface=True,width_m=min(float(ways[k]["tags"].get("width",WIDTH["parking_aisle"])) for k in ids))
        record("yellow",section.line,**tags)
        print(f"작은 노랑 {mark.area:.1f} m² · 최대 겹침 {overlap:.2f} m {ids} · 연결로 {section.line.length:.2f} m 삭제")
    for i,rule in enumerate(rules):
        if i not in matched:
            print(f"경고: 위치 {rule['point']}에 해당하는 {rule['colour']} 표시가 없습니다.")
    with Image.open(base) as original:
        check = original.convert("RGB")
    draw_check(check,sheet,records,buildings)
    for colour,rule in COLOURS.items():
        rows = [(g,p) for c,g,p in records if c==colour and p.get("override") not in ("remove_building","cut_building","remove_highway_segment")]
        linear = "highway" in rule["tags"]
        total = sum(g.length if linear else g.area for g,_ in rows)
        for g,p in rows:
            measure = f"{g.length:.2f} m" if linear else f"{g.area:.2f} m²"
            print(f"{p['id']} · {measure} · {', '.join(sheet.cells(g))}")
        print(f"{rule['label']} {len(rows)}개 · {total:.2f} {'m' if linear else 'm²'}")
    print(f"건물 삭제 {len(erased)}개 · {sum(buildings[k][0].area for k in erased):.2f} m²")
    for colour,label in (("blue","파랑 차도"),("green","초록 보행로")):
        print(f"{label} · 신설 {stats[colour+' add']}개 · OSM 선 승격 {stats[colour+' upgrade']}구간 · "
              f"기존 길 확인 {stats[colour+' confirmed_runs']}구간({stats[colour+' confirmed_m']:.1f} m) · "
              f"짧은 가지·고립선 제외 {stats[colour+' spurs']+stats[colour+' clipped_spurs']}개")
    print(f"보라 건물 · 대체 {stats['purple replace']}개 · 증축 {stats['purple extend']}개 · 신설 {stats['purple new']}개 · "
          f"지붕 {stats['purple roofs']}개 · 지정 생략 {stats['purple ignored']}개 · 내부 덧칠 생략 {stats['purple skipped']}개 · 별동 연결 경고 {stats['purple detached']}개")
    print(f"노랑 · 도로 삭제 면 {len(removed)}개 · 연결로 삭제 {len(selected)}개 · 다른 구간 경고·생략 {stats['yellow warnings']}개 · 중정·빈 공간 {stats['yellow cuts']}개 · 건물 전체 삭제 {len(erased)}개")
    collection = dict(type="FeatureCollection",attribution="Local knowledge on © OpenStreetMap contributors, ODbL 1.0",
                      features=features)
    # Use normally inherited workspace permissions. On Windows a file moved
    # out of TemporaryDirectory can retain that private directory's ACL.
    recovery = WORK/"field-import"
    recovery.mkdir(parents=True,exist_ok=True)
    staged_geo = recovery/(uuid4().hex+".geojson")
    staged_check = recovery/(uuid4().hex+".png")
    staged_geo.write_text(json.dumps(collection,ensure_ascii=False,indent=2),encoding="utf8")
    check.save(staged_check)
    blocked = []
    for src,dest in ((staged_geo,OUTPUT),(staged_check,PAINT/"check.png")):
        try:
            src.replace(dest)
            print(dest)
        except PermissionError:
            fallback=recovery/dest.name
            src.replace(fallback)
            blocked.append(f"{dest} (새 결과: {fallback})")
    if blocked:
        raise ValueError("기존 파일의 쓰기 권한이 없습니다. "+" / ".join(blocked))
    if links:
        stage = recovery/(uuid4().hex+".json")
        stage.write_text(json.dumps(config,ensure_ascii=False,indent=2)+"\n",encoding="utf8")
        stage.replace(DIRECTIVES)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command",choices=("sheet","import"))
    parser.add_argument("--link",action="append",default=[],metavar="paint-b1=way/123")
    args = parser.parse_args()
    try:
        if args.command=="sheet":
            make_sheet()
        else:
            import_painted(args.link)
    except (OSError,ValueError) as exc:
        parser.exit(1,f"{exc}\n")
