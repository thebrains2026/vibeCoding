"""1단계: 메가커피 공식 홈페이지 '매장찾기'에서 매장 정보를 모아 CSV로 저장"""
import csv
import time
from pathlib import Path
from urllib.robotparser import RobotFileParser

import requests
from bs4 import BeautifulSoup

# True: 서울의 구 3곳만 시험 수집 / False: 전국 수집
TEST_MODE = False

SITE = "https://www.mega-mgccoffee.com"
BASE = SITE + "/store/find"
SIDO_LIST = ["서울", "경기", "인천", "강원", "광주", "대전", "대구", "부산", "울산",
             "세종", "경남", "경북", "전남", "전북", "충남", "충북", "제주"]
FOLDER = Path(__file__).parent  # 이 파이썬 파일이 있는 폴더
FIELDS = ["name", "address", "phone", "latitude", "longitude"]
AGENT = "Mozilla/5.0 (study project)"

session = requests.Session()
session.headers["User-Agent"] = AGENT


def check_robots():
    """robots.txt에서 수집을 막고 있는지 확인"""
    res = session.get(SITE + "/robots.txt", timeout=15)
    if res.status_code == 404:  # robots.txt가 없는 경우
        return
    res.raise_for_status()
    robots = RobotFileParser()
    robots.parse(res.text.splitlines())
    for page in ("/store_area_search.php", "/store.php"):
        if not robots.can_fetch(AGENT, BASE + page):
            raise SystemExit(f"robots.txt가 수집을 허용하지 않습니다: {page}")


def request(method, url, **kwargs):
    """1초 쉬고 요청. 실패하면 3번까지 다시 시도"""
    for attempt in range(1, 4):
        time.sleep(1)
        try:
            res = session.request(method, url, timeout=15, **kwargs)
            res.raise_for_status()
            return res
        except requests.RequestException as error:
            print(f"  요청 실패 {attempt}/3: {error}")
    return None


def get_sigungu(sido):
    """시·도 안의 시·군·구 목록 가져오기"""
    res = request("GET", BASE + "/store_area_search.php",
                  params={"store_area_name": sido})
    if res is None:
        return []
    soup = BeautifulSoup(res.text, "html.parser")
    items = soup.select("li.store_area_search_list")
    names = [li.get("data-sigungu", "").strip() for li in items]
    return sorted({n for n in names if n})


def clean(value):
    """빈 값과 '-'는 빈칸으로 통일"""
    text = str(value or "").strip()
    return "" if text == "-" else text


def get_stores(sigungu):
    """시·군·구의 매장 목록 가져오기. 실패하면 None"""
    res = request("POST", BASE + "/store.php", data={"sigungu": sigungu})
    if res is None:
        return None
    try:
        return res.json().get("positions") or []
    except ValueError:
        print("  응답이 JSON 형식이 아닙니다.")
        return None


def save(filename, rows):
    with open(FOLDER / filename, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)


def main():
    check_robots()
    stores = {}  # 매장 번호(idx)를 열쇠로 써서 중복 제거
    failed = []

    for sido in (["서울"] if TEST_MODE else SIDO_LIST):
        districts = get_sigungu(sido)
        if not districts:
            failed.append(sido)
            continue
        if TEST_MODE:
            districts = districts[:3]

        for sigungu in districts:
            found = get_stores(sigungu)
            if found is None:
                failed.append(f"{sido} {sigungu}")
                continue
            print(f"{sido} {sigungu}: {len(found)}곳")
            for s in found:
                row = {
                    "name": clean(s.get("store_name2")),
                    "address": clean(s.get("store_address")),
                    "phone": clean(s.get("store_tel")),
                    "latitude": clean(s.get("store_lat")),
                    "longitude": clean(s.get("store_lng")),
                }
                if row["latitude"] == "0" or row["longitude"] == "0":
                    row["latitude"] = row["longitude"] = ""
                key = s.get("idx") or (row["name"], row["address"])
                stores[key] = row

    rows = list(stores.values())
    if not rows:
        raise SystemExit("수집된 매장이 없습니다. 사이트 구조가 바뀌었을 수 있습니다.")

    filename = "mega_test.csv" if TEST_MODE else "mega.csv"
    save(filename, rows)
    missing = [r for r in rows if not r["latitude"] or not r["longitude"]]
    save("missing.csv", missing)

    print(f"\n완료: {len(rows)}곳 저장 ({filename}), 좌표 누락 {len(missing)}곳")
    if failed:
        print("주의! 수집하지 못한 지역:", ", ".join(failed))


if __name__ == "__main__":
    main()
