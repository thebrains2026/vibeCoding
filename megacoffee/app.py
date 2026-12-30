"""2단계: mega.csv를 읽어 지역별 분포를 그래프로 보여주는 창 프로그램"""
import csv
import math
import platform
import sys
import tkinter as tk
from collections import Counter
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

import matplotlib
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure

# 한글과 마이너스 기호가 깨지지 않게 설정
FONTS = {"Windows": "Malgun Gothic", "Darwin": "AppleGothic"}
matplotlib.rcParams["font.family"] = FONTS.get(platform.system(), "NanumGothic")
matplotlib.rcParams["axes.unicode_minus"] = False

# exe로 실행하면 exe가 있는 폴더, 아니면 이 파일이 있는 폴더에서 CSV를 찾음
if getattr(sys, "frozen", False):
    BASE_DIR = Path(sys.executable).parent
else:
    BASE_DIR = Path(__file__).parent
CSV_FILE = BASE_DIR / "mega.csv"

# 주소의 첫 단어가 아래 글자로 시작하면 해당 시·도로 통일
SIDO_NAMES = {
    "서울": "서울", "경기": "경기", "인천": "인천", "강원": "강원",
    "광주": "광주", "대전": "대전", "대구": "대구", "부산": "부산",
    "울산": "울산", "세종": "세종", "경남": "경남", "경상남": "경남",
    "경북": "경북", "경상북": "경북", "전남": "전남", "전라남": "전남",
    "전북": "전북", "전라북": "전북", "충남": "충남", "충청남": "충남",
    "충북": "충북", "충청북": "충북", "제주": "제주",
}


def split_region(address):
    """주소에서 (시·도, 시·군·구)를 뽑기. 모르면 '확인필요'"""
    words = address.split()
    if not words:
        return "확인필요", "확인필요"
    second = words[1] if len(words) > 1 else ""

    if words[0].startswith("전남광주"):  # 통합특별시 주소는 광주/전남으로 나눔
        sido = "광주" if second in ("동구", "서구", "남구", "북구", "광산구") else "전남"
    else:
        sido = next((v for k, v in SIDO_NAMES.items() if words[0].startswith(k)),
                    "확인필요")

    if sido == "세종":
        return sido, "세종시"
    sigungu = second if second.endswith(("시", "군", "구")) else "확인필요"
    return sido, sigungu


def load_data():
    """CSV를 읽어 매장 목록 만들기"""
    with open(CSV_FILE, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    for row in rows:
        row["sido"], row["sigungu"] = split_region(row["address"])
        try:
            lat, lon = float(row["latitude"]), float(row["longitude"])
            # 우리나라 범위를 벗어난 좌표는 누락으로 처리
            ok = 33 <= lat <= 39 and 124 <= lon <= 132
        except ValueError:
            ok = False
        row["point"] = (lon, lat) if ok else None
    return rows


class App:
    def __init__(self, root, rows):
        self.rows = rows
        root.title("메가커피 지역별 분포 분석")
        root.geometry("1100x750")

        top = ttk.Frame(root, padding=8)
        top.pack(fill="x")
        for text, command in [("시·도별 막대", self.bar_sido),
                              ("시·군·구별 막대", self.bar_sigungu),
                              ("비율 원그래프", self.pie),
                              ("분포 산점도", self.scatter),
                              ("밀집도 히트맵", self.heatmap),
                              ("PNG 저장", self.save)]:
            ttk.Button(top, text=text, command=command).pack(side="left", padx=3)

        sidos = sorted({r["sido"] for r in rows})
        self.sido = tk.StringVar(value="서울" if "서울" in sidos else sidos[0])
        box = ttk.Combobox(top, textvariable=self.sido, values=sidos,
                           state="readonly", width=10)
        box.pack(side="left", padx=8)
        box.bind("<<ComboboxSelected>>", lambda event: self.bar_sigungu())

        no_point = sum(r["point"] is None for r in rows)
        unknown = sum("확인필요" in (r["sido"], r["sigungu"]) for r in rows)
        ttk.Label(root, padding=(8, 0), text=(
            f"전체 매장 {len(rows):,}곳 | 좌표 누락 {no_point}곳 | "
            f"주소 확인필요 {unknown}곳")).pack(anchor="w")

        self.figure = Figure(figsize=(11, 7))
        self.canvas = FigureCanvasTkAgg(self.figure, master=root)
        self.canvas.get_tk_widget().pack(fill="both", expand=True)
        self.bar_sido()

    def new_axes(self, title):
        """기존 그래프를 지우고 새 그래프 준비"""
        self.figure.clear()
        ax = self.figure.add_subplot()
        ax.set_title(title, fontsize=15)
        return ax

    def show(self):
        self.figure.tight_layout()
        self.canvas.draw()

    def draw_bar(self, counter, title):
        ax = self.new_axes(title)
        names, values = zip(*counter.most_common())
        bars = ax.bar(names, values, color="#f5b800")
        ax.bar_label(bars, fontsize=8)
        ax.set_ylabel("매장 수")
        ax.tick_params(axis="x", labelrotation=60 if len(names) > 12 else 0)
        self.show()

    def bar_sido(self):
        self.draw_bar(Counter(r["sido"] for r in self.rows), "시·도별 매장 수")

    def bar_sigungu(self):
        sido = self.sido.get()
        counter = Counter(r["sigungu"] for r in self.rows if r["sido"] == sido)
        self.draw_bar(counter, f"{sido} 시·군·구별 매장 수")

    def pie(self):
        ax = self.new_axes("시·도별 매장 비율 (3% 미만은 기타)")
        data, etc = {}, 0
        for name, n in Counter(r["sido"] for r in self.rows).most_common():
            if n / len(self.rows) < 0.03:
                etc += n
            else:
                data[name] = n
        if etc:
            data["기타"] = etc
        ax.pie(list(data.values()), labels=list(data), autopct="%.1f%%",
               startangle=90, counterclock=False)
        self.show()

    def points(self):
        """좌표가 있는 매장의 (경도 목록, 위도 목록)"""
        pts = [r["point"] for r in self.rows if r["point"]]
        if not pts:
            messagebox.showinfo("알림", "좌표가 있는 매장이 없습니다.")
            return None
        return list(zip(*pts))

    def map_axes(self, ax):
        ax.set_xlabel("경도")
        ax.set_ylabel("위도")
        ax.set_aspect(1 / math.cos(math.radians(36)))  # 지도 가로세로 비율 보정

    def scatter(self):
        data = self.points()
        if data is None:
            return
        ax = self.new_axes("매장 위치 분포")
        ax.scatter(*data, s=5, alpha=0.4, color="#d35400")
        self.map_axes(ax)
        self.show()

    def heatmap(self):
        data = self.points()
        if data is None:
            return
        ax = self.new_axes("매장 밀집도")
        hb = ax.hexbin(*data, gridsize=45, cmap="YlOrRd", mincnt=1, bins="log")
        self.figure.colorbar(hb, ax=ax, label="칸당 매장 수 (로그 눈금)")
        self.map_axes(ax)
        self.show()

    def save(self):
        path = filedialog.asksaveasfilename(defaultextension=".png",
                                            filetypes=[("PNG 이미지", "*.png")])
        if path:
            self.figure.savefig(path, dpi=150, bbox_inches="tight")
            messagebox.showinfo("저장 완료", path)


def main():
    root = tk.Tk()
    try:
        rows = load_data()
        if not rows:
            raise ValueError("mega.csv에 데이터가 없습니다.")
    except (OSError, ValueError, KeyError) as error:
        root.withdraw()
        messagebox.showerror("데이터 오류", f"mega.csv를 확인하세요.\n{error}")
        root.destroy()
        return
    App(root, rows)
    root.mainloop()


if __name__ == "__main__":
    main()
