"""Генерирует docs/05_Спецификация.md и docs/05_Спецификация.csv из calc/spec_data.py (единый источник с finmodel.xlsx)."""
import csv
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "calc"))
import spec_data as S  # noqa: E402


def money(x):
    return f"{x:,.0f}".replace(",", " ")


def num(x):
    return (f"{x:g}").replace(".", ",")


rows = S.ITEMS
cont = 0.10
lines = ["# 05. Спецификация оборудования и материалов", "",
         "Документ сгенерирован скриптом `docs/gen_spec.py` из `calc/spec_data.py`, того же источника, что лист «Спецификация» в "
         "`model/finmodel.xlsx`. Ручных расхождений между ними быть не может. Количества посчитаны по геометрии из `calc/params.py` "
         "и `spec_data.takeoff()`: пиломатериал и минвата идут с запасом на отходы 10 % и 5 %, листовые материалы с запасом 5–15 %. "
         "Цены указаны в рублях с НДС на 08.12.2026. В колонке «Статус» значение «проверено» означает, что цена найдена в открытом "
         "источнике, который указан в строке. Значение «оценка» означает, что цена в РФ поиском не найдена. Тогда она взята из "
         "диапазона аналогов, и диапазон приведён в колонке источника. Перед закупкой каждую позицию со статусом «оценка» нужно "
         "запросить у двух-трёх поставщиков региона.", "",
         "Колонка «На модуль» — количество на каждый модуль птичника 3,0 × 7,4 м. Колонка «Общее» — позиции отсека и общих систем, "
         "они покупаются один раз на шаге 1. Сумма шага 1 = (на модуль + общее) × цена.", ""]
tot_mod = tot_com = 0.0
for sec in S.sections():
    items = [r for r in rows if r[0] == sec]
    sm = sum(r[4] * r[6] for r in items)
    sc = sum(r[5] * r[6] for r in items)
    tot_mod += sm
    tot_com += sc
    lines += [f"## {sec}", "", "| Позиция | Модель / характеристика | Ед. | На модуль | Общее | Цена, руб | Сумма шаг 1, руб | Источник цены | Дата | Статус |",
              "|---|---|---|---|---|---|---|---|---|---|"]
    for r in items:
        s1 = (r[4] + r[5]) * r[6]
        lines.append(f"| {r[1]} | {r[2] or '—'} | {r[3]} | {num(r[4])} | {num(r[5])} | {money(r[6])} | {money(s1)} | {r[7]} | {r[8]} | {r[9]} |")
    lines += ["", f"Итого по разделу: на модуль {money(sm)} руб, общее {money(sc)} руб.", ""]
lines += ["## Сводка CAPEX", "",
          "| Показатель | Шаг 1 (1 модуль) | Шаг 2 (2 модуля) | Шаг 4 (4 модуля) |", "|---|---|---|---|"]
caps = {n: (tot_com + n * tot_mod) for n in (1, 2, 4)}
lines.append("| Без непредвиденных, руб | " + " | ".join(money(caps[n]) for n in (1, 2, 4)) + " |")
lines.append("| Непредвиденные 10 %, руб | " + " | ".join(money(caps[n] * cont) for n in (1, 2, 4)) + " |")
lines.append("| Итого CAPEX, руб | " + " | ".join(money(caps[n] * (1 + cont)) for n in (1, 2, 4)) + " |")
lines.append("| На голову, руб | " + " | ".join(money(caps[n] * (1 + cont) / (100 * n)) for n in (1, 2, 4)) + " |")
n_est = sum(1 for r in rows if r[9] != "проверено")
share_est = sum((r[4] + r[5]) * r[6] for r in rows if r[9] != "проверено") / sum((r[4] + r[5]) * r[6] for r in rows)
lines += ["", f"Позиций всего {len(rows)}, из них со статусом «оценка» {n_est}. На них приходится {share_est * 100:.0f} % суммы шага 1. "
          "Поэтому непредвиденные расходы заложены в размере 10 %, а в листе «Чувствительность» финмодели проверен перерасход +15 %.", "",
          "Ведомость объёмов на модуль (из `takeoff()`): " + "; ".join(f"{k} = {num(round(v, 2))}" for k, v in S.TM.items()) + ".", "",
          "Ведомость объёмов на сервисный отсек: " + "; ".join(f"{k} = {num(round(v, 2))}" for k, v in S.TS.items()) + ".", ""]
open(os.path.join(HERE, "05_Спецификация.md"), "w", encoding="utf-8").write("\n".join(lines))
with open(os.path.join(HERE, "05_Спецификация.csv"), "w", encoding="utf-8-sig", newline="") as f:
    w = csv.writer(f, delimiter=";")
    w.writerow(["Раздел", "Позиция", "Модель", "Ед.", "На модуль", "Общее", "Цена, руб", "Источник", "Дата", "Статус", "Шаг ввода"])
    w.writerows(rows)
print("CAPEX", {n: round(caps[n] * 1.1) for n in caps}, "est items", n_est, round(share_est, 2))
