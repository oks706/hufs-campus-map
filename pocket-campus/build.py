# Modified from Pocket City by April Zhu; PolyForm Noncommercial 1.0.0
# https://polyformproject.org/licenses/noncommercial/1.0.0/
# Required Notice: Copyright (c) 2026 April Zhu (Pocket City and Pocket Nature: the engines, page, scripts, references and examples;
# Colorfigures and iso-glow, on which the drawing kit is based). https://april-zhu.com/pocketcity
"""Build an offline campus atlas from the local OSM snapshot and project records."""
import argparse
import html
import json
import math
import os
import random
from pathlib import Path
import re
import subprocess
import sys

from shapely.geometry import LineString, Point, Polygon, box, shape
from shapely.ops import polylabel, unary_union
from shapely.geometry.polygon import orient
sys.dont_write_bytecode = True
from streets import prepare_streets
from field_edits import apply_edits, building_removals, covered_ids
from parking import Projection

SITE_URL = "https://oks706.github.io/hufs-campus-map/"
PAGE_TITLE = "한국외대 글로벌캠퍼스 지도 · 비공식"
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
WORK = HERE / "work"
ENV = dict(os.environ, PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1")
DEFAULT_SKILL = Path.home() / ".codex/skills/pocket-city"

# Project field survey: these five OSM ways do not correspond to buildings.
# Filter the build input before prep so they cannot mask roads or affect routing.
EXCLUDED_BUILDINGS = {1436367101, 1436367103, 1436367104, 1436367110, 1436367111}


def read(path):
    return path.read_text(encoding="utf-8-sig")


def load(path):
    return json.loads(read(path))


def dump(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


# Register primary keys identify records, including unnamed buildings. Only join
# individual buildings where SPEC §6 identifies the corresponding register entry.
REGISTER = {
    "baeknyeon": "11161100314257", "eomun": "1116115837",
    "gyoyang": "1116124284", "inmun": "11161100367010",
    "husaeng": "1116115836", "library": "1116129567",
    "changup": "111616951", "gyosu": "1116115835", "saenghwal": "1116110306",
}


def table_rows(spec, header):
    lines = spec.splitlines()
    def cells(line):
        return [part.strip() for part in line.strip().strip("|").split("|")]
    headers = [i for i, line in enumerate(lines) if line.startswith("|") and cells(line) == header]
    if len(headers) != 1:
        raise ValueError(f"SPEC.md: '{header[0]}' 표 헤더를 확인하세요")
    start = headers[0] + 1
    if start >= len(lines) or not all(re.fullmatch(r":?-{3,}:?", c) for c in cells(lines[start])) or len(cells(lines[start])) != len(header):
        raise ValueError(f"SPEC.md: '{header[0]}' 표 구분선 오류")
    for line in lines[start + 1:]:
        if not line.strip().startswith("|"):
            break
        row = cells(line)
        if len(row) != len(header):
            raise ValueError(f"SPEC.md: 표 열 수 불일치: {line}")
        yield row


def catalog():
    # Execute the canonical JS literal with Node, without parsing JS as JSON.
    script = "global.window={};require(process.argv[1]);process.stdout.write(JSON.stringify(window.CAMPUS))"
    data = json.loads(subprocess.check_output(
        ["node", "-e", script, str(ROOT / "prototype/campus-data.js")], cwd=ROOT))
    spec = read(ROOT / "SPEC.md")
    by_name = {b["name"]: b for b in data["buildings"]}
    registers = load(ROOT / "data/building-register.json")
    records = {r["mgmBldrgstPk"]: r for r in registers["buildings"]}
    for b in data["buildings"]:
        b["facilities"] = {}
        rec = records.get(REGISTER.get(b["id"]))
        if rec:
            b["register"] = rec["mgmBldrgstPk"]
            b["height"] = float(rec["heit"]) or None
            for f in rec["floors"]:
                if f["flrGbCdNm"] not in ("지상", "지하"):
                    continue
                num = int(f["flrNo"]) * (-1 if f["flrGbCdNm"] == "지하" else 1)
                use = f["etcPurps"] or f["mainPurpsCdNm"]
                if use and num:
                    uses = b["facilities"].setdefault(str(num), [])
                    if use not in uses:
                        uses.append(use)
    # Carry the project's researched facility summaries and entrance notes forward.
    matched = set()
    for row in table_rows(spec, ["번호","건물","영문","지상","지하","식당과 주요 시설","OSM id","층수 근거"]):
        name = row[1].split("(")[0].strip()
        b = by_name.get(name)
        if not b or name in matched or set(re.findall(r"way/\d+", row[6])) != set(b["osm"]):
            raise ValueError(f"SPEC.md: 건물 또는 OSM ID 매칭 실패: {row[1]} / {row[6]}")
        matched.add(name)
        b.update(summary=row[5], groundText=row[3], belowText=row[4])
        if b["id"] in ("haksaeng", "library"):
            for first, last, use in re.findall(r"(\d+)(?:~(\d+))?층 ([^,]*?(?:, (?!\d)[^,]*)*)(?=, \d|$)", row[5]):
                for level in range(int(first), int(last or first)+1):
                    uses = b["facilities"].setdefault(str(level), [])
                    if use not in uses:
                        uses.append(use)
    # SPEC lists 세향관 in prose after the building table.
    missing = set(by_name) - matched - {"세향관"}
    if missing:
        raise ValueError(f"SPEC.md: 건물 표 누락: {sorted(missing)}")
    restaurants = {r["name"]: r for r in data["restaurants"]}
    linked = set()
    meal_rows = list(table_rows(spec, ["식당","건물","층","입구","평일","주말","방학","비고"]))
    if len(meal_rows) < 9:
        raise ValueError(f"SPEC.md: 식당 표 {len(meal_rows)}행, 미확인 항목을 포함해 최소 9행 필요")
    for name, where, floor, entry, *_ in meal_rows:
        name = name.split("(")[0].strip()
        b = by_name.get(re.sub(r" [A-Z]동\([^()]+\)$", "", where))
        if not b:
            raise ValueError(f"SPEC.md: {name}의 건물 매칭 실패: {where}")
        if name not in restaurants and floor == "미확인":
            continue
        r = restaurants.get(name)
        if not r or r["building"] != b["id"] or str(r["floor"]) != floor or name in linked or not entry:
            raise ValueError(f"SPEC.md: 식당 매칭 실패: {name} / {where} / {floor}층")
        linked.add(name)
        r["entrance"] = entry if entry != "현장 확인" else "가까운 입구 미확인"
    if len(linked) < 8 or linked != set(restaurants):
        raise ValueError(f"SPEC.md: 식당 {len(linked)}곳, 누락 {sorted(set(restaurants)-linked)}")
    for b in data["buildings"]:
        b.setdefault("summary", b.get("note", ""))
        b.setdefault("groundText", "미확인" if b.get("estimated") else str(b["floors"]))
        b.setdefault("belowText", "미확인")
    # SPEC §6 cafe list uses “name: building N층, hours” and an indented
    # location list for the convenience-store chain with common hours.
    section = re.search(r"(?m)^카페와 편의점:\s*\n([\s\S]*?)\n메뉴는", spec)
    if not section:
        raise ValueError("SPEC.md: 카페와 편의점 목록을 확인하세요")
    section = section.group(1)
    chain = None
    services = {"cafe": set(), "store": set()}
    for line in section.splitlines():
        if not line.strip():
            continue
        match = re.fullmatch(r"- (.+?): (\S+) (\d+)층, (.+)", line)
        if match:
            name, building, floor, hours = match.groups()
            kind, chain = "cafe", None
        elif match := re.fullmatch(r"- (.+?편의점): (.+)", line):
            chain, hours = match.groups()
            continue
        elif chain and (match := re.fullmatch(r"  - (\S+) (\d+)층", line)):
            building, floor = match.groups()
            kind, name = "store", chain
        else:
            raise ValueError(f"SPEC.md: 카페·편의점 행 형식 오류: {line}")
        key = (name, building, floor)
        if building not in by_name or key in services[kind]:
            raise ValueError(f"SPEC.md: 중복 또는 건물 매칭 실패: {key}")
        services[kind].add(key)
        by_name[building].setdefault("services", []).append(dict(kind=kind,name=name,floor=int(floor),hours=hours))
    for kind, minimum in [("cafe",4), ("store",5)]:
        if len(services[kind]) < minimum:
            raise ValueError(f"SPEC.md: {kind} 지점 {len(services[kind])}개, 최소 {minimum}개 필요")
    return data


def partitions(b, name, height, bounds=None):
    # Illustrative masses partition the OSM exterior in local metres. A cut
    # between two parts has precisely the same endpoints on both of them.
    poly = Polygon(b["ring"])
    x0, y0, x1, y1 = bounds or poly.bounds
    if name == "eomun":
        bands = [(0, .37, .92, "wing"), (.37, .62, 1, "glazing"), (.62, 1, .92, "wing")]
    else:
        bands = [(0, .22, 1, "zinc"), (.22, .82, 1, "louvres"), (.82, 1, 1, "zinc")]
    zones = [(poly.intersection(box(x0+(x1-x0)*lo, y0-1, x0+(x1-x0)*hi, y1+1)), share, style)
             for lo, hi, share, style in bands]
    if name == "baeknyeon":
        tower = poly.intersection(box(x0+(x1-x0)*.59, y0+(y1-y0)*.64, x1+1, y1+1))
        zones = [(poly.difference(tower), .37, "colonnade"), (tower, 1, "tower")]
    parts = []
    for clipped, share, style in zones:
        for p in getattr(clipped, "geoms", [clipped]):
            if p.area > .01:
                ring = [[round(x, 3), round(y, 3)] for x, y in list(p.exterior.coords)[:-1]]
                parts.append(dict(ring=ring, h=round(height*share, 2), style=style))
    return parts


def run_skill(skill, tool, *args):
    subprocess.run([sys.executable, "-B", str(skill/"scripts"/tool), *map(str, args)],
                   cwd=HERE, env=ENV, check=True)


CAMPUS_CENTER = Projection(127.268095,37.336622)


def ground_from_osm(skill, destination, overrides=None, hidden=()):
    """Project the raw snapshot into planar metre geometry, without a renderer."""
    destination.mkdir(parents=True, exist_ok=True)
    osm = load(WORK/"osm.json")
    excluded = EXCLUDED_BUILDINGS | {int(key.removeprefix("way/")) for key in hidden}
    osm["elements"] = [e for e in osm["elements"] if not (e["type"] == "way" and e["id"] in excluded)]
    edits = apply_edits(osm,overrides,CAMPUS_CENTER) if overrides else {}
    survey = destination/"survey-osm.json"
    plot = destination/"plot.json"
    scene_file = destination/"scene.json"
    dump(survey, osm)
    run_skill(skill, "plot.py", "--osm", survey, "--lat", CAMPUS_CENTER.lat, "--lon", CAMPUS_CENTER.lon,
        "--size", "1450", "--rotate", "north", "--slide", "0", "--keep", "백년관;어문학관;인문경상관",
        "--out", plot)
    run_skill(skill, "prep.py", "--osm", survey, "--plot", plot, "--drive", "right", "--out", scene_file)
    return osm, load(scene_file), edits


def prepare(skill, data, override_file):
    overrides = load(override_file) if override_file.exists() else None
    features = overrides["features"] if overrides else []
    canonical = load(ROOT/"data/osm-buildings.geojson")["features"]
    # Older purple records stored only the primary way. Recover their secondary
    # matches from the existing survey without modifying the saved GeoJSON.
    legacy = [f for f in features if f["properties"].get("building") and f["properties"].get("osm_id")
              and "also_replaces" not in f["properties"]]
    if legacy:
        old = {f["properties"]["osm_id"]: CAMPUS_CENTER.local(shape(f["geometry"]))
               for f in canonical if int(f["properties"]["osm_id"][4:]) not in EXCLUDED_BUILDINGS}
        for f in legacy:
            p = f["properties"]
            p["also_replaces"] = sorted(covered_ids(CAMPUS_CENTER.local(shape(f["geometry"])),old)-{p["osm_id"]})
    props = [f["properties"] for f in features]
    merged, erased = building_removals(props,data["buildings"],
                                      {p["osm_id"] for p in props if p.get("override")=="remove_building"})
    hidden = merged.keys() | erased
    osm, scene, edits = ground_from_osm(skill, WORK, overrides, hidden)
    city = load(HERE/"style.json")
    buildings = {b["id"]: b for b in scene["buildings"]}
    owners = {"w"+w.split("/")[1]: b for b in data["buildings"] for w in b["osm"]}
    meta = scene["meta"]
    data["half"] = meta["half"]
    kx = 111320 * math.cos(math.radians(meta["lat"]))
    data["shapes"] = []
    city["buildings"] = {}
    sources = {}
    for f in canonical:
        key = "w"+f["properties"]["osm_id"].split("/")[1]
        if int(key[1:]) in EXCLUDED_BUILDINGS or f["properties"]["osm_id"] in hidden:
            continue
        source = shape(f["geometry"])
        ring = [[round((x-meta["lon"])*kx, 2), round((y-meta["lat"])*110574, 2)]
                for x, y in list(source.exterior.coords)[:-1]]
        sources[key] = Polygon(ring)
    # Put corrected anchors first when a campus identity owns several OSM ways.
    keys = [*edits,*(k for k in sources if k not in edits)]
    for key in keys:
        correction = edits.get(key)
        if correction:
            target,poly,whole = correction
            poly = orient(poly,sign=1)
            ring = [[round(x,3),round(y,3)] for x,y in list(poly.exterior.coords)[:-1]]
            center = polylabel(whole,tolerance=.25)
            owner_key = "w"+target[4:] if target.startswith("way/") else target
        else:
            poly = sources[key]
            ring = [list(p) for p in list(poly.exterior.coords)[:-1]]
            center = poly.representative_point()
            owner_key = key
        if correction and key not in buildings:
            # prep omits pieces under 3 m². Retain a painted wing or a small
            # courtyard fragment in the scene as well as the selection outline.
            bounds = poly.minimum_rotated_rectangle
            vertices = list(bounds.exterior.coords)
            a,b = max(zip(vertices,vertices[1:]),key=lambda pair:math.dist(*pair))
            length = math.dist(a,b)
            obb = dict(c=list(bounds.centroid.coords[0]),ax=[(b[i]-a[i])/length for i in (0,1)],
                       L=length,W=bounds.area/length,fill=poly.area/bounds.area)
            item = dict(id=key,kind="building",type="yes",min=0,obb=obb)
            scene["buildings"].append(item)
            buildings[key] = item
        actual = buildings[key]
        if not correction and max(abs(n) for pt in ring for n in pt) >= meta["half"]:
            raise ValueError(f"{key} touches plot edge")
        if not correction and poly.hausdorff_distance(Polygon(actual["ring"])) > 1:
            raise ValueError(f"OSM snapshots disagree on {key}; review before publishing")
        actual["ring"] = ring
        b = owners.get(owner_key)
        if correction and owner_key.startswith("paint-b") and b is None:
            b = dict(id=owner_key,name="이름 미확인 건물",unknown=True,facilities={},
                     osm=["연결 없음 · 현장 보정 "+owner_key])
            owners[owner_key] = b
            data["buildings"].append(b)
        height = ((b.get("height") or b["floors"]*3.6) if b and not b.get("unknown") else 9)
        style = {"height": height}
        if correction:
            style.update(roof="flat",rooftop="none")
        parts = [dict(ring=actual["ring"], h=height)]
        if b and b["id"] in ("baeknyeon", "eomun", "inmun"):
            parts = partitions(actual, b["id"], height, whole.bounds if correction and whole.covers(poly.representative_point()) else None)
            style.update(parts=parts, landmark=b["id"])
        city["buildings"][key] = style
        data["shapes"].append(dict(key=key, owner=b["id"] if b else owner_key,
                                   center=list(center.coords[0]), parts=parts))
    missing = {k for k in owners if k.startswith("w")} - {s["key"] for s in data["shapes"]} - {"w"+k[4:] for k in hidden}
    if missing:
        raise ValueError(f"캠퍼스 건물에 대응하는 GeoJSON 외곽선 누락: {sorted(missing)}")
    # A cross-campus merge still lets a directory entry focus the surviving
    # footprint. Only the primary campus identity owns the visible geometry.
    for b in data["buildings"]:
        if b["osm"] and all(k in hidden for k in b["osm"]):
            primary = next(merged[k] for k in b["osm"] if k in merged)
            primary_key = "w"+primary[4:]
            b["outlineOwner"] = owners[primary_key]["id"] if primary_key in owners else primary_key
    # Keep only a sample of illustrative scenery. Remove unverified boats
    # from the campus ponds, and prevent trees/people inside buildings.
    masks = [Polygon(b["ring"]).buffer(1) for b in buildings.values()]
    wet = [Polygon(rs[0], rs[1:]) for rs in scene["water"]]
    # prep fills the first large woodland to its 1,100-tree cap. Spread a
    # smaller, seeded sample over all mapped woodland and park polygons.
    cover = unary_union([Polygon(l["r"][0], l["r"][1:]) for l in scene["lawns"]
                         if l["kind"] in ("park", "wood", "forest")])
    streets = prepare_streets(scene, osm["elements"], masks, wet, overrides, osm.get("parking_pavement", []))
    if overrides and overrides["features"]:
        road_note = next(note for note in city["notes"] if note["title"] == "도로와 주차장")
        road_note["text"] = ("도로와 주차장은 OpenStreetMap을 바탕으로 그렸고, 현장 보정은 작성자가 직접 칠했습니다. "
                             "보도·연석, 통로 양옆의 추정 포장, 주차칸 배치와 차량은 일러스트입니다. "
                             "P는 주차장, P↓는 지하 주차장 위치입니다.")
        city["notes"].append(dict(title="현장 보정",text="도로·주차장·건물에 반영한 보정 좌표는 작성자의 현장 지식에서 왔습니다. "
                                  "이름 미확인 새 건물의 높이와 외관은 일러스트입니다. 지도와 보정 데이터에는 ODbL 1.0이 적용됩니다.",
                                  links=[dict(label="ODbL 1.0",url="https://opendatacommons.org/licenses/odbl/1-0/")]))
    roofs = []
    for f in features:
        props = f["properties"]
        if props.get("building")!="roof":
            continue
        footprint = CAMPUS_CENTER.local(shape(f["geometry"]))
        ring = list(orient(footprint, sign=1).exterior.coords)[:-1]
        # Put the columns inside the surveyed outline, near its principal corners.
        center = footprint.representative_point()
        supports = []
        for x,y in list(footprint.minimum_rotated_rectangle.exterior.coords)[:-1]:
            ray = LineString([center.coords[0],(x,y)])
            inside = ray.intersection(footprint)
            if inside.geom_type=="MultiLineString":
                inside = next(part for part in inside.geoms if part.distance(center)<.001)
            supports.append(list(inside.interpolate(.82,normalized=True).coords[0]))
        roofs.append(dict(style=props["roof_style"],name=props["note"],h=props["height"],
                          ring=[[round(x,3), round(y,3)] for x,y in ring], supports=supports,
                          rim=list(footprint.simplify(.65).exterior.coords)[:-1]))
        masks.append(footprint)
    if roofs:
        scene["campusRoofs"] = roofs
        note = next(n for n in city["notes"] if n["title"]=="현장 보정")
        note["text"] += " 무대와 정류장의 지붕 외곽은 작성자가 칠했습니다. 무대 지붕 약 5.5 m와 정류장 지붕 약 4 m의 높이, 기둥과 표지는 일러스트입니다."
    cover = cover.difference(unary_union([p.buffer(5) for p in [*masks,*wet,streets]])).buffer(-3)
    rng = random.Random(81)
    scene["trees"] = []
    for y in range(-700, 701, 75):
        for x in range(-700, 701, 75):
            cx, cy = x+rng.uniform(-22,22), y+rng.uniform(-22,22)
            for _ in range(rng.randint(1,3)):
                px, py = round(cx+rng.uniform(-13,13),2), round(cy+rng.uniform(-13,13),2)
                if cover.contains(Point(px,py)):
                    scene["trees"].append([px,py,scene["species"].index("Woodland"),""])
    scene["routes"] = [r for r in scene["routes"][::6] if not any(
        p.intersects(LineString(r["p"])) for p in masks + wet)]
    scene["boats"] = []
    dump(WORK/"scene.json", scene)
    dump(WORK/"city.json", city)
    run_skill(skill, "build.py", "--scene", "work/scene.json", "--city", "work/city.json",
        "--landmarks", "landmarks.js", "--out", "work/skill.html")
    return city


def build(skill, override_file=ROOT/"data/campus-overrides.geojson"):
    WORK.mkdir(exist_ok=True)
    data = catalog()
    city = prepare(skill, data, override_file)
    raw = read(WORK/"skill.html")
    blocks = re.findall(r'<script type="text/plain" id="(\w+)">\n(.*?)\n</script>', raw, re.S)
    if len(blocks) != 8:
        raise ValueError("Incompatible Pocket City script layout")
    scripts = []
    for key, body in blocks:
        if key in ("city","foliage"):
            body = read(HERE/(key+".js"))
        if key == "city":
            body += "\n" + read(HERE/"streets.js")
        scripts.append(f'<script type="text/plain" id="{key}">\n{body}\n</script>')
    notice = re.search(r"Required Notice:.*?\n\n", read(HERE/"LICENSE"), re.S).group().strip()
    page = read(HERE/"shell.html").replace("{{CSS}}", read(HERE/"campus.css"))
    page = page.replace("{{MAP_URL}}", html.escape(SITE_URL.rstrip("/") + "/pocket-campus/"))
    page = page.replace("{{PAGE_TITLE}}", html.escape(PAGE_TITLE))
    page = page.replace("{{NOTICE}}", html.escape(notice)).replace("{{ENGINE}}", "\n".join(scripts))
    for key, value in (("CAMPUS", data), ("STYLE", {k: v for k, v in city.items() if k != "buildings"})):
        page = page.replace("{{"+key+"}}", json.dumps(value, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/"))
    page = page.replace("{{MAP}}", read(HERE/"map.js")).replace("{{UI}}", read(HERE/"campus.js"))
    tmp = WORK/"index.new.html"
    tmp.write_bytes(page.encode("utf8"))
    tmp.replace(HERE/"index.html")
    print(f"index.html · {(HERE/'index.html').stat().st_size:,} bytes · {len(data['shapes'])} outlines")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skill", type=Path, default=DEFAULT_SKILL)
    parser.add_argument("--overrides",type=Path,help="검증할 보정 GeoJSON 경로")
    args=parser.parse_args()
    if args.overrides and not args.overrides.is_file():
        parser.error("보정 GeoJSON 파일을 찾을 수 없습니다.")
    build(args.skill.resolve(),args.overrides or ROOT/"data/campus-overrides.geojson")

