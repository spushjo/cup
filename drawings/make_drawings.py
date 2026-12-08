"""Генератор эскизных чертежей SVG. Геометрия берётся из calc/params.py, чтобы чертежи и расчёты не расходились.

Координаты плана: x — с запада на восток (вдоль блока), y — с севера на юг (вглубь). Начало — пересечение осей 1 и А.
Высоты: ±0,000 — чистый пол птичника.
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "calc"))
import params as P  # noqa: E402

W_SHEET, H_SHEET = 1600, 1131
FONT = "Arial, Helvetica, sans-serif"

# ------------------------------------------------------------------ геометрия (м)
SB = P.SERVICE_X                    # 2,4
GX = P.GRID_X                       # 3,0
CW = P.CORR_W                       # 1,4
DEPTH = P.CORR_W + P.GRID_Y         # 7,4
WT = P.WALL_T                       # 0,2
PT = 0.12                           # перегородка коридор/птичник
EL = {"grade": -0.925, "pile_top": -0.425, "sill_top": -0.225, "floor": 0.0, "slats": P.PIT_H, "ceil": P.H_IN,
      "attic": P.H_IN + 0.15, "roof_n": P.H_IN + 0.15 + 0.35 + 0.22, "roof_s": P.H_IN + 0.15 + 1.55 + 0.22}


def module_x(i):
    """Левая ось модуля i (1..)."""
    return SB + (i - 1) * GX


# ------------------------------------------------------------------ SVG-примитивы
class Svg:
    def __init__(self, w=W_SHEET, h=H_SHEET):
        self.w, self.h = w, h
        self.items = []

    def add(self, s):
        self.items.append(s)

    def line(self, x1, y1, x2, y2, cls="thin", extra=""):
        self.add(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" class="{cls}" {extra}/>')

    def rect(self, x, y, w, h, cls="thin", extra=""):
        if w < 0:
            x, w = x + w, -w
        if h < 0:
            y, h = y + h, -h
        self.add(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" class="{cls}" {extra}/>')

    def circle(self, x, y, r, cls="thin", extra=""):
        self.add(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r:.1f}" class="{cls}" {extra}/>')

    def path(self, d, cls="thin", extra=""):
        self.add(f'<path d="{d}" class="{cls}" {extra}/>')

    def poly(self, pts, cls="thin", extra=""):
        p = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
        self.add(f'<polygon points="{p}" class="{cls}" {extra}/>')

    def pline(self, pts, cls="thin", extra=""):
        p = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
        self.add(f'<polyline points="{p}" class="{cls}" fill="none" {extra}/>')

    def text(self, x, y, s, size=11, anchor="start", weight="normal", rot=0, cls="txt", fill=None):
        tr = f' transform="rotate({rot} {x:.1f} {y:.1f})"' if rot else ""
        f = f' fill="{fill}"' if fill else ""
        s = str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        self.add(f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" text-anchor="{anchor}" '
                 f'font-weight="{weight}" class="{cls}"{f}{tr}>{s}</text>')

    def mtext(self, x, y, lines, size=11, lh=None, anchor="start", weight="normal"):
        lh = lh or size * 1.3
        for i, s in enumerate(lines):
            self.text(x, y + i * lh, s, size, anchor, weight)

    def arrow(self, pts, cls="air_w"):
        p = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
        self.add(f'<polyline points="{p}" class="{cls}" fill="none" marker-end="url(#arr_{cls})"/>')

    def save(self, name, title):
        defs = f"""<defs>
<style>
 .txt {{ font-family: {FONT}; fill: #111; }}
 .thick {{ stroke: #111; stroke-width: 2.2; fill: none; }}
 .wall {{ stroke: #111; stroke-width: 1.4; fill: url(#h_ins); }}
 .wallsolid {{ stroke: #111; stroke-width: 1.4; fill: #d9d9d9; }}
 .thin {{ stroke: #111; stroke-width: 0.8; fill: none; }}
 .hair {{ stroke: #555; stroke-width: 0.5; fill: none; }}
 .dash {{ stroke: #111; stroke-width: 0.8; fill: none; stroke-dasharray: 6 3; }}
 .axis {{ stroke: #b00; stroke-width: 0.6; fill: none; stroke-dasharray: 14 3 2 3; }}
 .dim {{ stroke: #333; stroke-width: 0.6; fill: none; }}
 .equip {{ stroke: #0a4d8c; stroke-width: 1.0; fill: #e7f0fa; }}
 .equipline {{ stroke: #0a4d8c; stroke-width: 1.2; fill: none; }}
 .heat {{ stroke: #b03000; stroke-width: 1.0; fill: #fde3d6; }}
 .slat {{ stroke: #555; stroke-width: 0.8; fill: url(#h_slat); }}
 .ins {{ stroke: #333; stroke-width: 0.6; fill: url(#h_ins); }}
 .wood {{ stroke: #6b3d12; stroke-width: 0.8; fill: #f3dfc2; }}
 .steel {{ stroke: #333; stroke-width: 0.8; fill: #9aa3ab; }}
 .ground {{ stroke: none; fill: url(#h_ground); }}
 .film {{ stroke: #0a7a2a; stroke-width: 1.2; fill: none; stroke-dasharray: 4 2; }}
 .mesh {{ stroke: #555; stroke-width: 1.0; fill: none; stroke-dasharray: 1 2; }}
 .air_w {{ stroke: #1565c0; stroke-width: 1.6; fill: none; }}
 .air_s {{ stroke: #e65100; stroke-width: 1.6; fill: none; stroke-dasharray: 7 3; }}
 .wire {{ stroke: #111; stroke-width: 1.0; fill: none; }}
 .bus {{ stroke: #6a1b9a; stroke-width: 1.6; fill: none; }}
 .box {{ stroke: #111; stroke-width: 1.0; fill: #fff; }}
 .boxg {{ stroke: #111; stroke-width: 1.0; fill: #f1f1f1; }}
 .stage1 {{ stroke: #111; stroke-width: 1.2; fill: #cfe3cf; }}
 .stage2 {{ stroke: #111; stroke-width: 1.2; fill: #fff0c2; }}
 .stage4 {{ stroke: #111; stroke-width: 1.2; fill: #f4d6d6; }}
 .pile89 {{ stroke: #111; stroke-width: 1; fill: #fff; }}
 .pile108 {{ stroke: #111; stroke-width: 1; fill: #111; }}
</style>
<pattern id="h_ins" width="10" height="6" patternUnits="userSpaceOnUse">
 <path d="M0,3 Q2.5,0 5,3 T10,3" stroke="#999" stroke-width="0.6" fill="none"/></pattern>
<pattern id="h_slat" width="6" height="6" patternUnits="userSpaceOnUse">
 <path d="M0,0 L0,6 M3,0 L3,6" stroke="#999" stroke-width="0.6"/></pattern>
<pattern id="h_ground" width="8" height="8" patternUnits="userSpaceOnUse">
 <path d="M0,8 L8,0" stroke="#8a6d3b" stroke-width="0.7"/></pattern>
<marker id="arr_air_w" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto"><path d="M0,0 L8,4 L0,8 z" fill="#1565c0"/></marker>
<marker id="arr_air_s" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto"><path d="M0,0 L8,4 L0,8 z" fill="#e65100"/></marker>
<marker id="arr_thin" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto"><path d="M0,0 L8,4 L0,8 z" fill="#111"/></marker>
<marker id="arr_wire" markerWidth="7" markerHeight="7" refX="6" refY="3.5" orient="auto"><path d="M0,0 L7,3.5 L0,7 z" fill="#111"/></marker>
<marker id="arr_bus" markerWidth="7" markerHeight="7" refX="6" refY="3.5" orient="auto"><path d="M0,0 L7,3.5 L0,7 z" fill="#6a1b9a"/></marker>
</defs>"""
        body = "\n".join(self.items)
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{self.h}" '
               f'viewBox="0 0 {self.w} {self.h}">\n<title>{title}</title>\n{defs}\n'
               f'<rect x="0" y="0" width="{self.w}" height="{self.h}" fill="#fff"/>\n{body}\n</svg>\n')
        with open(os.path.join(HERE, name), "w", encoding="utf-8") as f:
            f.write(svg)
        print("saved", name)


def frame(s, sheet_code, sheet_title, scale_note, sheet_no):
    s.rect(40, 15, s.w - 55, s.h - 30, "thick")
    x0, y0, w, h = s.w - 15 - 640, s.h - 15 - 110, 640, 110
    s.rect(x0, y0, w, h, "thick")
    s.line(x0, y0 + 30, x0 + w, y0 + 30, "thin")
    s.line(x0, y0 + 62, x0 + w, y0 + 62, "thin")
    s.line(x0 + 470, y0 + 30, x0 + 470, y0 + h, "thin")
    s.line(x0 + 560, y0 + 30, x0 + 560, y0 + h, "thin")
    s.text(x0 + 8, y0 + 20, "Модульный автономный курятник 100→400 несушек (ЛПХ). Эскизная документация", 13, weight="bold")
    tl = wrap(f"{sheet_code}. {sheet_title}", 66)
    if len(tl) == 1:
        s.text(x0 + 8, y0 + 51, tl[0], 13, weight="bold")
    else:
        s.text(x0 + 8, y0 + 44, tl[0], 11.5, weight="bold")
        s.text(x0 + 8, y0 + 58, " ".join(tl[1:]), 11.5, weight="bold")
    s.text(x0 + 8, y0 + 80, scale_note, 10)
    s.text(x0 + 8, y0 + 97, "Не является проектной документацией по ГОСТ Р 21.101. Несущие конструкции и электроустановка —", 9.5)
    s.text(x0 + 8, y0 + 108, "проверка и подпись специалистов с допуском (см. док. 01 и 09).", 9.5)
    s.text(x0 + 478, y0 + 50, "Стадия", 10)
    s.text(x0 + 515, y0 + 80, "Эскиз", 12, anchor="middle")
    s.text(x0 + 568, y0 + 50, "Лист", 10)
    s.text(x0 + 600, y0 + 85, str(sheet_no), 16, anchor="middle", weight="bold")
    s.text(x0 + 478, y0 + 103, "08.12.2026", 10)


def dim_h(s, x1, x2, y, text=None, ext_from=None, size=10):
    """Горизонтальный размер в координатах листа, засечки 45°."""
    s.line(x1 - 6, y, x2 + 6, y, "dim")
    for x in (x1, x2):
        s.line(x - 4, y + 4, x + 4, y - 4, "thin")
        if ext_from is not None:
            s.line(x, ext_from, x, y + (4 if ext_from > y else -4), "hair")
    t = text if text is not None else f"{round(abs(x2 - x1) / s.scale * 1000):d}"
    s.text((x1 + x2) / 2, y - 3, t, size, "middle")


def dim_v(s, y1, y2, x, text=None, ext_from=None, size=10):
    s.line(x, y1 - 6, x, y2 + 6, "dim")
    for y in (y1, y2):
        s.line(x - 4, y + 4, x + 4, y - 4, "thin")
        if ext_from is not None:
            s.line(ext_from, y, x + (4 if ext_from > x else -4), y, "hair")
    t = text if text is not None else f"{round(abs(y2 - y1) / s.scale * 1000):d}"
    s.text(x - 3, (y1 + y2) / 2, t, size, "middle", rot=-90)


def axis_bubble(s, x, y, label):
    s.circle(x, y, 10, "thin", 'fill="#fff"')
    s.text(x, y + 4, label, 11, "middle", "bold")


def level_mark(s, x, y, value, left=False):
    d = -1 if left else 1
    s.pline([(x, y), (x + d * 6, y - 7), (x - d * 6, y - 7), (x, y)], "thin")
    s.line(x, y - 7, x + d * 60, y - 7, "thin")
    txt = ("±0,000" if abs(value) < 1e-6 else f"{value:+.3f}".replace(".", ","))
    s.text(x + d * 8, y - 10, txt, 10, "end" if left else "start")


def leader(s, x1, y1, x2, y2, label, size=10, anchor="start"):
    s.circle(x1, y1, 1.8, "thin", 'fill="#111"')
    s.line(x1, y1, x2, y2, "hair")
    s.line(x2, y2, x2 + (90 if anchor == "start" else -90), y2, "hair")
    s.text(x2 + (2 if anchor == "start" else -2), y2 - 3, label, size, anchor)


# ================================================================== А-01: этапы и участок
def sheet_stages():
    s = Svg()
    s.scale = 34.0
    frame(s, "А-01", "Схема размещения и этапы расширения 1 → 2 → 4 модуля", "Масштаб условный, размеры в мм", 1)
    s.text(60, 45, "Этапы расширения блока (вид в плане, север вверху)", 15, weight="bold")
    # Север
    s.path("M1500,60 L1510,95 L1500,88 L1490,95 Z", "thin", 'fill="#111"')
    s.text(1500, 55, "С", 14, "middle", "bold")
    y_top = 95
    stages = [(1, "Шаг 1: отсек + 1 модуль, 100 гол.", "stage1"), (2, "Шаг 2: + модуль 2, 200 гол.", "stage2"),
              (4, "Шаг 4: + модули 3, 4, 400 гол.", "stage4")]
    for k, (n, title, cls) in enumerate(stages):
        ox, oy = 110, y_top + k * 300
        sc = s.scale
        s.text(ox - 40, oy - 12, title, 13, weight="bold")
        # отсек
        s.rect(ox, oy, SB * sc, DEPTH * sc, "boxg")
        s.text(ox + SB * sc / 2, oy + DEPTH * sc / 2, "Отсек", 10, "middle")
        s.text(ox + SB * sc / 2, oy + DEPTH * sc / 2 + 12, "+8 °C", 10, "middle")
        for i in range(1, n + 1):
            x = ox + module_x(i) * sc
            stage_cls = "stage1" if i == 1 else ("stage2" if i == 2 else "stage4")
            s.rect(x, oy + CW * sc, GX * sc, P.GRID_Y * sc, stage_cls)
            s.rect(x, oy, GX * sc, CW * sc, "box")
            s.text(x + GX * sc / 2, oy + (CW + P.GRID_Y / 2) * sc, f"М{i}", 14, "middle", "bold")
            s.text(x + GX * sc / 2, oy + (CW + P.GRID_Y / 2) * sc + 15, "100 гол.", 10, "middle")
        s.text(ox + (SB + n * GX / 2) * sc, oy + CW * sc / 2 + 4, "коридор 1,4 м", 9, "middle")
        L = SB + n * GX
        # временный торец
        xe = ox + L * sc
        s.line(xe, oy - 4, xe, oy + DEPTH * sc + 4, "thick", 'stroke="#c62828" stroke-width="4"')
        s.text(xe + 8, oy + 20, "временный торец", 10)
        s.text(xe + 8, oy + 33, "(обшивка-комплект", 10)
        s.text(xe + 8, oy + 46, "переносится)", 10)
        if n < 4:
            nx = 4 if n == 2 else 2
            s.rect(xe, oy + 0, (nx - n) * GX * sc, DEPTH * sc, "dash")
            s.text(xe + (nx - n) * GX * sc / 2, oy + DEPTH * sc - 10, "резерв площадки", 10, "middle")
        dim_h(s, ox, ox + L * sc, oy + DEPTH * sc + 25, f"{round(L * 1000)}", oy + DEPTH * sc)
        dim_v(s, oy, oy + DEPTH * sc, ox - 22, f"{round(DEPTH * 1000)}", ox)
    # пояснения справа
    x = 760
    s.text(x, 110, "Принцип модульности", 14, weight="bold")
    lines = [
        "Блок растёт на восток шагом 3,0 м. Отсек (вход, санпропускник, щит, яйцесклад) строится один раз.",
        "Интерфейсы модуля: коридор 1,4 м (продолжение), магистраль воды ПП 20 под потолком птичника,",
        "кабельный лоток в коридоре, шина RS-485 (шлейф), линия 230 В от щита ЩР-1 по 3 группы на модуль.",
        "Временная торцевая стена — это несущая поперечная стена будущего модуля: под ней сразу 6 свай 108.",
        "При расширении снимают наружную обшивку торца (комплект: мембрана, рейка, 50 мм минваты, профлист)",
        "и переносят на новый торец. Птица в соседнем модуле остаётся за глухой утеплённой стеной.",
        "Стройплощадка нового модуля отделяется от действующего коридора временной плёночной перегородкой.",
    ]
    s.mtext(x, 135, lines, 11, 16)
    s.text(x, 270, "Размещение на участке (ориентиры, сверить с ПЗЗ)", 14, weight="bold")
    lines = [
        "Длинная сторона — запад–восток, птичники обращены на юг (вентиляторы и приток — южная стена),",
        "коридор и низкий свес кровли — на север (снег сходит на северную сторону, вход с запада).",
        "До границы соседнего участка — не менее 4 м (ориентир из СП 53.13330.2019, для ЛПХ/ИЖС действуют ПЗЗ).",
        "До колодца/скважины питьевой воды — компостная площадка не ближе 20 м (оценка, сверить с СанПиН 2.1.3684-21).",
        "Резерв площадки на восток: 12,0 м под модули 2–4 + 3 м проезд. Общий габарит при 4 модулях 14,4 × 7,4 м.",
        "Ввод: кабель ВБбШв 5×6 в траншее 0,7 м и вода ПЭ Ø32 в траншее ≥1,8 м от дома (принято по 40 м).",
        "Компостная площадка 6 м² (2 секции под навесом) — с подветренной стороны, ≥ 15 м от жилья.",
        "Площадка у западного входа: тамбур, дезбарьер; генератор с АВР в укрытии в 2 м от стены, выхлоп от двери.",
    ]
    s.mtext(x, 295, lines, 11, 16)
    # схема участка
    ox, oy, sc = 830, 450, 14
    s.text(760, oy - 15, "Схема участка (пример, М условный)", 13, weight="bold")
    s.rect(ox - 50, oy, 46 * sc, 30 * sc, "dash")
    s.text(ox - 45, oy + 14, "граница участка (пример)", 9)
    hx, hy = ox, oy + 9 * sc
    s.rect(hx, hy, 10 * sc, 9 * sc, "boxg")
    s.text(hx + 5 * sc, hy + 4.5 * sc, "Жилой дом", 10, "middle")
    s.text(hx + 5 * sc, hy + 4.5 * sc + 13, "щит, вода", 9, "middle")
    kx, ky = hx + 22 * sc, oy + 6 * sc
    s.rect(kx, ky, (SB + GX) * sc, DEPTH * sc, "stage1")
    s.rect(kx + (SB + GX) * sc, ky, 3 * GX * sc, DEPTH * sc, "dash")
    s.text(kx + 2, ky - 4, "курятник шаг 1 → 4", 9)
    s.pline([(hx + 10 * sc, hy + 3 * sc), (kx - 0.5 * sc, hy + 3 * sc), (kx - 0.5 * sc, ky + 1.0 * sc), (kx, ky + 1.0 * sc)],
            "thin", 'stroke="#c62828" stroke-dasharray="5 3"')
    s.text(hx + 11 * sc, hy + 3 * sc - 4, "кабель + вода (в смете 40 м)", 9)
    cx, cy = kx + 12 * sc, oy + 20 * sc
    s.rect(cx, cy, 3 * sc, 2 * sc, "box")
    s.text(cx + 1.5 * sc, cy + 2 * sc + 12, "компост 6 м²", 9, "middle")
    s.path(f"M{ox - 30},{oy + 28 * sc} l12,-10", "thin")
    s.text(ox - 40, oy + 29 * sc + 12, "въезд (корм, вывоз помёта)", 9)
    s.save("A-01_этапы_и_участок.svg", "А-01 Этапы расширения и размещение")


# ================================================================== А-02: план
def bird_room(s, ox, oy, sc, i, detail=True):
    xm = module_x(i)

    def X(x):
        return ox + (xm + x) * sc

    def Y(y):
        return oy + y * sc
    rx0, rx1 = WT / 2, GX - WT / 2            # внутренние грани по x
    ry0, ry1 = CW + PT / 2, DEPTH - WT / 2    # внутренние грани по y
    # настил
    s.rect(X(rx0), Y(ry0), P.SLAT_X * sc, P.SLAT_Y * sc, "slat")
    # насесты
    for k in range(P.PERCH_ROWS):
        yy = ry0 + 0.5 + k * 0.3
        s.line(X(rx0 + 0.05), Y(yy), X(rx0 + P.SLAT_X - 0.05), Y(yy), "thin", 'stroke="#6b3d12" stroke-width="1.6"')
    # ниппельная линия между насестами 4 и 5
    yn = ry0 + 0.5 + 3 * 0.3 + 0.15
    s.line(X(rx0 + 0.05), Y(yn), X(rx0 + P.SLAT_X - 0.05), Y(yn), "equipline", 'stroke-width="2.4"')
    for k in range(10):
        s.circle(X(rx0 + 0.15 + k * 0.2), Y(yn), 2.0, "equip")
    # гнёзда (в плане видны как полоса 0,35 вглубь птичника + лоток 0,15 в коридор)
    s.rect(X(rx0), Y(ry0), P.SLAT_X * sc, 0.35 * sc, "equip", 'fill="#cfe0f3"')
    for k in range(1, P.NEST_COLS):
        s.line(X(rx0 + k * P.NEST_W), Y(ry0), X(rx0 + k * P.NEST_W), Y(ry0 + 0.35), "equipline")
    s.rect(X(rx0), Y(CW - PT / 2 - 0.15), P.SLAT_X * sc, 0.15 * sc, "equip")
    # дверь в перегородке (открывается внутрь птичника), петли у гнёзд
    dx0, dx1 = rx0 + P.SLAT_X, rx1
    s.rect(X(dx0), Y(CW - PT / 2), (dx1 - dx0) * sc, PT * sc, "box")
    s.line(X(dx0), Y(ry0), X(dx0), Y(ry0 + P.DOOR_W), "thin")
    s.path(f"M{X(dx0 + P.DOOR_W):.1f},{Y(ry0):.1f} A{P.DOOR_W * sc:.1f},{P.DOOR_W * sc:.1f} 0 0 1 {X(dx0):.1f},{Y(ry0 + P.DOOR_W):.1f}",
           "hair")
    # вытяжной EC-вентилятор Ø160 (стояк у восточной стены, забор с h 0,9 м)
    s.circle(X(rx1 - 0.12), Y(ry0 + 1.0), 0.08 * sc, "equip", 'fill="#fff"')
    s.text(X(rx1 - 0.12), Y(ry0 + 1.0) + 3, "В1", 8, "middle")
    # аварийная шахта Ø110 в центре потолка
    s.circle(X(GX / 2), Y(4.4), 0.055 * sc, "equip", 'fill="#fff" stroke-dasharray="2 1"')
    s.text(X(GX / 2) + 8, Y(4.4) + 3, "Ш", 9)
    # южная стена: нагреватели, приточные клапаны (над ними), осевые вентиляторы
    for xc in (0.5, 2.3):
        s.rect(X(xc - 0.25), Y(ry1 - 0.12), 0.5 * sc, 0.1 * sc, "heat")
        s.rect(X(xc - 0.15), Y(ry1) - 2, 0.3 * sc, 4, "box", 'stroke="#1565c0"')
    for xc in (1.0, 2.0):
        s.rect(X(xc - 0.17), Y(ry1 - 0.06), 0.34 * sc, 0.06 * sc + WT * sc, "equip", 'fill="#ffe0b2"')
    # съёмный щит выгрузки помёта (h 0–0,9, под осевыми вентиляторами)
    s.rect(X(1.0), Y(ry1) - 2, 1.0 * sc, WT * sc + 4, "box", 'stroke="#2e7d32" stroke-width="1.6" stroke-dasharray="4 2" fill="none"')
    # кормушки
    for xc, yc in ((0.75, 4.9), (2.05, 4.9), (0.75, 6.2), (2.05, 6.2)):
        s.circle(X(xc), Y(yc), 0.2 * sc, "equip")
    # решётка-клапан перегородки (над гнёздами, h 1,9–2,3)
    s.rect(X(0.85), Y(CW - PT / 2) - 3, 0.4 * sc, PT * sc + 6, "box", 'stroke="#e65100" stroke-width="1.6"')
    # датчик WB-MSW на западной стене h 1,5
    s.rect(X(rx0), Y(4.6), 0.1 * sc, 0.12 * sc, "box", 'fill="#6a1b9a"')
    # водопровод под потолком вдоль перегородки (сквозной транзит через поперечные стены)
    s.line(X(0), Y(ry0 + 0.06), X(GX), Y(ry0 + 0.06), "thin", 'stroke="#00838f" stroke-width="1.6" stroke-dasharray="8 2 2 2"')
    if detail:
        s.text(X(GX / 2), Y(5.55), f"Птичник М{i}", 12, "middle", "bold")
        s.text(X(GX / 2), Y(5.55) + 14, "16,2 м², 100 гол.", 10, "middle")


def sheet_plan():
    s = Svg()
    sc = 92.0
    s.scale = sc
    frame(s, "А-02", "План на отм. ±0,000 (отсек + модули 1–2) с технологическим оборудованием",
          "М 1:50 при печати A1 (условно 1 м = 92 px). Размеры в мм", 2)
    ox, oy = 175, 185
    n = 2
    L = SB + n * GX

    def X(x):
        return ox + x * sc

    def Y(y):
        return oy + y * sc
    # оси
    xs = [0, SB] + [module_x(i) + GX for i in range(1, n + 1)]
    for k, x in enumerate(xs):
        s.line(X(x), Y(-0.75), X(x), Y(DEPTH + 0.75), "axis")
        axis_bubble(s, X(x), Y(-0.75) - 10, str(k + 1))
    for lab, y in (("А", 0), ("Б", CW), ("В", DEPTH)):
        s.line(X(-0.6), Y(y), X(L + 0.6), Y(y), "axis")
        axis_bubble(s, X(-0.6) - 10, Y(y), lab)
    # наружные стены
    s.rect(X(-WT / 2), Y(-WT / 2), L * sc + WT * sc, WT * sc, "wall")                     # север
    s.rect(X(-WT / 2), Y(DEPTH - WT / 2), L * sc + WT * sc, WT * sc, "wall")             # юг
    s.rect(X(-WT / 2), Y(-WT / 2), WT * sc, DEPTH * sc + WT * sc, "wall")                # запад
    s.rect(X(L - WT / 2), Y(-WT / 2), WT * sc, DEPTH * sc + WT * sc, "wall", 'stroke="#c62828" stroke-width="2.4"')  # врем. торец
    # поперечные стены
    for i in range(1, n):
        s.rect(X(module_x(i) + GX - WT / 2), Y(WT / 2), WT * sc, (DEPTH - WT) * sc, "wall")
    s.rect(X(SB - WT / 2), Y(CW + PT / 2), WT * sc, (DEPTH - CW - PT / 2 - WT / 2) * sc, "wall")  # отсек / М1 (ниже коридора)
    # перегородка коридор / птичники
    s.rect(X(SB), Y(CW - PT / 2), n * GX * sc, PT * sc, "wallsolid")
    # отсек: тамбур
    s.rect(X(WT / 2), Y(CW - 0.05), (1.2 - WT / 2) * sc, 0.1 * sc, "wallsolid")
    s.rect(X(1.2 - 0.05), Y(WT / 2), 0.1 * sc, (CW - WT / 2) * sc, "wallsolid")
    s.rect(X(WT / 2), Y(CW + 0.05), (SB - WT) * sc, 0.0, "hair")
    # перегородка отсек/коридор частично: от тамбура до осей — коридор открыт в отсек (чистая зона)
    # наружная дверь (запад), дверь тамбур→чистая зона
    s.rect(X(-WT / 2) - 1, Y(0.25), WT * sc + 2, 0.9 * sc, "box")
    s.path(f"M{X(WT / 2):.1f},{Y(0.25):.1f} A{0.9 * sc:.1f},{0.9 * sc:.1f} 0 0 1 {X(WT / 2 + 0.9):.1f},{Y(1.15):.1f}", "hair")
    s.line(X(WT / 2), Y(0.25), X(WT / 2 + 0.9 * math.cos(math.radians(10))), Y(0.25 + 0.9 * math.sin(math.radians(10))), "hair")
    s.rect(X(1.2 - 0.05) - 1, Y(0.35), 0.1 * sc + 2, 0.8 * sc, "box")
    s.path(f"M{X(1.25):.1f},{Y(0.35):.1f} A{0.8 * sc:.1f},{0.8 * sc:.1f} 0 0 1 {X(1.25 + 0.8):.1f},{Y(1.15):.1f}", "hair")
    # скамья-барьер в тамбуре
    s.rect(X(0.85), Y(0.15), 0.25 * sc, 1.15 * sc, "equip", 'fill="#fff3e0"')
    s.text(X(0.97), Y(0.75), "скамья-барьер", 8, "middle", rot=-90)
    s.rect(X(0.15), Y(1.0), 0.6 * sc, 0.3 * sc, "equip", 'fill="#e8f5e9"')
    s.text(X(0.45), Y(1.18), "дезковрик", 8, "middle")
    s.text(X(0.6), Y(0.15) + 12, "Тамбур", 10, "middle", "bold")
    s.text(X(0.6), Y(0.15) + 24, "«грязная» зона", 8, "middle")
    # оборудование отсека
    eq = [  # x, y, w, h, label
        (0.15, 1.55, 0.55, 0.45, "мойка + ВН 15 л"),
        (0.15, 2.15, 0.25, 0.8, "ЩР-1"),
        (0.45, 2.15, 0.25, 0.6, "ШАУ"),
        (0.15, 3.1, 0.5, 0.5, "ввод воды"),
        (0.15, 4.2, 0.65, 0.65, "холодильник"),
        (1.55, 1.6, 0.7, 1.4, "стол сортировки"),
        (1.55, 3.15, 0.7, 1.0, "стеллаж тары"),
        (1.0, 6.45, 1.25, 0.75, "подстилка"),
    ]
    for x, y, w, h, lab in eq:
        s.rect(X(x), Y(y), w * sc, h * sc, "equip")
        if w > h:
            s.text(X(x + w / 2), Y(y + h / 2) + 3, lab, 8, "middle")
        else:
            s.text(X(x + w / 2) + 3, Y(y + h / 2), lab, 8, "middle", rot=-90)
    for k in range(3):
        s.circle(X(0.45), Y(5.25 + k * 0.62), 0.29 * sc, "equip")
        s.text(X(0.45), Y(5.25 + k * 0.62) + 3, "корм", 8, "middle")
    s.rect(X(1.3), Y(DEPTH - WT / 2 - 0.12), 0.5 * sc, 0.1 * sc, "heat")
    s.text(X(1.2), Y(4.6), "Сервисный отсек", 12, "middle", "bold")
    s.text(X(1.2), Y(4.6) + 14, "+8 °C, чистая зона", 10, "middle")
    s.text(X(1.2), Y(4.6) + 27, "17,0 м²", 10, "middle")
    # коридор
    s.text(X(SB + n * GX / 2), Y(0.55), "Коридор обслуживания (чистая зона), ≥ +3 °C", 11, "middle", "bold")
    s.rect(X(SB + 1.2), Y(WT / 2), 0.5 * sc, 0.1 * sc, "heat")
    for i in range(1, n + 1):
        for xc in (0.7, 2.3):
            s.rect(X(module_x(i) + xc - 0.2), Y(-WT / 2) - 2, 0.4 * sc, WT * sc + 4, "box", 'stroke="#e65100" stroke-width="1.6"')
        bird_room(s, ox, oy, sc, i)
    # водопровод в отсеке от ввода до М1
    s.pline([(X(0.4), Y(3.1)), (X(0.4), Y(CW + 0.12)), (X(SB), Y(CW + 0.12))], "thin",
            'stroke="#00838f" stroke-width="1.6" stroke-dasharray="8 2 2 2"')
    # размеры
    top = Y(-0.75) - 45
    for a, b in zip(xs[:-1], xs[1:]):
        dim_h(s, X(a), X(b), top, ext_from=Y(-0.75) - 22)
    dim_h(s, X(0), X(L), top - 22, ext_from=None)
    left = X(-0.6) - 50
    dim_v(s, Y(0), Y(CW), left, ext_from=X(-0.6) - 22)
    dim_v(s, Y(CW), Y(DEPTH), left, ext_from=X(-0.6) - 22)
    dim_v(s, Y(0), Y(DEPTH), left - 22)
    # внутренние размеры модуля 1
    xm = module_x(1)
    yb = Y(DEPTH) + 40
    dim_h(s, X(xm + WT / 2), X(xm + WT / 2 + P.SLAT_X), yb - 0, "2100 (гнёзда, настил)")
    dim_h(s, X(xm + WT / 2 + P.SLAT_X), X(xm + GX - WT / 2), yb, "700")
    dim_h(s, X(xm + WT / 2), X(xm + GX - WT / 2), yb + 22, "2800 в свету")
    xr = X(xm + GX) + 0
    dim_v(s, Y(CW + PT / 2), Y(CW + PT / 2 + P.SLAT_Y), X(L) + 40, "2500 настил")
    dim_v(s, Y(CW + PT / 2), Y(DEPTH - WT / 2), X(L) + 64, "5800 в свету")
    dim_v(s, Y(WT / 2), Y(CW - PT / 2), X(L) + 40, "1240")
    # разрез
    xc = X(module_x(1) + GX / 2)
    for yy, d in ((Y(-0.75) - 4, -1), (Y(DEPTH + 0.75) + 4, 1)):
        s.line(xc, yy, xc, yy + d * 18, "thick")
        s.line(xc, yy, xc + 18, yy, "thick", 'marker-end="url(#arr_thin)"')
        s.text(xc - 6, yy + d * 6 + 4, "1", 13, "end", "bold")
    # экспликация
    lx, ly = 1010, 110
    s.text(lx, ly, "Условные обозначения и экспликация", 13, weight="bold")
    legend = [
        ("slat", "Решётчатый настил 2,1×2,5 м на h 0,55 м (под ним яма 2,9 м³ на оцинк. поддоне)"),
        ("perch", "Насесты 40×50, 7 рядов × 2,1 м = 14,7 м (≈15 см/гол.), лестницей 0,9→1,9 м над полом"),
        ("nipple", "Ниппельная линия, 10 ниппелей, регулятор давления, лебёдка"),
        ("nest", "Гнёзда в перегородке: 3 яруса × 7 = 21 (4,8 гол./гнездо), лотки в коридор"),
        ("feeder", "Кормушка бункерная 20 кг, Ø400, 4 шт. на модуль"),
        ("heat", "Конвектор 1,0 кВт с закрытым ТЭН, IP24, 2 шт./модуль (h 0,2–0,65)"),
        ("inlet", "Приточный клапан с противовесом 300×150 под потолком (над конвектором)"),
        ("fan", "Летний осевой вентилятор Ø300 с жалюзи, h 1,05–1,35, 2 шт."),
        ("ec", "В1 — стояк вытяжки EC Ø160, забор с h 0,9 м, выброс над кровлей"),
        ("stack", "Ш — гравитационная шахта Ø110, всегда открыта, забор h 2,2"),
        ("grille", "Летняя решётка 400×400: перегородка (привод с пружиной, без питания открыта) и сев. стена коридора"),
        ("sensor", "Датчик WB-MSW v.4 (t, RH, CO₂, люкс), h 1,5 м, в защитном кожухе"),
        ("water", "Водопровод ПП 20 под потолком птичников (h 2,2), транзит через стены"),
        ("hatch", "Съёмный щит 1,0×0,9 м (h 0–0,9, под вентиляторами) в южной стене — выгрузка помёта"),
    ]
    yy = ly + 22
    for key, txt in legend:
        x = lx
        if key == "slat":
            s.rect(x, yy - 9, 26, 12, "slat")
        elif key == "perch":
            s.line(x, yy - 3, x + 26, yy - 3, "thin", 'stroke="#6b3d12" stroke-width="1.6"')
        elif key == "nipple":
            s.line(x, yy - 3, x + 26, yy - 3, "equipline", 'stroke-width="2.4"')
            s.circle(x + 13, yy - 3, 2, "equip")
        elif key == "nest":
            s.rect(x, yy - 9, 26, 12, "equip", 'fill="#cfe0f3"')
        elif key == "feeder":
            s.circle(x + 13, yy - 3, 7, "equip")
        elif key == "heat":
            s.rect(x, yy - 7, 26, 8, "heat")
        elif key == "inlet":
            s.rect(x, yy - 5, 26, 4, "box", 'stroke="#1565c0"')
        elif key == "fan":
            s.rect(x, yy - 9, 26, 12, "equip", 'fill="#ffe0b2"')
        elif key == "ec":
            s.circle(x + 13, yy - 3, 7, "equip", 'fill="#fff"')
        elif key == "stack":
            s.circle(x + 13, yy - 3, 5, "equip", 'fill="#fff" stroke-dasharray="2 1"')
        elif key == "grille":
            s.rect(x + 4, yy - 9, 18, 12, "box", 'stroke="#e65100" stroke-width="1.6"')
        elif key == "sensor":
            s.rect(x + 8, yy - 9, 10, 12, "box", 'fill="#6a1b9a"')
        elif key == "hatch":
            s.rect(x, yy - 7, 26, 8, "box", 'stroke="#2e7d32" stroke-width="1.6" stroke-dasharray="4 2"')
        elif key == "water":
            s.line(x, yy - 3, x + 26, yy - 3, "thin", 'stroke="#00838f" stroke-width="1.6" stroke-dasharray="8 2 2 2"')
        s.text(x + 34, yy, txt, 10)
        yy += 20
    yy += 10
    s.text(lx, yy, "Примечания", 13, weight="bold")
    notes = [
        "1. Оси 2, 3, 4 — несущие поперечные стены (каркас 50×150, минвата 150), опирание прогонов кровли.",
        "2. Перегородка Б — ненесущая, 50×100 + ОСП 9 с двух сторон; в ней гнёзда, дверь, решётка-клапан.",
        "3. Внутренняя обшивка птичника на 1,2 м от пола — оцинкованный профлист С8 (мойка, грызуны).",
        "4. Единственный наружный вход — дверь в тамбур (ось 1). Двери птичников — только из коридора,",
        "   со смотровым окном 200×300 с сеткой; перед каждой — ванночка с дезраствором.",
        "5. Ось 4 (восток) — временный торец, см. А-01. При шаге 4 оси 5 и 6 добавляются так же.",
        "6. Водопровод проложен через птичники (не через коридор): при отключении питания птичник",
        "   держится выше +7 °C (48 ч при −25 °C), коридор ниже 0 °C через ≈ 12 ч; генератор с АВР включается за 10–30 с.",
        "7. Разрез 1-1 — лист А-03; узлы — лист А-05; сваи и каркас — лист А-04.",
    ]
    s.mtext(lx, yy + 20, notes, 10, 15)
    s.save("A-02_план_модуля.svg", "А-02 План отсека и модулей 1–2")


# ================================================================== А-03: разрез 1-1
def sheet_section():
    s = Svg()
    sc = 88.0
    s.scale = sc
    frame(s, "А-03", "Разрез 1-1 по модулю (север слева). Схема воздухообмена зимой и летом",
          "Условно 1 м = 88 px. Размеры в мм, отметки в м", 3)
    ox, oy0 = 190, 600      # oy0 — уровень ±0,000 на листе

    def X(y):               # координата плана y → x листа
        return ox + y * sc

    def Z(z):
        return oy0 - z * sc
    # грунт
    s.rect(X(-1.0), Z(EL["grade"]), (DEPTH + 2.0) * sc, 2.9 * sc, "ground")
    s.line(X(-1.0), Z(EL["grade"]), X(DEPTH + 1.0), Z(EL["grade"]), "thick")
    # сваи
    for y in (0.0, CW, 4.4, DEPTH):
        s.rect(X(y) - 4.5, Z(EL["pile_top"]), 9, 3.0 * sc, "steel")
        s.line(X(y) - 13, Z(EL["pile_top"] - 2.8), X(y) + 13, Z(EL["pile_top"] - 2.7), "thick")
        s.rect(X(y) - 12, Z(EL["pile_top"]) - 3, 24, 3, "steel")
    level_mark(s, X(-1.0) - 5, Z(EL["grade"]), EL["grade"], left=True)
    level_mark(s, X(DEPTH) + 30, Z(EL["pile_top"] - 3.0), EL["pile_top"] - 3.0)
    s.text(X(DEPTH) + 40, Z(EL["pile_top"] - 3.0) + 14, "низ сваи (2,5 м в грунте; промерзание ≤ 1,8 м; обойма от пучения;", 9)
    s.text(X(DEPTH) + 40, Z(EL["pile_top"] - 3.0) + 26, "в пучинистом грунте — XPS 50 по грунту под зданием и 1 м за периметр)", 9)
    # обвязка, лаги, пол
    s.rect(X(-WT / 2), Z(EL["sill_top"]), (DEPTH + WT) * sc, 0.2 * sc, "wood")   # обвязка (вдоль x — в разрезе сечения)
    s.rect(X(-WT / 2), Z(-0.025), (DEPTH + WT) * sc, 0.2 * sc, "ins")           # лаги 200 + утеплитель 150
    s.line(X(-WT / 2), Z(-0.025), X(DEPTH + WT / 2), Z(-0.025), "thin")
    s.rect(X(-WT / 2), Z(0.0), (DEPTH + WT) * sc, 0.025 * sc, "wood")
    s.line(X(-WT / 2), Z(-0.225) + 1, X(DEPTH + WT / 2), Z(-0.225) + 1, "mesh")
    # цоколь: сетка + профлист до грунта
    for y in (-WT / 2 - 0.03, DEPTH + WT / 2 + 0.03):
        s.line(X(y), Z(-0.225), X(y), Z(EL["grade"] - 0.3), "mesh")
    s.text(X(-0.9), Z(EL["grade"]) - 8, "проветр. подполье 0,5 м,", 9)
    s.text(X(-0.9), Z(EL["grade"]) + 4, "сетка 12×12 заглублена 0,3 м", 9)
    level_mark(s, X(-WT / 2) - 30, Z(0), 0.0, left=True)
    # стены
    h_n = EL["attic"] + 0.35
    h_s = EL["attic"] + 1.55
    s.rect(X(-WT / 2), Z(h_n), WT * sc, (h_n) * sc, "wall")
    s.rect(X(DEPTH - WT / 2), Z(h_s), WT * sc, (h_s) * sc, "wall")
    s.rect(X(CW - PT / 2), Z(EL["ceil"]), PT * sc, EL["ceil"] * sc, "wallsolid")
    # стальная облицовка 1,2 м
    s.line(X(DEPTH - WT / 2) - 2, Z(0), X(DEPTH - WT / 2) - 2, Z(1.2), "thin", 'stroke="#555" stroke-width="2.5"')
    s.line(X(CW + PT / 2) + 2, Z(0), X(CW + PT / 2) + 2, Z(1.2), "thin", 'stroke="#555" stroke-width="2.5"')
    # потолок и утеплитель
    s.rect(X(WT / 2), Z(EL["attic"]), (DEPTH - WT) * sc, 0.15 * sc, "ins")
    s.rect(X(WT / 2), Z(EL["attic"] + 0.05), (DEPTH - WT) * sc, 0.05 * sc, "ins")
    s.line(X(WT / 2), Z(EL["ceil"]), X(DEPTH - WT / 2), Z(EL["ceil"]), "thick")
    level_mark(s, X(-WT / 2) - 30, Z(EL["ceil"]), EL["ceil"], left=True)
    # кровля
    roof = [(X(-0.5), Z(EL["roof_n"] - 0.5 * 1.2 / DEPTH)), (X(DEPTH + 0.5), Z(EL["roof_s"] + 0.5 * 1.2 / DEPTH))]
    s.line(*roof[0], *roof[1], "thick")
    # прогоны (сечения), шаг 0,8 по скату
    n_p = int(math.ceil((DEPTH + 1.0) / 0.8)) + 1
    for k in range(n_p):
        y = -0.5 + k * (DEPTH + 1.0) / (n_p - 1)
        z = EL["roof_n"] + (y) * 1.2 / DEPTH
        s.rect(X(y) - 2.6, Z(z - 0.02), 5.2, 0.2 * sc, "wood")
    level_mark(s, X(-0.5) - 30, Z(EL["roof_n"]), EL["roof_n"], left=True)
    level_mark(s, X(DEPTH + 0.5) + 10, Z(EL["roof_s"]), EL["roof_s"])
    s.mtext(60, 110, ["Профлист НС35-0,5 по прогонам 50×200, шаг 0,8 м", "(опора — поперечные стены), уклон ≈ 9°"], 10, 13)
    s.text(X(3.2), Z(EL["attic"] + 0.55), "Холодный чердак, продух по свесам с сеткой", 10, "middle")
    # пол птичника — подстилка
    s.rect(X(CW + PT / 2), Z(0.1), (DEPTH - CW - PT / 2 - WT / 2) * sc, 0.1 * sc, "thin", 'fill="#f6e7b4"')
    # настил на h 0,55 и яма
    ys0 = CW + PT / 2
    s.rect(X(ys0), Z(P.PIT_H), P.SLAT_Y * sc, 0.05 * sc, "slat")
    for y in (ys0 + 0.05, ys0 + P.SLAT_Y / 2, ys0 + P.SLAT_Y - 0.05):
        s.line(X(y), Z(0), X(y), Z(P.PIT_H), "thin")
    s.rect(X(ys0 + 0.2), Z(0.35), (P.SLAT_Y - 0.4) * sc, 0.25 * sc, "thin", 'fill="#d7c49e" stroke="none"')
    s.text(X(ys0 + P.SLAT_Y / 2), Z(0.18), "пометная яма 0,55 м (≈19 мес.)", 9, "middle")
    level_mark(s, X(ys0 + P.SLAT_Y) + 6, Z(P.PIT_H), P.PIT_H)
    # насесты
    for k in range(P.PERCH_ROWS):
        y = ys0 + 0.5 + k * 0.3
        z = 0.9 + k * (1.9 - 0.9) / (P.PERCH_ROWS - 1)     # лестница 0,9 → 1,9 м над полом
        s.rect(X(y) - 2.5, Z(z), 5, 5, "wood")
    # ниппельная линия
    yn = ys0 + 0.5 + 3 * 0.3 + 0.15
    s.circle(X(yn), Z(P.PIT_H + 0.45), 3, "equip")
    s.line(X(yn), Z(P.PIT_H + 0.45), X(yn), Z(EL["ceil"]), "hair")
    # гнёзда (3 яруса) и лотки в коридор
    for t in range(P.NEST_TIERS):
        zb = 0.60 + t * 0.35
        s.rect(X(ys0), Z(zb + 0.33), 0.35 * sc, 0.33 * sc, "equip", 'fill="#cfe0f3"')
        s.line(X(ys0 + 0.35), Z(zb + 0.05), X(CW - PT / 2 - 0.15), Z(zb), "equipline")
        s.rect(X(CW - PT / 2 - 0.17), Z(zb), 0.17 * sc, 0.06 * sc, "equip")
    s.text(X(ys0 + 0.2), Z(1.85), "гнёзда 3 яруса", 9, "middle")
    # решётка-клапан перегородки над гнёздами
    s.rect(X(CW - PT / 2) - 2, Z(2.3), PT * sc + 4, 0.4 * sc, "box", 'stroke="#e65100" stroke-width="1.8"')
    # летняя решётка в северной стене коридора
    s.rect(X(-WT / 2) - 2, Z(2.2), WT * sc + 4, 0.4 * sc, "box", 'stroke="#e65100" stroke-width="1.8"')
    # конвектор и приточный клапан, вентилятор на южной стене
    yw = DEPTH - WT / 2
    s.rect(X(yw) - 0.1 * sc, Z(0.65), 0.1 * sc, 0.45 * sc, "heat")
    s.rect(X(yw) - 2, Z(2.32), WT * sc + 4, 0.15 * sc, "box", 'stroke="#1565c0" stroke-width="1.8"')
    s.rect(X(yw) - 2, Z(1.35), WT * sc + 4, 0.3 * sc, "equip", 'fill="#ffe0b2"')
    # кормушка
    s.rect(X(5.0) - 0.2 * sc, Z(0.35), 0.4 * sc, 0.06 * sc, "equip")
    s.rect(X(5.0) - 0.1 * sc, Z(0.75), 0.2 * sc, 0.4 * sc, "equip")
    # шахта Ш (в плоскости разреза) и стояк В1 (за плоскостью, пунктир)
    s.rect(X(4.4) - 0.055 * sc, Z(EL["roof_n"] + 4.4 * 1.2 / DEPTH + 1.37), 0.11 * sc, (1.37 + EL["roof_n"] + 4.4 * 1.2 / DEPTH - 2.2) * sc,
           "equip", 'fill="#fff"')
    s.path(f"M{X(4.4) - 12},{Z(5.25)} h24 l-12,-10 z", "thin", 'fill="#ddd"')
    s.text(X(4.4) + 14, Z(5.05), "Ш Ø110, h 3,0 м (+2,2 → +5,2)", 9)
    yv = CW + PT / 2 + 0.9
    s.rect(X(yv) - 0.08 * sc, Z(EL["roof_n"] + yv * 1.2 / DEPTH + 0.6), 0.16 * sc, (EL["roof_n"] + yv * 1.2 / DEPTH + 0.6 - 0.9) * sc,
           "dash")
    s.text(X(yv) - 4, Z(EL["roof_n"] + yv * 1.2 / DEPTH + 0.75), "В1 EC Ø160 (за плоскостью)", 9, "end")
    # стрелки воздуха — зима
    s.arrow([(X(DEPTH + 0.4), Z(2.4)), (X(yw - 0.1), Z(2.4)), (X(4.0), Z(2.3)), (X(2.6), Z(1.9)), (X(2.4), Z(1.3))], "air_w")
    s.arrow([(X(2.6), Z(1.1)), (X(yv + 0.05), Z(0.95))], "air_w")
    s.arrow([(X(4.0), Z(1.6)), (X(4.35), Z(2.1)), (X(4.4), Z(3.2))], "air_w")
    # лето
    s.arrow([(X(-0.7), Z(2.0)), (X(0.6), Z(2.0)), (X(1.2), Z(2.1)), (X(2.0), Z(2.0)), (X(4.5), Z(1.5)), (X(DEPTH - 0.3), Z(1.2)),
             (X(DEPTH + 0.7), Z(1.2))], "air_s")
    # подписи помещений
    s.text(X(0.7), Z(1.0), "Коридор", 11, "middle", "bold")
    s.text(X(0.7), Z(1.0) + 14, "≥ +3 °C", 10, "middle")
    s.text(X(5.6), Z(1.65), "Птичник", 12, "middle", "bold")
    s.text(X(5.6), Z(1.65) + 14, "+10…+20 °C зимой", 10, "middle")
    # размеры
    dim_h(s, X(0), X(CW), Z(EL["grade"]) + 60, ext_from=Z(EL["grade"]))
    dim_h(s, X(CW), X(4.4), Z(EL["grade"]) + 60)
    dim_h(s, X(4.4), X(DEPTH), Z(EL["grade"]) + 60)
    dim_h(s, X(0), X(DEPTH), Z(EL["grade"]) + 82)
    dim_v(s, Z(EL["ceil"]), Z(0), X(DEPTH) + 55)
    dim_v(s, Z(P.PIT_H), Z(0), X(CW) - 25)
    # пояснения
    lx, ly = 1030, 70
    s.text(lx, ly, "Воздухообмен (расчёт — док. 03)", 13, weight="bold")
    s.arrow([(lx, ly + 18), (lx + 40, ly + 18)], "air_w")
    s.mtext(lx + 50, ly + 22, ["Зима: приток через клапаны с противовесом под потолком",
                               "южной стены (смешение с конвекцией нагревателя), вытяжка",
                               "EC-вентилятором В1 с нижней зоны: 107 м³/ч при −25 °C",
                               "(по CO₂ ≤ 2500 ppm), до ≈ 230 м³/ч при 0 °C по влаге.",
                               "Ш — всегда открытая шахта: ≈ 15–30 м³/ч самотягой (0…−25 °C,",
                               "оценка, измерить при ПНР); без питания и генератора — единств. вытяжка."], 10, 14)
    s.arrow([(lx, ly + 118), (lx + 40, ly + 118)], "air_s")
    s.mtext(lx + 50, ly + 122, ["Лето: решётки северной стены коридора → коридор →",
                                "решётка-клапан перегородки (привод 24 В) → птичник →",
                                "2 осевых вентилятора Ø300 южной стены, до 1 800 м³/ч",
                                "(норма 5,5 м³/ч·кг = 1 045 м³/ч на 100 гол.)."], 10, 14)
    s.text(lx, ly + 205, "Состав ограждений (узлы — лист А-05)", 13, weight="bold")
    s.mtext(lx, ly + 225, [
        "Стена (U 0,226): профлист С8 / обрешётка 25 (вент. зазор) / мембрана /",
        "минвата 50 поперёк / минвата 150 в каркасе 50×150 / ПЭ 200 мкм /",
        "ОСП 9 (выше 1,2 м) или оцинк. профлист (до 1,2 м).",
        "Перекрытие (U 0,214): ОСП 9 / ПЭ 200 мкм / минвата 150 + 50 / ветрозащита.",
        "Пол (U 0,278): линолеум 33 кл. с подъёмом 150 / ОСП 22 / ПЭ 200 /",
        "минвата 150 между лагами 50×200 / мембрана / сетка 12×12 / подполье.",
        "Обработка древесины огнебиозащитой II группы."], 10, 14)
    s.text(lx, ly + 345, "Отметки", 13, weight="bold")
    s.mtext(lx, ly + 365, [
        "Чистый пол ±0,000; верх обвязки −0,225; оголовки свай −0,425.",
        "Планировка −0,925 (подполье ≈ 0,5 м); потолок +2,400.",
        f"Кровля по прогонам: север ≈ +{EL['roof_n']:.2f}, юг ≈ +{EL['roof_s']:.2f}; перепад 1,2 м.".replace(".", ",", 2),
        "Свая: 3 000 мм, оголовок 0,5 м над грунтом, заглубление 2,5 м."], 10, 14)
    s.save("A-03_разрез_1-1.svg", "А-03 Разрез 1-1")


# ================================================================== А-04: сваи и каркас
def sheet_piles():
    s = Svg()
    sc = 62.0
    s.scale = sc
    frame(s, "А-04", "Свайное поле на 4 модуля, схема обвязки, лаг, перекрытия и прогонов",
          "Условно 1 м = 62 px. Размеры в мм", 4)
    ox, oy = 120, 130
    n = 4
    L = SB + n * GX

    def X(x):
        return ox + x * sc

    def Y(y):
        return oy + y * sc
    s.text(60, 60, "1. Свайное поле (план). ● — свая 108×3000, лопасть 300; ○ — свая 89×3000, лопасть 250", 13, weight="bold")
    # заливка этапов
    s.rect(X(0), Y(0), (SB + GX) * sc, DEPTH * sc, "stage1", 'opacity="0.45"')
    s.rect(X(SB + GX), Y(0), GX * sc, DEPTH * sc, "stage2", 'opacity="0.45"')
    s.rect(X(SB + 2 * GX), Y(0), 2 * GX * sc, DEPTH * sc, "stage4", 'opacity="0.45"')
    # обвязка вдоль x на 4 линиях
    for y in (0, CW, 4.4, DEPTH):
        s.line(X(0), Y(y), X(L), Y(y), "thin", 'stroke="#6b3d12" stroke-width="3"')
    # сдвоенные балки под поперечными стенами вдоль y
    axes = [0, SB] + [module_x(i) + GX for i in range(1, n + 1)]
    for x in axes:
        s.line(X(x), Y(0), X(x), Y(DEPTH), "thin", 'stroke="#6b3d12" stroke-width="3"')
    # сваи
    cnt = {"89": 0, "108": 0}
    cross_ys = [0.0, 1.4, 2.9, 4.4, 5.9, 7.4]
    plain_ys = [0.0, 1.4, 4.4, 7.4]
    cols = [(0, "89", cross_ys), (1.2, "89", plain_ys), (SB, "108", cross_ys)]
    for i in range(1, n + 1):
        cols.append((module_x(i) + 1.5, "89", plain_ys))
        cols.append((module_x(i) + GX, "108", cross_ys))
    for x, kind, ys in cols:
        for y in ys:
            s.circle(X(x), Y(y), 6.5, "pile108" if kind == "108" else "pile89")
            cnt[kind] += 1
    for k, x in enumerate(axes):
        axis_bubble(s, X(x), Y(-0.6) - 8, str(k + 1))
        s.line(X(x), Y(-0.6), X(x), Y(DEPTH + 0.4), "axis")
    for lab, y in (("А", 0), ("Б", CW), ("В", DEPTH)):
        axis_bubble(s, X(-0.7) - 6, Y(y), lab)
        s.line(X(-0.7), Y(y), X(L + 0.3), Y(y), "axis")
    # размеры
    xs_all = sorted(set([c[0] for c in cols]))
    for a, b in zip(xs_all[:-1], xs_all[1:]):
        dim_h(s, X(a), X(b), Y(DEPTH) + 35, ext_from=Y(DEPTH) + 8)
    dim_h(s, X(0), X(L), Y(DEPTH) + 58)
    for a, b in zip(cross_ys[:-1], cross_ys[1:]):
        dim_v(s, Y(a), Y(b), X(L) + 40, ext_from=X(L) + 8)
    dim_v(s, Y(0), Y(DEPTH), X(L) + 64)
    # подписи этапов
    for xc, lab in (((SB + GX) / 2, "шаг 1"), (SB + 1.5 * GX, "шаг 2"), (SB + 3 * GX, "шаг 4 (М3, М4)")):
        s.text(X(xc), Y(3.65), lab, 13, "middle", "bold")
    # таблица свай
    def piles_step(k):
        n89 = 6 + 4 + 4 * k
        n108 = 6 + 6 * k
        return n89, n108
    tx, ty = 1110, 120
    s.text(tx, ty, "Ведомость свай", 13, weight="bold")
    rows = [("Шаг", "Ø89", "Ø108", "Всего")]
    for k in (1, 2, 4):
        a, b = piles_step(k)
        rows.append((f"{k} мод.", str(a), str(b), str(a + b)))
    for r_i, row in enumerate(rows):
        for c_i, val in enumerate(row):
            s.rect(tx + c_i * 85, ty + 10 + r_i * 22, 85, 22, "box")
            s.text(tx + c_i * 85 + 42, ty + 26 + r_i * 22, val, 11, "middle", "bold" if r_i == 0 else "normal")
    assert piles_step(4) == (cnt["89"], cnt["108"]), (piles_step(4), cnt)
    s.mtext(tx, ty + 115, [
        "Нагрузки (calc/structure.py, предварительно):",
        "свая под поперечной стеной, макс. 41 кН (расч.);",
        "промежуточная свая ≈ 20 кН.",
        "Несущая способность (оценка производителей):",
        "Ø89/250 — 25–35 кН; Ø108/300 — 40–60 кН.",
        "Обязательно: пробное завинчивание 2 свай с",
        "контролем момента; при недоборе — Ø133",
        "или доп. сваи. Решение — инженер (док. 09)."], 10.5, 15)
    # 2. каркас: лаги, перекрытие, прогоны — на модуль
    by = 715
    s.text(60, by - 20, "2. Схема каркаса одного модуля (план): лаги пола / балки перекрытия / прогоны кровли", 13, weight="bold")
    for j, (title, step, color, note) in enumerate([
        ("Лаги пола 50×200 (вдоль y)", None, "#6b3d12", "шаг 0,6; в пролёте Б–4,4 — шаг 0,4 (настил + яма 3,5 кПа)"),
        ("Балки перекрытия 50×150 (вдоль x)", 0.6, "#0a4d8c", "шаг 0,6, пролёт 3,0 между поперечными стенами"),
        ("Прогоны кровли 50×200 (вдоль x)", 0.8, "#b03000", "шаг 0,8 по скату, пролёт 3,0; снег. район V (2,5 кПа)"),
    ]):
        sx, sy, ssc = 90 + j * 300, by, 36
        s.rect(sx, sy, GX * ssc, DEPTH * ssc, "thin")
        s.line(sx, sy + CW * ssc, sx + GX * ssc, sy + CW * ssc, "dash")
        s.line(sx, sy, sx, sy + DEPTH * ssc, "thick")
        s.line(sx + GX * ssc, sy, sx + GX * ssc, sy + DEPTH * ssc, "thick")
        if step is None:
            x = 0.0
            while x <= GX + 1e-6:
                s.line(sx + x * ssc, sy, sx + x * ssc, sy + DEPTH * ssc, "thin", f'stroke="{color}" stroke-width="1.6"')
                x += 0.6
            x = 0.0
            while x <= GX + 1e-6:
                s.line(sx + (x + 0.2) * ssc, sy + CW * ssc, sx + (x + 0.2) * ssc, sy + 4.4 * ssc, "thin",
                       f'stroke="{color}" stroke-width="1.0" stroke-dasharray="3 2"')
                x += 0.6
            for y in (0, CW, 4.4, DEPTH):
                s.line(sx - 6, sy + y * ssc, sx + GX * ssc + 6, sy + y * ssc, "thin", 'stroke="#6b3d12" stroke-width="3"')
        else:
            y = 0.0
            ymax = DEPTH + (1.0 if step == 0.8 else 0)
            y0 = -0.5 if step == 0.8 else 0.0
            yy = y0
            while yy <= DEPTH + (0.5 if step == 0.8 else 0) + 1e-6:
                s.line(sx - (10 if step == 0.8 else 0), sy + yy * ssc, sx + GX * ssc + (10 if step == 0.8 else 0), sy + yy * ssc, "thin",
                       f'stroke="{color}" stroke-width="1.6"')
                yy += step
        s.text(sx, sy + DEPTH * ssc + 20, title, 10.5, weight="bold")
        s.mtext(sx, sy + DEPTH * ssc + 35, wrap(note, 44), 9.5, 12)
    s.save("A-04_сваи_и_каркас.svg", "А-04 Свайное поле и каркас")


# ================================================================== А-05: узлы
class Panel:
    """Панель узла: локальные координаты u (мм, по горизонтали) и z (мм, вверх), с обрезкой по рамке."""
    _n = 0

    def __init__(self, s, x, y, w, h, title, u0, z_top, k):
        Panel._n += 1
        self.s, self.x, self.y, self.w, self.h, self.u0, self.z_top, self.k = s, x, y, w, h, u0, z_top, k
        self.id = f"clip{Panel._n}"
        s.rect(x, y, w, h, "thin")
        s.text(x + 8, y + 18, title, 12.5, weight="bold")
        s.add(f'<clipPath id="{self.id}"><rect x="{x + 1}" y="{y + 26}" width="{w - 2}" height="{h - 27}"/></clipPath>')
        s.add(f'<g clip-path="url(#{self.id})">')

    def P(self, u, z):
        return self.x + 10 + (u - self.u0) * self.k, self.y + 30 + (self.z_top - z) * self.k

    def r(self, u1, z1, u2, z2, cls, extra=""):
        x1, y1 = self.P(min(u1, u2), max(z1, z2))
        self.s.rect(x1, y1, abs(u2 - u1) * self.k, abs(z2 - z1) * self.k, cls, extra)

    def l(self, u1, z1, u2, z2, cls="thin", extra=""):
        self.s.line(*self.P(u1, z1), *self.P(u2, z2), cls, extra)

    def close(self):
        self.s.add("</g>")

    def label(self, u, z, tx, ty, text, size=9.5):
        x, y = self.P(u, z)
        self.s.circle(x, y, 1.6, "thin", 'fill="#111"')
        self.s.line(x, y, tx - 3, ty - 3, "hair")
        self.s.text(tx, ty, text, size)


def sheet_nodes():
    s = Svg()
    s.scale = 1.0
    frame(s, "А-05", "Узлы 1–4: цоколь и пол; стена; южный карниз; гнёзда", "Узлы в масштабе, указанном в панели. Размеры в мм", 5)
    # ---------- Узел 1
    p = Panel(s, 55, 25, 760, 520, "Узел 1. Цоколь, пол, опирание наружной стены (М ≈ 1:8)", -450, 420, 0.33)
    p.r(-900, -925, 1000, -1400, "ground")
    p.l(-900, -925, 1000, -925, "thick")
    p.r(-145, -425, -55, -1400, "steel")                  # ствол сваи
    p.r(-225, -425, 25, -433, "steel")                    # оголовок 250
    p.r(-150, -225, -50, -425, "wood")                    # обвязка 2×50×200
    p.l(-50, -225, -50, -425, "hair")
    p.l(-150, -428, -50, -428, "film")
    p.r(-150, -25, -100, -225, "wood")                    # обвязочная лага
    p.r(-100, -25, 1000, -225, "wood", 'opacity="0.25"')  # лаги (вид)
    p.r(-100, -75, 1000, -225, "ins")                     # минвата 150
    p.l(-100, -226, 1000, -226, "film")
    p.l(-100, -232, 1000, -232, "mesh")
    p.l(-150, -22, 1000, -22, "film")                     # пароизоляция
    p.r(-150, 0, 1000, -22, "wood")                       # ОСП 22
    p.r(-150, 650, 0, 50, "ins")                          # стена 150
    p.r(-150, 50, 0, 0, "wood")                           # нижняя обвязка стены
    p.r(-110, 650, -60, 50, "wood", 'opacity="0.5"')      # стойка (вид)
    p.r(-200, 650, -150, -225, "ins")                     # минвата 50 снаружи до низа лаг
    p.l(-201, 650, -201, -225, "film")
    p.r(-226, 650, -201, -450, "wood")                    # обрешётка
    p.l(-228, 650, -228, -470, "thick")                   # профлист
    p.l(-232, -470, -232, -1225, "mesh")                  # цоколь: сетка
    p.l(-238, -470, -238, -925, "thin", 'stroke-width="2"')
    p.l(1, 0, 1, 650, "film")
    p.r(2, 1200, 6, 0, "steel")                           # оцинк. облицовка до 1,2 м
    p.l(10, 150, 10, 3, "thin", 'stroke="#455a64" stroke-width="2.4"')
    p.l(10, 3, 1000, 3, "thin", 'stroke="#455a64" stroke-width="2.4"')
    p.close()
    lx, ly = 470, 60
    labs = [(10, 100, "линолеум 33 кл. с подъёмом 150 мм, швы сварены"),
            (500, -11, "ОСП-3 22 мм; под ней ПЭ 200 мкм, нахлёст 150, бутил"),
            (700, -150, "минвата 150 между лагами 50×200 (шаг 0,6 / 0,4)"),
            (750, -226, "ветрозащитная мембрана на сетке"),
            (850, -232, "сетка оцинк. 12×12×1,0 по низу лаг (грызуны)"),
            (-100, -330, "обвязка 2×50×200 на 2 слоях рулонной гидроизол."),
            (-80, -429, "оголовок 250×250 + шпилька М12 в обвязку"),
            (-100, -1000, "свая 89 или 108 × 3000 (лист А-04), низ на отм. −3,425"),
            (-235, -700, "цоколь: сетка 12×12, заглубл. 0,3 м + профлист"),
            (4, 380, "оцинк. профлист С8 до h 1,2, выше ОСП 9"),
            (-75, 330, "каркас 50×150 шаг 0,6, минвата 150, ПЭ 200 изнутри"),
            (-175, 270, "минвата 50 поперёк + мембрана (до низа лаг)"),
            (-213, 200, "вентзазор 25, профлист С8 снаружи")]
    labs.sort(key=lambda t: -t[1])
    for k_, (u, z, t) in enumerate(labs):
        p.label(u, z, 520, 62 + k_ * 17, t)
    x, y = p.P(-420, 0)
    level_mark(s, x + 50, y, 0.0, left=True)
    x, y = p.P(-420, -925)
    level_mark(s, x + 50, y, -0.925, left=True)
    # ---------- Узел 2
    p2 = Panel(s, 825, 25, 760, 520, "Узел 2. Наружная стена, горизонтальное сечение (М ≈ 1:3), U = 0,226", -250, 320, 1.3)
    layers = [(-226, -225, "steel"), (-225, -200, "wood"), (-200, -150, "ins"), (-150, 0, "ins"), (0, 9, "wood")]
    for u1, u2, cls in layers:
        p2.r(u1, 300, u2, 0, cls)
    p2.l(-200, 300, -200, 0, "film")
    p2.l(0, 300, 0, 0, "film")
    p2.r(-150, 180, 0, 130, "wood")
    p2.l(-150, 180, 0, 130, "hair")
    p2.l(-150, 130, 0, 180, "hair")
    p2.r(-225, 70, -200, 20, "wood")
    p2.close()
    labs = [(-225, 290, "профлист С8-0,45 окрашенный"), (-212, 240, "обрешётка 25×50 — вентзазор 25"),
            (-200, 210, "ветро-влагозащитная мембрана, sd ≤ 0,02 м"), (-175, 250, "минвата 50, рейка 50×50 поперёк стоек"),
            (-75, 230, "минвата 150 (камен. 35–40 кг/м³)"), (-75, 155, "стойка 50×150, шаг 600"),
            (0, 270, "пароизоляция ПЭ 200 мкм (sd ≈ 70 м)"), (5, 210, "ОСП-3 9 / оцинк. профлист")]
    for k_, (u, z, t) in enumerate(labs):
        p2.label(u, z, 1250, 75 + k_ * 18, t)
    s.mtext(1250, 245, ["Снаружи — слева, птичник — справа.", "Глезер −25 °C / +10 °C / 70 %:",
                        "конденсации в толще нет; t внутр.", "поверхности 9,1 °C > точки росы 4,8 °C.",
                        "Слой 50 мм снаружи перекрывает", "мостики по стойкам (поэтому 150+50,", "а не 200 в каркасе).",
                        "Все проходки через ПЭ — манжеты", "или бутиловая лента."], 10, 14)
    # ---------- Узел 3
    p3 = Panel(s, 55, 555, 760, 440, "Узел 3. Южная стена: карниз, перекрытие, приточный клапан (М ≈ 1:20)", -800, 4500, 0.15)
    p3.r(-150, 2400, 0, 1300, "ins")
    p3.r(-200, 2620, -150, 1300, "ins")
    p3.r(-226, 4130, -201, 1300, "wood")
    p3.l(-228, 4130, -228, 1300, "thick")
    p3.r(-150, 4100, -50, 2550, "wood", 'opacity="0.45"')          # чердачная стена 50×100
    p3.r(-150, 2550, 0, 2400, "wood")                               # верхняя обвязка
    p3.r(0, 2550, 1800, 2400, "ins")                                # минвата 150 в балках
    p3.r(-150, 2600, 1800, 2550, "ins")                             # минвата 50
    p3.l(-150, 2602, 1800, 2602, "film")
    p3.l(0, 2398, 1800, 2398, "film")
    p3.r(0, 2398, 1800, 2389, "wood")
    slope = 1200 / 7400
    p3.l(-726, 4320 + 500 * slope * 0, 1800, 4320 - 2526 * slope, "thick")
    for u in (-650, -50, 750, 1550):
        z = 4320 - (u + 726) * slope
        p3.r(u, z - 15, u + 50, z - 215, "wood")
    p3.l(-226, 4130, -226, 4290, "mesh")
    p3.r(-226, 2300, 0, 2150, "box", 'stroke="#1565c0" stroke-width="2"')
    p3.r(-330, 2340, -226, 2320, "steel")
    p3.close()
    pts = [p3.P(-600, 2200), p3.P(-100, 2225), p3.P(600, 2330), p3.P(1700, 2330)]
    s.arrow(pts, "air_w")
    labs3 = [(-700, 4230, "свес 500, капельник; продух с сеткой 10×10"), (-100, 3500, "стена чердака 50×100 без утепления"),
             (900, 2590, "минвата 150 + 50 вразбежку, ветрозащита"), (900, 2394, "ПЭ 200 мкм, ОСП 9 по балкам 50×150 / 0,6"),
             (-100, 2225, "приточный клапан 300×150 с противовесом"),
             (-175, 2000, "минвата 50 доведена до h 2,6 (стык с потолком)")]
    labs3.sort(key=lambda t: -t[1])
    for k_, (u, z, t) in enumerate(labs3):
        p3.label(u, z, 470, 640 + k_ * 20, t)
    x, y = p3.P(1650, 2389)
    level_mark(s, x - 70, y + 16, 2.4)
    # ---------- Узел 4
    p4 = Panel(s, 825, 555, 760, 440, "Узел 4. Гнёзда со скатом яйца в коридор (М ≈ 1:12)", -1250, 2250, 0.2)
    p4.r(-1300, 300, 2000, 0, "thin", 'fill="#fff"')
    p4.l(-1300, 300, 2000, 300, "thick")
    p4.r(-120, 2400, 0, 300, "wallsolid")
    p4.r(0, 300 + 550, 2000, 300 + 520, "slat")
    for t in range(3):
        zb = 300 + 600 + t * 350
        p4.r(0, zb + 330, 350, zb, "equip", 'fill="#cfe0f3"')
        p4.l(350, zb + 50, -170, zb, "equipline")
        p4.r(-300, zb + 10, -120, zb - 20, "equip")
        p4.r(380, zb + 20, 430, zb - 20, "wood")
    p4.r(0, 300 + 1700, 380, 300 + 1680, "wood")
    p4.r(-120, 2300, 0, 1900, "box", 'stroke="#e65100" stroke-width="1.8"')
    p4.close()
    s.mtext(840, 615, ["Коридор", "лотки сбора", "на 3 уровнях", "0,6 / 0,95 / 1,3 м"], 10, 13)
    s.mtext(1330, 600, ["Гнездо 300 × 350 × 330 мм,", "пол — решётка с ковриком,", "уклон 8° к перегородке;",
                        "яйцо уходит через щель 60 мм", "под шторкой в лоток коридора.", "Присада 40×50 перед ярусом.",
                        "Нижний ярус — 0,05 м над", "настилом (h 0,55).", "Крышка-скат 45° — птица", "не сидит на гнёздах.",
                        "Верхний насест 1,9 м — выше", "верхнего яруса гнёзд (1,63),", "птица не ночует в гнёздах.", "Над гнёздами — решётка 400×400."], 10, 14)
    s.save("A-05_узлы.svg", "А-05 Узлы")


# ================================================================== Э-01: однолинейная схема
def sheet_sld():
    s = Svg()
    s.scale = 1.0
    frame(s, "Э-01", "Однолинейная схема щита ЩР-1 (на 4 модуля; шаг 1 — группы М1 и общие)",
          "Без масштаба. Схема — основа для проекта электрика; выполняет и подписывает лицо с допуском", 6)
    # ввод
    x = 90
    s.text(x, 50, "От ВРУ дома: QF вводной дома C32 3P (существующий). Кабель ВБбШв 5×6, L ≈ 40 м, траншея 0,7 м; ΔU 1,1 % при 11,8 кВт.", 12)
    s.text(x, 68, "Если на участке 1 фаза: ВБбШв 3×10, на шаге 4 — не более 5 нагревателей одновременно (уставка maxHeaters): 39 А, ΔU 3,1 %. TN-C-S, повторное заземление у ЩР-1.", 11)
    y0 = 120
    s.line(x + 20, y0, x + 20, y0 + 40, "wire", 'stroke-width="2.4"')
    s.text(x + 28, y0 + 22, "L1 L2 L3 N PE", 10)
    # перекидной рубильник 1-0-2
    s.rect(x - 10, y0 + 40, 140, 50, "box")
    s.text(x + 60, y0 + 60, "АВР: сеть 3 ф / ген. 1 ф", 10, "middle")
    s.text(x + 60, y0 + 75, "питает только ЩГП (см. ниже)", 10, "middle")
    s.line(x + 130, y0 + 65, x + 220, y0 + 65, "wire")
    s.rect(x + 220, y0 + 45, 150, 40, "boxg")
    s.text(x + 295, y0 + 62, "G генератор ≥ 5,5 кВт, автозапуск", 9.5, "middle")
    s.text(x + 295, y0 + 76, "укрытие в 2 м от стены", 9.5, "middle")
    # УЗИП, вводной, УЗО 100
    blocks = [("FV1 УЗИП тип 2, 3P+N", y0 + 110), ("QF1 вводной C25 3P", y0 + 160), ("QD1 УЗО 63 А 4P, 100 мА, тип A/S (противопожарное)", y0 + 210)]
    s.line(x + 20, y0 + 90, x + 20, y0 + 260, "wire", 'stroke-width="2.4"')
    for lab, yy in blocks:
        s.rect(x, yy, 40, 30, "box")
        s.text(x + 50, yy + 20, lab, 10.5)
    s.rect(x + 360, y0 + 160, 100, 30, "box")
    s.text(x + 410, y0 + 179, "PM счётчик", 10, "middle")
    s.text(x + 470, y0 + 179, "3ф, с RS-485 (WB-MAP3E) — опция", 10)
    s.line(x + 40, y0 + 175, x + 360, y0 + 175, "hair")
    # шина
    yb = y0 + 290
    s.line(x, yb, 1530, yb, "wire", 'stroke-width="3"')
    s.text(x, yb - 8, "Шины L1 / L2 / L3 / N / PE", 10.5, weight="bold")
    groups = [
        ("QF2", "C6", "—", "L1", "ЩГП. ШАУ: БП-ИБП DRC-60B 24 В, WB8, роутер (GSM — до АВР)", "0,06"),
        ("QFD3", "C10", "30", "L2", "Нагреватель отсека 1,0 кВт (∥ ТР +5 °C)", "1,0"),
        ("QFD4", "C10", "30", "L3", "Нагреватель коридора 1,0 кВт (∥ ТР +2 °C)", "1,0"),
        ("QFD5", "C16", "30", "L2", "Водонагреватель 1,5 кВт", "1,5"),
        ("QFD6", "C16", "30", "L3", "Розетки отсека и коридора IP44", "2,0"),
        ("QFD7", "C6", "30", "L1", "Свет отсек/коридор, холодильник", "0,19"),
        ("QFD8", "C6", "30", "L1", "Греющий кабель ввода воды + термостат", "0,05"),
        ("QFD9", "C10", "30", "L1", "ЩГП. М1 нагреватель А (∥ ТР-А +5 °C)", "1,0"),
        ("QFD10", "C10", "30", "L2", "М1 нагреватель Б (∥ ТР-Б +3 °C)", "1,0"),
        ("QFD11", "C6", "30", "L3", "ЩГП. М1 вентиляция, свет 24 В, обогрев ниппелей", "0,33"),
        ("QFD12…14", "", "30", "L2/L3/L1", "М2 — 3 группы (резерв мест)", "2,33"),
        ("QFD15…20", "", "30", "…", "М3, М4 — по 3 группы (резерв мест)", "4,66"),
    ]
    gx0, gw = x + 10, 118
    for k, (name, rating, rcd, ph, load, kw) in enumerate(groups):
        gx = gx0 + k * gw
        s.line(gx + 20, yb, gx + 20, yb + 40, "wire")
        s.rect(gx, yb + 40, 40, 34, "box")
        s.text(gx + 20, yb + 55, name, 8.5, "middle", "bold")
        s.text(gx + 20, yb + 68, rating + (f" {rcd}мА" if rcd != "—" else ""), 8, "middle")
        s.line(gx + 20, yb + 74, gx + 20, yb + 120, "wire")
        s.text(gx + 25, yb + 100, ph, 9)
        s.mtext(gx + 2, yb + 140, wrap(load, 17), 9, 11)
        s.text(gx + 2, yb + 210, f"{kw} кВт", 9.5, weight="bold")
    # управление нагревом
    yc = yb + 260
    s.text(x, yc, "Управление нагревателями модуля (принцип отказоустойчивости)", 13, weight="bold")
    s.mtext(x, yc + 20, [
        "Нагреватели А и Б: НО-контакты K1/K2 (WB-MR6C) ПАРАЛЛЕЛЬНО с механическими термостатами ТР-А +5 °C и ТР-Б +3 °C; отсек и коридор — так же (+5 / +2 °C).",
        "Отказ контроллера/шины/реле → реле разомкнуты, термостаты держат птичник ≈ +5 °C при −35 °C (calc: failsafe_winter). Цепи разных фаз и SELV — через промежуточные реле.",
        "ЩГП — шина гарантированного питания: нагреватели А, группы «вентиляция и свет» модулей, ШАУ. На генераторе Б, отсек, коридор, ВН и розетки обесточены.",
        "Пик: водонагреватель блокируется (K5 общ. через контактор) при > 3 нагревателях; после возврата питания ступени Б включаются через 60 с × номер модуля.",
        "EC В1: 230 В постоянно; 0–10 В от WB-MAO4 через перекидной контакт промежуточного реле KV (катушка от K3); KV без питания → встроенный потенциометр 50–60 м³/ч.",
        "Летние вентиляторы — K4, K5 (НО); вентилятор 1 ∥ НО-контакт KL термостата ТО +27 °C. Привод решётки 24 В с пружиной: питание через K6 и НЗ-контакт KL = закрыта; без питания открыта.",
    ], 10.5, 15)
    yl = yc + 140
    s.text(x, yl, "Расчётные нагрузки (calc/systems.py)", 13, weight="bold")
    s.mtext(x, yl + 20, [
        "Шаг 1: Pуст 8,2 кВт; Pпик 5,4 кВт (обе ступени, с блокировкой ВН); средняя зимой 2,5 кВт.   Шаг 2: 10,5 / 7,5 / 3,5 кВт.   Шаг 4: 15,3 / 11,8 / 5,4 кВт.",
        "Распределение по фазам: нагреватели модулей чередуются L1→L2→L3, перекос при 4 модулях ≤ 1 кВт.",
        "Заземление: контур у курятника (3 электрода, R ≤ 30 Ом), основная система уравнивания потенциалов: ниппельные линии, металлические",
        "кормушки, оцинкованная облицовка, трубы. Испытания: сопротивление изоляции, петля фаза–ноль, УЗО — протокол электролаборатории.",
        "Генератор с АВР (в базе): нагрузка ЩГП 1,2 / 2,3 / 4,6 кВт на шагах 1 / 2 / 4 → номинал ≥ 1,4 / 2,7 / 5,3 кВт; параллельная работа с сетью исключена АВР.",
    ], 10.5, 15)
    s.save("E-01_однолинейная_схема.svg", "Э-01 Однолинейная схема")


def wrap(txt, n):
    words, lines, cur = txt.split(), [], ""
    for w in words:
        if len(cur) + len(w) + 1 > n:
            lines.append(cur)
            cur = w
        else:
            cur = (cur + " " + w).strip()
    if cur:
        lines.append(cur)
    return lines


# ================================================================== А-06 (К-01): структурная схема автоматики
def sheet_automation():
    s = Svg()
    s.scale = 1.0
    frame(s, "К-01", "Структурная схема автоматизации и связи", "Без масштаба. Таблица входов-выходов — док. 04", 7)

    def box(x, y, w, h, title, lines=(), cls="box"):
        s.rect(x, y, w, h, cls)
        s.text(x + w / 2, y + 17, title, 11.5, "middle", "bold")
        for i, ln in enumerate(lines):
            s.text(x + 8, y + 34 + i * 13, ln, 9.5)
    # облако
    box(60, 60, 300, 110, "Интернет (не обязателен)", ["Telegram-бот: тревоги, сводка 2 раза/сут", "WireGuard VPN → веб-интерфейс WB8",
                                                       "Резервная копия конфигурации и журналов", "(нет интернета — всё работает локально)"], "boxg")
    box(420, 60, 260, 110, "Роутер LTE/Wi-Fi", ["от сети дома или LTE-модем", "питание 24 В от ИБП", "без проброса портов наружу"], "box")
    s.line(360, 115, 420, 115, "wire")
    box(760, 60, 330, 110, "Телефон владельца", ["Telegram, веб-панель через VPN", "SMS/дозвон от GSM-сигнализации",
                                                  "(независимый канал)"], "boxg")
    # контроллер
    box(420, 240, 260, 150, "Контроллер Wiren Board 8", ["wb-rules: регулирование, тревоги", "журнал, графики (wb-mqtt-db)",
                                                         "аппаратный watchdog", "часы RTC с батареей", "1-Wire, 2×RS-485, Ethernet, Wi-Fi",
                                                         "−40…+75 °C, в шкафу ШАУ (отсек +8)"])
    s.line(550, 170, 550, 240, "wire")
    # питание
    box(60, 240, 300, 150, "Питание 24 В DC (ИБП)", ["Mean Well DRC-60B + 2×АКБ 12 В 26 А·ч", "автономия ≈ 19 ч: WB8, модули,",
                                                     "датчики, роутер, приводы клапанов", "сигнал «сеть пропала» → вход WB8",
                                                     "нагреватели и вентиляторы — от 230 В", "(при отключении не работают)"], "boxg")
    s.line(360, 315, 420, 315, "wire", 'stroke-width="2"')
    # GSM
    box(760, 240, 330, 150, "GSM-сигнализация (независимая)", ["Кситал GSM-4Т или аналог, свой АКБ", "вход 1: «нет сети» (питание до АВР)",
                                                              "вход 2: реле «Всё в норме» WB (K4 общ.)", "датчик t в птичнике М1:",
                                                              "тревога < +3 °C и > +32 °C", "→ SMS + дозвон до 10 номеров"], "box")
    s.line(925, 240, 925, 170, "wire", 'stroke-dasharray="4 3"')
    s.text(935, 210, "GSM", 10)
    s.line(680, 330, 760, 330, "wire", 'marker-end="url(#arr_wire)"')
    s.text(690, 322, "K4 «норма»", 9.5)
    # шина RS-485
    yb = 450
    s.line(80, yb, 1520, yb, "bus")
    s.text(80, yb - 8, "Шина RS-485 №1, Modbus RTU 9600, шлейф вдоль коридора (кабель витая пара в экране + 24 В), терминатор 120 Ом на конце", 10.5)
    s.line(550, 390, 550, yb, "bus")
    devices = [
        (90, "Общий WB-MR6C", "адр. 10", ["K1 нагреватель отсека", "K2 нагреватель коридора", "K3 клапаны промывки (все)",
                                           "K4 реле «норма» → GSM", "K5 блокировка водонагревателя", "K6 резерв; K1/K2 ∥ ТР +5/+2 °C"]),
        (330, "WB-MCM8", "адр. 11", ["1 счётчик воды общий", "2–5 счётчики воды М1–М4", "6 шлейф тепл. извещателей",
                                     "7 «нет 230 В на ЩГП» (AC OK)", "8 геркон наружной двери"]),
        (570, "WB-MR6C М1", "адр. 21 (М2 — 22…)", ["K1 нагреватель А (∥ ТР-А +5 °C)", "K2 нагреватель Б (∥ ТР-Б +3 °C)", "K3 → реле KV: EC от AO / потенц.",
                                                   "K4 летний вент. 1 (∥ ТО +27 °C)", "K5 летний вент. 2", "K6 решётка: вкл. = закрыта"]),
        (810, "WB-MSW v.4 М1", "адр. 31 (М2 — 32…)", ["t, RH, CO₂ (NDIR)", "освещённость, шум", "h 1,5 м, в кожухе с сеткой",
                                                      "калибровка CO₂ — ручная", "раз в год по улице"]),
        (1050, "WB-MAO4 (М1+М2)", "адр. 41", ["AO1 EC-вент. М1 0–10 В", "AO2 EC-вент. М2 0–10 В", "AO3, AO4 резерв"]),
        (1290, "WB-LED (М1+М2)", "адр. 51", ["CH1 свет М1 24 В ШИМ", "CH2 свет М2 24 В ШИМ", "16 ч, рассвет/закат 15 мин",
                                             "БП 24 В 60 Вт (не ИБП)"]),
    ]
    for x, t, addr, lines in devices:
        s.line(x + 105, yb, x + 105, yb + 40, "bus")
        box(x, yb + 40, 220, 120, t, [addr] + lines)
    s.text(1050, yb + 185, "Для М3–М4: второй WB-MAO4 (адр. 42) и WB-LED (адр. 52)", 9.5)
    # 1-wire
    y1 = 690
    s.line(80, y1, 900, y1, "wire", 'stroke-dasharray="6 3"')
    s.pline([(420, 380), (392, 380), (392, 470), (66, 470), (66, y1), (80, y1)], "wire", 'stroke-dasharray="6 3"')
    s.text(80, y1 - 8, "1-Wire (DS18B20 в гильзах)", 10.5)
    for k, lab in enumerate(["улица (север, в тени)", "коридор", "отсек / яйцесклад", "ввод воды (короб)", "чердак (контроль)"]):
        xx = 110 + k * 160
        s.line(xx, y1, xx, y1 + 25, "wire")
        s.circle(xx, y1 + 32, 7, "box")
        s.text(xx + 12, y1 + 36, lab, 9.5)
    # описание логики
    lx, ly = 60, 770
    s.text(lx, ly, "Ключевые принципы (подробно — док. 04)", 13, weight="bold")
    s.mtext(lx, ly + 20, [
        "1. Без интернета ничего не меняется: регулирование, журнал и тревоги по GSM работают локально. Интернет даёт только Telegram и удалённый доступ.",
        "2. Отказоустойчивость по умолчанию: при отказе контроллера реле разомкнуты; нагреватели — от термостатов +5/+3 °C, EC — на потенциометре,",
        "   решётка открыта пружиной, летний вентилятор 1 — от термостата +27 °C, шахта открыта всегда; реле K4 «норма» размыкается → SMS.",
        "3. WB-MR6C — «безопасное состояние» при потере опроса Modbus > 60 с; kur-watchdog.sh при зависании wb-rules останавливает опрос (док. 04, 06).",
        "4. Датчики дублированы по смыслу: t птичника — WB-MSW + датчик GSM; отказ датчика (нет данных > 5 мин, скачок > 5 °C/мин) — переход",
        "   на резерв: ступень Б по t улицы, А — термостат +5 °C, EC 35 % (в тепло 100 %), лето — по t улицы, тревога «датчик».",
        "5. Удалённый доступ — только через исходящий VPN (WireGuard) или облачный сервис производителя; веб-интерфейс WB8 не публикуется в интернет.",
    ], 10.5, 15)
    s.save("K-01_структура_автоматики.svg", "К-01 Структурная схема автоматизации")


if __name__ == "__main__":
    sheet_stages()
    sheet_plan()
    sheet_section()
    sheet_piles()
    sheet_nodes()
    sheet_sld()
    sheet_automation()
