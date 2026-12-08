"""Тепловой баланс, вентиляция, влага/CO2/NH3, конденсат, лето и аварийные режимы.

Запуск: python3 calc/thermal.py  -> печатает отчёт и пишет calc/out/thermal.json
Все допущения — в calc/params.py.
"""
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
import params as P  # noqa: E402

CP_AIR = 1006.0      # Дж/(кг·К)
RHO_AIR = 1.25       # кг/м³ (≈ при 0…10 °C)
H_FG = 2.45e6        # Дж/кг, теплота парообразования
G = 9.81


# ============================================================ психрометрия
def p_sat(t):
    """Давление насыщения, Па (Магнус; над льдом при t<0)."""
    if t >= 0:
        return 610.94 * math.exp(17.625 * t / (t + 243.04))
    return 611.21 * math.exp(22.587 * t / (t + 273.86))


def x_of(t, rh, p=P.P_ATM):
    """Влагосодержание, кг/кг сухого воздуха."""
    pv = rh * p_sat(t)
    return 0.622 * pv / (p - pv)


def dew_point(t, rh):
    pv = rh * p_sat(t)
    lo, hi = -60.0, t
    for _ in range(60):
        mid = (lo + hi) / 2
        if p_sat(mid) > pv:
            hi = mid
        else:
            lo = mid
    return (lo + hi) / 2


# ============================================================ птица (CIGR)
def hen_total_W(t):
    phi20 = 6.28 * P.HEN_MASS ** 0.75 + 25 * P.EGG_MASS_DAY
    return phi20 * (1 + 4e-5 * (20 - t) ** 3)


def hen_sensible_W(t):
    frac = 0.8 - 1.85e-7 * (t + 10) ** 4
    return hen_total_W(t) * max(frac, 0.05)


def hen_vapour_kg_s(t):
    """Влага в воздух птичника на голову: дыхание × коэфф. подстилки/поилок + подсыхание помёта в яме."""
    latent = hen_total_W(t) - hen_sensible_W(t)
    return latent / H_FG * P.LITTER_MOISTURE_FACTOR + P.PIT_EVAP_KG_D_PER_HEN / 86400


def hen_sensible_net_W(t):
    """Явное тепло птицы за вычетом тепла, уходящего на испарение воды из помёта в яме."""
    return hen_sensible_W(t) - P.PIT_EVAP_KG_D_PER_HEN / 86400 * H_FG


def hen_co2_m3_h(t):
    return 0.185 * hen_total_W(t) / 1000.0


# ============================================================ ограждения
def u_layered(layers, rsi=0.13, rse=0.04, framing=None):
    """layers: [(d, lambda)], framing: (доля, [(d, lambda)] для пути по каркасу)."""
    r = rsi + rse + sum(d / lam for d, lam in layers)
    u_ins = 1 / r
    if framing is None:
        return u_ins, r
    frac, flayers = framing
    rf = rsi + rse + sum(d / lam for d, lam in flayers)
    u = (1 - frac) * u_ins + frac / rf
    return u, 1 / u


def wall_u_variant(d_main, d_over):
    mw, wood = 0.040, 0.15
    layers = [(d_main, mw)] + ([(d_over, mw)] if d_over else [])
    flay = [(d_main, wood)] + ([(d_over, mw)] if d_over else [])
    u, _ = u_layered(layers, rse=0.13, framing=(0.12, flay))
    return round(u * (1.05 if d_over else 1.0), 3)


def envelope_u():
    mw = 0.040   # минвата, расчётное λ (условия Б)
    wood = 0.15
    # стена изнутри: профлист(0) | пароизоляция | минвата 150 в каркасе 50×150 шаг 600 |
    # минвата 50 поперёк (обрешётка 50×50 шаг 600) | ветрозащита | зазор | профлист
    wall_u, _ = u_layered(
        [(0.15, mw), (0.05, mw)],
        rse=0.13,  # вентзазор: внешнее сопротивление как внутреннее
        framing=(0.12, [(0.15, wood), (0.05, mw)]),
    )
    # учёт перекрёстного слоя: каркас 50 мм тоже имеет мостики (8 %)
    wall_u = wall_u * 1.05
    # потолок: минвата 150 между балками 50×150 + 50 поперёк (итого 200 мм)
    ceil_u, _ = u_layered(
        [(0.15, mw), (0.05, mw)], rsi=0.10, rse=0.10,
        framing=(0.10, [(0.15, wood), (0.05, mw)]),
    )
    floor_u, _ = u_layered(
        [(0.025, wood), (0.15, mw)], rsi=0.17, rse=0.17,
        framing=(0.10, [(0.025, wood), (0.15, wood)]),
    )
    return {"wall_ext": round(wall_u, 3), "ceiling": round(ceil_u, 3), "floor": round(floor_u, 3)}


# ============================================================ геометрия модуля
def module_areas(kind):
    """kind: single (1 модуль, торец наружный), middle, end."""
    a = {}
    a["wall_ext"] = P.ROOM_X * P.H_IN  # южная стена; проём под лаз заглушён утеплённым щитом
    a["door_ext"] = 0.0
    if kind in ("single", "end"):
        a["wall_ext"] += P.ROOM_Y * P.H_IN
    a["ceiling"] = P.ROOM_X * P.ROOM_Y
    a["floor"] = P.ROOM_X * P.ROOM_Y
    a["partition"] = P.ROOM_X * P.H_IN
    return a


def corridor_areas(kind):
    a = {
        "wall_ext": P.GRID_X * P.H_IN,
        "ceiling": P.GRID_X * (P.CORR_W - P.WALL_T / 2),
        "floor": P.GRID_X * (P.CORR_W - P.WALL_T / 2),
    }
    if kind in ("single", "end"):
        a["wall_ext"] += (P.CORR_W - P.WALL_T / 2) * P.H_IN - 0.9 * 2.0
        a["door_ext"] = 0.0  # торцевая дверь коридора только в сервисном блоке
    return a


def ua_room(kind, U):
    a = module_areas(kind)
    te_shift = {
        "wall_ext": 0.0, "door_ext": 0.0,
        "ceiling": P.ATTIC_DELTA, "floor": P.T_UNDER_FLOOR_DELTA,
    }
    ua = {k: a[k] * U[k] for k in ("wall_ext", "door_ext", "ceiling", "floor") if a[k] > 0}
    return ua, te_shift, a["partition"] * U["partition"]


def ua_corr(kind, U):
    a = corridor_areas(kind)
    return {k: a[k] * U[k] for k in a if a[k] > 0}


# ============================================================ мин. вентиляция
def min_vent(t_in, t_out, n=P.HENS_PER_MODULE, rh_out=None, co2_max=None):
    """Минимальный воздухообмен (м³/ч) по влаге, CO2, NH3."""
    rh_out = P.RH_OUT_WINTER if rh_out is None else rh_out
    co2_max = P.CO2_MAX_PPM if co2_max is None else co2_max
    x_i = x_of(t_in, P.RH_IN_MAX)
    x_e = x_of(t_out, rh_out)
    m_h2o = n * hen_vapour_kg_s(t_in) / max(x_i - x_e, 2e-4)
    co2 = n * hen_co2_m3_h(t_in)  # м³/ч
    v_co2 = co2 / ((co2_max - P.CO2_OUT_PPM) * 1e-6)  # м³/ч
    nh3_mg_h = n * P.NH3_KG_PER_HEN_YEAR_WINTER * 1e6 / 8760
    v_nh3 = nh3_mg_h / P.NH3_MAX_MG_M3
    return {
        "moisture_m3h": m_h2o / RHO_AIR * 3600,
        "co2_m3h": v_co2,
        "nh3_m3h": v_nh3,
        "governing_m3h": max(m_h2o / RHO_AIR * 3600, v_co2, v_nh3),
    }


# ============================================================ стационарный баланс
def steady_opt(kind, t_out, U, rh_out=None):
    """Стратегия контроллера: держать t не ниже уставки догрева, но при избытке тепла
    птицы позволять подняться до T_IN_MAX_FREE — это снижает нужный воздухообмен по влаге.
    Выбирается t_in с минимальной мощностью догрева."""
    best = None
    t = P.T_IN_WINTER_HEAT
    while t <= P.T_IN_MAX_FREE + 1e-9:
        s = steady(kind, t_out, U, t_set=t, rh_out=rh_out)
        key = (s["heater_room_W"] + s["heater_corridor_W"], t)
        if best is None or key < best[0]:
            best = (key, s)
        t += 0.5
    return best[1]


def steady(kind, t_out, U, t_set=None, extra_vent_m3h=0.0, rh_out=None):
    """Мощность догрева птичника и коридора для удержания t_set при t_out."""
    t_set = P.T_IN_WINTER_HEAT if t_set is None else t_set
    ua, shift, ua_part = ua_room(kind, U)
    uac = ua_corr(kind, U)
    mv = min_vent(t_set, t_out, rh_out=rh_out)
    v = mv["governing_m3h"] + extra_vent_m3h
    t_supply = t_out  # приток через стеновые клапаны под потолком южной стены
    q_env = sum(ua[k] * (t_set - (t_out + shift[k])) for k in ua)
    q_vent = v / 3600 * RHO_AIR * CP_AIR * (t_set - t_supply)
    q_birds = P.HENS_PER_MODULE * hen_sensible_net_W(t_set)

    # коридор: тепло через перегородку = потери коридора (+ нагреватель, если нужен)
    ua_c = sum(uac.values())
    shift_c = {"wall_ext": 0.0, "door_ext": 0.0, "ceiling": P.ATTIC_DELTA, "floor": P.T_UNDER_FLOOR_DELTA}
    te_c = sum(uac[k] * (t_out + shift_c[k]) for k in uac) / ua_c
    # инфильтрация коридора 0,3 1/ч
    inf_c = 0.3 * P.GRID_X * P.CORR_W * P.H_IN / 3600 * RHO_AIR * CP_AIR
    t_c = (ua_part * t_set + ua_c * te_c + inf_c * t_out) / (ua_part + ua_c + inf_c)
    q_corr_heater = 0.0
    if t_c < P.T_CORRIDOR_MIN:
        q_corr_heater = (ua_c * (P.T_CORRIDOR_MIN - te_c) + inf_c * (P.T_CORRIDOR_MIN - t_out)
                         - ua_part * (t_set - P.T_CORRIDOR_MIN))
        t_c = P.T_CORRIDOR_MIN
    q_part = ua_part * (t_set - t_c)
    q_heater = q_env + q_part + q_vent - q_birds
    return {
        "kind": kind, "t_out": t_out, "t_in": t_set,
        "vent_m3h": round(v, 1), "vent_basis": {k: round(val, 1) for k, val in mv.items()},
        "q_envelope_W": round(q_env), "q_partition_W": round(q_part), "q_vent_W": round(q_vent),
        "q_birds_sensible_W": round(q_birds), "heater_room_W": round(max(q_heater, 0)),
        "surplus_W": round(max(-q_heater, 0)), "t_corridor": round(t_c, 1),
        "heater_corridor_W": round(max(q_corr_heater, 0)),
        "ua_envelope_W_K": round(sum(ua.values()), 1), "ua_partition_W_K": round(ua_part, 1),
    }


def free_running_temp(kind, t_out, U, vent_m3h):
    """Температура птичника без отопления при заданном воздухообмене (решение баланса)."""
    lo, hi = t_out, 40.0
    ua, shift, ua_part = ua_room(kind, U)
    for _ in range(80):
        t = (lo + hi) / 2
        loss = sum(ua[k] * (t - (t_out + shift[k])) for k in ua)
        loss += ua_part * (t - (t_out + 0.5 * (t - t_out)))  # коридор ≈ середина
        loss += vent_m3h / 3600 * RHO_AIR * CP_AIR * (t - t_out)
        gain = P.HENS_PER_MODULE * hen_sensible_net_W(t)
        if gain > loss:
            lo = t
        else:
            hi = t
    return (lo + hi) / 2


# ============================================================ годовое потребление
def annual_heating(kind, U):
    """Бин-метод: часы по нормальному распределению вокруг среднемесячной t."""
    total_kwh = 0.0
    heater_hours = 0.0
    deficit_dh = 0.0
    hours_below = {-15: 0.0, -20: 0.0, -25: 0.0, -30: 0.0}
    monthly = []
    for m in range(12):
        mu, sd, days = P.MONTH_T[m], P.MONTH_SD[m], P.MONTH_DAYS[m]
        kwh_m = 0.0
        for i in range(-30, 31):
            z = i / 10.0
            w = math.exp(-z * z / 2) / math.sqrt(2 * math.pi) * 0.1
            t = mu + z * sd
            h = days * 24 * w
            s = steady_opt(kind, t, U, rh_out=P.MONTH_RH[m]) if t < 16 else None
            for thr in hours_below:
                if t < thr:
                    hours_below[thr] += h
            if s is None:
                continue
            kwh_m += (s["heater_room_W"] + s["heater_corridor_W"]) / 1000 * h
            if s["heater_room_W"] > 0:
                heater_hours += h
                deficit_dh += (s["t_in"] - t) * h
        monthly.append(round(kwh_m, 1))
        total_kwh += kwh_m
    return {"kwh_year": round(total_kwh), "monthly_kwh": monthly,
            "heater_hours": round(heater_hours), "deficit_degree_hours_Kh": round(deficit_dh),
            "hours_below": {k: round(v) for k, v in hours_below.items()}}


# ============================================================ лето
def summer(U):
    t_out = P.T_OUT_SUMMER
    t_in = t_out + P.DT_SUMMER
    q_birds = P.HENS_PER_MODULE * hen_sensible_net_W(t_in)
    # солнечная нагрузка: чердак до t_out+20 К, южная стена sol-air +15 К
    a = module_areas("single")
    q_sol = a["ceiling"] * U["ceiling"] * 20 + P.ROOM_X * P.H_IN * U["wall_ext"] * 15
    q_equip = 60
    q = q_birds + q_sol + q_equip
    v = q / (RHO_AIR * CP_AIR * P.DT_SUMMER) * 3600
    v_kg = v / (P.HENS_PER_MODULE * P.HEN_MASS)
    # проверка при абсолютном максимуме: какой перегрев при той же вентиляции ×1,5
    v_norm = 5.5 * P.HENS_PER_MODULE * P.HEN_MASS  # м³/ч по отраслевому ориентиру 5–6 м³/(ч·кг)
    # перегрев при нормативном расходе, если явная доля тепла птицы 40 % (консервативно)
    q_cons = P.HENS_PER_MODULE * hen_total_W(t_in) * 0.40 + q_sol + q_equip
    dt_norm = q_cons / (RHO_AIR * CP_AIR * v_norm / 3600)
    return {"t_out": t_out, "t_in": t_in, "q_birds_W": round(q_birds), "q_solar_W": round(q_sol),
            "vent_norm_m3h": round(v_norm), "dt_at_norm_conservative_K": round(dt_norm, 2),
            "installed_fans_m3h": 2 * 900,
            "vent_m3h": round(v), "vent_m3h_per_kg": round(v_kg, 2),
            "hen_total_W_at_tin": round(hen_total_W(t_in), 2),
            "hen_sensible_W_at_tin": round(hen_sensible_W(t_in), 2),
            "recommended_fan_m3h": int(math.ceil(v * 1.3 / 100) * 100)}


# ============================================================ конденсат (Глезер)
def glaser_wall(t_in, rh_in, t_out, rh_out):
    """Слои изнутри наружу: (имя, d, λ, μ). Возвращает t и p на границах."""
    layers = [
        ("профлист/панель ПВХ внутр.", 0.0005, 50.0, 1e5),
        ("пароизоляция ПЭ 200 мкм (sd≈70 м)", 0.0002, 0.35, 350000),
        ("минвата 150 мм", 0.15, 0.040, 1.0),
        ("минвата 50 мм", 0.05, 0.040, 1.0),
        ("ветрозащитная мембрана (sd 0,02 м)", 0.0005, 0.2, 40),
    ]
    rsi, rse = 0.13, 0.13
    r_tot = rsi + rse + sum(d / lam for _, d, lam, _ in layers)
    sd_tot = sum(d * mu for _, d, _, mu in layers)
    pi, pe = rh_in * p_sat(t_in), rh_out * p_sat(t_out)
    res = []
    r_acc, sd_acc = rsi, 0.0
    for name, d, lam, mu in layers:
        r_acc += d / lam
        sd_acc += d * mu
        t = t_in - (t_in - t_out) * r_acc / r_tot
        p = pi - (pi - pe) * sd_acc / sd_tot
        res.append({"after_layer": name, "t": round(t, 1), "p_vap": round(p), "p_sat": round(p_sat(t)),
                    "condensation": p > p_sat(t)})
    t_si = t_in - (t_in - t_out) * rsi / r_tot
    return {"t_inner_surface": round(t_si, 1), "dew_point_indoor": round(dew_point(t_in, rh_in), 1),
            "interfaces": res, "sd_total_m": round(sd_tot, 1)}


# ============================================================ аварийные режимы
def stack_flow_m3h(t_in, t_out, area_m2=0.0095, height=3.0, cd=None):
    cd = P.STACK_CD if cd is None else cd
    if t_in <= t_out:
        return 0.0
    v = cd * area_m2 * math.sqrt(2 * G * height * (t_in - t_out) / (t_in + 273.15))
    return v * 3600


def simulate(kind, U, t_out, scenario, hours=48, t0=12.0, n_stacks=1, rh_out=None):
    """Двухузловая модель (птичник + коридор), шаг 60 с.

    scenario: outage (нет сети, нет генератора), heater_fail, fan_fail, outage_gen (генератор ч/з 2 ч)
    """
    ua, shift, ua_part = ua_room(kind, U)
    uac = ua_corr(kind, U)
    ua_c = sum(uac.values())
    c_room = 1.3e6     # Дж/К эффективная теплоёмкость птичника (птица, подстилка, отделка, вода)
    c_corr = 0.25e6
    vol = P.ROOM_X * P.ROOM_Y * P.H_IN
    t, tc = t0, 5.0
    x = x_of(t0, 0.65)
    co2 = 1800.0
    infil = 0.10 * vol  # м³/ч неорганизованная
    dt = 60.0
    out = {"min_t": t, "t_hist": [], "first_t_below_0_h": None, "first_t_below_5_h": None,
           "co2_max": co2, "co2_5000_h": None, "rh_max": 0.0, "rh_90_h": None, "corr_below_0_h": None,
           "max_t": t, "first_t_above_33_h": None, "first_t_above_35_h": None}
    x_e = x_of(t_out, P.RH_OUT_WINTER if rh_out is None else rh_out)
    for step in range(int(hours * 3600 / dt)):
        hr = step * dt / 3600
        stack = n_stacks * stack_flow_m3h(t, t_out)
        power = scenario not in ("outage",) or False
        if scenario == "outage_gen":
            power = hr >= 2.0
        fan_ok = power and scenario != "fan_fail"
        heater_ok = power and scenario != "heater_fail"
        need = min_vent(max(t, 0.0), t_out)["governing_m3h"]
        fan = max(need - stack - infil, 0) if fan_ok else 0.0
        if fan_ok and t < P.T_IN_WINTER_HEAT - 2:  # аварийная экономия тепла: CO2 до 4500 ppm
            fan = max(min_vent(t, t_out, co2_max=P.CO2_EMERG_PPM)["co2_m3h"] - stack - infil, 0)
        v = stack + infil + fan
        q_env = sum(ua[k] * (t - (t_out + shift[k])) for k in ua)
        q_part = ua_part * (t - tc)
        q_vent = v / 3600 * RHO_AIR * CP_AIR * (t - t_out)
        q_heat = 0.0
        if heater_ok and t < P.T_IN_WINTER_HEAT:
            q_heat = P.HEATER_KW_PER_MODULE * 1000
        q_b = P.HENS_PER_MODULE * hen_sensible_net_W(t)
        t += (q_b + q_heat - q_env - q_part - q_vent) * dt / c_room
        # коридор
        qc_heat = P.CORRIDOR_HEATER_KW * 1000 if (power and tc < P.T_CORRIDOR_MIN) else 0.0
        shift_c = {"wall_ext": 0.0, "door_ext": 0.0, "ceiling": P.ATTIC_DELTA, "floor": P.T_UNDER_FLOOR_DELTA}
        qc_loss = sum(uac[k] * (tc - (t_out + shift_c[k])) for k in uac)
        qc_loss += 0.3 * P.GRID_X * P.CORR_W * P.H_IN / 3600 * RHO_AIR * CP_AIR * (tc - t_out)
        tc += (q_part + qc_heat - qc_loss) * dt / c_corr
        # влага (без учёта сорбции подстилкой — консервативно)
        m_air = vol * RHO_AIR
        w = P.HENS_PER_MODULE * hen_vapour_kg_s(t)
        x += (w - v / 3600 * RHO_AIR * (x - x_e)) * dt / m_air
        x = min(x, x_of(t, 1.0))  # избыток конденсирует
        rh = min(x / x_of(t, 1.0), 1.0)
        co2 += (P.HENS_PER_MODULE * hen_co2_m3_h(t) * 1e6 - v * (co2 - P.CO2_OUT_PPM)) / vol * dt / 3600
        out["min_t"] = min(out["min_t"], t)
        out["co2_max"] = max(out["co2_max"], co2)
        out["max_t"] = max(out["max_t"], t)
        if out["first_t_above_33_h"] is None and t > 33:
            out["first_t_above_33_h"] = round(hr, 2)
        if out["first_t_above_35_h"] is None and t > 35:
            out["first_t_above_35_h"] = round(hr, 2)
        out["rh_max"] = max(out["rh_max"], rh)
        if out["first_t_below_5_h"] is None and t < 5:
            out["first_t_below_5_h"] = round(hr, 1)
        if out["first_t_below_0_h"] is None and t < 0:
            out["first_t_below_0_h"] = round(hr, 1)
        if out["co2_5000_h"] is None and co2 > 5000:
            out["co2_5000_h"] = round(hr, 1)
        if out["corr_below_0_h"] is None and tc < 0:
            out["corr_below_0_h"] = round(hr, 1)
        if out["rh_90_h"] is None and rh > 0.9:
            out["rh_90_h"] = round(hr, 1)
        if step % 60 == 0:
            out["t_hist"].append((round(hr, 1), round(t, 1), round(tc, 1), round(co2), round(rh, 2)))
    out["t_end"] = round(t, 1)
    out["t_corr_end"] = round(tc, 1)
    out["co2_end"] = round(co2)
    out["min_t"] = round(out["min_t"], 1)
    out["max_t"] = round(out["max_t"], 1)
    out["co2_max"] = round(out["co2_max"])
    out["rh_max"] = round(out["rh_max"], 2)
    out["scenario"], out["t_out"], out["kind"] = scenario, t_out, kind
    return out


def failsafe_steady(kind, t_out, U, ec_m3h, heaters=((5.0, 1.0), (3.0, 1.0)), t_corr=2.0):
    """Безопасное состояние зимой (контроллер не работает, сеть есть): нагреватели на механических
    термостатах (уставка, кВт), EC на встроенном потенциометре, шахта, инфильтрация; коридор на своём термостате.
    Возвращает установившуюся t птичника (термостаты моделируются как пропорциональные в полосе 0,5 К)."""
    ua, shift, ua_part = ua_room(kind, U)
    vol = P.ROOM_X * P.ROOM_Y * P.H_IN

    def balance(t):
        v = ec_m3h + stack_flow_m3h(t, t_out) + 0.10 * vol
        loss = sum(ua[k] * (t - (t_out + shift[k])) for k in ua) + ua_part * (t - t_corr)
        loss += v / 3600 * RHO_AIR * CP_AIR * (t - t_out)
        heat = sum(kw * 1000 * clamp01((sp - t) / 0.5 + 0.5) for sp, kw in heaters)
        return P.HENS_PER_MODULE * hen_sensible_net_W(t) + heat - loss

    lo, hi = t_out, 40.0
    for _ in range(80):
        mid = (lo + hi) / 2
        if balance(mid) > 0:
            lo = mid
        else:
            hi = mid
    return round((lo + hi) / 2, 1)


def clamp01(x):
    return 0.0 if x < 0 else (1.0 if x > 1 else x)


def nh3_sensitivity(U):
    """Воздухообмен и догрев торцевого модуля при разной зимней эмиссии NH3."""
    base = P.NH3_KG_PER_HEN_YEAR_WINTER
    out = {}
    for e in (0.10, 0.15, 0.20, 0.30):
        P.NH3_KG_PER_HEN_YEAR_WINTER = e
        for t_out in (P.T_OUT_DESIGN, P.T_OUT_STRESS):
            st = steady("end", t_out, U)
            out[f"{e}_{t_out}"] = {"vent_m3h": st["vent_m3h"], "heater_W": st["heater_room_W"]}
    P.NH3_KG_PER_HEN_YEAR_WINTER = base
    return out


# ============================================================ main
def main():
    U = dict(P.U)
    calc_u = envelope_u()
    U.update(calc_u)
    res = {"U": U}
    res["hen"] = {t: {"total_W": round(hen_total_W(t), 2), "sensible_W": round(hen_sensible_W(t), 2),
                      "vapour_g_day": round(hen_vapour_kg_s(t) * 86400 * 1000, 1),
                      "co2_l_h": round(hen_co2_m3_h(t) * 1000, 2)} for t in (5, 10, 14, 20, 30)}
    res["min_vent"] = {t: {k: round(v, 1) for k, v in min_vent(P.T_IN_WINTER_HEAT, t).items()}
                       for t in (0, -10, -25, -32)}
    res["steady"] = [steady(k, t, U) for k in ("single", "middle", "end")
                     for t in (P.T_OUT_DESIGN, P.T_OUT_CHECK, P.T_OUT_STRESS, -15, -5)]
    res["steady_opt"] = [steady_opt(k, t, U) for k in ("single", "middle")
                         for t in (P.T_OUT_DESIGN, -15, -5, 0, 5)]
    # чувствительность к уставке догрева (для сравнения «тепло против корма»)
    sens = {}
    base = P.T_IN_WINTER_HEAT
    for tset in (6, 8, 10, 12, 14, 16):
        P.T_IN_WINTER_HEAT = tset
        sens[tset] = annual_heating("middle", U)["kwh_year"]
    P.T_IN_WINTER_HEAT = base
    res["heat_setpoint_sensitivity_kwh"] = sens
    res["wall_variants_U"] = {"100": wall_u_variant(0.10, 0), "150": wall_u_variant(0.15, 0),
                              "150+50": wall_u_variant(0.15, 0.05), "200+50": wall_u_variant(0.20, 0.05)}
    res["free_running"] = {
        f"{k}_{t}": round(free_running_temp(k, t, U, min_vent(P.T_IN_WINTER_HEAT, t)["governing_m3h"]), 1)
        for k in ("single", "middle") for t in (-5, -10, -15, -25)}
    res["annual"] = {k: annual_heating(k, U) for k in ("single", "middle", "end")}
    res["summer"] = summer(U)
    res["glaser"] = {"design": glaser_wall(P.T_IN_WINTER_HEAT, P.RH_IN_MAX, P.T_OUT_DESIGN, P.RH_OUT_WINTER),
                     "stress_rh80": glaser_wall(14, 0.80, P.T_OUT_STRESS, P.RH_OUT_WINTER)}
    res["dew_point_in"] = round(dew_point(P.T_IN_WINTER_HEAT, P.RH_IN_MAX), 1)
    sims = []
    for t_out in (P.T_OUT_DESIGN, P.T_OUT_STRESS):
        for sc in ("outage", "heater_fail", "fan_fail", "outage_gen"):
            s = simulate("single", U, t_out, sc)
            s.pop("t_hist")
            sims.append(s)
    res["failures"] = sims
    # лето: отключение питания при +30 °C (вентиляция только шахтой и щелями, t птичника стартует с +31)
    su = simulate("single", U, 30.0, "outage", hours=6, t0=31.0, rh_out=0.45)
    su.pop("t_hist")
    res["summer_outage"] = su
    res["failsafe_winter"] = {f"{t}_ec{ec}": failsafe_steady("end", t, U, ec)
                              for t in (P.T_OUT_DESIGN, P.T_OUT_CHECK, P.T_OUT_STRESS) for ec in (55, 110)}
    res["stack_m3h"] = {t: round(stack_flow_m3h(P.T_IN_WINTER_HEAT, t), 1) for t in (0, -10, -25, -35)}
    res["nh3_sensitivity"] = nh3_sensitivity(U)
    os.makedirs(os.path.join(os.path.dirname(__file__), "out"), exist_ok=True)
    with open(os.path.join(os.path.dirname(__file__), "out", "thermal.json"), "w") as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    return res


if __name__ == "__main__":
    r = main()
    print("U:", r["U"])
    print("Птица:", json.dumps(r["hen"], ensure_ascii=False))
    print("Мин. вентиляция при +10 внутри:", json.dumps(r["min_vent"], ensure_ascii=False))
    for s in r["steady"]:
        print(s)
    print("Оптимальная стратегия:")
    for s in r["steady_opt"]:
        print(s)
    print("Чувствительность к уставке:", r["heat_setpoint_sensitivity_kwh"])
    print("Без отопления (t в птичнике при мин. вентиляции):", r["free_running"])
    for k, v in r["annual"].items():
        print("Год", k, v)
    print("Лето:", r["summer"])
    print("Глезер:", json.dumps(r["glaser"], ensure_ascii=False, indent=0))
    for s in r["failures"]:
        print(s)
    print("Лето, отключение при +30:", r["summer_outage"])
    print("Безопасное состояние зимой (t птичника):", r["failsafe_winter"])
    print("Шахта, м³/ч:", r["stack_m3h"])
    print("NH3:", r["nh3_sensitivity"])
