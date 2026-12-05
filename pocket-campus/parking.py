"""OSM surface-parking footprints and optional locally painted corrections."""
import math
from dataclasses import dataclass

from shapely import affinity
from shapely.geometry import LineString, Polygon, shape
from shapely.ops import polygonize, unary_union
from shapely.prepared import prep


@dataclass(frozen=True)
class Projection:
    lon: float
    lat: float

    @property
    def kx(self):
        return 111320 * math.cos(math.radians(self.lat))

    ky = 110574

    def local(self, geom):
        return affinity.affine_transform(geom, [self.kx, 0, 0, self.ky, -self.lon*self.kx, -self.lat*self.ky])

    def geographic(self, geom):
        return affinity.affine_transform(geom, [1/self.kx, 0, 0, 1/self.ky, self.lon, self.lat])


def polygons(geom):
    if geom.is_empty:
        return
    if geom.geom_type == "Polygon":
        yield geom
    elif hasattr(geom, "geoms"):
        for part in geom.geoms:
            yield from polygons(part)


def osm_parking(elements, projection):
    """Assemble way and relation areas, including split outer ways and holes."""
    areas, surface = [], []
    for element in elements:
        tags = element.get("tags", {})
        if tags.get("amenity") != "parking" or element["type"] == "node":
            continue
        def coords(way):
            return [(p["lon"], p["lat"]) for p in way.get("geometry", [])]
        if element["type"] == "way":
            ring = coords(element)
            if len(ring) < 4 or ring[0] != ring[-1]:
                continue
            geom = Polygon(ring)
        else:
            def assemble(roles):
                lines = [LineString(coords(m)) for m in element.get("members", [])
                         if m.get("role", "") in roles and len(coords(m)) >= 2]
                return unary_union(list(polygonize(unary_union(lines))))
            geom = assemble(("", "outer")).difference(assemble(("inner",)))
        geom = projection.local(geom).buffer(0)
        areas.append(geom)
        if tags.get("parking", "surface") == "surface" and not tags.get("layer", "0").startswith("-"):
            surface.append(geom)
    return unary_union(areas), unary_union(surface)


def parking_areas(elements, projection, overrides, available):
    osm, paved = osm_parking(elements, projection)
    accepted = []
    if overrides is not None:
        if overrides.get("type") != "FeatureCollection":
            raise ValueError("보정 파일은 GeoJSON FeatureCollection이어야 합니다.")
        for f in overrides["features"]:
            props = f["properties"]
            if (props.get("amenity"), props.get("parking")) != ("parking", "surface"):
                continue
            lot = projection.local(shape(f["geometry"]))
            if lot.geom_type not in ("Polygon", "MultiPolygon") or not lot.is_valid or lot.area <= 0:
                raise ValueError(f"잘못된 주차장 도형: {props.get('id')}")
            fraction = lot.intersection(osm).area / lot.area
            if fraction > .30 + 1e-9:
                print(f"경고: {props.get('id')} 보정 면적의 {fraction:.1%}가 OSM 주차장과 겹쳐 제외합니다.")
                continue
            remainder = lot.difference(osm).intersection(available)
            if remainder.area:
                accepted.append(remainder)
    return paved.intersection(available), unary_union(accepted)


def add_lot_bays(free, stripes, cars):
    """Fill only free ground, reserving a drive aisle between parking rows."""
    # On a campus-sized painted area, sample representative bays to keep the
    # offline scene light. The pavement always retains the full polygon.
    stride = max(1, math.ceil(math.sqrt(free.area/(2.65*11*2000))))
    for lot in polygons(free):
        if lot.area < 13.25:
            continue
        rect = list(lot.minimum_rotated_rectangle.exterior.coords)
        a,b = max(zip(rect,rect[1:]), key=lambda e: math.dist(*e))
        angle = math.atan2(b[1]-a[1], b[0]-a[0]) % math.pi
        c,s = math.cos(angle),math.sin(angle)
        rotated = affinity.rotate(lot, -angle, origin=a, use_radians=True)
        xmin,ymin,xmax,ymax = rotated.bounds
        allowed = prep(lot)
        def point(x,y):
            return [round(a[0]+(x-a[0])*c-(y-a[1])*s,2), round(a[1]+(x-a[0])*s+(y-a[1])*c,2)]
        rows = max(1, int((ymax-ymin+6)/11))
        cols = int((xmax-xmin)/2.65)
        start_y = (ymin+ymax-(rows-1)*11-5)/2
        start_x = (xmin+xmax-cols*2.65)/2
        for row in range(0,rows,stride):
            y = start_y+row*11
            for col in range(0,cols,stride):
                x = start_x+col*2.65
                corners = [point(x,y),point(x,y+5),point(x+2.65,y+5),point(x+2.65,y)]
                if not allowed.covers(Polygon(corners)):
                    continue
                stripes.append(corners)
                if (row+col*7)%11 < 3:
                    cars.append([*point(x+1.325,y+2.5),round(-s,4),round(c,4),(row+col)%4])
