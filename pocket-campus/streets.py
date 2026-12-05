# Modified from Pocket City by April Zhu; PolyForm Noncommercial 1.0.0
# https://polyformproject.org/licenses/noncommercial/1.0.0/
# Required Notice: Copyright (c) 2026 April Zhu (Pocket City and Pocket Nature: the engines, page, scripts, references and examples;
# Colorfigures and iso-glow, on which the drawing kit is based). https://april-zhu.com/pocketcity
"""Build the campus street illustration in local metres from OSM way geometry."""
import math
from collections import Counter, defaultdict
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union
from shapely.prepared import prep
from parking import Projection, add_lot_bays, parking_areas


# Widths in metres are illustration defaults where OSM has no width.
WIDTH = {"tertiary": 9, "residential": 6.5, "service": 5, "alley": 3.4,
         "parking_aisle": 5.8, "track": 3.4, "footway": 2.4, "path": 1.8}
SIDEWALK = {"tertiary": 1.9, "residential": 1.4}


def rings(geometry):
    result = []
    for poly in getattr(geometry, "geoms", [geometry]):
        if poly.geom_type != "Polygon" or poly.is_empty or poly.area < .05:
            continue
        simplified = poly.simplify(.09, preserve_topology=True)
        result.append([[[round(x, 2), round(y, 2)] for x, y in list(r.coords)[:-1]]
                       for r in [simplified.exterior, *simplified.interiors]])
    return result


def prepare_streets(scene, elements, buildings, water, overrides=None, pavement=()):
    meta = scene["meta"]
    half = meta["half"]
    plot = box(-half, -half, half, half)
    kx = 111320 * math.cos(math.radians(meta["lat"]))
    def xy(p):
        return ((p["lon"]-meta["lon"])*kx, (p["lat"]-meta["lat"])*110574)

    surfaces, aisles, sidewalks, mainlines, signs = defaultdict(list), [], [], [], []
    junctions, node_coords = Counter(), {}
    counts, bridges = Counter(), defaultdict(list)
    for way in elements:
        tags = way.get("tags", {})
        if way["type"] == "node" and tags.get("amenity") == "parking":
            x,y = xy(way)
            if max(abs(x), abs(y)) < half:
                signs.append([round(x,2), round(y,2), tags.get("parking") == "underground"])
        if way["type"] != "way" or tags.get("highway") not in WIDTH:
            continue
        kind = tags["highway"]
        if kind == "service" and tags.get("service") in ("parking_aisle", "alley"):
            kind = tags["service"]
        line = LineString([xy(p) for p in way["geometry"]])
        width = float(tags.get("width", WIDTH[kind]))
        road = line.buffer(width/2, quad_segs=3)
        if not road.intersects(plot) or tags.get("tunnel") == "yes" or int(tags.get("layer", 0)) < 0:
            continue
        counts[kind] += 1
        if kind in ("tertiary","residential","service","parking_aisle","alley"):
            for i,(node,coord) in enumerate(zip(way["nodes"],line.coords)):
                junctions[node] += 1 if i in (0,len(way["nodes"])-1) else 2
                node_coords[node] = coord
        surface = tags.get("surface",kind) if kind in ("path","track","footway") else kind
        surfaces[surface].append(road)
        if tags.get("bridge") == "yes":
            bridges[surface].append(road)
        if kind in SIDEWALK and tags.get("sidewalk") not in ("no","none","separate"):
            sidewalks.append(line.buffer(width/2+SIDEWALK[kind], quad_segs=3))
        if kind == "parking_aisle":
            aisles.append((way["id"], line, width))
        if kind == "tertiary" and tags.get("junction") != "roundabout":
            mainlines.append(line)

    solid = unary_union(buildings+water)
    available = plot.difference(solid)
    crossings = unary_union([Point(node_coords[n]).buffer(4.5) for n,degree in junctions.items() if degree >= 3])
    center_ink = unary_union(mainlines).intersection(available).difference(crossings)
    centers = [[[round(x,2),round(y,2)] for x,y in seg.coords] for seg in
               getattr(center_ink, "geoms", [center_ink]) if seg.geom_type == "LineString" and seg.length > 2]
    surfaces = {k: unary_union(items).intersection(available) for k,items in surfaces.items()}
    for k, decks in bridges.items():
        deck = unary_union(decks).intersection(plot).difference(unary_union(buildings))
        surfaces[k] = surfaces[k].union(deck)
    sidewalk = unary_union(sidewalks).intersection(available)
    motor = unary_union([surfaces[k] for k in ("tertiary","residential","service","alley","parking_aisle") if k in surfaces])
    pitches = [Polygon(l["r"][0], l["r"][1:]) for l in scene["lawns"] if l["kind"]=="pitch"]
    forbidden = prep(unary_union([solid, sidewalk, *pitches, *surfaces.values()]))
    bays, stripes, cars = [], [], []
    for way_id,line,width in aisles:
        for a,b in zip(line.coords, list(line.coords)[1:]):
            dx,dy = b[0]-a[0], b[1]-a[1]
            length = math.hypot(dx,dy)
            slots = int((length-5)/2.65)
            if slots < 1:
                continue
            ux,uy = dx/length, dy/length
            for side in (-1,1):
                def point(s,t):
                    return [round(a[0]+ux*s-side*uy*t,2), round(a[1]+uy*s+side*ux*t,2)]
                for i in range(slots):
                    s = (length-slots*2.65)/2+i*2.65
                    t = width/2
                    corners = [point(s,t),point(s+2.65,t),point(s+2.65,t+5),point(s,t+5)]
                    bay = Polygon(corners)
                    interior = bay.buffer(-.08)
                    if not plot.covers(bay) or forbidden.intersects(interior) or any(old.intersects(interior) for old in bays):
                        continue
                    bays.append(bay)
                    stripes.append([corners[0],corners[3],corners[2],corners[1]])
                    if (way_id+i*7+side) % 11 < 3:
                        cars.append([*point(s+1.325,t+2.55),round(-side*uy,4),round(side*ux,4),(way_id+i)%4])
    parking = unary_union(bays)
    osm_lots, local_lots = parking_areas(elements, Projection(meta["lon"],meta["lat"]), overrides, available)
    if not osm_lots.is_empty or not local_lots.is_empty:
        # Pitch tags constrain guessed aisle-side bays above. A supplied lot
        # has its own footprint, so an underlying lawn or pitch cannot erase it.
        lots = unary_union([osm_lots,local_lots]).difference(unary_union([sidewalk,*surfaces.values()]))
        add_lot_bays(lots.difference(parking), stripes, cars)
        parking = parking.union(lots)
    if pavement:
        infill = unary_union([LineString(coords).buffer(width/2, quad_segs=3) for width,coords in pavement])
        parking = parking.union(infill.intersection(available).difference(motor))
    surfaces["parking"] = parking
    surfaces["curb"] = unary_union([motor,parking]).buffer(.32, quad_segs=2).intersection(available)
    surfaces["sidewalk"] = sidewalk.difference(surfaces["curb"])
    scene["streets"] = {"surfaces": {k:rings(v) for k,v in surfaces.items()},
                        "centers": centers, "stripes": stripes, "cars": cars, "signs": signs}
    if not local_lots.is_empty:
        scene["streets"]["localParking"] = True
    print("Street ways inside plot:", dict(counts), "illustrative bays:", len(stripes), "cars:", len(cars))
    return unary_union(list(surfaces.values()))
