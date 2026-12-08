"""Сборка финансовой модели finmodel.xlsx (все расчёты — формулами Excel).

Запуск: python3 model/build_model.py && python3 <xlsx-skill>/scripts/recalc.py model/finmodel.xlsx
Синие — вводимые допущения, чёрные — формулы, зелёные — ссылки на другие листы.
"""
import json
import os
import sys

from openpyxl import Workbook
from openpyxl.comments import Comment
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.workbook.defined_name import DefinedName
from openpyxl.utils import get_column_letter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "calc"))
import spec_data as SD  # noqa: E402

TH = json.load(open(os.path.join(ROOT, "calc", "out", "thermal.json")))
SY = json.load(open(os.path.join(ROOT, "calc", "out", "systems.json")))

F = "Arial"
BLUE = Font(name=F, color="0000FF", size=10)
BLACK = Font(name=F, size=10)
GREEN = Font(name=F, color="008000", size=10)
BOLD = Font(name=F, bold=True, size=10)
TITLE = Font(name=F, bold=True, size=13)
HDR = Font(name=F, bold=True, size=10, color="FFFFFF")
HDR_FILL = PatternFill("solid", fgColor="1F4E78")
KEY_FILL = PatternFill("solid", fgColor="FFFF00")
SUB_FILL = PatternFill("solid", fgColor="DDEBF7")
THIN = Side(style="thin", color="BFBFBF")
BOX = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
RUB = '#,##0;(#,##0);"-"'
RUB2 = '#,##0.00;(#,##0.00);"-"'
PCT = '0.0%;(0.0%);"-"'
NUM1 = '#,##0.0;(#,##0.0);"-"'

wb = Workbook()


def name(n, ref):
    wb.defined_names[n] = DefinedName(n, attr_text=ref)


def header(ws, row, cols, widths=None):
    for i, c in enumerate(cols, 1):
        cell = ws.cell(row=row, column=i, value=c)
        cell.font, cell.fill, cell.border = HDR, HDR_FILL, BOX
        cell.alignment = Alignment(wrap_text=True, vertical="center")
    if widths:
        for i, w in enumerate(widths, 1):
            ws.column_dimensions[get_column_letter(i)].width = w


def put(ws, ref, value, font=BLACK, fmt=None, fill=None, bold=False):
    c = ws[ref]
    c.value = value
    c.font = Font(name=F, size=10, bold=bold, color=font.color) if bold else font
    if fmt:
        c.number_format = fmt
    if fill:
        c.fill = fill
    c.border = BOX
    return c


# ====================================================================== Допущения
ws = wb.active
ws.title = "Допущения"
ws["A1"] = "Финансовая модель: автономный курятник на 100 → 400 несушек (ЛПХ, Татарстан). Допущения"
ws["A1"].font = TITLE
ws["A2"] = ("Легенда: синие значения — вводимые допущения (меняйте их), чёрные — формулы, зелёные — ссылки на другие листы; "
            "жёлтая заливка — ключевые допущения. Дата цен: 08.12.2026. Пример: поменяйте «Цена яйца, прямые продажи» "
            "на 180 — пересчитаются все листы.")
ws["A2"].font = Font(name=F, size=9, italic=True)
ws.merge_cells("A2:G2")
ws.row_dimensions[2].height = 42
ws["A2"].alignment = Alignment(wrap_text=True)
header(ws, 4, ["Имя", "Параметр", "Значение", "Ед.", "Источник / обоснование", "Дата", "Статус"],
       [20, 52, 13, 12, 70, 11, 11])

L = SY["mod1"]["labour"]["total_min_per_day"], SY["mod2"]["labour"]["total_min_per_day"], SY["mod4"]["labour"]["total_min_per_day"]
INPUTS = [
    ("Стадо и продуктивность", None),
    ("hens_mod", "Поголовье на модуль", 100, "гол", "решение заказчика: 100 → 400", "08.12.2026", "задано", True),
    ("pullet_price", "Цена молодки 17 нед. (привитой)", 550, "руб/гол", "regtorg Москва 650 руб (05.06.2026), блог 400 руб; регион — оценка 550", "08.12.2026", "оценка", True),
    ("pullet_age_wk", "Возраст посадки", 17, "нед", "Lohmann: перевод 16–18 нед", "", "норма", False),
    ("depop_age_wk", "Возраст выбраковки", 80, "нед", "Lohmann Brown-Classic: продуктивность до 80 нед", "", "решение", False),
    ("downtime_wk", "Санитарный разрыв (чистка, дезинфекция)", 3, "нед", "практика «всё пусто — всё занято»", "", "решение", False),
    ("eggs_hh", "Яиц на начальную несушку к 80 нед (напольное)", 340, "шт", "Lohmann LB-Classic клетки 366,8 к 80 нед (lohmann-breeders.com); −7 % на напольное — оценка", "08.12.2026", "оценка", True),
    ("saleable", "Доля товарного яйца", 0.95, "доля", "бой, грязь, мелкое — 5 % (оценка)", "", "оценка", False),
    ("mortality", "Падёж за цикл", 0.07, "доля", "напольное содержание, 63 нед — оценка 5–8 %", "", "оценка", False),
    ("feed_g", "Корм на голову в сутки", 120, "г", "Hy-Line Brown 110,7 г/сут ср. 18–90 нед (hyline.com) + холод/напольное", "08.12.2026", "оценка", False),
    ("Цены и сбыт", None),
    ("feed_price", "Цена комбикорма ПК1-2", 35.5, "руб/кг", "СелХозМир Казань: Богданович ПК1-2 40 кг 1 420 руб (fis.ru)", "08.12.2026", "проверено", True),
    ("price_direct", "Цена яйца, прямые продажи", 160, "руб/10 шт", "Казань: фермерское 145 (oltmanns.ru), ЛПХ с доставкой 250 (kozalavka.ru); средняя розница РФ 114,6 (ноя 2026)", "08.12.2026", "оценка", True),
    ("price_wh", "Цена яйца, излишки (магазин/оптом)", 105, "руб/10 шт", "ср. розница РФ 114,6 руб/10 (ноя 2026) минус наценка — оценка", "08.12.2026", "оценка", False),
    ("share_direct", "Доля прямых продаж", 0.85, "доля", "допущение", "", "оценка", True),
    ("spent_price", "Цена выбракованной курицы", 250, "руб/гол", "локальный рынок ЛПХ — оценка 200–350", "", "оценка", False),
    ("pack_cost", "Упаковка (бугорок на 10 шт + этикетка)", 9, "руб/10 шт", "оценка", "", "оценка", False),
    ("sales_cost", "Затраты на сбыт (доставка, топливо)", 5, "руб/10 шт", "оценка", "", "оценка", False),
    ("Прочие затраты", None),
    ("litter_m3", "Подстилка на модуль в год", SY["mod1"]["manure_feed"]["litter_m3_year_per_module"], "м³", "calc/systems.py", "08.12.2026", "расчёт", False),
    ("litter_price", "Цена стружки/опила", 1500, "руб/м³", "оценка", "", "оценка", False),
    ("vet_hen", "Ветпрепараты на голову за цикл (дегельминтизация, витамины)", 25, "руб/гол", "оценка", "", "оценка", False),
    ("vet_fixed", "Ветврач, ВСД/справки, ВСЭ, анализы — в год", 8000, "руб/год", "оценка; учёт и ВСД с 01.09.2026 (svoiyayca.ru)", "", "оценка", False),
    ("disinf_cycle", "Дезинфекция модуля за цикл", 1500, "руб", "оценка", "", "оценка", False),
    ("water_price", "Вода (если не своя скважина)", 40, "руб/м³", "оценка", "", "оценка", False),
    ("comm", "Связь (2 SIM) и ТО генератора (масло, ежемесячные прогоны, топливо)", 9800, "руб/год", "оценка: связь 400 руб/мес + генератор 5 000 руб/год", "", "оценка", False),
    ("tariff", "Тариф э/э, сельское население РТ (1-й диапазон)", 4.85, "руб/кВт·ч", "с 01.10.2026: ntr-24.ru, tatar-inform.ru", "08.12.2026", "проверено", True),
    ("tariff_comm", "Тариф э/э прочие потребители (для КФХ/ИП)", 10.5, "руб/кВт·ч", "оценка 9–12", "", "оценка", False),
    ("rep_bld", "Ремонт здания, доля CAPEX в год", 0.015, "доля", "оценка", "", "оценка", False),
    ("rep_eq", "Ремонт оборудования и сетей, доля CAPEX в год", 0.03, "доля", "оценка (кабели и трубы в земле почти не требуют ремонта)", "", "оценка", False),
    ("life_bld", "Срок службы здания", 20, "лет", "каркас с огнебиозащитой", "", "оценка", False),
    ("life_eq", "Срок службы оборудования", 7, "лет", "", "", "оценка", False),
    ("contingency", "Непредвиденные расходы к CAPEX", 0.10, "доля", "", "", "решение", False),
    ("Труд и финансы", None),
    ("labour_rate", "Стоимость часа труда владельца (альтернативная)", 300, "руб/ч", "оценка", "", "оценка", False),
    ("lab1", "Труд, 1 модуль (уход + упаковка)", L[0], "мин/сут", "calc/systems.py", "08.12.2026", "расчёт", False),
    ("lab2", "Труд, 2 модуля", L[1], "мин/сут", "calc/systems.py", "08.12.2026", "расчёт", False),
    ("lab4", "Труд, 4 модуля", L[2], "мин/сут", "calc/systems.py", "08.12.2026", "расчёт", False),
    ("disc", "Ставка дисконтирования", 0.15, "доля", "оценка (≈ключевая ставка + риск)", "", "оценка", False),
    ("wc_months", "Оборотный капитал на запуск модуля: корм, мес", 1, "мес", "", "", "решение", False),
    ("Энергия (из calc/)", None),
    ("kwh1", "Потребление э/э, 1 модуль", SY["mod1"]["energy_kwh_year"], "кВт·ч/год", "calc/systems.py (догрев — бин-метод thermal.py)", "08.12.2026", "расчёт", False),
    ("kwh2", "Потребление э/э, 2 модуля", SY["mod2"]["energy_kwh_year"], "кВт·ч/год", "calc/systems.py", "08.12.2026", "расчёт", False),
    ("kwh4", "Потребление э/э, 4 модуля", SY["mod4"]["energy_kwh_year"], "кВт·ч/год", "calc/systems.py", "08.12.2026", "расчёт", False),
    ("Производные (формулы)", None),
    ("cycle_wk", "Длина цикла с разрывом", "=depop_age_wk-pullet_age_wk+downtime_wk", "нед", "", "", "формула", False),
    ("lay_days", "Дней содержания несушки за цикл", "=(depop_age_wk-pullet_age_wk)*7", "сут", "", "", "формула", False),
    ("cyc_year", "Циклов в год на модуль", "=52.14/cycle_wk", "1/год", "", "", "формула", False),
    ("price_blend", "Средневзвешенная цена яйца", "=share_direct*price_direct+(1-share_direct)*price_wh", "руб/10 шт", "", "", "формула", False),
]
row = 5
for item in INPUTS:
    if item[1] is None:
        c = ws.cell(row=row, column=1, value=item[0])
        c.font = BOLD
        for col in range(1, 8):
            ws.cell(row=row, column=col).fill = SUB_FILL
        row += 1
        continue
    key, label, val, unit, src, date, status, keyflag = item
    ws.cell(row=row, column=1, value=key).font = Font(name=F, size=9, color="808080")
    ws.cell(row=row, column=2, value=label).font = BLACK
    c = ws.cell(row=row, column=3, value=val)
    c.font = BLACK if isinstance(val, str) else BLUE
    if isinstance(val, float) and val < 1:
        c.number_format = PCT if key not in ("tariff",) else RUB2
    elif isinstance(val, float):
        c.number_format = RUB2
    else:
        c.number_format = '#,##0.00' if isinstance(val, str) else '#,##0'
    if keyflag:
        c.fill = KEY_FILL
    ws.cell(row=row, column=4, value=unit).font = BLACK
    ws.cell(row=row, column=5, value=src).font = Font(name=F, size=9)
    ws.cell(row=row, column=6, value=date).font = Font(name=F, size=9)
    ws.cell(row=row, column=7, value=status).font = Font(name=F, size=9)
    for col in range(1, 8):
        ws.cell(row=row, column=col).border = BOX
    name(key, f"'Допущения'!$C${row}")
    row += 1
ws.freeze_panes = "C5"

# ====================================================================== Спецификация
sp = wb.create_sheet("Спецификация")
sp["A1"] = "Спецификация оборудования и материалов (CAPEX). Кол-во — из ведомости объёмов calc/spec_data.py"
sp["A1"].font = TITLE
cols = ["№", "Раздел", "Позиция", "Модель / характеристика", "Ед.", "Кол-во на модуль", "Кол-во общее",
        "Цена, руб", "Сумма на модуль, руб", "Сумма общие, руб", "Шаг ввода общих", "Источник цены", "Дата", "Статус"]
header(sp, 3, cols, [5, 24, 48, 34, 9, 10, 10, 11, 13, 13, 9, 55, 11, 11])
r0 = 4
for i, it in enumerate(SD.ITEMS):
    rr = r0 + i
    sec, nm, model, unit, qm, qc, price, src, date, status, step = it
    vals = [i + 1, sec, nm, model, unit, qm, qc, price, f"=F{rr}*H{rr}", f"=G{rr}*H{rr}", step, src, date, status]
    for j, v in enumerate(vals, 1):
        c = sp.cell(row=rr, column=j, value=v)
        c.border = BOX
        c.font = BLUE if j in (6, 7, 8, 11) else (Font(name=F, size=9) if j in (12, 13, 14) else BLACK)
        if j in (8, 9, 10):
            c.number_format = RUB
        if j in (6, 7):
            c.number_format = '#,##0.00'
rN = r0 + len(SD.ITEMS) - 1
name("sp_sec", f"'Спецификация'!$B${r0}:$B${rN}")
name("sp_mod", f"'Спецификация'!$I${r0}:$I${rN}")
name("sp_com", f"'Спецификация'!$J${r0}:$J${rN}")
name("sp_step", f"'Спецификация'!$K${r0}:$K${rN}")
tr = rN + 2
put(sp, f"C{tr}", "ИТОГО без непредвиденных", bold=True)
put(sp, f"I{tr}", f"=SUM(I{r0}:I{rN})", fmt=RUB, bold=True)
put(sp, f"J{tr}", f"=SUM(J{r0}:J{rN})", fmt=RUB, bold=True)
sp.freeze_panes = "D4"

# ====================================================================== CAPEX
cx = wb.create_sheet("CAPEX")
cx["A1"] = "CAPEX по разделам и шагам масштабирования, руб"
cx["A1"].font = TITLE
header(cx, 3, ["Раздел", "На 1 модуль", "Общие (шаг 1)", "Шаг 1: 1 модуль", "Шаг 2: 2 модуля", "Шаг 4: 4 модуля", "Здание?"],
       [44, 14, 14, 16, 16, 16, 9])
secs = SD.sections()
for i, s in enumerate(secs):
    rr = 4 + i
    put(cx, f"A{rr}", s)
    put(cx, f"B{rr}", f'=SUMIF(sp_sec,A{rr},sp_mod)', GREEN, RUB)
    put(cx, f"C{rr}", f'=SUMIFS(sp_com,sp_sec,A{rr},sp_step,"<=1")', GREEN, RUB)
    for col, n in (("D", 1), ("E", 2), ("F", 4)):
        put(cx, f"{col}{rr}", f'={n}*B{rr}+SUMIFS(sp_com,sp_sec,$A{rr},sp_step,"<={n}")', BLACK, RUB)
    put(cx, f"G{rr}", 1 if s in SD.BUILDING_SECTIONS else 0, BLUE)
last = 3 + len(secs)
rs = last + 1
put(cx, f"A{rs}", "Итого без непредвиденных", bold=True)
for col in "BCDEF":
    put(cx, f"{col}{rs}", f"=SUM({col}4:{col}{last})", fmt=RUB, bold=True)
put(cx, f"A{rs+1}", "Непредвиденные расходы")
for col in "BCDEF":
    put(cx, f"{col}{rs+1}", f"={col}{rs}*contingency", fmt=RUB)
put(cx, f"A{rs+2}", "ИТОГО CAPEX", bold=True)
for col in "BCDEF":
    put(cx, f"{col}{rs+2}", f"={col}{rs}+{col}{rs+1}", fmt=RUB, bold=True, fill=KEY_FILL)
put(cx, f"A{rs+3}", "в т. ч. здание (разделы 1–4) с непредвиденными")
for col in "DEF":
    put(cx, f"{col}{rs+3}", f"=SUMPRODUCT({col}4:{col}{last},$G$4:$G${last})*(1+contingency)", fmt=RUB)
put(cx, f"A{rs+4}", "в т. ч. оборудование и сети с непредвиденными")
for col in "DEF":
    put(cx, f"{col}{rs+4}", f"={col}{rs+2}-{col}{rs+3}", fmt=RUB)
put(cx, f"A{rs+5}", "Поголовье, гол")
for col, n in (("D", 1), ("E", 2), ("F", 4)):
    put(cx, f"{col}{rs+5}", f"={n}*hens_mod", fmt=RUB)
put(cx, f"A{rs+6}", "CAPEX на голову, руб", bold=True)
for col in "DEF":
    put(cx, f"{col}{rs+6}", f"={col}{rs+2}/{col}{rs+5}", fmt=RUB, bold=True)
put(cx, f"A{rs+7}", "Прирост CAPEX на шаге")
put(cx, f"D{rs+7}", f"=D{rs+2}", fmt=RUB)
put(cx, f"E{rs+7}", f"=E{rs+2}-D{rs+2}", fmt=RUB)
put(cx, f"F{rs+7}", f"=F{rs+2}-E{rs+2}", fmt=RUB)
put(cx, f"A{rs+8}", "Оборотный капитал на запуск модуля (молодка + корм)")
put(cx, f"B{rs+8}", "=hens_mod*pullet_price+hens_mod*feed_g/1000*30.4*wc_months*feed_price", fmt=RUB)
for col, n in (("D", 1), ("E", 2), ("F", 4)):
    put(cx, f"{col}{rs+8}", f"={n}*$B${rs+8}", fmt=RUB)
name("capex1", f"'CAPEX'!$D${rs+2}")
name("capex2", f"'CAPEX'!$E${rs+2}")
name("capex4", f"'CAPEX'!$F${rs+2}")
name("bld1", f"'CAPEX'!$D${rs+3}")
name("bld2", f"'CAPEX'!$E${rs+3}")
name("bld4", f"'CAPEX'!$F${rs+3}")
name("wc_mod", f"'CAPEX'!$B${rs+8}")
cx_total_row = rs + 2

# ====================================================================== Экономика (установившийся год)
ec = wb.create_sheet("Экономика")
ec["A1"] = "Экономика установившегося года (без налогов: доход ЛПХ, п. 13 ст. 217 НК РФ — проверить условия)"
ec["A1"].font = TITLE
header(ec, 3, ["Показатель", "1 модуль", "2 модуля", "4 модуля", "Комментарий"], [52, 15, 15, 15, 60])
E = {}


def erow(label, f1, f2, f4, note="", fmt=RUB, bold=False, key=None, fill=None):
    rr = erow.r
    put(ec, f"A{rr}", label, bold=bold)
    for col, f in (("B", f1), ("C", f2), ("D", f4)):
        put(ec, f"{col}{rr}", f, fmt=fmt, bold=bold, fill=fill)
    ec[f"E{rr}"] = note
    ec[f"E{rr}"].font = Font(name=F, size=9)
    if key:
        E[key] = rr
    erow.r += 1
    return rr


erow.r = 4


def per(expr):
    """формула для трёх колонок: n = 1, 2, 4 (подставляется {n})."""
    return [expr.replace("{n}", str(n)) for n in (1, 2, 4)]


erow("Модулей", 1, 2, 4, fmt='0', key="n")
erow("Поголовье (мест)", *per("={n}*hens_mod"), key="hens")
erow("Яиц всего за год", *per("={n}*hens_mod*eggs_hh*cyc_year"), key="eggs")
erow("Яиц товарных за год", *[f"={c}{E['eggs']}*saleable" for c in "BCD"], key="eggs_s")
erow("Десятков товарных", *[f"={c}{E['eggs_s']}/10" for c in "BCD"], key="dz", note="на 1 место ≈ eggs_hh × cyc_year × saleable / 10")
erow("ВЫРУЧКА", "", "", "", bold=True)
erow("Яйцо", *[f"={c}{E['dz']}*price_blend" for c in "BCD"], key="rev_egg")
erow("Выбракованная птица", *per("={n}*hens_mod*(1-mortality)*spent_price*cyc_year"), key="rev_spent")
erow("Итого выручка", *[f"={c}{E['rev_egg']}+{c}{E['rev_spent']}" for c in "BCD"], key="rev", bold=True)
erow("ПЕРЕМЕННЫЕ ЗАТРАТЫ", "", "", "", bold=True)
erow("Корм, кг/год", *per("={n}*hens_mod*(1-mortality/2)*lay_days*feed_g/1000*cyc_year"), key="feed_kg", fmt=RUB)
erow("Корм", *[f"={c}{E['feed_kg']}*feed_price" for c in "BCD"], key="c_feed")
erow("Молодка (ремонт стада)", *per("={n}*hens_mod*pullet_price*cyc_year"), key="c_pul")
erow("Упаковка", *[f"={c}{E['dz']}*pack_cost" for c in "BCD"], key="c_pack")
erow("Сбыт (доставка)", *[f"={c}{E['dz']}*sales_cost*share_direct" for c in "BCD"], key="c_sales")
erow("Подстилка", *per("={n}*litter_m3*litter_price"), key="c_lit")
erow("Ветеринария и дезинфекция", *per("={n}*(hens_mod*vet_hen+disinf_cycle)*cyc_year+vet_fixed"), key="c_vet")
erow("Вода", *per("={n}*hens_mod*0.22*365/1000*water_price"), key="c_wat", note="0,22 л/гол/сут; при своей скважине обнулить water_price")
erow("Электроэнергия", "=kwh1*tariff", "=kwh2*tariff", "=kwh4*tariff", key="c_el", note="кВт·ч из calc/systems.py × тариф")
erow("Связь и ТО генератора", "=comm", "=comm", "=comm", key="c_com")
erow("Ремонт здания и оборудования", "=bld1*rep_bld+(capex1-bld1)*rep_eq", "=bld2*rep_bld+(capex2-bld2)*rep_eq",
     "=bld4*rep_bld+(capex4-bld4)*rep_eq", key="c_rep")
erow("Итого денежные затраты (без труда)", *[f"=SUM({c}{E['c_feed']}:{c}{E['c_rep']})" for c in "BCD"], key="cost", bold=True)
erow("EBITDA до оплаты труда владельца", *[f"={c}{E['rev']}-{c}{E['cost']}" for c in "BCD"], key="ebitda", bold=True, fill=KEY_FILL,
     note="денежный поток установившегося года, если владелец работает сам")
erow("Труд владельца (альтернативная стоимость)", "=lab1*365/60*labour_rate", "=lab2*365/60*labour_rate", "=lab4*365/60*labour_rate", key="c_lab")
erow("EBITDA после оплаты труда", *[f"={c}{E['ebitda']}-{c}{E['c_lab']}" for c in "BCD"], key="ebitda_l", bold=True)
erow("Амортизация", "=bld1/life_bld+(capex1-bld1)/life_eq", "=bld2/life_bld+(capex2-bld2)/life_eq", "=bld4/life_bld+(capex4-bld4)/life_eq", key="dep")
erow("Прибыль после амортизации, без труда", *[f"={c}{E['ebitda']}-{c}{E['dep']}" for c in "BCD"], key="np", bold=True)
erow("Прибыль после амортизации и труда", *[f"={c}{E['ebitda_l']}-{c}{E['dep']}" for c in "BCD"], key="np_l", bold=True)
erow("ПОКАЗАТЕЛИ", "", "", "", bold=True)
erow("Маржа EBITDA (до труда), % выручки", *[f"=IF({c}{E['rev']}=0,0,{c}{E['ebitda']}/{c}{E['rev']})" for c in "BCD"], fmt=PCT, key="m_pct")
erow("EBITDA до труда на 1 место, руб/год", *[f"={c}{E['ebitda']}/{c}{E['hens']}" for c in "BCD"], key="eb_hen")
erow("Полная себестоимость 10 яиц (с трудом и амортизацией)", *[f"=({c}{E['cost']}+{c}{E['c_lab']}+{c}{E['dep']}-{c}{E['rev_spent']})/{c}{E['dz']}" for c in "BCD"], fmt=RUB2, key="unit_cost")
erow("Безубыточная цена 10 яиц: денежная (без труда и амортизации)", *[f"=({c}{E['cost']}-{c}{E['rev_spent']})/{c}{E['dz']}" for c in "BCD"], fmt=RUB2, key="be_cash")
erow("Безубыточная цена 10 яиц: полная", *[f"={c}{E['unit_cost']}" for c in "BCD"], fmt=RUB2, key="be_full")
erow("CAPEX", "=capex1", "=capex2", "=capex4", key="capex")
erow("Простая окупаемость по EBITDA до труда, лет", *[f"=IF({c}{E['ebitda']}<=0,\"не окупается\",{c}{E['capex']}/{c}{E['ebitda']})" for c in "BCD"], fmt='0.0', key="pb", fill=KEY_FILL)
erow("Простая окупаемость с оплатой труда, лет", *[f"=IF({c}{E['ebitda_l']}<=0,\"не окупается\",{c}{E['capex']}/{c}{E['ebitda_l']})" for c in "BCD"], fmt='0.0', key="pb_l")
erow("Безубыточное поголовье при текущих ценах (без труда), гол", *[
    f"=IF(({c}{E['rev']}-({c}{E['cost']}-{c}{E['c_el']}-{c}{E['c_com']}-{c}{E['c_rep']}-vet_fixed))<=0,\"нет\",({c}{E['c_el']}+{c}{E['c_com']}+{c}{E['c_rep']}+vet_fixed+{c}{E['dep']})/(({c}{E['rev']}-({c}{E['cost']}-{c}{E['c_el']}-{c}{E['c_com']}-{c}{E['c_rep']}-vet_fixed))/{c}{E['hens']}))"
    for c in "BCD"], fmt='#,##0', key="be_hens", note="постоянные (э/э, связь, ремонт, ветврач, амортизация) / вклад на голову")
for k in ("ebitda", "c_feed", "dz", "feed_kg", "np", "np_l", "rev", "c_el", "eggs_s", "c_pack", "rev_spent", "hens", "c_lab"):
    name(f"e4_{k}", f"'Экономика'!$D${E[k]}")
    name(f"e1_{k}", f"'Экономика'!$B${E[k]}")
ec.freeze_panes = "B4"

# ====================================================================== ДДС 10 лет
cf = wb.create_sheet("ДДС_10лет")
cf["A1"] = "Денежный поток 10 лет при масштабировании 1 → 2 → 4 модуля, руб (номинал, без инфляции цен)"
cf["A1"].font = TITLE
NY = 10
yc = [get_column_letter(2 + i) for i in range(NY)]
header(cf, 3, ["Статья"] + [f"Год {i+1} ({2027+i})" for i in range(NY)] + ["Комментарий"], [50] + [13] * NY + [50])
COM = get_column_letter(2 + NY)
put(cf, "A4", "Модулей в работе (на конец года)")
for i, v in enumerate([1, 2, 4] + [4] * (NY - 3)):
    put(cf, f"{yc[i]}4", v, BLUE, '0')
put(cf, "A5", "Новых модулей за год")
put(cf, f"{yc[0]}5", f"={yc[0]}4", fmt='0')
for i in range(1, NY):
    put(cf, f"{yc[i]}5", f"={yc[i]}4-{yc[i-1]}4", fmt='0')
put(cf, "A6", "Доля года продуктивности для нового модуля")
for i, v in enumerate([0.45] + [0.75] * (NY - 1)):
    put(cf, f"{yc[i]}6", v, BLUE, PCT)
cf[f"{COM}6"] = "Год 1: стройка мар–май, посадка в июне. Далее — посадка в начале года, яйцо с 20–21 нед"
put(cf, "A7", "Модуле-эквивалент продуктивных")
for i in range(NY):
    prev = f"{yc[i-1]}4" if i > 0 else "0"
    put(cf, f"{yc[i]}7", f"={prev}+{yc[i]}5*{yc[i]}6", fmt=RUB2)
labels = {8: "Выручка", 9: "Переменные затраты (корм, молодка, упаковка, сбыт, подстилка, вет, вода)",
          10: "Постоянные: э/э, связь, ремонт, ветврач", 11: "EBITDA до оплаты труда", 12: "CAPEX (прирост)",
          13: "Оборотный капитал на запуск модулей", 14: "Денежный поток (без оплаты труда)",
          15: "Накопленный денежный поток", 16: "Труд владельца (альтернативная стоимость)",
          17: "Денежный поток с оплатой труда", 18: "Накопленный с оплатой труда"}
for rr_, lab in labels.items():
    put(cf, f"A{rr_}", lab, bold=rr_ in (11, 14, 15))
rev_mod = f"('Экономика'!$D${E['rev']}/4)"
var_mod = (f"(('Экономика'!$D${E['c_feed']}+'Экономика'!$D${E['c_pul']}+'Экономика'!$D${E['c_pack']}+'Экономика'!$D${E['c_sales']}"
           f"+'Экономика'!$D${E['c_lit']}+'Экономика'!$D${E['c_wat']}+'Экономика'!$D${E['c_vet']}-vet_fixed)/4)")
for i in range(NY):
    c = yc[i]
    put(cf, f"{c}8", f"={c}7*{rev_mod}", GREEN, RUB)
    put(cf, f"{c}9", f"=-{c}7*{var_mod}", GREEN, RUB)
    fix = (f"-(IF({c}4<=1,kwh1,IF({c}4<=2,kwh2,kwh4))*tariff+comm+vet_fixed"
           f"+IF({c}4<=1,bld1*rep_bld+(capex1-bld1)*rep_eq,IF({c}4<=2,bld2*rep_bld+(capex2-bld2)*rep_eq,bld4*rep_bld+(capex4-bld4)*rep_eq)))")
    put(cf, f"{c}10", "=" + fix, fmt=RUB)
    put(cf, f"{c}11", f"=SUM({c}8:{c}10)", fmt=RUB, bold=True)
    cap_now = f"IF({c}4<=1,capex1,IF({c}4<=2,capex2,capex4))"
    cap_prev = "0" if i == 0 else f"IF({yc[i-1]}4<=1,capex1,IF({yc[i-1]}4<=2,capex2,capex4))"
    put(cf, f"{c}12", f"=-({cap_now}-{cap_prev})", fmt=RUB)
    put(cf, f"{c}13", f"=-{c}5*wc_mod", fmt=RUB)
    put(cf, f"{c}14", f"={c}11+{c}12+{c}13", fmt=RUB, bold=True)
    put(cf, f"{c}15", f"={c}14" if i == 0 else f"={yc[i-1]}15+{c}14", fmt=RUB, bold=True)
    put(cf, f"{c}16", f"=-IF({c}4<=1,lab1,IF({c}4<=2,lab2,lab4))*365/60*labour_rate", fmt=RUB)
    put(cf, f"{c}17", f"={c}14+{c}16", fmt=RUB)
    put(cf, f"{c}18", f"={c}17" if i == 0 else f"={yc[i-1]}18+{c}17", fmt=RUB)
Y5, Y10 = yc[4], yc[9]
put(cf, "A20", "Остаточная стоимость активов: конец года 5 / конец года 10 (линейно)")
put(cf, f"{Y5}20", "=bld4*(1-4.5/life_bld)+(capex4-bld4)*MAX(0,1-4.5/life_eq)", fmt=RUB)
put(cf, f"{Y10}20", "=bld4*(1-9.5/life_bld)+(capex4-bld4)*MAX(0,1-9.5/life_eq)", fmt=RUB)
cf[f"{COM}20"] = "средний возраст активов 4,5 / 9,5 года (ввод в годы 1–3); оборудование после 7 лет — 0"
rows_k = [
    ("NPV 5 лет (без оплаты труда, с остаточной стоимостью)", f"=NPV(disc,B14,C14,D14,E14,F14+{Y5}20)"),
    ("NPV 10 лет (без оплаты труда, с остаточной стоимостью)", f"=NPV(disc,B14:J14)+(K14+{Y10}20)/(1+disc)^10"),
    ("NPV 10 лет с оплатой труда, с остаточной стоимостью", f"=NPV(disc,B17:J17)+(K17+{Y10}20)/(1+disc)^10"),
    ("IRR 10 лет (без оплаты труда, с остаточной стоимостью)", "=IRR(B24:K24)"),
    ("Год выхода накопленного потока в плюс (без труда)", '=IF(K15<0,"после 10-го года",MATCH(TRUE,INDEX(B15:K15>=0,0),0))'),
    ("Год выхода в плюс с оплатой труда", '=IF(K18<0,"после 10-го года",MATCH(TRUE,INDEX(B18:K18>=0,0),0))'),
]
for j, (lab, f) in enumerate(rows_k):
    put(cf, f"A{21+j if j < 3 else 22+j}", lab, bold=j in (1, 3, 4))
put(cf, "B21", rows_k[0][1], fmt=RUB)
put(cf, "B22", rows_k[1][1], fmt=RUB, bold=True, fill=KEY_FILL)
put(cf, "B23", rows_k[2][1], fmt=RUB)
put(cf, "A24", "Поток для IRR (год 10 с остаточной стоимостью)")
for i in range(NY):
    c = yc[i]
    put(cf, f"{c}24", f"={c}14" + (f"+{Y10}20" if c == Y10 else ""), fmt=RUB)
put(cf, "A25", rows_k[3][0], bold=True)
put(cf, "B25", rows_k[3][1], fmt=PCT, bold=True, fill=KEY_FILL)
put(cf, "A26", rows_k[4][0], bold=True)
put(cf, "B26", rows_k[4][1], fmt='0', bold=True, fill=KEY_FILL)
put(cf, "A27", rows_k[5][0])
put(cf, "B27", rows_k[5][1], fmt='0')

# ====================================================================== Чувствительность
se = wb.create_sheet("Чувствительность")
se["A1"] = "Чувствительность EBITDA (до труда) установившегося года, 4 модуля (400 гол), руб"
se["A1"].font = TITLE
header(se, 3, ["Фактор", "Изменение", "Значение фактора", "Δ EBITDA, руб/год", "EBITDA, руб/год", "Окупаемость CAPEX, лет", "Как считается"],
       [36, 12, 16, 16, 16, 14, 70])
base = "e4_ebitda"
rows_s = [
    ("База", 0, "=price_direct", "=0", "все допущения листа «Допущения»"),
    ("Цена корма", 0.2, "=feed_price*(1+B{r})", "=-e4_c_feed*B{r}", "Δ = −затраты на корм × δ"),
    ("Цена корма", -0.2, "=feed_price*(1+B{r})", "=-e4_c_feed*B{r}", ""),
    ("Цена яйца (обе цены)", 0.2, "=price_direct*(1+B{r})", "=e4_dz*price_blend*B{r}", "Δ = десятки × средняя цена × δ"),
    ("Цена яйца (обе цены)", -0.2, "=price_direct*(1+B{r})", "=e4_dz*price_blend*B{r}", ""),
    ("Падёж, п.п. за цикл", 0.05, "=mortality+B{r}", "=-B{r}/2*(e4_rev-e4_rev_spent)-B{r}*e4_rev_spent/(1-mortality)+B{r}/2*e4_c_feed/(1-mortality/2)",
     "доп. падёж в среднем с середины цикла: −½δ яйца, −δ выбраковки, +½δ корм"),
    ("Падёж, п.п. за цикл", -0.03, "=mortality+B{r}", "=-B{r}/2*(e4_rev-e4_rev_spent)-B{r}*e4_rev_spent/(1-mortality)+B{r}/2*e4_c_feed/(1-mortality/2)", ""),
    ("Продуктивность (яиц на несушку)", 0.10, "=eggs_hh*(1+B{r})", "=(e4_rev-e4_rev_spent-e4_c_pack-e4_dz*sales_cost*share_direct)*B{r}", "выручка яйца − упаковка − сбыт, × δ"),
    ("Продуктивность (яиц на несушку)", -0.10, "=eggs_hh*(1+B{r})", "=(e4_rev-e4_rev_spent-e4_c_pack-e4_dz*sales_cost*share_direct)*B{r}", ""),
    ("Тариф э/э", 0.30, "=tariff*(1+B{r})", "=-e4_c_el*B{r}", ""),
    ("Тариф э/э → коммерческий (КФХ/ИП)", "=tariff_comm/tariff-1", "=tariff_comm", "=-e4_c_el*B{r}", "переход на тариф прочих потребителей"),
    ("Доля прямых продаж", -0.35, "=share_direct+B{r}", "=e4_dz*(price_direct-price_wh)*B{r}", "если удастся продать напрямую только 50 %"),
    ("CAPEX (хозспособ −12 % / перерасход +15 %)", -0.12, "=capex4*(1+B{r})", "=-(capex4*B{r})*(rep_bld+rep_eq)/2", "окупаемость ниже считается от изменённого CAPEX"),
    ("CAPEX (хозспособ −12 % / перерасход +15 %)", 0.15, "=capex4*(1+B{r})", "=-(capex4*B{r})*(rep_bld+rep_eq)/2", ""),
]
for i, (fac, d, val, delta, note) in enumerate(rows_s):
    rr = 4 + i
    put(se, f"A{rr}", fac)
    put(se, f"B{rr}", d, BLUE if not isinstance(d, str) else BLACK, PCT)
    put(se, f"C{rr}", val.replace("{r}", str(rr)), fmt=RUB2)
    put(se, f"D{rr}", delta.replace("{r}", str(rr)), fmt=RUB)
    put(se, f"E{rr}", f"={base}+D{rr}", fmt=RUB, bold=(i == 0))
    cap = f"capex4*(1+B{rr})" if fac.startswith("CAPEX") else "capex4"
    put(se, f"F{rr}", f'=IF(E{rr}<=0,"не окупается",{cap}/E{rr})', fmt='0.0')
    se[f"G{rr}"] = note
    se[f"G{rr}"].font = Font(name=F, size=9)
put(se, "B5", 0.2, BLUE, PCT)
gr = 4 + len(rows_s) + 2
se[f"A{gr}"] = "Двухфакторная таблица: EBITDA до труда (4 модуля), руб/год. Строки — цена яйца прямых продаж, столбцы — цена корма"
se[f"A{gr}"].font = BOLD
feed_vals = [28, 32, 35.5, 39, 43]
egg_vals = [110, 130, 150, 160, 180, 200, 220]
put(se, f"A{gr+1}", "Цена яйца \\ корм, руб/кг", bold=True)
for j, fv in enumerate(feed_vals):
    put(se, f"{get_column_letter(2+j)}{gr+1}", fv, BLUE, RUB2)
for i, ev in enumerate(egg_vals):
    rr = gr + 2 + i
    put(se, f"A{rr}", ev, BLUE, RUB)
    for j in range(len(feed_vals)):
        col = get_column_letter(2 + j)
        put(se, f"{col}{rr}",
            f"={base}+e4_dz*share_direct*($A{rr}-price_direct)-e4_feed_kg*({col}${gr+1}-feed_price)", fmt=RUB)
se.freeze_panes = "A4"

# ====================================================================== Сценарии
sc = wb.create_sheet("Сценарии")
sc["A1"] = "Сценарии: установившийся год, 4 модуля (400 мест). Драйверы сценария — синие ячейки"
sc["A1"].font = TITLE
header(sc, 3, ["Показатель", "Пессимистичный", "Базовый", "Оптимистичный", "Комментарий"], [48, 16, 16, 16, 60])
drv = [
    ("Цена яйца прямых продаж, руб/10", [140, "=price_direct", 190], RUB, "диапазон Казани 145–250 (поиск 08.12.2026)"),
    ("Цена корма, руб/кг", [40, "=feed_price", 31], RUB2, "оптимист.: опт от завода/своя дробилка + БВМК — оценка"),
    ("Яиц на начальную несушку к 80 нед", [310, "=eggs_hh", 360], RUB, ""),
    ("Падёж за цикл", [0.10, "=mortality", 0.05], PCT, ""),
    ("Доля прямых продаж", [0.6, "=share_direct", 0.95], PCT, ""),
    ("Цена молодки, руб", [650, "=pullet_price", 450], RUB, ""),
]
for i, (lab, vals, fmt, note) in enumerate(drv):
    rr = 4 + i
    put(sc, f"A{rr}", lab)
    for col, v in zip("BCD", vals):
        put(sc, f"{col}{rr}", v, BLUE if not isinstance(v, str) else GREEN, fmt, fill=KEY_FILL if col != "C" else None)
    sc[f"E{rr}"] = note
calc_rows = [
    ("Десятков товарных", "=4*hens_mod*{c}6*cyc_year*saleable/10", RUB),
    ("Выручка (яйцо + выбраковка)", "={c}10*({c}8*{c}4+(1-{c}8)*price_wh)+4*hens_mod*(1-{c}7)*spent_price*cyc_year", RUB),
    ("Корм", "=4*hens_mod*(1-{c}7/2)*lay_days*feed_g/1000*cyc_year*{c}5", RUB),
    ("Молодка", "=4*hens_mod*{c}9*cyc_year", RUB),
    ("Упаковка и сбыт", "={c}10*(pack_cost+sales_cost*{c}8)", RUB),
    ("Прочие денежные затраты (как в базе)", "='Экономика'!$D${lit}+'Экономика'!$D${vet}+'Экономика'!$D${wat}+'Экономика'!$D${el}+'Экономика'!$D${com}+'Экономика'!$D${rep}", RUB),
    ("EBITDA до труда", "={c}11-{c}12-{c}13-{c}14-{c}15", RUB),
    ("EBITDA после труда", "={c}16-lab4*365/60*labour_rate", RUB),
    ("Простая окупаемость CAPEX, лет (до труда)", '=IF({c}16<=0,"не окупается",capex4/{c}16)', '0.0'),
    ("Полная себестоимость 10 яиц, руб", "=({c}12+{c}13+{c}14+{c}15+lab4*365/60*labour_rate+'Экономика'!$D${dep}-4*hens_mod*(1-{c}7)*spent_price*cyc_year)/{c}10", RUB2),
]
for i, (lab, f, fmt) in enumerate(calc_rows):
    rr = 10 + i
    put(sc, f"A{rr}", lab, bold=lab.startswith("EBITDA") or lab.startswith("Простая"))
    for c in "BCD":
        ff = f.replace("{c}", c).format(lit=E["c_lit"], vet=E["c_vet"], wat=E["c_wat"], el=E["c_el"], com=E["c_com"],
                                         rep=E["c_rep"], dep=E["dep"]) if "{lit}" in f or "{dep}" in f else f.replace("{c}", c)
        put(sc, f"{c}{rr}", ff, fmt=fmt, bold=lab.startswith("EBITDA") or lab.startswith("Простая"))

# ====================================================================== TCO
tc = wb.create_sheet("TCO_5лет")
tc["A1"] = "Сравнение ключевых решений по совокупной стоимости владения за 5 лет (блок 4 модуля), руб"
tc["A1"].font = TITLE
tc["A2"] = "TCO = CAPEX + 5 × (эксплуатационные затраты + ожидаемые потери от отказов) − остаточная стоимость. Меньше — лучше."
tc["A2"].font = Font(name=F, size=9, italic=True)
header(tc, 4, ["Решение / вариант", "CAPEX", "Затраты в год", "Ожидаемые потери в год", "Остаток через 5 лет", "TCO 5 лет",
               "Мин. TCO", "Основание цифр"], [46, 13, 13, 14, 14, 14, 8, 80])
tr = [5]


def block(title, rows):
    r = tr[0]
    c = tc.cell(row=r, column=1, value=title)
    c.font = BOLD
    for col in range(1, 9):
        tc.cell(row=r, column=col).fill = SUB_FILL
    r += 1
    first = r
    for lab, capex, opex, loss, resid, note in rows:
        put(tc, f"A{r}", lab)
        for col, v in (("B", capex), ("C", opex), ("D", loss), ("E", resid)):
            put(tc, f"{col}{r}", v, BLUE if not (isinstance(v, str) and v.startswith("=")) else BLACK, RUB)
        put(tc, f"F{r}", f"=B{r}+5*(C{r}+D{r})-E{r}", fmt=RUB, bold=True)
        tc[f"H{r}"] = note
        tc[f"H{r}"].font = Font(name=F, size=9)
        tc[f"H{r}"].alignment = Alignment(wrap_text=True)
        r += 1
    last = r - 1
    for rr in range(first, last + 1):
        put(tc, f"G{rr}", f'=IF(F{rr}=MIN($F${first}:$F${last}),"✔","")')
    tr[0] = r + 1


bld_shell = "=bld4"
block("1. Каркас здания (4 модуля + отсек)", [
    ("A. Деревянный каркас + минвата (принят)", bld_shell, "=bld4*rep_bld", 2000, "=bld4*(1-5/life_bld)",
     "CAPEX — лист CAPEX (разделы 1–4); риск грызунов 2 000 руб/год — оценка"),
    ("B. Сэндвич-панели PIR 100 мм на ЛСТК", "=bld4*1.4", "=bld4*1.4*0.01", 6000, "=bld4*1.4*(1-5/life_bld)",
     "оценка +40 % к CAPEX коробки (цены РФ на PIR-панели поиском не найдены; KZ ≈14 400 тенге/м²); грызуны в PIR-сердечнике — 6 000/год; срок службы принят равным для всех вариантов"),
    ("C. SIP-панели (ОСП + пенополистирол)", "=bld4*0.95", "=bld4*0.95*0.02", 12000, "=bld4*0.95*(1-5/20)",
     "оценка; ПСБ — гнездование грызунов и горючесть Г3–Г4, повышенный риск в птичнике"),
])
dh = TH["annual"]["middle"]["deficit_degree_hours_Kh"]
area_walls4 = round(4 * SD.TM["ext_wall_ins_m2"] + SD.TS["ext_wall_ins_m2"] + 2 * SD.TM["cross_wall_m2"], 1)
wu = TH["wall_variants_U"]
block(f"2. Утепление наружных стен ({area_walls4} м²; часы дефицита тепла — {dh} К·ч/год из thermal.py)", [
    (f"100 мм (U={wu['100']})", f"={area_walls4}*0.10*3300", f"=({wu['100']}-{wu['150+50']})*{area_walls4}*{dh}/1000*tariff", 3000, 0,
     "конденсат на стойках при −25 и RH≥70 % — ожидаемые потери 3 000/год (оценка)"),
    (f"150 мм (U={wu['150']})", f"={area_walls4}*0.15*3300", f"=({wu['150']}-{wu['150+50']})*{area_walls4}*{dh}/1000*tariff", 1000, 0,
     "мостики по стойкам: t поверхности 6,4 °C ≈ точке росы при 80 % RH"),
    (f"150+50 мм перекрёстно (U={wu['150+50']}, принят)", f"={area_walls4}*0.20*3300+{area_walls4}/0.6*0.05*0.05*20000", 0, 0, 0,
     "база сравнения; рейка 50×50 шаг 600"),
    (f"200+50 мм (U={wu['200+50']})", f"={area_walls4}*0.25*3300+{area_walls4}/0.6*0.05*0.05*20000+{area_walls4}*0.05*1.5*20000/0.6*0.15",
     f"=({wu['200+50']}-{wu['150+50']})*{area_walls4}*{dh}/1000*tariff", 0, 0, "каркас 50×200 вместо 50×150 (дороже пиломатериал)"),
])
block("3. Контроллер и мониторинг (4 зоны)", [
    ("A. Wiren Board 8 + модули Modbus (принят)", 34000 + 4 * 4200 + 2 * 6500 + 2 * 6000 + 4500 + 4 * 9500, "=16*labour_rate/5+1000", "=0.02*15000",
     0, "оборудование — лист Спецификация; наладка 16 ч; отказ 2 %/год × потери 15 000 руб"),
    ("B. ОВЕН ПР200 ×2 + расширения + ПВТ110 + CO2 + GSM-модуль", 2 * 17754 + 2 * 6000 + 4 * 7000 + 4 * 15000 + 10000,
     "=24*labour_rate/5+1000", "=0.01*15000", 0,
     "ПР200-220.2.2.0 17 754 руб (owen.ru, Сатро-Паладин); прочее — оценка; программирование OWEN Logic 24 ч"),
    ("C. ESP32 + ESPHome/Home Assistant (самосборка)", 30000, "=40*labour_rate/5+1000", "=0.10*15000", 0,
     "дёшево, но отказ 10 %/год (самосборка, питание, ПО) и 40 ч наладки — оценка"),
    ("C'. То же + потеря 0,5 % продуктивности от дрейфа бытовых датчиков в аммиаке", 30000, "=40*labour_rate/5+1000+2*4*1500",
     "=0.10*15000+0.005*e4_rev", 0, "порог: при потере ≥0,5 % выручки (или 2 заменах датчиков в год) самосборка проигрывает WB8"),
    ("D. Специализированный контроллер птичника", 150000, "=8*labour_rate/5+1000", "=0.01*15000", 0,
     "Rotem/Stienen/Fancom — оценка; рассчитаны на крупные корпуса, избыточны"),
])
block("4. Резервное питание (кроме DC-ИБП автоматики — есть во всех вариантах)", [
    ("A. Без генератора, только ввод под генератор", 6000, 0, "=0.5*0.4*14000+4*0.3*1500+1*0.3*0.3*(4*hens_mod*pullet_price+80000)", 0,
     "зима: длинные отключения >8 ч 0,5/год × 40 % в мороз × 14 000 руб; короткие 4/год × 30 % × 1 500; лето: отключение >1 ч 1/год × 30 % в жаркие часы × 30 % вероятность массовой гибели × (стадо 4 модулей + 80 000 руб недополученной выручки) — оценка"),
    ("B. Инверторный генератор 3,5 кВт, ручной пуск через ввод", 44000, 4000, "=0.5*0.4*14000*0.3+4*0.3*1500*0.5+1*0.3*0.3*0.5*(4*hens_mod*pullet_price+80000)", "=38000*0.5",
     "оценка цены; владелец или сосед запускает за 1–3 ч — летом этого часто мало; ТО и топливо 4 000/год"),
    ("C. Генератор ≥ 5,5 кВт + АВР с автозапуском, ЩГП (принят)", 84789, 5000, "=(0.5*0.4*14000+1*0.3*0.3*(4*hens_mod*pullet_price+80000))*0.05", "=84789*0.5",
     "Patriot GRS 6500E 52 789 руб (ВсеИнструменты 2026) + АВР 18 000 + ЩГП 6 000 + укрытие 8 000 (оценка); остаточный риск — отказ пуска 5 %"),
])
block("5. Рекуперация тепла вентвоздуха", [
    ("A. Без рекуператора (принят)", 0, 0, 0, 0, f"догрев птичников ≈{(2*TH['annual']['end']['kwh_year']+2*TH['annual']['middle']['kwh_year'])/1000:.1f} МВт·ч/год на 4 модуля (calc); рекуператор в пыльном воздухе обмерзает и требует мойки".replace(".", ",", 1)),
    ("B. Пластинчатый рекуператор на модуль", 4 * 25000, f"=-0.6*{TH['annual']['middle']['kwh_year']}*4*tariff+4*12*0.5*labour_rate", 2000, "=100000*0.5",
     "экономия ≤60 % догрева; ежемесячная мойка от пыли 0,5 ч; обмерзание при −25 — риск"),
])
L4, L4a = SY["mod4"]["labour"]["total_min_per_day"], SY["mod4"]["labour_auger"]["total_min_per_day"]
block("6. Кормление", [
    ("A. Бункерные кормушки 4×20 кг на модуль (принят)", 16 * 2500, 0, 0, "=40000*0.3",
     "базовая линия трудозатрат"),
    ("B. Шнековая кормолиния с бункером через все модули", 90000, f"=-({L4}-{L4a})*365/60*labour_rate+2000", 1500, "=90000*0.4",
     f"экономия {round(L4 - L4a, 1)} мин/сут (calc/systems.py); ТО 2 000/год; риск заклинивания"),
])

# ====================================================================== Энергия (справочно)
en = wb.create_sheet("Энергия")
en["A1"] = "Годовое потребление электроэнергии, кВт·ч (из calc/systems.py и calc/thermal.py)"
en["A1"].font = TITLE
header(en, 3, ["Потребитель", "1 модуль", "2 модуля", "4 модуля"], [60, 12, 12, 12])
keys = list(SY["mod4"]["energy_rows"].keys())
rr = 4
for k in keys:
    base_k = k.split(" × ")[0]
    put(en, f"A{rr}", base_k)
    for col, m in (("B", "mod1"), ("C", "mod2"), ("D", "mod4")):
        v = next((val for kk, val in SY[m]["energy_rows"].items() if kk.split(" × ")[0] == base_k), 0)
        put(en, f"{col}{rr}", v, BLUE, RUB)
    rr += 1
put(en, f"A{rr}", "Итого", bold=True)
for col in "BCD":
    put(en, f"{col}{rr}", f"=SUM({col}4:{col}{rr-1})", fmt=RUB, bold=True)
put(en, f"A{rr+1}", "Стоимость по тарифу, руб/год")
for col in "BCD":
    put(en, f"{col}{rr+1}", f"={col}{rr}*tariff", fmt=RUB)
put(en, f"A{rr+2}", "Проверка: совпадает с допущением kwhN")
put(en, f"B{rr+2}", f"=B{rr}-kwh1", fmt=RUB)
put(en, f"C{rr+2}", f"=C{rr}-kwh2", fmt=RUB)
put(en, f"D{rr+2}", f"=D{rr}-kwh4", fmt=RUB)

for sh in wb.worksheets:
    for row_ in sh.iter_rows():
        for c in row_:
            if c.font and c.font.name != F:
                c.font = Font(name=F, size=c.font.size or 10, bold=c.font.bold, italic=c.font.italic, color=c.font.color)

out = os.path.join(ROOT, "model", "finmodel.xlsx")
wb.save(out)
print("saved", out)
