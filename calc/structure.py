"""Предварительная проверка несущих элементов (оценочная, НЕ заменяет расчёт инженера-конструктора).

Нормы: СП 20.13330.2016 (нагрузки), СП 64.13330.2017 (деревянные конструкции), СП 24.13330 (сваи).
Упрощения: шарнирные однопролётные балки; расчётное сопротивление изгибу сосны 2 сорта принято
R = 13 МПа (СНиП II-25-80 табл. 3, п.1а) × mв = 0,9 (повышенная влажность птичника/чердака);
несущая способность винтовых свай — по типовым данным производителей (оценка), подтверждается
пробным завинчиванием с контролем крутящего момента.
"""
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
import params as P  # noqa: E402

SG = {"III": 1.5, "IV": 2.0, "V": 2.5, "VI": 3.0}   # кПа, СП 20.13330.2016 табл. 10.1
SNOW_DISTRICT = "V"            # принято с запасом для Поволжья/Урала (Казань — IV, Пермь/Уфа — V)
GF_SNOW, GF_DEAD, GF_LIVE = 1.4, 1.1, 1.2
R_BEND = 13.0 * 0.9            # МПа
E = 10000.0                    # МПа
ROOF_DEAD = 0.12               # кПа: профлист 0,05 + прогоны/плёнка 0,07
ATTIC_LIVE = 0.7               # кПа, нерабочий чердак (СП 20 табл. 8.3)
CEIL_DEAD = 0.20               # кПа: минвата 200 мм + ОСП 9 + пароизоляция
FLOOR_DEAD = 0.35              # кПа: ОСП 22, линолеум, минвата, сетка
FLOOR_LIVE = 2.0               # кПа: птица + подстилка + персонал (с.-х. помещения, оценка)
MANURE_PIT = 0.55 * 650 * 9.81 / 1000   # кПа: полная пометная яма 0,55 м, ρ 650 кг/м³ = 3,5 кПа
SLATS_DEAD = 0.25              # кПа: настил + каркас + насесты + гнёзда
PILE_CAP = {"89 (лопасть 250)": (25.0, 35.0), "108 (лопасть 300)": (40.0, 60.0)}  # кН, оценка диапазона
GAMMA_K = 1.4                  # коэфф. надёжности по грунту для несущей способности без испытаний статикой (СП 24, оценка)
PILE_L = 3.0                   # м, длина сваи (оголовок −0,425, планировка −0,925 → в грунте 2,5 м)
PILE_EMBED = PILE_L - 0.5
# Морозное пучение (СП 24.13330 / СП 22.13330). Касательная сила пучения τfh для сильнопучинистых
# грунтов при глубине промерзания до ~1,5–2 м принята 110 кПа (оценка, сверить с действующей редакцией).
TAU_FH = 110.0                 # кПа
SLEEVE_K = 0.5                 # снижение τfh противопучинной обоймой (2 слоя ПЭ со смазкой) — оценка
D0 = {"суглинок": 0.23, "супесь, песок мелкий": 0.28}   # м, СП 22.13330.2016 п. 5.5.3
KH_COLD = 1.1                  # неотапливаемое подполье
XPS_DF_FACTOR = 0.5            # XPS 50 мм по грунту под зданием и на 1,0 м за периметр: глубина промерзания ≈ ×0,5 (оценка)
UPLIFT_TO_COMP = 0.8           # несущая способность лопасти на выдёргивание / на вдавливание (оценка)


def beam(b, h, span, q_design, q_norm, limit=200):
    w = b * h ** 2 / 6
    i = b * h ** 3 / 12
    m = q_design * span ** 2 / 8                     # кН·м
    sigma = m * 1e6 / w                              # МПа
    f = 5 * q_norm * (span * 1000) ** 4 / (384 * E * i)
    return {"section": f"{b}×{h}", "span_m": span, "q_design_kN_m": round(q_design, 2), "M_kNm": round(m, 2),
            "sigma_MPa": round(sigma, 1), "R_MPa": round(R_BEND, 1), "util_strength": round(sigma / R_BEND, 2),
            "deflection_mm": round(f, 1), "deflection_limit_mm": round(span * 1000 / limit, 1),
            "ok": sigma <= R_BEND and f <= span * 1000 / limit}


def checks(purlin_step=0.8, joist_step_slats=0.4):
    sg = SG[SNOW_DISTRICT]
    out = {"snow_district": SNOW_DISTRICT, "Sg_kPa": sg}
    roof_d = sg * GF_SNOW + ROOF_DEAD * GF_DEAD
    roof_n = sg + ROOF_DEAD
    for step in (1.0, purlin_step):
        out[f"purlin_50x200_step_{step}"] = beam(50, 200, P.GRID_X, roof_d * step, roof_n * step)
    out["ceiling_joist_50x150_step_0.6"] = beam(50, 150, P.GRID_X, (CEIL_DEAD * GF_DEAD + ATTIC_LIVE * GF_LIVE) * 0.6,
                                               (CEIL_DEAD + ATTIC_LIVE) * 0.6, 250)
    slat_d = FLOOR_DEAD * GF_DEAD + (MANURE_PIT + SLATS_DEAD) * GF_DEAD + 0.6 * GF_LIVE
    slat_n = FLOOR_DEAD + MANURE_PIT + SLATS_DEAD + 0.6
    for step in (0.6, joist_step_slats):
        out[f"floor_joist_50x200_slats_step_{step}"] = beam(50, 200, 3.0, slat_d * step, slat_n * step, 250)
    lit_d = FLOOR_DEAD * GF_DEAD + FLOOR_LIVE * GF_LIVE
    out["floor_joist_50x200_litter_step_0.6"] = beam(50, 200, 3.0, lit_d * 0.6, (FLOOR_DEAD + FLOOR_LIVE) * 0.6, 250)

    # ---- сваи. Кровля опирается на поперечные стены; стена передаёт нагрузку сдвоенной балкой
    roof_len_h = P.GRID_Y + P.CORR_W + 1.0          # 8,4 м с вылетами
    wall_line = (roof_d * P.GRID_X * roof_len_h                      # кровля с полосы 3,0 м
                 + (CEIL_DEAD * GF_DEAD + ATTIC_LIVE * GF_LIVE) * P.GRID_X * (P.GRID_Y + P.CORR_W)  # перекрытие
                 + 0.5 * GF_DEAD * (P.GRID_Y + P.CORR_W) * 3.5)                                     # сама стена
    # под поперечной стеной 6 свай: y = 0; 1,4; 2,9; 4,4; 5,9; 7,4 (сдвоенная балка 2×50×200 по ним)
    ys = [0.0, 1.4, 2.9, 4.4, 5.9, 7.4]
    trib = []
    for i, y in enumerate(ys):
        left = (y - ys[i - 1]) / 2 if i else 0.5            # вылет кровли 0,5 м
        right = (ys[i + 1] - y) / 2 if i < len(ys) - 1 else 0.5
        trib.append(left + right)
    share_max = max(trib) / roof_len_h
    floor_trib = 1.5 * 3.0                          # м² пола на сваю линии y = 4,4 (по x 1,5, по y 3,0)
    floor_q = 0.5 * slat_d + 0.5 * lit_d            # половина площади — зона настила
    pile_axis = wall_line * share_max + floor_trib * floor_q
    pile_axis_4pcs = wall_line * 3.0 / roof_len_h + floor_trib * floor_q    # вариант 4 свай под стеной
    pile_mid = floor_trib * floor_q + 0.3 * GF_DEAD * 3.0 * 1.5      # промежуточная свая: пол + перегородка
    out["pile_axis_if_4_piles_kN"] = round(pile_axis_4pcs, 1)
    out["cross_wall_pile_lines_y"] = ys
    out["cross_wall_total_kN"] = round(wall_line, 1)
    out["pile_axis_max_kN"] = round(pile_axis, 1)
    out["pile_mid_y4.4_kN"] = round(pile_mid, 1)
    out["pile_capacity_kN_estimate"] = PILE_CAP
    # ---- морозное пучение: промежуточная свая (минимальная постоянная нагрузка) — самая опасная
    mt = sum(-t for t in P.MONTH_T if t < 0)
    n_dead_mid = (FLOOR_DEAD + SLATS_DEAD * 0.5) * floor_trib * 0.9      # кН, γf = 0,9 для удерживающих
    heave = {}
    for soil, d0 in D0.items():
        df = round(KH_COLD * d0 * math.sqrt(mt), 2)
        for label, k_df, k_sl in (("без мер", 1.0, 1.0), ("обойма", 1.0, SLEEVE_K), ("обойма + XPS", XPS_DF_FACTOR, SLEEVE_K)):
            for dia, cap in (("89", PILE_CAP["89 (лопасть 250)"][0]), ("108", PILE_CAP["108 (лопасть 300)"][0])):
                f_heave = TAU_FH * math.pi * int(dia) / 1000 * df * k_df * k_sl
                resist = cap * UPLIFT_TO_COMP / GAMMA_K + n_dead_mid
                heave[f"{soil}; {label}; Ø{dia}"] = {"d_f_m": round(df * k_df, 2), "F_heave_kN": round(f_heave, 1),
                                                     "resist_kN": round(resist, 1), "ok": f_heave <= resist,
                                                     "blade_below_df_m": round(PILE_EMBED - df * k_df, 2)}
    out["frost_heave_mid_pile"] = heave
    out["pile_required_capacity_kN"] = round(pile_axis * GAMMA_K, 1)
    out["pile_length_m"] = PILE_L
    out["pile_decision"] = ("под несущими поперечными стенами (оси 2, 3, 4…) — 6 свай 108 с лопастью 300 по линиям y = 0; 1,4; 2,9; 4,4; "
                            "5,9; 7,4 и сдвоенная балка 2×50×200; западный торец (ось 1) — 6 свай 89; промежуточные ряды — "
                            "4 сваи 89 с лопастью 250; длина всех свай 3,0 м; в зоне промерзания противопучинная обойма; при пучинистом "
                            "грунте — XPS 50 мм по грунту под зданием и 1,0 м за периметр (в песках не нужно)")
    return out


if __name__ == "__main__":
    r = checks()
    os.makedirs(os.path.join(os.path.dirname(__file__), "out"), exist_ok=True)
    json.dump(r, open(os.path.join(os.path.dirname(__file__), "out", "structure.json"), "w"), ensure_ascii=False, indent=1)
    for k, v in r.items():
        print(k, v)
