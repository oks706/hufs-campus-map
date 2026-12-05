# 한국외대 글로벌캠퍼스 지도 (비공식)

한국외국어대학교 글로벌캠퍼스(용인)를 손그림 느낌의 입체 지도로 보여 주는 웹 페이지입니다. 건물 안의 식당과 강의실이 몇 층, 어느 입구 쪽에 있는지와 지금 문을 연 식당을 휴대폰에서 바로 찾을 수 있습니다.

> 이 지도는 재학생 개인이 만든 비공식·비영리 프로젝트입니다. 한국외국어대학교와 제휴·후원·승인 관계가 없습니다. 내용이 틀리거나 바뀔 수 있으니, 공식 정보는 [학교 누리집](https://www.hufs.ac.kr/)에서 확인하세요.

**지도 보기:** https://oks706.github.io/hufs-campus-map/

<p>
  <img src="pocket-campus/shots/index-spring-iso.png" alt="봄의 글로벌캠퍼스 전체 지도" width="68%">
  <img src="pocket-campus/shots/phone-spring-selected.png" alt="휴대폰에서 건물을 고른 화면" width="28%">
</p>

## 할 수 있는 것

- 건물 17곳(기숙사 같은 단지 포함)을 눌러 층별 용도와 건물 안 식당을 봅니다.
- 강의실 번호나 건물·식당 이름으로 찾습니다.
- 지금 영업 중인 식당을 모아 봅니다. 24시간 매장도 들어 있습니다.
- 봄·여름·가을·겨울로 계절을 바꿔 봅니다.
- 조작은 다음과 같고, ⌂ 버튼을 누르면 처음 화면으로 돌아갑니다.
  - 휴대폰: 한 손가락으로 돌리고, 두 손가락으로 옮기거나 확대합니다.
  - PC: 드래그로 돌리고, 휠로 확대하고, 휠 버튼을 누른 채 끌어 옮깁니다.

주소 뒤에 붙이는 옵션입니다.

| 옵션 | 하는 일 |
|---|---|
| `?select=husaeng` | 건물을 골라서 엽니다. 건물 id는 `prototype/campus-data.js`에 있습니다. |
| `?q=4207` | 강의실 번호나 이름을 찾습니다. |
| `?open` | 지금 영업 중인 식당 목록을 엽니다. |
| `?time=12:30&day=1` | 시각과 요일(0이 일요일)을 바꿔 영업 여부를 봅니다. |
| `?still` | 움직임 없이 그립니다. |

## 만든 과정

1. **기획.** 학교 캠퍼스 지도는 평면 그림뿐이고, 건물 안의 식당이나 강의실 위치는 나와 있지 않습니다. 그래서 "어느 건물 몇 층, 어느 입구"를 휴대폰에서 빨리 찾는 지도를 기획했습니다. 2026 AI 캠퍼스 바이브코딩 경진대회(한국외대 × 네이버클라우드)에 기획서로 냈던 아이디어입니다. 수상작은 아니고, 대회가 끝난 뒤 개인 프로젝트로 이어서 만들었습니다.
2. **데이터.** 건물 외곽선과 도로는 OpenStreetMap에서, 층수와 층별 용도는 국토교통부 건축물대장 공개 API에서 가져왔습니다. 식당, 영업시간, 강의실 번호 규칙은 직접 조사해 [SPEC.md](SPEC.md)에 정리했습니다.
3. **첫 시제품.** three.js로 3D 지도([prototype/](prototype/))를 만들어, 건물을 고르고 층별로 보는 흐름을 먼저 확인했습니다.
4. **지도 다시 그리기.** April Zhu의 [Pocket City](https://april-zhu.com/pocketcity) 스킬로 캠퍼스를 손그림 등각 지도로 그렸습니다. 그 위에 건물 패널, 층별 식당, 강의실 검색, 영업 중 목록을 얹었습니다([pocket-campus/](pocket-campus/)).
5. **AI와 나눠 맡기.** 작업은 이렇게 나눴습니다.
   - 코드는 OpenAI Codex가 작성했습니다.
   - Claude Code는 작업 지시서를 쓰고 결과를 검토했습니다.
   - 약관과 공개 데이터 조사는 Claude API의 웹 검색으로 했습니다.
6. **현장 보정.** OpenStreetMap에 없거나 틀린 도로·주차장·건물은 이렇게 고쳤습니다.
   - 위에서 내려다본 평면도를 만들고, 고칠 곳을 그림판에서 색으로 칠합니다.
   - 칠한 자리를 좌표로 바꿔 지도에 넣는 도구(`pocket-campus/paint.py`)를 만들었습니다.
   - 색은 다섯 가지입니다: 빨강은 주차장, 파랑은 차도, 초록은 보행로, 노랑은 지우기, 보라는 건물입니다.
7. **지킨 원칙.**
   - 네이버·카카오·구글 지도 이미지는 따라 그리지 않았습니다.
   - 국토지리정보원 측량성과는 쓰지 않았습니다.
   - 학교 교표와 로고는 쓰지 않았습니다.
   - 학교 누리집에서 자료를 자동으로 가져오지 않습니다.

## 직접 실행하기

- **보기만 할 때:** `pocket-campus/index.html`을 브라우저로 엽니다. 파일 하나로 되어 있어 인터넷 없이도 열립니다.
- **다시 빌드할 때:** 다음이 필요합니다.
  - Python 3.9 이상과 shapely, numpy, scipy, pillow
  - Pocket City 스킬. 기본 위치는 `~/.codex/skills/pocket-city`이고, 다른 곳에 있으면 `--skill`로 경로를 알려 줍니다.

  ```
  python pocket-campus/build.py
  ```
- **확인용 렌더:** Node 18 이상과 Chrome으로 `pocket-campus/render.mjs`를 씁니다. 자세한 방법은 [pocket-campus/README.md](pocket-campus/README.md)에 있습니다.
- **현장 보정:**
  1. `python pocket-campus/paint.py sheet`로 칠할 평면도를 만듭니다.
  2. 고칠 곳을 칠한 그림을 `pocket-campus/paint/painted.png`로 저장합니다.
  3. `python pocket-campus/paint.py import`를 실행하고, 다시 빌드합니다.
- **건축물대장 다시 받기:** [공공데이터포털](https://www.data.go.kr/data/15134735/openapi.do)에서 받은 인증키를 `.env`의 `DATA_GO_KR_KEY`에 넣고, `python tools/fetch_floors.py`를 실행합니다.

## 폴더

| 폴더 | 내용 |
|---|---|
| `pocket-campus/` | 지금 쓰는 지도: 빌드 스크립트, 캠퍼스 화면, 현장 보정 도구, 렌더 |
| `prototype/` | three.js 3D 시제품과 캠퍼스 데이터(`campus-data.js`) |
| `data/` | OpenStreetMap 건물 외곽선, 건축물대장, 현장 보정 데이터 |
| `tools/` | 건축물대장을 받는 스크립트 |
| `SPEC.md` | 요구사항과 조사한 캠퍼스 정보 |

## 출처와 라이선스

폴더마다 라이선스가 다릅니다. 자세한 내용은 [LICENSE.md](LICENSE.md)에 있습니다.

- **지도 엔진과 `pocket-campus/`:** [Pocket City](https://april-zhu.com/pocketcity) by April Zhu를 바탕으로 했습니다. PolyForm Noncommercial 1.0.0이라 **비상업적 용도로만** 쓸 수 있습니다.
- **지도 데이터:** © [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors, ODbL 1.0
- **층별 용도:** 국토교통부 건축물대장 정보 서비스(공공데이터포털)
- **시제품:** [three.js](https://threejs.org/) (MIT)
