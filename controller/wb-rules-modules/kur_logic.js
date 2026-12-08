// kur_logic.js — чистая логика регулирования курятника (ES5, без обращений к устройствам).
// Используется движком wb-rules (Wiren Board, Duktape/ES5) через require("kur_logic")
// и тестами на Node.js (controller/test/test_logic.js). Все уставки — в DEFAULTS и
// переопределяются виртуальным устройством "kur_settings" в веб-интерфейсе контроллера.

var DEFAULTS = {
  // нагрев птичника
  heatSp: 10.0,          // °C, уставка 1-й ступени (нагреватель А)
  heatHyst: 0.5,         // °C, гистерезис
  heatStage2Delta: 1.0,  // °C ниже уставки — включается ступень Б
  heatPanic: 7.0,        // °C — обе ступени без условий
  // вентиляция
  tWarmMax: 20.0,        // °C, до этой температуры зимой даём птичнику прогреться (экономия тепла)
  tCoolFull: 23.0,       // °C, при этой температуре EC-вентилятор на 100 %
  co2Start: 2200,        // ppm — начало роста вентиляции (равновесие ≈ 2250 ppm, экономия тепла)
  co2Max: 2500,          // ppm — норма (EC на 100 % минимального зимнего режима)
  co2Emerg: 4500,        // ppm — предел в режиме экономии тепла (нагрев не справляется)
  rhStart: 65,           // % — начало роста вентиляции по влажности
  rhMax: 70,             // %
  ecMin: 20,             // % — минимальная скорость EC (≈ 45 м³/ч)
  ecSensorFail: 35,      // % — скорость при отказе датчика
  ecMaxSummerGate: 95,   // % — порог, после которого подключается летняя вентиляция
  // лето
  summerTon1: 24.0, summerTon2: 26.0, summerHyst: 2.0,
  summerToutMin: 8.0,    // °C — ниже наружной температуры летние вентиляторы запрещены
                         //        (если датчик улицы неисправен — разрешены по t птичника, перегрев опаснее)
  damperLeadS: 60,       // с — открыть решётку до пуска вентилятора
  rhBoostDelta: 5,       // % над rhMax — в межсезонье при EC на максимуме подключается вентилятор 1 по влажности
  fbSummerT1: 22.0, fbSummerT2: 27.0,   // °C улицы — резерв лета при отказе датчика птичника
  fbEcWarmTout: 15.0,    // °C улицы — выше при отказе датчика EC на 100 %
  // пиковая мощность
  maxHeaters: 8,         // макс. включённых нагревателей птичников одновременно (1 фаза, шаг 4: 5)
  restoreStepS: 60,      // с — после возврата питания ступени Б включаются по модулям с этим шагом
  // коридор, отсек, ввод воды
  corrOn: 3.0, corrOff: 4.0, bayOn: 8.0, bayOff: 9.0,
  // свет
  lightOnMin: 5 * 60, lightOffMin: 21 * 60, rampMin: 15, lightLevel: 41, // % для ≈ 20 лк
  // промывка ниппельных линий
  flushAtMin: 13 * 60, flushDurS: 180, flushHotExtraAtMin: 17 * 60, flushHotT: 25.0,
  // блокировка водонагревателя
  whBlockHeaters: 3,
  // тревоги
  alarm: {
    tLowWarn: 6.0, tLowCrit: 4.0, tHighWarn: 28.0, tHighCrit: 32.0,
    co2Warn: 3000, co2Crit: 5000, rhWarn: 85, rhWarnMin: 60,
    corrLow: 1.0, waterEntryLow: 2.0, eggLow: 2.0, eggHigh: 20.0,
    noWaterMin: 180,        // мин без импульса счётчика (1 л) в светлое время, кроме первого часа света — тревога
    waterHighFactor: 2.0    // расход за час > 2 × среднего — утечка
  },
  // достоверность датчиков
  sensorMaxStepPerMin: 5.0, // °C/мин — скачок считается сбоем
  tValidMin: -40, tValidMax: 60
};

function clamp(x, a, b) { return x < a ? a : (x > b ? b : x); }
function ramp(x, x0, x1) { return x1 === x0 ? (x >= x1 ? 1 : 0) : clamp((x - x0) / (x1 - x0), 0, 1); }

function merge(base, over) {
  var r = {}, k;
  for (k in base) { if (base.hasOwnProperty(k)) { r[k] = base[k]; } }
  if (over) { for (k in over) { if (over.hasOwnProperty(k) && over[k] !== undefined && over[k] !== null) { r[k] = over[k]; } } }
  return r;
}

// Проверка датчика: значение, флаг ошибки шины и скачок относительно прошлого значения.
// prev: последнее ДОСТОВЕРНОЕ значение {v, tMs} или null. Возвращает {ok, reason}.
// После скачка значение снова принимается, когда с последнего достоверного прошло ≥ 10 мин.
function sensorValid(v, errFlag, prev, nowMs, cfg) {
  if (errFlag) { return { ok: false, reason: "ошибка связи" }; }
  if (v === null || v === undefined || isNaN(v)) { return { ok: false, reason: "нет данных" }; }
  if (v < cfg.tValidMin || v > cfg.tValidMax) { return { ok: false, reason: "вне диапазона" }; }
  if (prev && prev.v !== null && prev.tMs !== undefined && nowMs > prev.tMs) {
    var dtMin = (nowMs - prev.tMs) / 60000;
    if (dtMin > 0 && dtMin < 10 && Math.abs(v - prev.v) / Math.max(dtMin, 1 / 6) > cfg.sensorMaxStepPerMin) {
      return { ok: false, reason: "скачок" };
    }
  }
  return { ok: true, reason: "" };
}

// Двухступенчатый нагрев с гистерезисом. st: {a, b, bothSinceMs}
function heat(t, st, cfg, nowMs) {
  var a = st.a, b = st.b;
  if (t < cfg.heatSp) { a = true; } else if (t > cfg.heatSp + cfg.heatHyst) { a = false; }
  var sp2 = cfg.heatSp - cfg.heatStage2Delta;
  if (t < sp2) { b = true; } else if (t > sp2 + cfg.heatHyst) { b = false; }
  if (t < cfg.heatPanic) { a = true; b = true; }
  var since = (a && b) ? (st.bothSinceMs || nowMs) : 0;
  return { a: a, b: b, bothSinceMs: since };
}

// Режим экономии тепла: обе ступени работают > 30 мин и t ниже уставки на 2 °C —
// нагрев не справляется (мороз ниже расчётного или отказ нагревателя). Тогда допускаем CO2 до co2Emerg.
function heatSavingMode(t, heatState, cfg, nowMs) {
  return !!(heatState.a && heatState.b && heatState.bothSinceMs &&
            nowMs - heatState.bothSinceMs > 30 * 60000 && t < cfg.heatSp - 2.0);
}

// EC-вентилятор, % (0–100). Берётся максимум из потребностей по CO2, влажности и перегреву.
function ecFan(t, rh, co2, cfg, saving) {
  var co2Hi = saving ? cfg.co2Emerg : cfg.co2Max;
  var co2Lo = saving ? cfg.co2Emerg - 500 : cfg.co2Start;
  var dCo2 = (co2 === null || isNaN(co2)) ? 0.5 : ramp(co2, co2Lo, co2Hi);
  var dRh = (rh === null || isNaN(rh)) ? 0.3 : ramp(rh, cfg.rhStart, cfg.rhMax);
  if (saving) { dRh = Math.min(dRh, 0.3); }           // при нехватке тепла влагу терпим до тревоги
  var dT = ramp(t, cfg.tWarmMax, cfg.tCoolFull);
  if (t < cfg.heatSp - 1.0 && !saving) { dRh = Math.min(dRh, 0.5); }  // холодно — не выдуваем тепло влагой
  var d = Math.max(dCo2, dRh, dT);
  return Math.round(cfg.ecMin + (100 - cfg.ecMin) * d);
}

// Летняя вентиляция: решётка и 2 осевых вентилятора. st: {damper, f1, f2, damperOpenedMs, rhBoost}
// Датчик улицы неисправен → летний режим разрешён по t птичника (перегрев опаснее холодного притока).
// rh (необязательный): в межсезонье при EC на максимуме и RH выше rhMax + rhBoostDelta включается вентилятор 1.
function summer(t, tOut, ecPct, st, cfg, nowMs, rh) {
  var outKnown = tOut !== null && tOut !== undefined && !isNaN(tOut);
  var allowed = outKnown ? tOut >= cfg.summerToutMin : t >= cfg.summerTon1;
  // запрос (w1, w2) хранится отдельно от выхода (f1, f2): пока решётка открывается, выход ещё выключен
  var want1 = st.w1 !== undefined ? !!st.w1 : !!st.f1, want2 = st.w2 !== undefined ? !!st.w2 : !!st.f2, boost = !!st.rhBoost;
  var rhOk = rh !== null && rh !== undefined && !isNaN(rh);
  if (!allowed) { want1 = false; want2 = false; boost = false; } else {
    if (t >= cfg.summerTon1 && ecPct >= cfg.ecMaxSummerGate) { want1 = true; }
    if (t < cfg.summerTon1 - cfg.summerHyst && !boost) { want1 = false; }
    if (rhOk && rh >= cfg.rhMax + cfg.rhBoostDelta && ecPct >= cfg.ecMaxSummerGate && t >= cfg.heatSp + 2) { boost = true; want1 = true; }
    if (boost && (!rhOk || rh < cfg.rhMax || t < cfg.heatSp + 1)) {
      boost = false;
      if (t < cfg.summerTon1 - cfg.summerHyst) { want1 = false; }
    }
    if (t >= cfg.summerTon2) { want2 = true; }
    if (t < cfg.summerTon2 - cfg.summerHyst) { want2 = false; }
    if (want2) { want1 = true; }
  }
  var damper = want1 || want2;
  var opened = damper ? (st.damper && typeof st.damperOpenedMs === "number" ? st.damperOpenedMs : nowMs) : 0;
  var ready = damper && (nowMs - opened >= cfg.damperLeadS * 1000);
  return { damper: damper, f1: want1 && ready, f2: want2 && ready, w1: want1, w2: want2, damperOpenedMs: opened, rhBoost: boost };
}

// Резерв лета при отказе датчика птичника: по t улицы; без датчика улицы — по сезону (май–сентябрь).
function fallbackSummer(tOut, month, cfg) {
  var known = tOut !== null && tOut !== undefined && !isNaN(tOut);
  var f1 = known ? tOut >= cfg.fbSummerT1 : (month >= 4 && month <= 8);    // month: 0 = январь
  var f2 = known ? tOut >= cfg.fbSummerT2 : false;
  return { damper: f1 || f2, f1: f1 || f2, f2: f2, damperOpenedMs: 0, rhBoost: false };
}

// Ограничение одновременно включённых нагревателей птичников (пиковая мощность, 1 фаза, генератор).
// reqs: [{a, b, t}] по модулям; ступени А важнее Б; при нехватке Б отключается у самых тёплых модулей,
// затем А у самых тёплых. allowB[i] = false — ступень Б модуля ещё ждёт ступенчатого пуска после возврата сети.
function limitHeaters(reqs, maxOn, allowB) {
  var out = [], i, k, cand = [];
  for (i = 0; i < reqs.length; i++) {
    out.push({ a: !!reqs[i].a, b: !!reqs[i].b && (!allowB || allowB[i] !== false) });
  }
  var on = 0;
  for (i = 0; i < out.length; i++) { on += (out[i].a ? 1 : 0) + (out[i].b ? 1 : 0); }
  if (on <= maxOn) { return out; }
  for (i = 0; i < out.length; i++) { cand.push(i); }
  cand.sort(function (x, y) { return (reqs[y].t === null ? -99 : reqs[y].t) - (reqs[x].t === null ? -99 : reqs[x].t); });
  for (k = 0; k < cand.length && on > maxOn; k++) { if (out[cand[k]].b) { out[cand[k]].b = false; on--; } }
  for (k = 0; k < cand.length && on > maxOn; k++) { if (out[cand[k]].a) { out[cand[k]].a = false; on--; } }
  return out;
}

function hyst(t, on, off, state) {
  if (t === null || isNaN(t)) { return true; }        // нет датчика — греем (безопасно)
  if (t < on) { return true; }
  if (t > off) { return false; }
  return state;
}

// Свет: минуты суток → % яркости с рассветом/закатом.
function light(minOfDay, cfg) {
  var on = cfg.lightOnMin, off = cfg.lightOffMin, r = cfg.rampMin, L = cfg.lightLevel;
  if (minOfDay < on || minOfDay >= off) { return 0; }
  if (minOfDay < on + r) { return Math.round(L * (minOfDay - on) / r); }
  if (minOfDay >= off - r) { return Math.round(L * (off - minOfDay) / r); }
  return L;
}

// Промывка: true, если сейчас окно промывки.
function flush(minOfDay, secOfMin, tBirdMax, cfg) {
  var s = (minOfDay * 60 + secOfMin);
  var w1 = s >= cfg.flushAtMin * 60 && s < cfg.flushAtMin * 60 + cfg.flushDurS;
  var w2 = tBirdMax >= cfg.flushHotT && s >= cfg.flushHotExtraAtMin * 60 && s < cfg.flushHotExtraAtMin * 60 + cfg.flushDurS;
  return w1 || w2;
}

// Оценка тревог модуля. Возвращает массив {level: "crit"|"warn", code, text}.
function moduleAlarms(m, cfg) {
  var a = cfg.alarm, out = [];
  var name = "М" + m.idx;
  if (!m.sensorOk) { out.push({ level: "crit", code: name + "_sensor", text: name + ": отказ датчика (" + m.sensorReason + "), работа по резервному алгоритму" }); return out; }
  if (m.t < a.tLowCrit) { out.push({ level: "crit", code: name + "_tlow", text: name + ": t " + m.t.toFixed(1) + " °C — ниже " + a.tLowCrit }); }
  else if (m.t < a.tLowWarn) { out.push({ level: "warn", code: name + "_tlow", text: name + ": t " + m.t.toFixed(1) + " °C — низкая" }); }
  if (m.t > a.tHighCrit) { out.push({ level: "crit", code: name + "_thigh", text: name + ": t " + m.t.toFixed(1) + " °C — тепловой стресс" }); }
  else if (m.t > a.tHighWarn) { out.push({ level: "warn", code: name + "_thigh", text: name + ": t " + m.t.toFixed(1) + " °C — жарко" }); }
  if (m.co2Fail || m.rhFail) { out.push({ level: "warn", code: name + "_aux", text: name + ": нет данных " + (m.co2Fail ? "CO₂" : "") + (m.co2Fail && m.rhFail ? " и " : "") + (m.rhFail ? "влажности" : "") + " — вентиляция по запасному правилу" }); }
  if (m.co2 !== null && m.co2 !== undefined && m.co2 > a.co2Crit) { out.push({ level: "crit", code: name + "_co2", text: name + ": CO₂ " + Math.round(m.co2) + " ppm" }); }
  else if (m.co2 !== null && m.co2 !== undefined && m.co2 > a.co2Warn) { out.push({ level: "warn", code: name + "_co2", text: name + ": CO₂ " + Math.round(m.co2) + " ppm" }); }
  if (m.rhHighMin >= a.rhWarnMin) { out.push({ level: "warn", code: name + "_rh", text: name + ": RH > " + a.rhWarn + " % более часа — проверить подстилку и поилки" }); }
  if (m.noWaterMin >= a.noWaterMin) { out.push({ level: "crit", code: name + "_nowater", text: name + ": нет расхода воды " + m.noWaterMin + " мин в светлое время" }); }
  if (m.waterHourL !== null && m.waterAvgHourL > 0 && m.waterHourL > a.waterHighFactor * m.waterAvgHourL && m.waterHourL > 5) {
    out.push({ level: "warn", code: name + "_leak", text: name + ": расход воды " + m.waterHourL.toFixed(1) + " л/ч — возможна утечка" });
  }
  if (m.heaterSuspect) { out.push({ level: "warn", code: name + "_heater", text: name + ": нагрев включён 40 мин, t не растёт — проверить нагреватели" }); }
  return out;
}

function commonAlarms(c, cfg) {
  var a = cfg.alarm, out = [];
  if (c.mainsLost) { out.push({ level: "crit", code: "mains", text: "Нет 230 В на шине гарантированного питания: сети нет и генератор не запустился. Вентиляторы и нагрев остановлены, работает шахта; ИБП ≈ 19 ч" }); }
  if (c.fireLoopOpen) { out.push({ level: "crit", code: "fire", text: "Сработал тепловой извещатель / обрыв шлейфа" }); }
  if (c.waterEntryT !== null && c.waterEntryT < a.waterEntryLow) { out.push({ level: "crit", code: "wentry", text: "Ввод воды " + c.waterEntryT.toFixed(1) + " °C — угроза замерзания" }); }
  if (c.corrT !== null && c.corrT < a.corrLow) { out.push({ level: "warn", code: "corr", text: "Коридор " + c.corrT.toFixed(1) + " °C — яйцо и трубы под угрозой" }); }
  if (c.eggT !== null && (c.eggT < a.eggLow || c.eggT > a.eggHigh)) { out.push({ level: "warn", code: "egg", text: "Яйцесклад " + c.eggT.toFixed(1) + " °C" }); }
  if (c.doorOpenNight) { out.push({ level: "warn", code: "door", text: "Наружная дверь открыта ночью" }); }
  return out;
}

// Количество включённых нагревателей птичников → блокировка водонагревателя.
function waterHeaterBlocked(heatersOn, cfg) { return heatersOn > cfg.whBlockHeaters; }

// Резервный нагрев при отказе датчика птичника: ступень Б по наружной температуре
// (открытый контур), ступень А — механический термостат +5 °C в силовой цепи.
function fallbackHeatB(tOut, minuteCounter) {
  if (tOut === null || isNaN(tOut)) { return minuteCounter % 10 < 5; }   // 50 % цикла
  var duty = clamp((5 - tOut) / 35, 0, 0.9);                             // при −25 ≈ 0,86
  return (minuteCounter % 10) < Math.round(duty * 10);
}

var api = {
  DEFAULTS: DEFAULTS, merge: merge, clamp: clamp, ramp: ramp, sensorValid: sensorValid, heat: heat,
  heatSavingMode: heatSavingMode, ecFan: ecFan, summer: summer, hyst: hyst, light: light, flush: flush,
  moduleAlarms: moduleAlarms, commonAlarms: commonAlarms, waterHeaterBlocked: waterHeaterBlocked,
  fallbackHeatB: fallbackHeatB, fallbackSummer: fallbackSummer, limitHeaters: limitHeaters
};

// Экспорт: и в wb-rules, и в Node объект exports существует — копируем свойства в него.
if (typeof exports !== "undefined") { for (var key in api) { if (api.hasOwnProperty(key)) { exports[key] = api[key]; } } }
