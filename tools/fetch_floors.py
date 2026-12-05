"""Download floor counts and per-floor uses of the HUFS Global Campus buildings from the national building register (건축물대장).

Needs DATA_GO_KR_KEY in .env: the data.go.kr 일반 인증키 (Decoding 값 권장, Encoding 값도 동작),
approved (활용신청) for 국토교통부_건축HUB_건축물대장정보 서비스 (https://www.data.go.kr/data/15134735/openapi.do).
API details: OpenAPI활용가이드 (건축HUB 건축물대장 1.0).

The campus sits on several lots of 왕산리 (CAMPUS_LOTS, found by scanning all 왕산리 lots for 교육연구시설 on
2026-10-28; 일반 lot 232, 956 and others belong to other schools). This fetches the 표제부 and 층별개요 of each lot.

Usage: python tools/fetch_floors.py
Writes data/building-register.json and prints one line per building (동).
"""
import collections
import datetime
import json
import pathlib
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

ROOT = pathlib.Path(__file__).resolve().parent.parent
BASE = "https://apis.data.go.kr/1613000/BldRgstHubService/"
SIGUNGU = "41461"  # 경기도 용인시 처인구
BJDONG = "25321"  # 모현읍 왕산리 (법정동코드 4146125321, code.go.kr)
AREA = "경기도 용인시 처인구 모현읍 왕산리"
# (platGbCd, bun, ji): platGbCd 1 = 산, 0 = 일반
CAMPUS_LOTS = [("1", "0039", "0084"), ("1", "0055", "0003"), ("1", "0055", "0004"), ("1", "0082", "0001"),
               ("1", "0084", "0001"), ("1", "0085", "0000"), ("1", "0089", "0000"), ("0", "0157", "0000")]

sys.stdout.reconfigure(encoding="utf-8")
sys.stderr.reconfigure(encoding="utf-8")


def service_key():
    env = ROOT / ".env"
    if env.exists():
        for line in env.read_text(encoding="utf-8").splitlines():
            if line.startswith("DATA_GO_KR_KEY="):
                return line.split("=", 1)[1].strip()
    sys.exit(".env 파일에 DATA_GO_KR_KEY=발급받은키 를 넣어 주세요.")


def call(op, key, params):
    """Return (items, totalCount). Uses XML: JSON requests often get 503 or an empty body from this gateway."""
    k = key if "%" in key else urllib.parse.quote(key, safe="")  # an Encoding key is already percent-encoded
    url = f"{BASE}{op}?serviceKey={k}&" + urllib.parse.urlencode(params)
    body = ""
    for attempt in range(4):
        try:
            with urllib.request.urlopen(url, timeout=30) as resp:
                body = resp.read().decode("utf-8")
        except urllib.error.HTTPError as e:
            if e.code < 500:
                raise
        if body.strip():
            break
        time.sleep(2 ** attempt)
    else:
        sys.exit("API가 계속 빈 응답이나 503을 돌려줍니다. 잠시 뒤 다시 실행해 주세요.")
    time.sleep(0.2)  # stay well under the 30 tps limit
    try:
        root = ET.fromstring(body)
    except ET.ParseError:
        sys.exit(f"XML이 아닌 응답입니다.\n{body[:400]}")
    if root.tag == "OpenAPI_ServiceResponse":  # gateway-level error (key not registered, quota exceeded, ...)
        sys.exit(f"API 호출 오류: {root.findtext('.//returnAuthMsg') or root.findtext('.//errMsg')}")
    if root.findtext("header/resultCode") not in (None, "00"):
        sys.exit(f"API 오류: {root.findtext('header/resultMsg')}")
    items = [{c.tag: (c.text or "").strip() for c in item} for item in root.iter("item")]
    return items, int(root.findtext("body/totalCount") or 0)


def fetch(op, key, parcel):
    items, page = [], 1
    while True:
        got, total = call(op, key, {"sigunguCd": SIGUNGU, "bjdongCd": BJDONG, **parcel, "numOfRows": 100, "pageNo": page})
        items += got
        if not got or len(items) >= total:
            return items
        page += 1


def floor_key(f):
    n = int(f.get("flrNo") or 0)
    return -n if f.get("flrGbCdNm") == "지하" else n


def main():
    key = service_key()
    titles, floors = [], collections.defaultdict(list)
    for gb, bun, ji in CAMPUS_LOTS:
        lot = {"platGbCd": gb, "bun": bun, "ji": ji}
        titles += [t for t in fetch("getBrTitleInfo", key, lot) if "교육연구" in t.get("mainPurpsCdNm", "")]
        for f in fetch("getBrFlrOulnInfo", key, lot):
            floors[f.get("mgmBldrgstPk")].append(f)
    for t in titles:
        t["floors"] = sorted(floors.get(t["mgmBldrgstPk"], []), key=floor_key)

    out = ROOT / "data" / "building-register.json"
    out.write_text(json.dumps({
        "source": "국토교통부 건축HUB 건축물대장정보 서비스 (표제부 getBrTitleInfo, 층별개요 getBrFlrOulnInfo)",
        "retrieved": datetime.date.today().isoformat(),
        "area": f"{AREA} 캠퍼스 지번 {len(CAMPUS_LOTS)}곳, 주용도 교육연구시설",
        "buildings": titles,
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(titles)}개 동, {out.relative_to(ROOT)}에 저장")
    for t in sorted(titles, key=lambda t: (t["platGbCd"], t["bun"], t["ji"], t.get("dongNm", ""))):
        uses = " / ".join(
            f"{'B' if f.get('flrGbCdNm') == '지하' else ''}{f.get('flrNo')}:{(f.get('etcPurps') or f.get('mainPurpsCdNm') or '')[:24]}"
            for f in t["floors"])
        lot = f"{'산' if t['platGbCd'] == '1' else ''}{int(t['bun'])}-{int(t['ji'])}"
        print(f"- {lot} {t.get('dongNm') or '(이름 없음)'} | 지상 {t.get('grndFlrCnt')} 지하 {t.get('ugrndFlrCnt')}"
              f" | {t.get('totArea')}㎡ | 사용승인 {t.get('useAprDay') or '-'}\n    {uses[:300]}")


if __name__ == "__main__":
    main()
