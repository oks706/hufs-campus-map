"""Trace physical road sections between junctions in the effective OSM network."""
from collections import defaultdict
from dataclasses import dataclass
from itertools import count

from shapely.geometry import LineString, Point

from field_edits import local_line, road_way


@dataclass
class Section:
    line: LineString
    edges: list
    ends: tuple
    end_nodes: tuple

    @property
    def ways(self):
        return {way for way, _ in self.edges}


def sections(elements, projection):
    links = defaultdict(list)
    endpoints, points = {}, {}
    for way in elements:
        if not road_way(way):
            continue
        ids = way["nodes"]
        points.update(zip(ids, local_line(way, projection).coords))
        for i, (a, b) in enumerate(zip(ids, ids[1:])):
            if a == b:
                continue
            edge = (way["id"], i)
            endpoints[edge] = (a, b)
            links[a].append(edge)
            links[b].append(edge)

    seen = set()
    # Start at junctions and dead ends first. The second pass includes rings.
    starts = sorted(links, key=lambda n: len(links[n]) == 2)
    for start in starts:
        for first in links[start]:
            if first in seen:
                continue
            node, edge = start, first
            coords, edges = [points[node]], []
            while edge not in seen:
                seen.add(edge)
                edges.append(edge)
                a, b = endpoints[edge]
                node = b if node == a else a
                coords.append(points[node])
                if len(links[node]) != 2:
                    break
                edge = next(e for e in links[node] if e != edge)
            yield Section(LineString(coords), edges, (len(links[start]), len(links[node])), (start, node))


def choose_section(mark, candidates):
    hits = sorted(((mark.intersection(s.line).length, s) for s in candidates
                   if mark.intersects(s.line)), key=lambda hit: -hit[0])
    if not hits or hits[0][0] < .001:
        return None, 0
    if len(hits) > 1 and hits[0][0] - hits[1][0] < .001:
        return None, hits[0][0]
    return hits[0][1], hits[0][0]


def remove_sections(osm, edits, erased, projection):
    requests = [(p,g) for p,g in edits if p.get("override") == "remove_highway_segment"]
    if not requests and erased.is_empty:
        return
    network = list(sections(osm["elements"], projection))
    dropped = defaultdict(set)

    def drop(section):
        for way, i in section.edges:
            dropped[way].add(i)

    for p, line in requests:
        # Re-check the complete geometry so a changed junction cannot erase a neighbour.
        matches = [s for s in network if abs(s.line.length-line.length)<.02
                   and s.line.hausdorff_distance(line)<.02]
        if len(matches) != 1:
            print(f"경고: {p['id']}의 교차점 사이 구간이 바뀌어 삭제를 생략합니다.")
            continue
        drop(matches[0])
        if p.get("keep_parking_surface"):
            osm.setdefault("parking_pavement", []).append((p["width_m"],list(line.coords)))
    if not erased.is_empty:
        for s in network:
            endpoints = zip(s.ends, (s.line.coords[0],s.line.coords[-1]))
            if s.line.length < 10 and any(degree==1 and erased.boundary.distance(Point(pt))<.002
                                          for degree,pt in endpoints):
                drop(s)

    if not dropped:
        return
    elements = osm["elements"]
    fresh = count(min(0,*(w["id"] for w in elements if w["type"]=="way"))-1,-1)
    for way in list(elements):
        if way["type"]!="way" or way["id"] not in dropped:
            continue
        elements.remove(way)
        start, used = 0, False
        # Each deleted edge separates runs of surviving edges.
        for end in sorted(dropped[way["id"]]|{len(way["nodes"])-1}):
            if end>start:
                elements.append({**way,"id":next(fresh) if used else way["id"],
                                 "nodes":way["nodes"][start:end+1],"geometry":way["geometry"][start:end+1]})
                used=True
            start=end+1
