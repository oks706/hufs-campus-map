"""Separate field-drawn additions from confirmations and upgrades of OSM centrelines."""
from collections import Counter, defaultdict
from dataclasses import dataclass
from itertools import groupby
import math

from shapely.geometry import LineString, Point
from shapely.ops import nearest_points, substring, unary_union
from shapely.strtree import STRtree

from field_edits import lines, local_line, road_way
from streets import WIDTH


WALK = {"footway","path","pedestrian","steps","track","bridleway","cycleway","corridor"}


@dataclass
class ReferenceRoad:
    osm_id: str
    line: LineString
    original: LineString
    distance: float
    walk: bool


def reference_roads(elements, projection, area, erased):
    refs = []
    for w in elements:
        if not road_way(w):
            continue
        tags = w["tags"]
        original = local_line(w,projection)
        if not original.intersects(area):
            continue
        kind = tags["highway"]
        style = tags.get("service",kind) if kind=="service" else kind
        width = float(tags.get("width",WIDTH.get(style,WIDTH.get(kind,2.4 if kind in WALK else 5))))
        for part in lines(original.difference(erased) if original.intersects(erased) else original):
            refs.append(ReferenceRoad("way/"+str(w["id"]),part,original,max(4,width/2+2),kind in WALK))
    return refs


def merge_ranges(intervals):
    merged = []
    for a,b in sorted(intervals):
        if merged and a<=merged[-1][1]+.01:
            merged[-1][1]=max(b,merged[-1][1])
        elif b-a>.001:
            merged.append([a,b])
    return merged


def match_roads(paths, refs, stats):
    """Classify at <=1 m spacing. Save upgrades along the original OSM way."""
    tree = STRtree([r.line for r in refs])
    radius = max((r.distance for r in refs),default=8)
    upgrades = defaultdict(list)
    originals = {r.osm_id:r.original for r in refs}
    degree = Counter(p for _,line in paths for p in (line.coords[0],line.coords[-1]))

    def match(point):
        candidates = []
        for i in tree.query(point,predicate="dwithin",distance=radius):
            ref = refs[i]
            d = point.distance(ref.line)
            if d<=ref.distance:
                candidates.append((d,i))
        return min(candidates)[1] if candidates else None

    for colour,path in paths:
        count = max(1,math.ceil(path.length))
        step = path.length/count
        samples = [match(path.interpolate((i+.5)*step)) for i in range(count)]
        for key,group in groupby(enumerate(samples),key=lambda item:item[1]):
            indices = [i for i,_ in group]
            lo,hi = indices[0]*step,(indices[-1]+1)*step
            segment = substring(path,lo,hi)
            if key is not None:
                ref = refs[key]
                if colour=="blue" and ref.walk:
                    # Project short steps separately, including bends and closed ways.
                    positions = [ref.original.project(nearest_points(path.interpolate(i*step),ref.line)[1])
                                 for i in range(indices[0],indices[-1]+2)]
                    for a,b in zip(positions,positions[1:]):
                        a,b=sorted((a,b))
                        if b-a<ref.original.length/2 or not ref.original.is_ring:
                            upgrades[ref.osm_id].append((a,b))
                        else:
                            upgrades[ref.osm_id].extend([(0,a),(b,ref.original.length)])
                else:
                    stats[colour+" confirmed_m"] += hi-lo
                    stats[colour+" confirmed_runs"] += 1
                continue

            coords=list(segment.coords)
            anchored=[]
            for idx,adjacent,endpoint in [(0,indices[0]-1,path.coords[0]),(-1,indices[-1]+1,path.coords[-1])]:
                p=Point(coords[idx])
                if 0<=adjacent<count:
                    ref=refs[samples[adjacent]]
                else:
                    matches=tree.query(p,predicate="dwithin",distance=8)
                    ref=min((refs[i] for i in matches),key=lambda r:r.line.distance(p),default=None)
                if ref is not None:
                    # Preserve the first vertex outside the corridor. Moving it
                    # sideways would drag a whole long, parallel segment back
                    # onto the carriageway. Only the short connector is new.
                    junction=nearest_points(p,ref.line)[1]
                    if p.distance(junction)>.001:
                        if idx==0:
                            coords.insert(0,junction.coords[0])
                        else:
                            coords.append(junction.coords[0])
                anchored.append(ref is not None or degree[endpoint]>1)
            added=LineString(coords)
            if added.length<.25 or (segment.length<10 and not all(anchored)):
                stats[colour+" clipped_spurs"]+=1
            else:
                yield colour,added,{"road_action":"add"}
    for osm_id,intervals in sorted(upgrades.items()):
        for a,b in merge_ranges(intervals):
            if b-a>.1:
                yield "blue",substring(originals[osm_id],a,b),dict(road_action="upgrade",osm_id=osm_id,
                                                                 start_m=a,end_m=b)



def clean_additions(rows, refs, stats):
    """Join degree-two nodes; prune dead ends after clipping and snapping."""
    upgrades = [r for r in rows if r[2]["road_action"]=="upgrade"]
    paths = [r for r in rows if r[2]["road_action"]=="add"]
    roads = STRtree([r.line for r in refs])
    def key(pt):
        return tuple(round(x,4) for x in pt)
    while paths:
        tree=STRtree([line for _,line,_ in paths])
        incident=defaultdict(list)
        for i,(_,line,_) in enumerate(paths):
            for end in (0,-1):
                incident[key(line.coords[end])].append((i,end))

        def neighbours(pt):
            return tree.query(Point(pt),predicate="dwithin",distance=.001)
        def on_osm(pt):
            return len(roads.query(Point(pt),predicate="dwithin",distance=.001))>0

        joins={}
        for pt,ends in incident.items():
            if len(ends)!=2:
                continue
            (i,a),(j,b)=ends
            if i==j or paths[i][0]!=paths[j][0] or on_osm(pt) or len(neighbours(pt))!=2:
                continue
            joins[i,a]=(j,b)
            joins[j,b]=(i,a)
        combined=[]
        used=set()
        for i,(colour,line,props) in enumerate(paths):
            if i in used:
                continue
            used.add(i)
            coords=list(line.coords)
            for side in (-1,0):
                current=(i,side)
                while current in joins:
                    j,end=joins[current]
                    if j in used:
                        break
                    used.add(j)
                    tail=list(paths[j][1].coords)
                    if end==-1:
                        tail.reverse()
                    coords = coords+tail[1:] if side==-1 else list(reversed(tail[1:]))+coords
                    current=(j,-1 if end==0 else 0)
                    stats[colour+" joined"]+=1
            combined.append((colour,LineString(coords),props))
        if len(combined)!=len(paths):
            paths=combined
            continue
        keep=[]
        for i,(colour,line,props) in enumerate(paths):
            if line.length<10:
                ends=[line.coords[0],line.coords[-1]]
                # A short segment with a real connection at each end is a junction link.
                if any(len(neighbours(pt))==1 and not on_osm(pt) for pt in ends):
                    stats[colour+" clipped_spurs"]+=1
                    continue
            keep.append((colour,line,props))
        if len(keep)==len(paths):
            break
        paths=keep
    return paths+upgrades
