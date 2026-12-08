// kuryatnik.js — сценарий wb-rules для Wiren Board 8 (ES5).
// Кладётся в /etc/wb-rules/, модуль логики kur_logic.js — в /etc/wb-rules-modules/.
// Вся логика регулирования — в kur_logic.js (покрыта тестами controller/test/test_logic.js).
// Здесь только привязка к устройствам, цикл опроса, журнал и уведомления.
//
// ВНИМАНИЕ при пусконаладке (док. 04, 06): имена устройств и каналов ниже — по умолчанию для
// модулей Wiren Board с указанными адресами; сверить с вкладкой «Устройства» веб-интерфейса.
// Каждый выход проверяется вручную до включения автоматики (чек-лист док. 06).

var L = require("kur_logic");

// ------------------------------------------------------------------ конфигурация
var N_MOD = 1;   // число построенных модулей (1 → 2 → 4)

function modDev(i) {
  return {
    relay: "wb-mr6c_" + (20 + i),            // K1 нагр. А, K2 нагр. Б, K3 EC авто, K4/K5 летние, K6 решётка
    msw: "wb-msw-v4_" + (30 + i),
    ao: "wb-mao4_" + (i <= 2 ? 41 : 42) + "/Channel " + (i <= 2 ? i : i - 2),   // 0–10 В EC (значение в мВ)
    led: "wb-led_" + (i <= 2 ? 51 : 52),
    ledCh: (i <= 2 ? i : i - 2),
    water: "wb-mcm8_11/Input " + (1 + i) + " counter"   // 1 имп = 1 л (счётчик с выходом 1 л/имп)
  };
}
var DEV = {
  common: "wb-mr6c_10",                       // K1 отсек, K2 коридор, K3 промывка, K4 «норма», K5 блок. ВН
  waterMain: "wb-mcm8_11/Input 1 counter",
  fireLoop: "wb-mcm8_11/Input 6",             // 1 = шлейф замкнут (норма)
  mainsOk: "wb-mcm8_11/Input 7",              // 1 = сигнал AC OK от DRC-60B
  door: "wb-mcm8_11/Input 8",                 // 1 = дверь закрыта
  tOut: "wb-w1/28-000000000001",              // заменить на реальные адреса DS18B20
  tCorr: "wb-w1/28-000000000002",
  tBay: "wb-w1/28-000000000003",
  tWaterEntry: "wb-w1/28-000000000004",
  tAttic: "wb-w1/28-000000000005"
};
var LOOP_S = 10;

// ------------------------------------------------------------------ виртуальные устройства
var SETTINGS = [
  ["heatSp", "Уставка нагрева птичника, °C", 10, 5, 20],
  ["tWarmMax", "Допустимый прогрев зимой, °C", 20, 12, 24],
  ["co2Max", "CO₂ норма, ppm", 2500, 1500, 3000],
  ["co2Emerg", "CO₂ в режиме экономии тепла, ppm", 4500, 3000, 5000],
  ["rhMax", "Влажность макс., %", 70, 55, 85],
  ["ecMin", "EC-вентилятор минимум, %", 20, 10, 60],
  ["summerTon1", "Лето: 1-й вентилятор с, °C", 24, 18, 30],
  ["summerTon2", "Лето: 2-й вентилятор с, °C", 26, 20, 32],
  ["lightOnMin", "Свет: включение, мин от 00:00", 300, 0, 1439],
  ["lightOffMin", "Свет: выключение, мин от 00:00", 1260, 0, 1439],
  ["lightLevel", "Свет: яркость, %", 41, 5, 100],
  ["flushAtMin", "Промывка: время, мин от 00:00", 780, 0, 1439],
  ["maxHeaters", "Макс. нагревателей птичников одновременно", 8, 1, 8]
];
var cells = {};
SETTINGS.forEach(function (s, k) {
  cells[s[0]] = { title: s[1], type: "range", value: s[2], min: s[3], max: s[4], order: k, readonly: false };
});
cells.manual = { title: "Ручной режим (автоматика не управляет выходами)", type: "switch", value: false, order: 100 };
defineVirtualDevice("kur_settings", { title: "Курятник — уставки", cells: cells });

var stCells = {
  alarms: { title: "Активные тревоги", type: "text", value: "", order: 1 },
  normal: { title: "Всё в норме", type: "switch", value: false, readonly: true, order: 2 },
  heatersOn: { title: "Нагревателей птичников вкл.", type: "value", value: 0, order: 3 },
  heartbeat: { title: "Пульс сценария, с (для kur-watchdog.sh)", type: "value", value: 0, order: 4 }
};
for (var m = 1; m <= 4; m++) {
  stCells["m" + m + "_ec"] = { title: "М" + m + " EC-вентилятор, %", type: "value", value: 0, order: 10 * m };
  stCells["m" + m + "_mode"] = { title: "М" + m + " режим", type: "text", value: "", order: 10 * m + 1 };
  stCells["m" + m + "_water_day"] = { title: "М" + m + " вода за сутки, л", type: "value", value: 0, order: 10 * m + 2 };
}
defineVirtualDevice("kur_status", { title: "Курятник — состояние", cells: stCells });

// ------------------------------------------------------------------ утилиты
function rd(path) {
  try {
    var v = dev[path];
    return (v === undefined || v === null || v === "") ? null : Number(v);
  } catch (e) { return null; }
}
function rdErr(path) {
  try { var e = dev[path + "#error"]; return !!(e && e !== ""); } catch (x) { return true; }
}
function wr(path, v) {
  try { if (dev[path] !== v) { dev[path] = v; } } catch (e) { log.error("Запись " + path + ": " + e); }
}
function cfgNow() {
  var over = {};
  SETTINGS.forEach(function (s) { over[s[0]] = rd("kur_settings/" + s[0]); });
  return L.merge(L.DEFAULTS, over);
}

// Уведомления: Telegram через внешний скрипт (токен в /etc/kuryatnik/telegram.env, не в коде).
// При отсутствии интернета скрипт складывает сообщение в очередь и досылает позже.
function notify(text) {
  var safe = String(text).replace(/'/g, "’");
  runShellCommand("/usr/local/bin/kur-notify.sh '" + safe + "'", { captureOutput: false });
  log.warning("[КУРЯТНИК] " + text);
}

// Энергонезависимое хранилище wb-rules: только простые значения (строки и числа) — объекты
// без StorableObject не сохраняются между перезапусками.
var store = new PersistentStorage("kuryatnik", { global: true });
function stGet(k, def) { var v = store[k]; return (v === undefined || v === null) ? def : v; }

// ------------------------------------------------------------------ состояние
var S = { mods: {}, corr: true, bay: true, active: {}, minuteCounter: 0, lastDigestH: -1,
          mainsWasLost: false, mainsBackMs: 0, flushEndMs: 0, tMaxPrev: 20 };
for (var i = 1; i <= N_MOD; i++) {
  S.mods[i] = { heat: { a: false, b: false, bothSinceMs: 0 }, sum: { damper: false, f1: false, f2: false, damperOpenedMs: 0, rhBoost: false },
                prevT: null, rhHighMin: 0, noWaterMin: 0, lastWater: null, waterHist: [], heatAOnSinceMs: 0, tAtHeatOn: null };
}

// ------------------------------------------------------------------ основной цикл
function loop() {
  var cfg = cfgNow();
  var now = new Date(), nowMs = now.getTime();
  var minOfDay = now.getHours() * 60 + now.getMinutes();
  var manual = !!dev["kur_settings/manual"];
  var tOut = rdErr(DEV.tOut) ? null : rd(DEV.tOut);
  var alarms = [];
  var lightPct = L.light(minOfDay, cfg);
  var isDay = lightPct > 0;
  var lightHourDone = minOfDay >= cfg.lightOnMin + 60;
  var mainsLost = rd(DEV.mainsOk) === 0;
  if (mainsLost) { S.mainsWasLost = true; }
  if (!mainsLost && S.mainsWasLost) { S.mainsWasLost = false; S.mainsBackMs = nowMs; }
  // промывка: окно промывки и 5 мин после него не учитываются в статистике воды
  var flushNow = L.flush(minOfDay, now.getSeconds(), S.tMaxPrev, cfg);
  if (flushNow) { S.flushEndMs = nowMs + 5 * 60000; }
  var flushWin = flushNow || nowMs < S.flushEndMs;
  var tMax = -99;
  var mods = [], reqs = [], allowB = [];

  for (var i = 1; i <= N_MOD; i++) {
    var d = modDev(i), st = S.mods[i];
    var t = rd(d.msw + "/Temperature"), rh = rhErrSafe(d, rd(d.msw + "/Humidity")), co2 = co2ErrSafe(d, rd(d.msw + "/CO2"));
    var sv = L.sensorValid(t, rdErr(d.msw + "/Temperature"), st.prevT, nowMs, cfg);
    if (sv.ok) { st.prevT = { v: t, tMs: nowMs }; }
    var ec, heatA, heatB, mode;
    if (sv.ok) {
      st.heat = L.heat(t, st.heat, cfg, nowMs);
      var saving = L.heatSavingMode(t, st.heat, cfg, nowMs);
      ec = L.ecFan(t, rh, co2, cfg, saving);
      st.sum = L.summer(t, tOut, ec, st.sum, cfg, nowMs, rh);
      heatA = st.heat.a; heatB = st.heat.b;
      mode = saving ? "экономия тепла (CO₂ до " + cfg.co2Emerg + ")" : (st.sum.rhBoost ? "влажность: вентилятор 1" : (st.sum.damper ? "лето" : "норма"));
      tMax = Math.max(tMax, t);
      if (heatA) {
        if (!st.heatAOnSinceMs) { st.heatAOnSinceMs = nowMs; st.tAtHeatOn = t; }
      } else { st.heatAOnSinceMs = 0; }
    } else {
      // резерв при отказе датчика птичника: ступень А — механический термостат +5 °C (реле разомкнуто),
      // ступень Б — по t улицы; лето — по t улицы (или по сезону); EC фиксированная, в тепло — 100 %
      heatA = false;
      heatB = L.fallbackHeatB(tOut, S.minuteCounter);
      st.sum = L.fallbackSummer(tOut, now.getMonth(), cfg);
      if (st.sum.f1) { heatB = false; }
      ec = (tOut !== null && tOut >= cfg.fbEcWarmTout) || st.sum.f1 ? 100 : cfg.ecSensorFail;
      mode = "резерв: отказ датчика";
      st.heatAOnSinceMs = 0;
    }
    mods.push({ i: i, d: d, st: st, t: sv.ok ? t : null, rh: rh, co2: co2, sv: sv, ec: ec, mode: mode });
    reqs.push({ a: heatA, b: heatB, t: sv.ok ? t : null });
    // после возврата питания ступени Б включаются по очереди (пусковой пик, генератор)
    allowB.push(!S.mainsBackMs || nowMs - S.mainsBackMs >= cfg.restoreStepS * 1000 * i);
  }
  var lim = L.limitHeaters(reqs, cfg.maxHeaters, allowB);
  var heatersOn = 0;

  for (var k = 0; k < mods.length; k++) {
    var md = mods[k], dd = md.d, sm = md.st, idx = md.i;
    var hA = lim[k].a && !mainsLost, hB = lim[k].b && !mainsLost;
    heatersOn += (hA ? 1 : 0) + (hB ? 1 : 0);

    // вода: счётчик 1 л/имп; окно промывки учитывается отдельно
    var w = rd(dd.water);
    var dW = (sm.lastWater === null || w === null) ? 0 : Math.max(0, w - sm.lastWater);
    if (w !== null) { sm.lastWater = w; }
    var key = "m" + idx;
    var today = now.toDateString();
    if (stGet(key + "_date", "") !== today) {
      var prevL = stGet(key + "_l", 0), prevAvg = stGet(key + "_avgH", 1.4);
      store[key + "_avgH"] = stGet(key + "_date", "") === "" ? prevAvg : 0.7 * prevAvg + 0.3 * (prevL / 16);
      store[key + "_yday"] = prevL;
      store[key + "_l"] = 0;
      store[key + "_flushL"] = 0;
      store[key + "_date"] = today;
    }
    if (flushWin) {
      store[key + "_flushL"] = stGet(key + "_flushL", 0) + dW;
      dW = 0;
      sm.noWaterMin = 0;
    } else {
      store[key + "_l"] = stGet(key + "_l", 0) + dW;
      sm.noWaterMin = (isDay && lightHourDone && dW === 0) ? sm.noWaterMin + LOOP_S / 60 : 0;
    }
    sm.waterHist.push(dW);
    if (sm.waterHist.length > 3600 / LOOP_S) { sm.waterHist.shift(); }
    var hourL = sm.waterHist.reduce(function (a, b) { return a + b; }, 0);
    sm.rhHighMin = (md.rh !== null && md.rh > cfg.alarm.rhWarn) ? sm.rhHighMin + LOOP_S / 60 : 0;

    var mAl = L.moduleAlarms({
      idx: idx, sensorOk: md.sv.ok, sensorReason: md.sv.reason, t: md.t, co2: md.co2, rhHighMin: sm.rhHighMin,
      co2Fail: md.co2 === null, rhFail: md.rh === null,
      noWaterMin: Math.floor(sm.noWaterMin), waterHourL: hourL, waterAvgHourL: stGet(key + "_avgH", 1.4),
      heaterSuspect: !!(sm.heatAOnSinceMs && nowMs - sm.heatAOnSinceMs > 40 * 60000 && md.t < cfg.heatSp && md.t - sm.tAtHeatOn < 0.3)
    }, cfg);
    alarms = alarms.concat(mAl);

    if (!manual) {
      // при пропаже питания все выходы размыкаются (экономия ИБП; после возврата — ступенчатый пуск)
      wr(dd.relay + "/K1", hA);
      wr(dd.relay + "/K2", hB);
      wr(dd.relay + "/K3", !mainsLost);                 // промежуточное реле: EC от AO; без питания — потенциометр
      wr(dd.ao, Math.round(md.ec * 100));               // % → мВ (0–10 000)
      wr(dd.relay + "/K6", !mainsLost && !sm.sum.damper); // привод с пружиной: питание = решётка закрыта
      wr(dd.relay + "/K4", !mainsLost && sm.sum.f1);
      wr(dd.relay + "/K5", !mainsLost && sm.sum.f2);
      wr(dd.led + "/Channel " + dd.ledCh, lightPct > 0);
      wr(dd.led + "/Channel " + dd.ledCh + " Brightness", lightPct);
    }
    dev["kur_status/m" + idx + "_ec"] = md.ec;
    dev["kur_status/m" + idx + "_mode"] = mainsLost ? "нет питания" : md.mode;
    dev["kur_status/m" + idx + "_water_day"] = Math.round(stGet(key + "_l", 0));
  }
  S.tMaxPrev = tMax > -99 ? tMax : S.tMaxPrev;

  // общие потребители
  var tCorr = rdErr(DEV.tCorr) ? null : rd(DEV.tCorr);
  var tBay = rdErr(DEV.tBay) ? null : rd(DEV.tBay);
  var tWE = rdErr(DEV.tWaterEntry) ? null : rd(DEV.tWaterEntry);
  S.corr = L.hyst(tCorr, cfg.corrOn, cfg.corrOff, S.corr);
  S.bay = L.hyst(tBay, cfg.bayOn, cfg.bayOff, S.bay);
  var whBlock = L.waterHeaterBlocked(heatersOn, cfg);
  alarms = alarms.concat(L.commonAlarms({
    mainsLost: mainsLost, fireLoopOpen: rd(DEV.fireLoop) === 0, waterEntryT: tWE, corrT: tCorr, eggT: tBay,
    doorOpenNight: rd(DEV.door) === 0 && !isDay
  }, cfg));
  var crit = alarms.filter(function (a) { return a.level === "crit"; }).length;

  if (!manual) {
    wr(DEV.common + "/K1", S.bay && !mainsLost);
    wr(DEV.common + "/K2", S.corr && !mainsLost);
    wr(DEV.common + "/K3", flushNow && !mainsLost);
    wr(DEV.common + "/K5", whBlock || mainsLost);
  }
  // реле «норма» для GSM-сигнализации: включено, только если нет критических тревог и не ручной режим
  wr(DEV.common + "/K4", crit === 0 && !manual);

  // уведомления о новых и снятых тревогах
  var nowActive = {};
  alarms.forEach(function (a) {
    nowActive[a.code] = a;
    if (!S.active[a.code]) { notify((a.level === "crit" ? "‼️ " : "⚠️ ") + a.text); }
  });
  for (var code in S.active) {
    if (S.active.hasOwnProperty(code) && !nowActive[code]) { notify("✅ Снято: " + S.active[code].text); }
  }
  S.active = nowActive;
  dev["kur_status/alarms"] = alarms.map(function (a) { return a.text; }).join("; ");
  dev["kur_status/normal"] = crit === 0;
  dev["kur_status/heatersOn"] = heatersOn;

  // сводка 2 раза в сутки (вода — за вчерашние сутки и сегодня без промывки)
  var h = now.getHours();
  if ((h === 8 || h === 20) && S.lastDigestH !== h) {
    S.lastDigestH = h;
    var parts = [];
    for (var j = 1; j <= N_MOD; j++) {
      var dj = modDev(j);
      parts.push("М" + j + ": " + fmt(rd(dj.msw + "/Temperature")) + " °C, RH " + fmt(rd(dj.msw + "/Humidity")) +
                 " %, CO₂ " + fmt(rd(dj.msw + "/CO2")) + ", вода вчера " + Math.round(stGet("m" + j + "_yday", 0)) +
                 " л, сегодня " + Math.round(stGet("m" + j + "_l", 0)) + " л");
    }
    notify("Сводка: улица " + fmt(tOut) + " °C, коридор " + fmt(tCorr) + " °C. " + parts.join("; ") +
           (alarms.length ? ". Тревоги: " + alarms.length : ". Тревог нет"));
  }
  if (h !== 8 && h !== 20) { S.lastDigestH = -1; }
  S.minuteCounter = Math.floor(nowMs / 60000);
  dev["kur_status/heartbeat"] = Math.floor(nowMs / 1000);
}

function rhErrSafe(d, rh) { return rdErr(d.msw + "/Humidity") ? null : rh; }
function co2ErrSafe(d, co2) { return rdErr(d.msw + "/CO2") ? null : co2; }
function fmt(v) { return v === null || isNaN(v) ? "—" : (Math.round(v * 10) / 10).toString().replace(".", ","); }

setInterval(function () {
  try { loop(); } catch (e) {
    log.error("kuryatnik loop: " + e);
    // ошибка в цикле — снимаем «норму»: GSM сообщит владельцу. Пульс не обновляется, поэтому
    // kur-watchdog.sh через 3–6 мин перезапустит wb-rules, а если не поможет — остановит опрос Modbus
    // (wb-mqtt-serial), и WB-MR6C через 60 с без опроса перейдут в безопасное состояние (все реле разомкнуты).
    try { dev[DEV.common + "/K4"] = false; } catch (x) { /* нет связи */ }
  }
}, LOOP_S * 1000);

log.info("kuryatnik.js запущен, модулей: " + N_MOD);
