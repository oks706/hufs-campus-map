# 캠퍼스 지도 데이터 출처와 이용 조건

| 파일 | 출처와 내용 | 파일에 기록된 날짜 | 이용 조건 |
|---|---|---|---|
| [osm-buildings.geojson](osm-buildings.geojson) | © OpenStreetMap contributors. Overpass API로 추출한 글로벌캠퍼스 건물 외곽선 | 추출일 2026-10-28 (`retrieved`) | [Open Database License 1.0](https://opendatacommons.org/licenses/odbl/1-0/) · [OSM 저작권 안내](https://www.openstreetmap.org/copyright) |
| [building-register.json](building-register.json) | 국토교통부 건축물대장 정보 서비스(공공데이터포털). 표제부와 층별개요의 건물 속성 및 층별 용도 | 조회일 2026-10-28 (`retrieved`) | 포털에 명시된 이용허락범위는 ‘제한 없음’. [국토교통부 건축HUB 건축물대장정보 서비스](https://www.data.go.kr/data/15134735/openapi.do) |

[수집 스크립트](../tools/fetch_floors.py)의 요청 경로는 `/1613000/BldRgstHubService/`이며, 사용한 기능은 `getBrTitleInfo`(표제부)와 `getBrFlrOulnInfo`(층별개요)다.

[Pocket City OSM 스냅샷](../pocket-campus/work/osm.json)은 별도로 2026-12-05에 추출했다. Overpass 원본 기준 시각은 `2026-12-05T11:27:09Z`다. 이 스냅샷과 [배포 HTML](../pocket-campus/index.html)에 내장된 OSM 파생 장면 데이터에는 ODbL 1.0이 적용된다. 도로·주차 통로 등 지도 지오메트리의 출처는 OpenStreetMap이다. [OSM 저작권 안내](https://www.openstreetmap.org/copyright)
