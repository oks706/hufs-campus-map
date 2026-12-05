"""Extract area and centre-line geometry from field-sheet brush strokes."""
import math
import numpy as np
from scipy import ndimage
from shapely import affinity
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import linemerge, nearest_points, unary_union
from collections import Counter
from field_edits import lines

from parking import polygons

# Degrees on the hue wheel. The two Paint blues share a tag and hue interval.
COLOURS = {
    "red":    dict(rgb=[[237,28,36],[255,0,0]], hue=[[340,360],[0,20]], tags={"amenity":"parking","parking":"surface"}, prefix="paint-", label="주차장"),
    "blue":   dict(rgb=[[63,72,204],[0,162,232]], hue=[[180,261]], tags={"highway":"service"}, prefix="paint-r", label="차도"),
    "green":  dict(rgb=[[34,177,76]], hue=[[88,169]], tags={"highway":"footway"}, prefix="paint-f", label="보행로"),
    "yellow": dict(rgb=[[255,242,0]], hue=[[41,75]], tags={"override":"remove_highway"}, prefix="paint-x", label="도로 삭제", building_rule={"coverage_min":.5,"override":"remove_building"}),
    "purple": dict(rgb=[[163,73,164]], hue=[[270,329]], tags={"building":"yes"}, prefix="paint-b", label="건물"),
}


def components(hsv, colour, mpp):
    """Grow saturated seeds into connected antialiased edges of the same hue."""
    h,s,v = hsv.transpose(2,0,1)
    allowed = np.zeros(h.shape, dtype=bool)
    for low, high in COLOURS[colour]["hue"]:
        allowed |= (h >= math.ceil(low*255/360)) & (h <= math.floor(high*255/360))
    mask = ndimage.binary_propagation(allowed & (s>=112) & (v>=85),
                                     mask=allowed & (s>=36) & (v>=60))
    structure = np.ones((3,3),bool)
    if colour not in ("green","blue"):
        radius = max(1,round(1/mpp)) if colour=="purple" else 1
        pad = radius+1
        mask = np.pad(mask,pad,mode="edge")
        mask = ndimage.binary_closing(mask,structure,iterations=radius)
        mask = ndimage.binary_opening(mask,structure)[pad:-pad,pad:-pad]
    labels,_ = ndimage.label(mask,structure)
    for i,slices in enumerate(ndimage.find_objects(labels),1):
        ys,xs = slices
        yield labels[slices]==i,xs.start,ys.start


def vectorize(component, x, y):
    """Union horizontal pixel runs; identical runs on successive rows form one box."""
    active, rectangles = {}, []
    for row,line in enumerate(component,start=y):
        boundaries = np.flatnonzero(np.diff(np.r_[False,line,False]))
        runs = {(x+int(a),x+int(b)) for a,b in boundaries.reshape(-1,2)}
        for a,b in active.keys()-runs:
            rectangles.append(box(a,active.pop((a,b)),b,row))
        for run in runs-active.keys():
            active[run] = row
    rectangles.extend(box(a,start,b,y+len(component)) for (a,b),start in active.items())
    return unary_union(rectangles)


def areas(hsv, colour, sheet, *, raw=False):
    minimum = 0 if raw else (1 if colour=="purple" else 50)
    result = []
    plot = box(-sheet.half,-sheet.half,sheet.half,sheet.half)
    for component,x,y in components(hsv,colour,sheet.mpp):
        if component.sum()*sheet.mpp**2 < minimum:
            continue
        ground = sheet.geometry(vectorize(component,x,y))
        for p in polygons(ground):
            if p.area >= minimum:
                if raw:
                    result.append(p)
                elif colour=="purple":
                    fixed = rectify(p).intersection(plot)
                    if not fixed.is_empty and fixed.area>=minimum:
                        result.append(fixed)
                else:
                    result.append(p.simplify(1))
    return sorted(result,key=lambda p:(-p.bounds[3],p.bounds[0]))


def rectify(poly):
    rough = poly.simplify(.75)
    edges = np.diff(np.asarray(rough.exterior.coords),axis=0)
    lengths = np.linalg.norm(edges,axis=1)
    angles = np.arctan2(edges[:,1],edges[:,0])
    # Fourfold circular mean makes opposite and perpendicular walls agree.
    bearing = np.angle(np.sum(lengths**2*np.exp(4j*angles)))/4
    pivot = rough.centroid.coords[0]
    aligned = affinity.rotate(rough,-bearing,origin=pivot,use_radians=True)
    def corners(ring):
        runs = []
        for (x,y),(u,v) in zip(ring.coords,list(ring.coords)[1:]):
            horizontal = abs(u-x)>=abs(v-y)
            weight = max(abs(u-x),abs(v-y))
            offset = ((y+v) if horizontal else (x+u))/2
            if runs and runs[-1][0]==horizontal:
                runs[-1][1] += offset*weight
                runs[-1][2] += weight
            else:
                runs.append([horizontal,offset*weight,weight])
        if len(runs)>1 and runs[-1][0]==runs[0][0]:
            _,total,w = runs.pop()
            runs[0][1] += total
            runs[0][2] += w
        result = []
        for prev,cur in zip(runs[-1:]+runs[:-1],runs):
            a,b = prev[1]/prev[2],cur[1]/cur[2]
            result.append((b,a) if prev[0] else (a,b))
        return result
    shell = corners(aligned.exterior)
    holes = [c for ring in aligned.interiors if len(c:=corners(ring))>=4]
    if len(shell)>=4:
        fixed = Polygon(shell,holes)
        if fixed.is_valid:
            candidate=affinity.rotate(fixed,bearing,origin=pivot,use_radians=True)
            if candidate.intersection(poly).area/candidate.union(poly).area>=.9:
                return candidate
    return rough


def skeleton(mask):
    """Zhang–Suen thinning, evaluating each deletion pass simultaneously."""
    a = np.pad(mask,1).astype(np.uint8)
    while True:
        removed = False
        for second in (False,True):
            n,ne,e,se,s,sw,w,nw = ns = [a[:-2,1:-1],a[:-2,2:],a[1:-1,2:],a[2:,2:],
                                          a[2:,1:-1],a[2:,:-2],a[1:-1,:-2],a[:-2,:-2]]
            count = sum(ns)
            rises = sum(((p==0)&(q==1)).astype(np.uint8) for p,q in zip(ns,ns[1:]+ns[:1]))
            preserve = (n*e*w | n*s*w) if second else (n*e*s | e*s*w)
            mid = a[1:-1,1:-1]
            drop = (mid==1)&(count>=2)&(count<=6)&(rises==1)&(preserve==0)
            if drop.any():
                mid[drop] = 0
                removed = True
        if not removed:
            return a[1:-1,1:-1]


def chains(mask):
    points = {tuple(p) for p in np.argwhere(skeleton(mask))}
    graph = {}
    for y,x in sorted(points):
        graph[y,x] = [(y+dy,x+dx) for dy,dx in ((-1,0),(0,1),(1,0),(0,-1),(-1,-1),(-1,1),(1,-1),(1,1))
                      if (y+dy,x+dx) in points and not
                      (dy and dx and ((y+dy,x) in points or (y,x+dx) in points))]
    visited = set()
    starts = [p for p,n in graph.items() if len(n)!=2]
    for start in starts+list(graph):  # second pass includes closed loops
        for node in graph[start]:
            if (start,node) in visited:
                continue
            path = [start,node]
            visited.update(((start,node),(node,start)))
            while len(graph[node])==2:
                other = next(n for n in graph[node] if n!=path[-2])
                if (node,other) in visited:
                    break
                visited.update(((node,other),(other,node)))
                path.append(other)
                node = other
            yield path,len(graph[start])==1,len(graph[node])==1


def roads(hsv, colour, sheet):
    result = []
    for component,x,y in components(hsv,colour,sheet.mpp):
        for path,_,_ in chains(component):
            coords = [(x+c+.5,y+r+.5) for r,c in path]
            line = sheet.geometry(LineString(coords)).simplify(1.25)
            if line.length>0:
                result.append(line)
    return result


def connected_roads(layers, existing, stats):
    def endpoints(paths):
        degree = Counter(pt for line in paths for pt in (line.coords[0],line.coords[-1]))
        return [(i,pt,other) for i,line in enumerate(paths)
                for pt,other in [(line.coords[0],line.coords[1]),(line.coords[-1],line.coords[-2])]
                if degree[pt]==1]

    for colour,paths in layers.items():
        # A crossing in a single bitmap hides the lower-colour stroke. Bridge
        # facing ends only when another painted road actually crosses the gap.
        peers = unary_union([l for c,ls in layers.items() if c!=colour for l in ls])
        ends = endpoints(paths)
        candidates = []
        for i,(road,a,prev) in enumerate(ends):
            for j,(other,b,nxt) in enumerate(ends[:i]):
                gap = math.dist(a,b)
                if road==other or not .01<gap<=8:
                    continue
                link = LineString([a,b])
                if gap>3 and (peers.is_empty or link.distance(peers)>1.0):
                    continue
                def facing(p,q,r):
                    return sum((x-y)*(z-x) for x,y,z in zip(p,q,r))/(math.dist(p,q)*gap)
                if facing(a,prev,b)>.55 and facing(b,nxt,a)>.55:
                    candidates.append((gap,i,j,link))
        joined = set()
        for _,i,j,link in sorted(candidates,key=lambda c:c[0]):
            if i not in joined and j not in joined:
                paths.append(link)
                joined.update((i,j))
        while paths:
            paths = list(lines(linemerge([list(l.coords) for l in paths])))
            degree = Counter(pt for line in paths for pt in (line.coords[0],line.coords[-1]))
            keep = []
            for line in paths:
                ends = (line.coords[0],line.coords[-1])
                dangling = any(degree[p]==1 and (peers.is_empty or peers.distance(Point(p))>1)
                               and (existing.is_empty or existing.distance(Point(p))>1) for p in ends)
                isolated_loop = line.is_ring and degree[ends[0]]==2
                if line.length<10 and (dangling or isolated_loop):
                    stats[colour+" spurs"] += 1
                else:
                    keep.append(line)
            if len(keep)==len(paths):
                break
            paths=keep
        layers[colour]=paths
    all_painted = [(c,i,line) for c,paths in layers.items() for i,line in enumerate(paths)]
    for colour,paths in layers.items():
        free = {pt for _,pt,_ in endpoints(paths)}
        for i,line in enumerate(paths):
            coords = list(line.coords)
            for idx in (0,-1):
                if coords[idx] not in free:
                    continue
                p = Point(coords[idx])
                # Prefer existing roads for a stable junction. Also snap a painted
                # T ending just short of the middle of another painted stroke.
                if not existing.is_empty and existing.distance(p)<=8:
                    coords[idx] = nearest_points(p,existing)[1].coords[0]
                else:
                    nearby = [(other.distance(p),other) for c,j,other in all_painted if (c,j)!=(colour,i)
                              and other.distance(p)<=8 and .05<other.project(p)<other.length-.05]
                    if nearby:
                        peer = min(nearby,key=lambda v:v[0])[1]
                        coords[idx] = nearest_points(p,peer)[1].coords[0]
            snapped = LineString(coords)
            connector = line.coords[0] not in free and line.coords[-1] not in free
            if snapped.length>=1.5 or (connector and snapped.length>.01):
                yield colour,snapped
