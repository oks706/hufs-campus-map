"""Apply surveyed geometry to the in-memory build snapshot in local metres."""
import math
from collections import defaultdict
from itertools import count

from shapely.geometry import LineString, Point, Polygon, shape
from shapely.ops import split, substring, unary_union

from parking import polygons


def covered_ids(area, footprints):
    """The denominator is each original way's area, not the brush area."""
    return {key for key,footprint in footprints.items()
            if area.intersection(footprint).area >= footprint.area * .5}


def edited_buildings(edits, originals):
    """Compose all brush strokes for an identity before cutting its courtyards."""
    groups = defaultdict(list)
    for p,g in edits:
        if (p.get("building") and p["building"]!="roof") or p.get("override")=="cut_building":
            groups[p.get("osm_id") or p["id"]].append((p,g))
    result = {}
    for key,items in groups.items():
        strokes = [g for p,g in items if p.get("building")]
        replace = any(p.get("building") and p.get("building_action")!="extend" for p,_ in items)
        if not replace:
            strokes.append(originals[key])
        total = unary_union(strokes)
        cuts = [g for p,g in items if p.get("override")=="cut_building"]
        result[key] = total.difference(unary_union(cuts)) if cuts else total
    return result


def building_removals(properties, campus, yellow_ids):
    """Resolve original ways once, before generating scene geometry or parking masks."""
    purple = [p for p in properties if p.get("building") and p.get("osm_id")]
    primary = {p["osm_id"] for p in purple}
    campus_names = {key:b["name"] for b in campus for key in b["osm"]}
    merged = {}
    for p in purple:
        others = p.get("also_replaces", [])
        names = {campus_names[k] for k in [p["osm_id"],*others] if k in campus_names}
        if len(names)>1:
            print(f"경고: {p['id']}에 서로 다른 캠퍼스 건물이 포함됩니다 · {', '.join(sorted(names))}")
        for key in others:
            if key not in primary:
                merged.setdefault(key, p["osm_id"])
    erased = set(yellow_ids) - primary - merged.keys()
    for b in campus:
        ways = set(b["osm"])
        attempted = ways & erased
        if attempted and not ways.difference(merged, erased):
            erased.difference_update(attempted)
            print(f"경고: {b['name']}의 마지막 외곽선을 보호합니다. 노랑 삭제 생략 · {', '.join(sorted(attempted))}")
    return merged, erased


def lines(geom):
    if geom.is_empty:
        return
    if geom.geom_type=="LineString":
        yield geom
    elif hasattr(geom,"geoms"):
        for part in geom.geoms:
            yield from lines(part)


def road_way(way):
    t = way.get("tags",{})
    return (way["type"]=="way" and t.get("highway") and len(way.get("geometry",[]))>=2
            and t.get("area")!="yes" and t.get("tunnel") not in ("yes","building_passage")
            and not t.get("layer","0").startswith("-"))


def local_line(way, projection):
    return projection.local(LineString([(p["lon"],p["lat"]) for p in way["geometry"]]))


def simple_shells(poly):
    """The town renderer accepts simple rings. Split real courtyards into filled pieces."""
    if not poly.interiors:
        yield poly
        return
    x0,_,x1,_ = poly.bounds
    y = Polygon(poly.interiors[0]).representative_point().y
    for piece in split(poly,LineString([(x0-1,y),(x1+1,y)])).geoms:
        yield from simple_shells(piece)


def apply_edits(osm, overrides, projection):
    """Return keyed rendering metadata. Survey source files are never written."""
    features = overrides.get("features",[])
    edited = [(f["properties"],projection.local(shape(f["geometry"]))) for f in features
              if any(k in f["properties"] for k in ("highway","override","building"))]
    if not edited:
        return {}
    elements = osm["elements"]
    ways = {e["id"]:e for e in elements if e["type"]=="way"}
    next_way = count(min(0,*ways)-1,-1)
    next_node = count(-1,-1)
    nodes = {}
    def encode(coords):
        geo = [dict(lon=x,lat=y) for x,y in projection.geographic(LineString(coords)).coords]
        ids = []
        for p in geo:
            key = (round(p["lon"],9),round(p["lat"],9))
            if key not in nodes:
                nodes[key] = next(next_node)
            ids.append(nodes[key])
        return dict(nodes=ids,geometry=geo)
    for way in ways.values():
        for p,n in zip(way.get("geometry",[]),way.get("nodes",[])):
            nodes[round(p["lon"],9),round(p["lat"],9)] = n

    originals = {f"way/{w['id']}": Polygon(local_line(w,projection).coords)
                 for w in ways.values() if w.get("tags",{}).get("building") and len(w.get("geometry",[]))>=4}
    footprints = {}
    for target,merged in edited_buildings(edited, originals).items():
        existing = target.startswith("way/")
        original = ways[int(target[4:])] if existing else {"type":"way","tags":{"building":"yes"}}
        if existing:
            elements.remove(original)
        pieces = sorted((q for p in polygons(merged) for q in simple_shells(p)),key=lambda p:-p.area)
        for i,p in enumerate(pieces):
            identifier = original["id"] if existing and i==0 else next(next_way)
            elements.append({**original,"id":identifier,**encode(p.exterior.coords)})
            footprints["w"+str(identifier)] = (target,p,max(polygons(merged),key=lambda a:a.area))

    from paint_roads import merge_ranges
    additions = [(p,g) for p,g in edited if g.geom_type=="LineString" and "highway" in p and p.get("road_action")!="upgrade"]
    upgrades = defaultdict(list)
    for props,geom in edited:
        if props.get("road_action")=="upgrade":
            upgrades[int(props["osm_id"][4:])].append((props["start_m"],props["end_m"]))
    erased = unary_union([g for p,g in edited if p.get("override")=="remove_highway"])
    from road_segments import remove_sections
    if not additions and not upgrades and erased.is_empty:
        remove_sections(osm, edited, erased, projection)
        return footprints
    # Older files contain unclassified painted strokes. Apply the same OSM-first
    # policy in memory when rebuilding those files.
    legacy = [(p,g) for p,g in additions if not p.get("road_action")]
    if legacy:
        from paint_roads import reference_roads, match_roads
        from collections import Counter
        area = unary_union([g for _,g in legacy]).envelope.buffer(20)
        refs = reference_roads(elements,projection,area,erased)
        additions = [(p,g) for p,g in additions if p.get("road_action")]
        paths = [("blue" if p["highway"]=="service" else "green",g) for p,g in legacy]
        for colour,line,p in match_roads(paths,refs,Counter()):
            if p["road_action"]=="upgrade":
                upgrades[int(p["osm_id"][4:])].append((p["start_m"],p["end_m"]))
            else:
                additions.append((dict(highway="service" if colour=="blue" else "footway",source="local_knowledge"),line))
    new_network = unary_union([g for _,g in additions])
    records = []
    for way in list(elements):
        if not road_way(way):
            continue
        line = local_line(way,projection)
        ranges = merge_ranges(upgrades.get(way["id"],[]))
        if not ranges and not line.intersects(erased) and (not additions or line.distance(new_network)>.001):
            continue
        elements.remove(way)
        spans = []
        start=0
        for a,b in ranges:
            spans.extend([(start,a,False),(a,b,True)])
            start=b
        spans.append((start,line.length,False))
        used_id=False
        for a,b,upgrade in spans:
            if b-a<.001:
                continue
            piece=line if a==0 and b==line.length else substring(line,a,b)
            tags=way["tags"]
            if upgrade:
                tags={**tags,"highway":"service","source":"local_knowledge"}
                # A footway width describes its former use, not the new carriageway.
                tags.pop("width",None)
            for part in lines(piece.difference(erased) if piece.intersects(erased) else piece):
                records.append(({**way,"tags":tags,"id":next(next_way) if used_id else way["id"]},part))
                used_id=True
    first_new = len(records)
    for props,line in additions:
        tags = {k:props[k] for k in ("highway","source")}
        records.append((dict(type="way",id=next(next_way),tags=tags),line))
    # Node cross streets and snapped T junctions at the same coordinate.
    cuts = defaultdict(list)
    for i in range(first_new,len(records)):
        for j in range(i):
            other = records[j][0]["tags"]
            if other.get("bridge")=="yes" or other.get("layer","0")!="0":
                continue
            line,peer = records[i][1],records[j][1]
            hit = line.intersection(peer)
            points = [p for p in getattr(hit,"geoms",[hit]) if p.geom_type=="Point" and not p.is_empty]
            # Coordinates from a projection round trip may miss a T by nanometres.
            for l,r in [(line,peer),(peer,line)]:
                for coord in (l.coords[0],l.coords[-1]):
                    point = Point(coord)
                    if point.distance(r)<.001:
                        points.append(point)
            for p in points:
                cuts[i].append(line.project(p))
                cuts[j].append(peer.project(p))
    for i,(way,line) in enumerate(records):
        coordinates=list(line.coords)
        if cuts[i]:
            pos=[0]
            for a,b in zip(coordinates,coordinates[1:]):
                pos.append(pos[-1]+math.dist(a,b))
            distances=sorted(set(pos+cuts[i]))
            coordinates=[line.interpolate(x).coords[0] for k,x in enumerate(distances)
                         if not k or x-distances[k-1]>.00001]
        if len(coordinates)>=2:
            elements.append({**way,**encode(coordinates)})
    remove_sections(osm, edited, erased, projection)
    return footprints

