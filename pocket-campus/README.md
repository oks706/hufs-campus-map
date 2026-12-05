# 한국외대 글로벌캠퍼스 지도

[지도 열기](index.html) · [후생관 모바일 화면](shots/phone-spring-selected.png) · [봄 캠퍼스 전경](shots/index-spring-iso.png)

`index.html`을 브라우저에서 바로 연다. 건물의 지붕·벽 또는 이름표를 누르면 층별 안내가 열린다. 마우스는 왼쪽 드래그로 회전하고, 휠 드래그로 이동하며, 휠을 굴려 확대·축소한다. 휴대폰은 한 손가락으로 회전하고 두 손가락으로 이동하거나 확대한다. ⌂은 이동·회전·배율을 초기화한다. 하단 시트의 손잡이로 안내 영역을 넓힐 수 있다. 계절과 행사는 상단에서 선택하며, 출처와 그림의 해석은 **지도 노트**에 있다.

## 다시 빌드하기

저장소 루트의 Windows PowerShell에서 실행한다. Python에 Shapely가 설치되어 있어야 한다. 이 작업에서는 Python 3.13, Shapely 2.1.2, Node 24를 사용했다. 브라우저에는 별도 설치가 필요 없다.

```powershell
python pocket-campus/build.py
Start-Process pocket-campus/index.html
```

기본 스킬 경로는 `$HOME\.codex\skills\pocket-city`다. 다른 위치에 설치했다면 `python pocket-campus/build.py --skill 'C:\경로\pocket-city'`로 지정한다. 빌드는 보관된 [OSM 스냅샷](work/osm.json)에서 시작한다. 네트워크 요청, 학교 사이트 수집, 공공데이터포털 API 호출, 환경 파일 로딩이 없다.

1. 스킬의 `plot.py`와 `prep.py --drive right`가 `work/plot.json`, `work/plot-preview.svg`, `work/scene.json`을 만든다.
2. [캠퍼스 데이터](../prototype/campus-data.js)에서 건물·식당·요일별 시간표를 읽고 [GeoJSON](../data/osm-buildings.geojson)의 외곽선을 OSM way ID로 연결한다. 장면의 동명 건물이나 근접 좌표로 대신 연결하지 않는다. 두 OSM 원본의 외곽선 차이가 1m를 넘거나 건물이 플롯에 닿으면 빌드가 해당 ID를 보고한다.
3. [건축물대장](../data/building-register.json)의 관리번호로 확인 가능한 건물의 높이와 층별 용도를 읽는다. [SPEC 6장](../SPEC.md)의 입구·시설 표를 함께 읽어 표시한다. 복수 동이나 근거가 충돌하는 건물은 대장의 동별 용도를 임의의 외곽선에 붙이지 않는다.
4. SPEC 표의 열·구분선과 카페·편의점 목록 문법을 검사한다. 식당 표 9행(층 미확인 1행 포함), 운영시간을 연결한 식당 8곳, 카페 4곳, 편의점 5곳이 최소 수량이다. 수량 부족, 중복 지점, 미등록 건물명, 식당의 건물·층 불일치, OSM ID 누락 시 빌드를 중단하고 기존 HTML을 보존한다.
5. [스타일](style.json)과 OSM으로부터 `work/city.json`을 만들고 [랜드마크](landmarks.js)와 함께 스킬의 `build.py`에 넘긴다. 완성된 엔진 블록에 캠퍼스 화면·데이터를 넣어 단일 HTML을 쓴다. `city.js`, `foliage.js`, `render.mjs`는 프로젝트 안에서 수정한 스킬 사본이다. 사본과 같은 디렉터리에 [LICENSE](LICENSE)가 있다.

## 플롯과 포함 범위

| 항목 | 결과 |
|---|---|
| 중심과 크기 | 37.336622° N, 127.268095° E · 1,450 × 1,450m |
| 방향 | 플롯 회전 0°, 이동 0m. 북쪽 정렬이다. 첫 화면과 ⌂은 안내 대상 17곳의 벽과 지붕을 화면 안에 맞춘다. 방위각은 데스크톱 −24°, 폰 −15°이고 내려다보는 각도는 36°다. 축소하면 1,450m 정사각형 전체가 보인다. |
| OSM 원본 | 2026-12-05 스냅샷. 여백을 포함한 조회 영역에 요소 219개, 건물 53개가 있다. |
| 화면 | 원본 외곽선 24개 중 현장 확인으로 5개를 제외해 19개를 그린다. 가장자리에 잘린 건물은 없다. 평지 town 엔진, 우측통행. |
| 안내 대상 | 건물·단지 17곳이 19개 외곽선에 대응한다. 제1·2기숙사는 각각 두 외곽선을 공유한다. |

백년관, 어문학관, 교양관, 자연과학관, 인문경상관, 공학관, 학생회관, 도서관, 후생관, 왕산문화예술관, 창업보육센터, 국제사회교육원, 제2기숙사, 제1기숙사, 교수연구동, 세향관, 생활관을 담았다. 식당 시간표가 있는 후생관·어문학관·제2기숙사를 모두 선택할 수 있다. 사용자가 현장에서 건물이 없음을 확인한 `way/1436367101`, `way/1436367103`, `way/1436367104`, `way/1436367110`, `way/1436367111`은 [빌드 설정](build.py)의 `EXCLUDED_BUILDINGS`에 기록했다. 플롯·장면 생성 전에 제외 목록을 적용하고, GeoJSON으로 선택 영역을 만들 때도 같은 목록을 적용한다. 원본 OSM 스냅샷과 GeoJSON은 보존한다.

## 도로와 주차장

기존 엔진은 차도를 합쳐 같은 색으로 칠하고 주차 통로도 폭 4.2m의 서비스 도로로 처리했다. [도로 빌드](streets.py)는 스냅샷의 OSM way 중심선과 노면 태그를 읽는다. 스냅샷은 플롯 밖까지 담고 있어 실제 1,450m 정사각형과 교차하는 건수는 다르다.

| OSM 분류 | 스냅샷 way | 플롯과 교차 | 폭 기본값 |
|---|---:|---:|---:|
| tertiary | 5 | 1 | 9m |
| residential | 8 | 0 | 6.5m |
| service (세부 태그 없음) | 39 | 9 | 5m |
| service / alley | 1 | 0 | 3.4m |
| service / parking_aisle | 17 | 12 | 5.8m |
| track | 9 | 4 | 3.4m |
| path | 16 | 10 | 1.8m |
| footway | 5 | 1 | 2.4m |

도로 종류별 폭은 태그에 값이 없을 때 쓰는 일러스트 기준이다. 흙길·비포장길·콘크리트는 OSM의 `surface`를 따라 칠한다. 차도가 만나는 곳은 하나의 연석 외곽선으로 합치고 교차점에서 중심선을 끊는다. 주요 도로에는 보도를 덧그린다. 주차 통로의 직선 구간 양옆에 공간이 있을 때만 칸을 배치한다. 건물·수면·운동장·길·다른 칸과 겹치는 후보는 버린다. 주차장 노드 두 곳은 확대하면 P와 P↓(지하)로 구별한다.

**주차장 면적·주차칸 배치·차량은 일러스트**다. OSM에는 주차장 면이 없으며 생성한 662칸과 자동차 175대는 현장 수용 대수나 점유 현황을 뜻하지 않는다. 페이지의 지도 노트에도 이 차이를 적었다. [원본 OSM 스냅샷](work/osm.json) · [주차장 확대 렌더](shots/phone-spring-parking.png)

첫 화면의 이름표는 이전에 지붕 위 한 위치에서 겹치면 생략됐다. 현재는 가까운 빈 위치를 찾아 지붕과 선으로 잇는다. 제목·나침반·조작 버튼과 겹치는 위치를 피하고, 안내 대상 17곳의 이름표를 각각 한 번씩 그린다. 이동 범위는 플롯 경계로 제한한다. 핀치는 두 접점의 중점을 기준으로 배율과 위치를 함께 계산한다.

## 현장에서 확인한 도로·주차장·건물 칠하기

1. **원본 만들기** — 저장소 루트에서 `python pocket-campus/paint.py sheet`를 실행한다. `pocket-campus/paint/sheet.png`는 북쪽이 위인 3000 × 3000 px 지도다. 왼쪽 위 A1부터 격자 한 칸은 50 m(96 px)다. 좌표와 색 규칙을 담은 `sheet.json`을 PNG와 한 쌍으로 보관한다.
2. **칠하고 확인하기** — 그림판에서 원본 복사본을 열고 아래 범례대로 칠한 뒤 같은 폴더에 `painted.png`로 저장한다. `python pocket-campus/paint.py import`를 실행하면 종류별 개수, 면적·길이, 격자, 건물 연결 결과를 출력한다. `paint/check.png`에서 삭제 영역의 빗금과 건물의 옛 외곽선(점선), 새 외곽선, 연결 이름을 확인한다. 연결을 바로잡으려면 예를 들어 `python pocket-campus/paint.py import --link paint-b1=way/468432127`로 다시 실행한다. 여러 건물에는 `--link`를 반복할 수 있다. 지정한 OSM ID와 보라 영역 안의 경위도 한 점을 저장하므로 다음 가져오기에서도 연결이 유지된다. [현장 좌표 지정](../data/paint-directives.json)
3. **지도에 반영하기** — `python pocket-campus/build.py`를 실행하고 `pocket-campus/index.html`을 연다. 가져올 때마다 `data/campus-overrides.geojson`을 현재 그림에서 찾은 전체 결과로 교체하므로, 이전 보정을 유지하려면 같은 그림에 이어서 칠한다. 보정 파일을 빌드 입력에서 빼면 기본 지도로 돌아간다.

| 그림판 색 (RGB) | 칠하는 방법 | 빌드에 사용하는 태그 |
|---|---|---|
| 빨강 (237, 28, 36) 또는 순수 빨강 | 지상 주차장 면을 채운다. | `amenity=parking`, `parking=surface` |
| 파랑 (63, 72, 204) 또는 하늘색 (0, 162, 232) | 차도 중심을 긋는다. 기존 보행로를 차도로 바꿀 때는 그 위를 따라 긋는다. | `highway=service` |
| 초록 (34, 177, 76) | 보행로 중심을 긋는다. | `highway=footway` |
| 노랑 (255, 242, 0) | 도로·건물 지우기. 도로는 지울 구간을, 건물은 기존 외곽 면적의 절반 이상을 덮는다. | 도로는 `override=remove_highway` 또는 `remove_highway_segment`, 건물은 `override=cut_building` 또는 `remove_building`과 대상 `osm_id` |
| 보라 (163, 73, 164) | 그림판의 사각형·다각형을 **채우기**로 그린다. 여러 도형을 붙여 날개가 있는 건물을 그릴 수 있다. | `building=yes`, 현장에서 확인한 지붕은 `building=roof`, 연결된 경우 `osm_id=way/…` |

이미지 비율의 상대 오차가 1% 이내이면 원래 좌표 프레임인 3000 × 3000으로 최근접 이웃(NEAREST) 재표본화한다. 입력 파일은 보존하고 비율 오차가 더 크면 중단한다. 색상 범위로 그림판 팔레트와 붓 가장자리를 인식한다. JPEG도 읽으며 `painted.png`, `painted.jpg`, `painted.jpeg` 순서로 찾는다. 한 픽셀에는 한 색만 남으므로 교차하는 두 획은 가는 붓으로 접하게 그린다. 모든 보정에는 `source=local_knowledge`를 기록한다.

- **선**은 세선화한 뒤 분기점에서 추적하고 약 1.25 m 허용오차로 단순화한다. 열린 끝점은 8 m 안의 기존 도로에 붙인다. 기존 중심선까지의 거리가 **지도상 반폭 + 2 m와 4 m 중 큰 값** 이내이면 같은 길로 판정한다. 파랑으로 덧칠한 기존 차도와 주차 통로, 초록으로 덧칠한 기존 길은 OSM 선·등급·폭을 유지한다. 보행로·길 위의 파랑은 해당 OSM 중심선 구간만 차도로 승격한다. 나머지 획은 신설하며, 분기 없는 조각을 잇고 10 m 미만 막다른 가지와 고립선을 정리한다. 도로 폭은 차도 5 m, 보행로 2.4 m다. 노란 면은 도로와 겹친 구간을 끊으며, 잘린 주차 통로에는 추정 주차칸을 배치하지 않는다.
- **면**은 닫기·열기로 잡티를 거른다. 주차장의 최소 면적은 50 m², 노랑 표시의 최소 면적은 10 m²다. 10 m² 이상 50 m² 미만인 노랑은 교차점 사이 중심선과 겹친 길이가 가장 긴 도로 구간 하나를 통째로 지운다. 동률이거나 지정된 대상과 다르면 경고하고 생략한다. 50 m² 이상은 칠한 면 안에서만 도로를 자른 뒤, 잘린 끝에 생긴 10 m 미만의 막다른 토막을 정리한다. 건물 삭제는 작은 건물에도 적용되도록 붓 면적 대신 각 외곽선의 피복 비율을 사용한다. 주차장은 보정된 건물 외곽을 제외하고, OSM 주차장과 겹치는 비율이 보정 면적의 30%를 넘으면 경고 후 건너뛴다. 나머지는 중복 면적을 제외하고 기존 주차 통로·주차칸과 합친다.
- **건물**은 가까운 붓자국 사이의 작은 틈을 메우고 긴 벽을 기준으로 모서리를 직각으로 맞춘다. 정리한 면과 칠한 면의 교집합/합집합(IoU)이 0.9 미만이면 곡선을 살린 단순화 외곽을 쓴다. 겹치는 면적이 가장 큰 원래 건물에 연결하고, 겹침이 없으면 중심 간 거리 80 m 이내의 가장 가까운 건물에 연결한다. 그 밖의 건물은 이름 미확인으로 추가한다. 연결한 건물의 기존 이름·층·시설·강의실 정보는 유지되며 선택 영역과 이름표 기준점은 새 도형을 따른다.

- **보라색으로 여러 외곽선을 덮으면** 주 연결은 겹친 면적(m²)이 가장 큰 건물을 따른다. 주 외곽선의 50% 이상을 덮으면 대체한다. 절반 미만을 덮고 밖으로 뻗은 면은 증축으로 합치며, 안쪽에만 칠한 면은 경고하고 생략한다. 다른 외곽선도 각각 자기 면적의 50% 이상이 덮이면 함께 대체한다. 함께 대체한 OSM ID는 `also_replaces`에 기록하고, 출력과 `check.png`에 이름·ID를 표시한다. 서로 다른 캠퍼스 건물이 포함되면 경고한다. 지도에서 누르면 주 건물을 열고, 다른 건물의 마지막 외곽선까지 합쳐진 경우 그 건물의 목록·검색은 합쳐진 위치를 가리킨다.
- **노란색으로 건물을 지울 때** 유효한 노란 면을 합쳐 기존 외곽선별 피복률을 판정한다. 절반 미만은 겹친 부분만 잘라 중정·빈 공간을 만든다. 구멍을 지나는 선으로 건물을 나눈 단순 다각형들이 안쪽 벽과 선택 영역을 구성한다. 절반 이상은 그 외곽선을 지우는 대상이다. 보라색으로 이미 대체한 외곽선은 중복 삭제하지 않는다. 이름 있는 캠퍼스 건물의 마지막 외곽선까지 사라질 경우 해당 건물의 노랑 삭제를 모두 건너뛰고 경고한다. 같은 노란 면의 도로 삭제는 그대로 적용된다. 이전 그림에 새 판정 규칙을 적용하려면 `paint.py import`를 다시 실행한다.

칠하기용 지도는 로컬 OSM 스냅샷과 프로젝트의 건물 이름 연결을 사용한다. 보정 지오메트리의 출처는 작성자의 현장 지식이다. 원본 지도(© OpenStreetMap contributors)와 현장 보정 모두 ODbL 1.0을 따른다. 원본 OSM은 그대로 보관하며, 칠하기용 이미지와 검사용 이미지는 Git에서 제외한다. [OSM 스냅샷](work/osm.json) · [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/)

### 실제 칠한 지도 검증

2026-12-05의 `painted.png`에서 제2기숙사 두 외곽선은 한 건물로 합쳐졌고, 어문학관은 기존 면에 약 76 m²가 더해졌다. 백년관과 공학관에는 각각 중정이 하나 생겼다. Q11~Q12 노천극장 무대는 칠한 외곽 그대로 약 5.5 m 높이 지붕을 올렸다. L12~M12 버스 정류장에는 약 4 m 높이 지붕과 표지를 그렸다. 두 지붕의 기둥·높이·마감은 일러스트이며 건물 목록과 층수에서 제외했다. H12~I12와 K12 구조물은 현장 확인에 따라 생략했다. 주차장 보정은 42면이며, 파랑 45구간과 초록 89구간을 신설하고 기존 길 1구간(7.05 m)을 OSM 중심선을 따라 차도로 승격했다. 공학관 서쪽 주차장의 동쪽 노랑(24.7 m²)은 OSM 가로 연결로 `way/1436367116`와 3.74 m 겹쳐 교차점 사이 12.47 m를 삭제했다. 서쪽 노랑(27.9 m²)은 세로 차도 쪽 구간에 더 많이 걸쳐 경고하고 생략했다. 양쪽 세로 차도의 중심선은 그대로이고 삭제 구간의 포장면을 주차장에 합쳤다. 본선 반폭에 2 m를 더한 범위(6.5 m) 안에서 나란히 중복된 신설 구간은 없었다. 확대 렌더와 이름표 확인 화면은 [현장 보정 렌더](shots/field/)에 있다.

오프라인 Chrome의 390 × 844, DPR 2에서 첫 화면을 7초간 회전해 여름 57.6 FPS(403프레임), 겨울 56.8 FPS(398프레임)를 측정했다. 두 지붕과 도로 보정을 포함한 오프라인 HTML은 470,784바이트다. 플롯 가장자리의 수면 교차 구간은 한 번만 계산하고, 폰 원경에서는 한 픽셀보다 작은 지붕·외벽 장식을 생략한다.

좌표 지정은 WGS84 경도·위도 순서이며 칠한 면이 기준점을 포함할 때 적용한다. 무대와 정류장의 종류, 두 곳의 생략, 세 건물의 연결과 노랑 점 두 개의 대상 도로를 기록했다. 같은 입력을 다시 가져와 동일한 GeoJSON을 확인했다. `render.mjs`에서 `--at 동쪽m,북쪽m`은 플롯 중심에서 잰 좌표이며 `--pitch`는 고도각이다. 확대 검증 지점은 무대 `112,178`, 정류장 `-120,148`, 공학관 서쪽 주차장 `-78,101`이다. [노천극장](shots/field/stage-roof-spring-yaw110-x12.png) · [버스 정류장](shots/field/bus-roof-spring-yaw-70-x12.png) · [공학관 서쪽 주차장](shots/field/engineering-parking-spring-bird-x9.png)

Windows에서 기존 생성 파일의 접근이 거부되면 가져오기는 새 GeoJSON과 검사용 그림을 `pocket-campus/work/field-import/`에 보존하고 경로를 출력한다. 이 경우 `python pocket-campus/build.py --overrides pocket-campus/work/field-import/campus-overrides.geojson`으로 같은 지도를 빌드할 수 있다. 기존 파일을 쓸 수 있는 계정에서 `python pocket-campus/paint.py import`를 실행하면 표준 경로에 저장한다.

## 건물 안 정보와 검색

- `?select=husaeng`으로 건물을 연다. `?q=4207`은 인문경상관 2층, `?q=0212`는 백년관 2층, `?q=6B01`은 학생회관 지하 1층, `?q=2214-1`은 교양관 2층을 선택한다. 건물명·식당명과 등록된 시설도 검색할 수 있다. 호실은 SPEC의 번호 규칙으로 해석하며 실재 호실 목록이나 실내 평면을 뜻하지 않는다.
- `?open&time=12:00&day=0`은 일요일 정오의 정규 식당 시간표를 적용한다. 시간대는 한국 기준이며 0은 일요일이다. 개점 시각을 포함하고 마감 시각은 제외한다. 금요일 별도 마감과 끼니 사이의 공백을 반영한다. 주말 정보가 없는 식당은 **운영 미확인**으로 표시한다. 영업 중인 식당과 24시간 쿱스켓 편의점을 별도 목록으로 표시하며 두 목록에 등장하는 모든 건물을 지도에 강조한다. 일요일 23:59에는 식당 0곳, 편의점 5곳이다. 지점을 누르면 해당 층이 열린다. 카페는 요일별 시간이 미확인이라 층별 시설에서 안내한다.
- 시각·요일을 생략하면 한국의 현재 시각을 따른다. `?still`은 시간 진행과 카메라 보간을 생략한다. 기본 계절은 한국 현재 월로 정하며, 식당 시계를 바꿔도 계절은 유지된다.
- 후생관 1층과 2층, 기숙사식당은 SPEC에서 확인한 입구 안내를 쓴다. 위치를 특정할 수 없는 입구는 미확인으로 남겼다. 기숙사식당은 G동(Gaon Plaza) 1층이며 지도 강조는 제2기숙사 단지 단위다. 영업 표시는 2026년 2학기 정규 시간표 기준이다. 임시 주말 운영은 원자료의 기간 메모로 남기고 방학·공휴일의 별도 영업은 확정하지 않았다.
- 자연과학관 지하층, 학생회관 및 인문경상관의 현장 층수 등 SPEC 7장의 확인 사항은 유지된다. 왕산문화예술관과 세향관은 층수 미확인을 표시하며 모델에는 시제품의 추정 층수를 썼다.

## 랜드마크와 조사 기록

전체 형태가 다른 본관과 리모델링 특징이 뚜렷한 두 강의동을 골랐다. 각 부분은 OSM 외곽선 안을 나누어 만들었다. `ccw`로 면 방향을 통일하고 닫힌 `block` 및 `planOrder`로 낮은 동과 높은 동의 앞뒤 관계를 그린다. 나머지 건물은 `city.json`의 공공건물·주거동 등 스타일 규칙을 사용한다.

| 건물 | 그림에 반영한 특징 | 현장·설계 자료 |
|---|---|---|
| 백년관 | 운동장 쪽 곡선 열주, 낮은 강의동과 높은 연구 타워, 유리 외벽. 전체 높이는 대장의 다목적관에서 읽는다. | [aoa architects 설계 설명·사진](https://www.aoaarchitects.com/campuscolonnadehufs) |
| 어문학관 | 두 날개와 가운데 푸른 커튼월, 층별 띠 | [월간 WINDOOR 어문학관 현장 취재·사진](https://www.windoor.co.kr/news/articleView.html?idxno=889) |
| 인문경상관 | 긴 외곽선을 따라 이어지는 수평 루버와 양 끝의 징크 패널 | [월간 WINDOOR 인문경상관 현장 취재·사진](https://www.windoor.co.kr/news/articleView.html?idxno=877) |

외관 자료는 재료·색·형태의 정성적 참고에 사용했다. 세부 치수가 확인되지 않은 부재의 위치·간격·부분 높이, 창·지붕의 세부, 나머지 건물의 재료와 색은 **일러스트**다. 사진이나 타사 지도 이미지를 페이지에 넣거나 지오메트리로 따라 그리지 않았다.

## 계절과 행사

봄의 연두색 수관, 여름의 젖은 길과 비, 가을 단풍, 겨울 낙엽수 가지와 상록수를 그린다. 3~5월·6~8월·9~11월·12~2월을 각각 한 계절로 정했다. 기상청의 한국 기후 설명을 참고했다. 장면 속 수종 비율, 잎 색, 그날의 강수와 옷차림은 실제 관측 결과와 구별한 일러스트다. [기상청 한국 기후특성](https://www.weather.go.kr/w/climate/statistics/korea.do)

**전기 학위수여식**을 정기 행사로 담았다. 2026년 2월 글로벌캠퍼스 학부 행사는 백년관 컨퍼런스홀에서 열렸고, 다음 전기 학위수여식도 2027년 2월 학사일정에 실렸다. 행사 선택 시 백년관 1층으로 이동한다. 장소는 2026년 행사 기준이며 겨울 나무와 보행자는 일러스트다. [외대학보 1112호 1면](https://e-book.hufs.ac.kr/src/viewer/download.php?host=main&no=1&site=20260305_143038#page=1) · [한국외대 2026학년도 학사일정](https://e-book.hufs.ac.kr/src/viewer/download.php?host=main&no=1&site=studentlifeguide2026#page=4) · [컨퍼런스홀 시설 안내](https://flex.hufs.ac.kr/ois/12357/subview.do)

## 렌더와 성능 재현

공유 카드의 미리보기는 저장소 루트에서 `node pocket-campus/render.mjs pocket-campus/index.html --og-image`로 재생성한다. 최종 HTML에 내장된 봄 장면에서 모든 건물 외곽과 지붕이 들어오게 구도를 맞춘다. 지도 이름표와 조작 패널을 제외한 그림만 1200×630 JPEG로 저장한다. [공유 카드 그림](og-image.jpg)

저장소 루트에서 실행한다. Node 22 이상과 Chrome 또는 Chromium이 필요하다. 다른 설치 경로는 `$env:CHROME`으로 지정한다. 스킬의 렌더 스크립트를 Windows 파일 URL·오프라인 모드·정확한 뷰포트·실제 표시 프레임 집계에 맞췄다. 격리된 헤드리스 Chrome의 임시 프로필과 TEMP/TMP는 `pocket-campus/work/tmp/`에 생성한다.

```powershell
$map = 'pocket-campus/index.html'
$render = 'pocket-campus/render.mjs'
$shots = 'pocket-campus/shots'
node $render $map --size 1280x820 --view iso,bird --season spring,summer,autumn,winter --query still --out $shots --verify
node $render $map --size 390x844 --view selected --season spring --query 'select=husaeng&time=12:00&day=3&still' --prefix phone --out $shots
node $render $map --size 390x844 --view iso,notes,list-end --season winter --query still --prefix phone --out $shots --verify
node $render $map --size 390x844 --view iso --season winter --query 'open&time=23:59&day=0&still' --prefix phone-night --out $shots
node $render $map --size 390x844 --view parking --season spring --query still --prefix phone --out $shots
node $render $map --size 1280x820 --view parking --season spring --query still --out pocket-campus/work/streets
node $render $map --size 1280x820 --view selected --season graduation --query still --out pocket-campus/work/measure
foreach ($building in 'baeknyeon','eomun','inmun') {
    $views = (0,60,120,180,240,300,'bird' | ForEach-Object { "close-$building-$_" }) -join ','
    node $render $map --view $views --size 1280x820 --season spring --query still --out "$shots/landmarks"
}
foreach ($view in 'parking','iso') {
    foreach ($season in 'summer','winter') {
        node $render $map --size 390x844 --dpr 2 --season $season --view $view --fps --out pocket-campus/work/streets
    }
}
```

Chrome에서 네트워크를 끄고 `file://`로 확인했다. [shots](shots/)에는 계절별 iso·bird 8장과 폰의 첫 화면·후생관 선택·일요일 밤 영업 목록·주차장 확대·지도 노트·목록 끝 고지 6장이 있다. 랜드마크별 여섯 방향과 고각 렌더는 `shots/landmarks/`에 로컬로 생성하고 Git에서 제외한다. 행사 확인 렌더는 `work/measure/`에 둔다.

1280×820과 390×844에서 입력 이벤트로 가운데 버튼·왼쪽 버튼·휠·이동 한계를 검사하고, 폰에서 두 손가락 이동·핀치를 검사했다. 이동 전후 같은 지점의 화면 변화량이 손의 이동량과 1 CSS 픽셀 이내로 일치하는지 확인했다. 첫 화면에서 17곳의 이름표가 서로 또는 조작 버튼과 겹치지 않는지, 건물 모서리·지붕이 모두 지도 안에 있는지, 축소 후 플롯의 네 모서리가 보이는지, ⌂을 누르면 원래 시점이 복원되는지 검사했다. 오프라인 링크, 강의실·식당 검색, 금요일 마감 시각, 일요일 밤의 식당 0곳·편의점 5곳과 백년관 3층 선택, 회전·확대 뒤 포인터 선택도 확인했다.

| 390×844 · DPR 2 | 여름 회전 | 겨울 회전 |
|---|---:|---:|
| 이전 버전 첫 화면 (48b48e5의 기록) | 52.3 FPS (366프레임) | 55.4 FPS (388프레임) |
| 이번 버전 첫 화면 | 55.5 FPS (389프레임) | 54.6 FPS (382프레임) |
| 이번 버전 주차장 최대 확대 | 55.4 FPS (388프레임) | 56.8 FPS (398프레임) |

현장 보정 전 HTML은 373,169바이트였다. Windows 헤드리스 Chrome의 동일한 렌더러에서 GPU 가속을 끄고 각 표의 시점에서 카메라 목표각을 32ms마다 2°씩 바꿨다. 준비 시간 1.5초 후 실제 표시한 프레임을 7초 동안 셌다. 실물 휴대폰 GPU·발열에 따른 성능은 미측정이다.

폰에서는 회전 중 지도 그림의 픽셀 배율을 1, 정지 시 최대 1.5로 두고 건물 이름표는 최대 2로 그린다. 워커가 다음 각도를 그리는 동안 완성된 프레임을 표시한다. 폰의 유휴 상태에서는 초당 한 번 갱신하고 숨긴 탭과 정지 모드의 유휴 상태에서는 렌더링을 멈춘다.

1,450m 플롯을 유지하면서 OSM 숲·공원 폴리곤에 고정 난수로 나무를 배치했다. 원본 prep의 추정 나무 1,100그루 중 화면에 그리는 수를 데스크톱 531그루, 폰 266그루로 정했고 보행 경로는 7개다. 먼 나무는 계절별 작은 그림으로 그린다. 근접 시 수관을 상세하게 그리며, 원경에서는 화면 한 픽셀보다 작은 포장 질감을 생략한다. 위치가 확인되지 않은 보트는 생략했다. 숲 경계, 길, 물, 건물 외곽선은 OSM에 근거하며 나무 한 그루의 위치, 운동장 선, 보행자의 이동은 예시다.

## 비공식 지도 · 라이선스와 출처

이 지도는 재학생 개인이 만든 비공식·비영리 프로젝트입니다. 한국외국어대학교와 제휴·후원·승인 관계가 없으며, 내용이 틀리거나 바뀔 수 있으니 공식 정보는 학교 누리집에서 확인하세요. [한국외국어대학교](https://www.hufs.ac.kr/)

제목에는 ‘비공식’을 표시하고, 같은 고지문을 지도 노트와 전체 건물 목록 끝에 싣는다. 제목 아이콘은 접힌 지도와 위치 핀을 그린 자체 SVG다.

- **OSM 지도 데이터** — © OpenStreetMap contributors, ODbL 1.0. 건물 외곽선은 2026-10-28에 추출했다. `work/osm.json`은 2026-12-05에 추출했고 원본 기준 시각은 11:27:09 UTC다. 이 스냅샷과 `index.html`의 OSM 파생 장면 데이터에도 ODbL 1.0이 적용된다. 도로·주차 통로와 건물 외곽선의 원본은 OpenStreetMap이다. 선택적으로 추가하는 도로·주차장·건물 보정은 작성자의 현장 지식에서 오며 같은 ODbL 1.0을 따른다. [데이터 출처](../data/README.md) · [OpenStreetMap 저작권 안내](https://www.openstreetmap.org/copyright) · [ODbL 1.0 전문](https://opendatacommons.org/licenses/odbl/1-0/)
- **층별 용도** — 국토교통부 건축물대장 정보 서비스(공공데이터포털). 2026-10-28에 조회한 건축HUB 표제부와 층별개요를 사용한다. 포털의 이용허락범위는 ‘제한 없음’이다. [공공데이터포털 서비스 안내](https://www.data.go.kr/data/15134735/openapi.do)
- **그림 엔진** — Pocket City by April Zhu(수정본 포함). 엔진과 이 그림의 이용 조건은 PolyForm Noncommercial 1.0.0이다. 배포 HTML의 주석 머리말과 화면의 지도 노트에 출처와 고지를 실었다. [Pocket City](https://april-zhu.com/pocketcity) · [PolyForm Noncommercial 1.0.0](https://polyformproject.org/licenses/noncommercial/1.0.0/) · [동봉 LICENSE](LICENSE)

```text
Required Notice: Copyright (c) 2026 April Zhu (Pocket City and Pocket Nature: the engines, page, scripts, references and examples;
Colorfigures and iso-glow, on which the drawing kit is based). https://april-zhu.com/pocketcity
```

