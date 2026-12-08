"""Инженерные системы: электрические нагрузки, кабель, ИБП, генератор, вода, свет,
помёт, корм, оборудование на модуль, трудозатраты.

Запуск: python3 calc/systems.py -> calc/out/systems.json и печать.
"""
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
import params as P  # noqa: E402

N_MOD_MAX = 4

# ------------------------------------------------------------------ электрика
# (наименование, P, кВт; кол-во на модуль или на блок; коэффициент спроса зимой)
LOADS_MODULE = [
    ("Нагреватель 1,0 кВт (2 шт.)", 1.0, 2, 0.45),   # средний спрос при −25: 0,87/2
    ("Вентилятор мин. EC Ø160", 0.06, 1, 0.5),
    ("Вентилятор летний осевой Ø300", 0.12, 2, 0.0),  # зимой не работает
    ("Привод летнего клапана 24 В", 0.005, 1, 0.0),
    ("Свет LED 24 В, 2×10 Вт", 0.02, 1, 0.7),
    ("Греющий кабель ниппельной линии 4 м × 10 Вт", 0.04, 1, 0.1),
]
LOADS_COMMON = [
    ("Нагреватель коридора 1,0 кВт", 1.0, 1, 0.3),
    ("Нагреватель сервисного отсека 1,0 кВт", 1.0, 1, 0.6),
    ("Водонагреватель 15 л, 1,5 кВт", 1.5, 1, 0.2),
    ("Холодильник-яйцесклад", 0.15, 1, 0.4),
    ("Греющий кабель ввода воды 3 м × 16 Вт", 0.05, 1, 1.0),
    ("Шкаф автоматики (WB8, модули, БП, роутер)", 0.06, 1, 1.0),
    ("Освещение коридора и отсека", 0.04, 1, 0.3),
    ("Розетки (инструмент, мойка, пылесос)", 2.0, 1, 0.1),
]


def electrical(n_mod):
    rows = []
    p_inst = p_dem = 0.0
    for name, p, q, k in LOADS_MODULE:
        rows.append((f"{name} × {n_mod} мод.", p * q * n_mod, p * q * n_mod * k))
    for name, p, q, k in LOADS_COMMON:
        rows.append((name, p * q, p * q * k))
    p_inst = sum(r[1] for r in rows)
    p_dem = sum(r[2] for r in rows)
    # пиковая расчётная мощность: нагреватели релейные, поэтому в мороз и при прогреве после
    # отключения обе ступени всех модулей могут работать одновременно (2,0 кВт/мод),
    # + коридор и отсек на полную, 1 кВт розеток; водонагреватель заблокирован (>3 нагревателей).
    p_peak = n_mod * (2.0 + 0.06 + 0.02 + 0.04) + 1.0 + 1.0 + 0.15 + 0.05 + 0.06 + 0.04 + 1.0
    p_peak_wh = p_peak + 1.5  # без блокировки водонагревателя
    return {"rows": [(r[0], round(r[1], 3), round(r[2], 3)) for r in rows],
            "p_installed_kW": round(p_inst, 2), "p_avg_winter_kW": round(p_dem, 2),
            "p_peak_kW": round(p_peak, 2), "p_peak_no_interlock_kW": round(p_peak_wh, 2)}


def cable(p_kw, length_m, phases, s_mm2, cos=0.98):
    rho = 0.0225  # Ом·мм²/м медь при 70 °C (упрощённо)
    if phases == 1:
        i = p_kw * 1000 / (230 * cos)
        du = 2 * length_m * rho * i / s_mm2 / 230 * 100
    else:
        i = p_kw * 1000 / (math.sqrt(3) * 400 * cos)
        du = math.sqrt(3) * length_m * rho * i / s_mm2 / 400 * 100
    return {"I_A": round(i, 1), "dU_pct": round(du, 2)}


def ups():
    # DC-нагрузка шкафа: WB8 4 Вт, модули Modbus 8×0,5, датчики WB-MSW 4×0,5, роутер 4G 6 Вт,
    # GSM-сигнализация — свой аккумулятор. Вентиляторы на ИБП НЕ сидят: аварийный воздухообмен —
    # гравитационные шахты (см. thermal.py, сценарий outage).
    # При пропаже сети контроллер размыкает все реле (катушки WB-MR6C не потребляют), приводы решёток
    # питаются от отдельного БП 24 В без резерва. Остаются: WB8, модули, датчики, роутер, аварийный свет.
    p_w = 4 + 8 * 0.5 + 4 * 0.5 + 6 + 3  # +3 Вт аварийный свет коридора LED 24 В
    hours_target = 12
    eta = 0.85
    dod = 0.7
    wh = p_w * hours_target / eta / dod
    ah_24 = wh / 24
    return {"load_W": p_w, "autonomy_h_target": hours_target, "battery_Wh_needed": round(wh),
            "battery_Ah_24V_needed": round(ah_24, 1),
            "chosen": "DC-ИБП 24 В (Mean Well DRC-60B или аналог) + 2×12 В 26 А·ч AGM",
            "autonomy_h_chosen": round(24 * 26 * eta * dod / p_w, 1)}


def generator(n_mod):
    # Генератор с АВР питает только шину гарантированного питания ЩГП: нагреватель А каждого
    # модуля (1 кВт), группу «вентиляция, свет, обогрев ниппелей» (зимой EC 0,06 + свет 0,02 + кабель 0,04;
    # летом EC 0,06 + 2 осевых 0,24 + свет 0,02 = 0,32 кВт), шкаф автоматики 0,1 кВт.
    # Нагреватели Б, отсек, коридор, водонагреватель и розетки на генераторе обесточены (аппаратно, через АВР).
    p_winter = n_mod * (1.0 + 0.06 + 0.02 + 0.04) + 0.1
    p_summer = n_mod * 0.32 + 0.1
    p = max(p_winter, p_summer)
    s_kva = p / 0.9 * 1.25  # запас 25 % на пуск двигателей и неравномерность
    return {"priority_load_kW": round(p, 2), "summer_load_kW": round(p_summer, 2), "gen_kVA_min": round(s_kva, 1),
            "gen_kW_rated_min": round(p * 1.15, 1)}


# ------------------------------------------------------------------ вода
def water(n_mod):
    hens = n_mod * P.HENS_PER_MODULE
    l_day_avg = hens * 0.22   # л/гол/сут, при 18–20 °C ≈ 1,8–2 × корм
    l_day_max = hens * 0.35   # жара +30
    l_day_service = 30        # мойка рук, обуви, уборка
    nipples = math.ceil(P.HENS_PER_MODULE / 10)   # 1 ниппель на 8–10 кур
    return {"hens": hens, "avg_l_day": round(l_day_avg + l_day_service), "max_l_day": round(l_day_max + l_day_service),
            "nipples_per_module": nipples, "nipple_line_m": P.SLAT_X,
            "pipe": "ПЭ100 SDR11 Ø32 мм в траншее ниже глубины промерзания (≥1,8 м), ввод — в утеплённом "
                    "коробе с греющим кабелем"}


# ------------------------------------------------------------------ свет
def lighting():
    area = P.ROOM_X * P.ROOM_Y
    lm = 2 * 10 * 110  # 2 светильника × 10 Вт × 110 лм/Вт
    uf, mf = 0.45, 0.8
    e_full = lm * uf * mf / area
    return {"area_m2": round(area, 1), "lux_at_100pct": round(e_full), "target_lux": "15–25 (продуктивный период)",
            "dim_pct_for_20lux": round(20 / e_full * 100),
            "program": "16 ч света (05:00–21:00), рассвет/закат 15 мин диммированием"}


# ------------------------------------------------------------------ помёт, подстилка, корм
def manure_feed(n_mod):
    hens = n_mod * P.HENS_PER_MODULE
    fresh_kg_day = hens * 0.12
    under_slats = 0.6
    pit_m3 = P.SLAT_X * P.SLAT_Y * P.PIT_H  # настил 2,1×2,4 м, яма 0,55 м
    acc_m3_year_mod = P.HENS_PER_MODULE * 0.12 * 365 * under_slats * 0.45 / 650  # высыхание до 45 % массы, ρ 650
    litter_m3_year_mod = (P.ROOM_X * P.ROOM_Y - P.SLAT_X * P.SLAT_Y) * 0.10 * 3  # 10 см, 3 замены/досыпки в год
    feed_kg_day = hens * 0.118
    return {"fresh_manure_t_year": round(fresh_kg_day * 365 / 1000, 1),
            "pit_volume_m3_per_module": round(pit_m3, 2),
            "pit_accumulation_m3_year_per_module": round(acc_m3_year_mod, 2),
            "pit_fill_months": round(pit_m3 / acc_m3_year_mod * 12, 1),
            "litter_m3_year_per_module": round(litter_m3_year_mod, 1),
            "manure_plus_litter_m3_year_total": round(n_mod * (acc_m3_year_mod * 1.0 + litter_m3_year_mod + 0.5), 1),
            "compost_platform_m2": round(max(6, n_mod * 3.0), 1),
            "feed_kg_day": round(feed_kg_day, 1), "feed_t_year": round(feed_kg_day * 365 / 1000, 2),
            "feed_bags_40kg_week": round(feed_kg_day * 7 / 40, 1)}


def equipment_per_module():
    hens = P.HENS_PER_MODULE
    return {
        "nests": {"holes": P.NEST_COLS * P.NEST_TIERS, "hens_per_hole": round(hens / (P.NEST_COLS * P.NEST_TIERS), 1),
                  "layout": "3 яруса × 7 гнёзд 300×350 мм в перегородке (2,1 м), скат 8° в коридор; рядом дверь 0,7 м"},
        "feeders": {"tube_feeders_20kg": math.ceil(hens / 25), "refill_days": round(4 * 20 / (hens * 0.118), 1)},
        "drinkers": {"nipples": math.ceil(hens / 10), "regulator": 1, "line_m": P.SLAT_X},
        "perches_m": round(P.PERCH_ROWS * P.SLAT_X, 1), "perch_cm_per_hen": round(P.PERCH_ROWS * P.SLAT_X / hens * 100, 1),
        "slat_area_m2": round(P.SLAT_X * P.SLAT_Y, 2),
        "density_hens_m2": round(hens / (P.ROOM_X * P.ROOM_Y), 2),
    }


# ------------------------------------------------------------------ труд
def labour(n_mod, auger=False):
    """Минуты в сутки (средние за год). Сбор яйца — из коридора, без входа в птичник.
    Уход за птицей отделён от упаковки яйца под сбыт (упаковка зависит от канала продаж)."""
    daily = {
        "Сбор яиц из лотков в коридоре (1 раз, зимой 2 раза)": 2 + 1.5 * n_mod,
        "Осмотр птичников через смотровые окна дверей, падёж": 2 + 1.0 * n_mod,
        "Проверка панели контроллера/телефона": 1,
    }
    weekly = {
        "Засыпка бункерных кормушек 4×20 кг на модуль": 0 if auger else 8 * n_mod,
        "Засыпка бункера кормолинии (мешки 40 кг)": 4 * n_mod if auger else 0,
        "Досыпка подстилки, рыхление у поилок": 6 * n_mod,
        "Полный осмотр птичника с заходом (2 раза в неделю)": 6 * n_mod,
        "Замена дезковриков, уборка коридора и отсека": 20,
        "Приём корма (мешки) и закладка на склад": 10 + 2 * n_mod,
    }
    packing = 1 + n_mod * 100 * 0.85 / 40  # укладка в коробки ~40 яиц/мин
    d = sum(daily.values())
    w = sum(weekly.values()) / 7
    return {"daily": {k: round(v, 1) for k, v in daily.items()}, "weekly": weekly,
            "husbandry_min_per_day": round(d + w, 1), "packing_min_per_day": round(packing, 1),
            "total_min_per_day": round(d + w + packing, 1)}


def service_bay_heating_kwh():
    """Сервисный отсек 2,4×7,4 м: +8 °C (яйцесклад, санпропускник, склад). Бин-метод по месяцам."""
    u_wall, u_ceil, u_floor = 0.226, 0.175, 0.278
    a_wall = 7.4 * 2.4 + 2 * (2.4 * 2.4) - 2 * 0.9 * 2.0   # западный торец + юж./сев. стены без дверей
    ua = a_wall * u_wall + 2 * 0.9 * 2.0 * 1.2 + 2.4 * 7.4 * (u_ceil + u_floor)
    inf = 0.5 * 2.4 * 7.4 * 2.4 / 3600 * 1.25 * 1006  # 0,5 1/ч (двери)
    gains = 0.12 * 1000  # Вт: холодильник, шкаф, водонагреватель (потери)
    t_set = 8.0
    kwh = 0.0
    for m in range(12):
        mu, sd, days = P.MONTH_T[m], P.MONTH_SD[m], P.MONTH_DAYS[m]
        for i in range(-30, 31):
            z = i / 10
            w = math.exp(-z * z / 2) / math.sqrt(2 * math.pi) * 0.1
            t = mu + z * sd
            q = (ua + inf) * (t_set - t) - gains
            if q > 0:
                kwh += q / 1000 * days * 24 * w
    return round(kwh), round(ua + inf, 1)


def energy(n_mod):
    """Годовое потребление, кВт·ч. Догрев птичников — из thermal.py (бин-метод)."""
    th = json.load(open(os.path.join(os.path.dirname(__file__), "out", "thermal.json")))
    a = th["annual"]
    if n_mod == 1:
        heat_rooms = a["single"]["kwh_year"]
    else:
        heat_rooms = a["end"]["kwh_year"] + (n_mod - 1) * a["middle"]["kwh_year"]
    sb, _ = service_bay_heating_kwh()
    per_mod = {
        "Вентилятор мин. EC (ср. 20 Вт круглый год)": 0.020 * 8760,
        "Летние вентиляторы 2×120 Вт (2000 ч + 600 ч)": 0.12 * 2000 + 0.12 * 600,
        "Свет 2×10 Вт, 16 ч, диммирование 45 %": 0.020 * 0.45 * 16 * 365,
        "Греющий кабель ниппельной линии (аварийно, 300 ч)": 0.04 * 300,
        "Привод клапана, датчики": 5,
    }
    common = {
        "Догрев сервисного отсека (+8 °C)": sb,
        "Шкаф автоматики 20 Вт": 0.020 * 8760,
        "Холодильник-яйцесклад": 0.4 * 365,
        "Водонагреватель (≈20 л/сут горячей воды)": 1.2 * 365,
        "Греющий кабель ввода воды 50 Вт × 3000 ч": 0.05 * 3000,
        "Свет коридора и отсека": 0.04 * 2 * 365,
    }
    rows = {"Догрев птичников и коридора": heat_rooms}
    for k, v in per_mod.items():
        rows[k + f" × {n_mod}"] = v * n_mod
    rows.update(common)
    rr = {k: round(v) for k, v in rows.items()}
    return rr, sum(rr.values())   # итог = сумма округлённых строк (сходится с листом «Энергия»)


def main():
    res = {}
    for n in (1, 2, 4):
        res[f"mod{n}"] = {
            "electrical": electrical(n),
            "generator": generator(n),
            "water": water(n),
            "manure_feed": manure_feed(n),
            "labour": labour(n),
            "labour_auger": labour(n, auger=True),
            "energy_rows": energy(n)[0],
            "energy_kwh_year": energy(n)[1],
        }
    res["cable_4mod"] = {
        "3ф ВБбШв 5×6, 40 м": cable(electrical(4)["p_peak_kW"], 40, 3, 6),
        "1ф ВБбШв 3×10, 40 м, шаг 4 без ограничения": cable(electrical(4)["p_peak_kW"], 40, 1, 10),
        "1ф ВБбШв 3×10, 40 м, шаг 4, не более 5 нагревателей (maxHeaters = 5)": cable(electrical(4)["p_peak_kW"] - 3.0, 40, 1, 10),
        "1ф ВБбШв 3×10, 40 м, шаг 2": cable(electrical(2)["p_peak_kW"], 40, 1, 10),
    }
    res["service_bay"] = dict(zip(("kwh_year", "UA_W_K"), service_bay_heating_kwh()))
    res["ups"] = ups()
    res["lighting"] = lighting()
    res["equipment_per_module"] = equipment_per_module()
    os.makedirs(os.path.join(os.path.dirname(__file__), "out"), exist_ok=True)
    with open(os.path.join(os.path.dirname(__file__), "out", "systems.json"), "w") as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    return res


if __name__ == "__main__":
    print(json.dumps(main(), ensure_ascii=False, indent=1))
