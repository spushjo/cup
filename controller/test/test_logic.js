// Тесты логики и «прогон» сценария wb-rules в имитаторе. Запуск: node controller/test/test_logic.js
"use strict";
const assert = require("assert");
const path = require("path");
const fs = require("fs");
const vm = require("vm");
const L = require(path.join(__dirname, "..", "wb-rules-modules", "kur_logic.js"));
const C = L.DEFAULTS;
let passed = 0;
function ok(name, fn) { fn(); passed++; console.log("ok  ", name); }

// ---------------------------------------------------------------- ES5-совместимость (Duktape)
ok("ES5: нет let/const/=>/шаблонных строк", () => {
  for (const f of ["wb-rules-modules/kur_logic.js", "wb-rules/kuryatnik.js"]) {
    const src = fs.readFileSync(path.join(__dirname, "..", f), "utf8").replace(/\/\/.*$/gm, "");
    assert(!/\blet\s|\bconst\s|=>|`/.test(src), f + " содержит конструкции не из ES5");
  }
});

// ---------------------------------------------------------------- нагрев
ok("нагрев: ступени и гистерезис", () => {
  let st = { a: false, b: false, bothSinceMs: 0 };
  st = L.heat(9.6, st, C, 0); assert(st.a && !st.b);
  st = L.heat(10.3, st, C, 0); assert(st.a, "в зоне гистерезиса А держится");
  st = L.heat(10.6, st, C, 0); assert(!st.a);
  st = L.heat(8.8, st, C, 0); assert(st.a && st.b);
  st = L.heat(9.3, st, C, 0); assert(st.b, "Б держится до 9,5");
  st = L.heat(9.6, st, C, 0); assert(!st.b);
  st = L.heat(6.5, { a: false, b: false }, C, 0); assert(st.a && st.b, "аварийно обе");
});

ok("режим экономии тепла через 30 мин работы обеих ступеней ниже 8 °C", () => {
  const st = { a: true, b: true, bothSinceMs: 1 };
  assert(!L.heatSavingMode(7.5, st, C, 1 + 29 * 60000));
  assert(L.heatSavingMode(7.5, st, C, 1 + 31 * 60000));
  assert(!L.heatSavingMode(8.5, st, C, 1 + 31 * 60000));
});

// ---------------------------------------------------------------- вентиляция
ok("EC: минимум, CO₂, влажность, перегрев", () => {
  assert.strictEqual(L.ecFan(12, 55, 1500, C, false), 20);
  assert.strictEqual(L.ecFan(12, 55, 2500, C, false), 100);
  assert.strictEqual(L.ecFan(12, 55, 2350, C, false), 60);
  assert.strictEqual(L.ecFan(12, 70, 1500, C, false), 100);
  assert.strictEqual(L.ecFan(12, 62, 1500, C, false), 20, "RH 62 % — ещё минимум");
  assert.strictEqual(L.ecFan(21.5, 50, 1000, C, false), 60);
  assert.strictEqual(L.ecFan(8.5, 75, 1500, C, false), 60, "холодно: влагу выдуваем не более 50 %");
});
ok("EC: в экономии тепла CO₂ до 4500, влажность ограничена", () => {
  assert.strictEqual(L.ecFan(7, 90, 2500, C, true), Math.round(20 + 80 * 0.3));
  assert.strictEqual(L.ecFan(7, 50, 4500, C, true), 100);
});
ok("EC: нет данных CO₂ — не меньше 60 %", () => {
  assert(L.ecFan(12, 55, null, C, false) >= 60);
});

ok("лето: запрет при холодной улице, решётка открывается до вентилятора", () => {
  let st = { damper: false, f1: false, f2: false, damperOpenedMs: 0 };
  st = L.summer(25, 5, 100, st, C, 0); assert(!st.damper && !st.f1);
  st = L.summer(25, 22, 100, st, C, 1000); assert(st.damper && !st.f1, "сначала решётка");
  st = L.summer(25, 22, 100, st, C, 62000); assert(st.f1 && !st.f2);
  st = L.summer(26.5, 22, 100, st, C, 70000); assert(st.f1 && st.f2);
  st = L.summer(23.9, 22, 100, st, C, 80000); assert(st.f1 && !st.f2);
  st = L.summer(21.5, 22, 100, st, C, 90000); assert(!st.damper && !st.f1);
});

ok("коридор и отсек: гистерезис, без датчика — греть", () => {
  assert.strictEqual(L.hyst(2.9, 3, 4, false), true);
  assert.strictEqual(L.hyst(3.5, 3, 4, true), true);
  assert.strictEqual(L.hyst(4.1, 3, 4, true), false);
  assert.strictEqual(L.hyst(null, 3, 4, false), true);
});

// ---------------------------------------------------------------- свет и промывка
ok("свет: 16 ч, рассвет/закат 15 мин", () => {
  assert.strictEqual(L.light(4 * 60 + 59, C), 0);
  assert.strictEqual(L.light(5 * 60 + 7, C), Math.round(41 * 7 / 15));
  assert.strictEqual(L.light(12 * 60, C), 41);
  assert.strictEqual(L.light(20 * 60 + 50, C), Math.round(41 * 10 / 15));
  assert.strictEqual(L.light(21 * 60, C), 0);
  let on = 0; for (let m = 0; m < 1440; m++) { if (L.light(m, C) > 0) on++; }
  assert.strictEqual(on, 16 * 60 - 1);
});
ok("промывка: 13:00 3 мин, в жару ещё 17:00", () => {
  assert(L.flush(13 * 60, 0, 20, C)); assert(L.flush(13 * 60 + 2, 59, 20, C)); assert(!L.flush(13 * 60 + 3, 0, 20, C));
  assert(!L.flush(17 * 60 + 1, 0, 20, C)); assert(L.flush(17 * 60 + 1, 0, 26, C));
});

// ---------------------------------------------------------------- датчики и тревоги
ok("достоверность датчика", () => {
  assert(L.sensorValid(10, false, { v: 10.2, tMs: 0 }, 10000, C).ok);
  assert(!L.sensorValid(20, false, { v: 10, tMs: 0 }, 10000, C).ok, "скачок 10 °C за 10 с");
  assert(!L.sensorValid(85, false, null, 0, C).ok);
  assert(!L.sensorValid(10, true, null, 0, C).ok);
});
ok("тревоги модуля", () => {
  const base = { idx: 1, sensorOk: true, t: 12, co2: 1500, rhHighMin: 0, noWaterMin: 0, waterHourL: 1, waterAvgHourL: 1.4 };
  assert.strictEqual(L.moduleAlarms(base, C).length, 0);
  const a = L.moduleAlarms(Object.assign({}, base, { t: 3.5 }), C); assert(a[0].level === "crit");
  assert(L.moduleAlarms(Object.assign({}, base, { co2: 5200 }), C)[0].level === "crit");
  assert(L.moduleAlarms(Object.assign({}, base, { noWaterMin: 185 }), C)[0].code === "М1_nowater");
  assert(L.moduleAlarms(Object.assign({}, base, { waterHourL: 12 }), C)[0].code === "М1_leak");
  assert(L.moduleAlarms(Object.assign({}, base, { sensorOk: false, sensorReason: "скачок" }), C)[0].code === "М1_sensor");
});
ok("блокировка водонагревателя и резервный нагрев", () => {
  assert(!L.waterHeaterBlocked(3, C)); assert(L.waterHeaterBlocked(4, C));
  let on = 0; for (let m = 0; m < 10; m++) { if (L.fallbackHeatB(-25, m)) on++; }
  assert.strictEqual(on, 9);
  on = 0; for (let m = 0; m < 10; m++) { if (L.fallbackHeatB(10, m)) on++; }
  assert.strictEqual(on, 0);
});

ok("лето: датчик улицы неисправен — вентиляция по t птичника", () => {
  let st = { damper: false, f1: false, f2: false, damperOpenedMs: 0 };
  st = L.summer(25, null, 100, st, C, 0); assert(st.damper, "решётка открывается без датчика улицы");
  st = L.summer(25, null, 100, st, C, 61000); assert(st.f1);
  st = L.summer(15, null, 100, { damper: false, f1: false, f2: false, damperOpenedMs: 0 }, C, 0); assert(!st.damper, "холодно — нет");
});
ok("межсезонье: вентилятор 1 по влажности при EC на максимуме", () => {
  let st = { damper: false, f1: false, f2: false, damperOpenedMs: 0 };
  st = L.summer(14, 10, 100, st, C, 0, 77); assert(st.damper && st.rhBoost);
  st = L.summer(14, 10, 100, st, C, 61000, 74); assert(st.f1, "держится до rhMax");
  st = L.summer(14, 10, 100, st, C, 70000, 68); assert(!st.damper && !st.rhBoost, "отключился ниже rhMax");
  st = L.summer(14, 5, 100, { damper: false, f1: false, f2: false, damperOpenedMs: 0 }, C, 0, 80); assert(!st.damper, "холодная улица — запрет");
});
ok("резерв лета при отказе датчика птичника", () => {
  assert(L.fallbackSummer(25, 6, C).f1 && !L.fallbackSummer(25, 6, C).f2);
  assert(L.fallbackSummer(28, 6, C).f2);
  assert(!L.fallbackSummer(10, 6, C).damper);
  assert(L.fallbackSummer(null, 6, C).f1, "июль без датчика улицы — вентилятор 1");
  assert(!L.fallbackSummer(null, 0, C).f1, "январь без датчика улицы — нет");
});
ok("ограничение числа нагревателей и ступенчатый пуск", () => {
  const reqs = [{ a: true, b: true, t: 7 }, { a: true, b: true, t: 8 }, { a: true, b: true, t: 6 }, { a: true, b: true, t: 9 }];
  let r = L.limitHeaters(reqs, 5);
  assert.strictEqual(r.filter(x => x.a).length + r.filter(x => x.b).length, 5);
  assert(r.every(x => x.a), "ступени А сохраняются");
  assert(r[2].b, "у самого холодного Б остаётся");
  r = L.limitHeaters(reqs, 8, [true, false, false, false]);
  assert(r[0].b && !r[1].b && !r[3].b, "Б ждут своей очереди после возврата питания");
});
ok("тревога об отказе датчика CO₂ / влажности", () => {
  const base = { idx: 1, sensorOk: true, t: 12, co2: null, co2Fail: true, rhFail: false, rhHighMin: 0, noWaterMin: 0, waterHourL: 1, waterAvgHourL: 1.4 };
  const a = L.moduleAlarms(base, C); assert(a.length === 1 && a[0].code === "М1_aux" && a[0].level === "warn");
});

// ---------------------------------------------------------------- прогон сценария wb-rules в имитаторе
ok("сценарий kuryatnik.js: 24 ч при −25 °C, датчик в норме, затем отказ датчика", () => {
  const devs = {};
  const writes = [];
  let intervalFn = null;
  const devProxy = new Proxy(devs, {
    get: (o, k) => (k in o ? o[k] : (String(k).endsWith("#error") ? "" : undefined)),
    set: (o, k, v) => { o[k] = v; writes.push([k, v]); return true; }
  });
  const vd = (name, d) => { for (const c in d.cells) devs[name + "/" + c] = d.cells[c].value; };
  function PersistentStorage() { return {}; }
  let fakeNow = new Date(2026, 0, 15, 0, 0, 0).getTime();
  class FakeDate extends Date { constructor(...a) { super(...(a.length ? a : [fakeNow])); } static now() { return fakeNow; } }
  const ctx = {
    dev: devProxy, defineVirtualDevice: vd, log: { info() {}, warning() {}, error: (m) => { throw new Error(m); } },
    runShellCommand: () => {}, PersistentStorage, setInterval: (fn) => { intervalFn = fn; }, require: () => L, Date: FakeDate,
    Math, Number, String, isNaN
  };
  vm.createContext(ctx);
  vm.runInContext(fs.readFileSync(path.join(__dirname, "..", "wb-rules", "kuryatnik.js"), "utf8"), ctx);
  // простая модель птичника: тепло нагревателей и птицы против потерь при −25
  let t = 10.0, co2 = 2000;
  Object.assign(devs, { "wb-w1/28-000000000001": -25, "wb-w1/28-000000000002": 3.5, "wb-w1/28-000000000003": 8.5,
    "wb-w1/28-000000000004": 5, "wb-mcm8_11/Input 6": 1, "wb-mcm8_11/Input 7": 1, "wb-mcm8_11/Input 8": 1,
    "wb-msw-v4_31/Humidity": 62, "wb-mcm8_11/Input 2 counter": 0 });
  let tMin = 99, tMaxSeen = -99, onA = 0, steps = 0, water = 0, ventSum = 0, co2Sum = 0;
  for (let s = 0; s < 24 * 360; s++) {
    fakeNow += 10000;
    devs["wb-msw-v4_31/Temperature"] = Math.round(t * 10) / 10;
    devs["wb-msw-v4_31/CO2"] = co2;
    water += 22 / (16 * 360) * (new FakeDate().getHours() >= 5 && new FakeDate().getHours() < 21 ? 1 : 0);
    devs["wb-mcm8_11/Input 2 counter"] = Math.floor(water);
    intervalFn();
    const a = devs["wb-mr6c_21/K1"] ? 1000 : 0, b = devs["wb-mr6c_21/K2"] ? 1000 : 0;
    const ec = (devs["wb-mao4_41/Channel 1"] || 0) / 10000;          // доля
    const vent = 15 + ec * 350;                                       // м³/ч: шахта 15 + EC до 350
    const qLoss = 12.7 * (t + 25) + 0.34 * vent * (t + 25) + 12.1 * (t - 3.5);
    t += (a + b + 924 - qLoss) * 10 / 1.3e6;
    co2 += (0.222e6 - vent * (co2 - 420)) / 39 * 10 / 3600;          // 100 гол. × 2,22 л/ч CO₂, V = 39 м³
    ventSum += vent; co2Sum += co2;
    tMin = Math.min(tMin, t); if (s > 360) tMaxSeen = Math.max(tMaxSeen, t);
    if (a) onA++; steps++;
  }
  assert(tMin > 8.5, "t не падает ниже 8,5: " + tMin.toFixed(2));
  assert(tMaxSeen < 12.5, "нет перегрева: " + tMaxSeen.toFixed(2));
  assert(devs["kur_status/normal"] === true, "тревог нет: " + devs["kur_status/alarms"]);
  assert(devs["wb-mr6c_10/K4"] === true, "реле «норма» включено");
  assert(devs["wb-mr6c_10/K2"] !== undefined);
  // отказ датчика: скачок до 40 °C
  fakeNow += 10000; devs["wb-msw-v4_31/Temperature"] = 40; intervalFn();
  assert(devs["wb-mr6c_21/K1"] === false, "А отдана механическому термостату");
  assert(devs["wb-mr6c_10/K4"] === false, "«норма» снята → SMS");
  assert(/резерв/.test(devs["kur_status/m1_mode"]));
  // датчик снова в норме (через 10 мин), затем пропало питание на шине гарантированного питания
  devs["wb-msw-v4_31/Temperature"] = 8.0; fakeNow += 11 * 60000; intervalFn();
  devs["wb-mcm8_11/Input 7"] = 0; fakeNow += 10000; intervalFn();
  for (const k of ["K1", "K2", "K4", "K5", "K6"]) assert(devs["wb-mr6c_21/" + k] === false, "без питания " + k + " разомкнуто");
  assert(devs["wb-mr6c_10/K4"] === false && /гарантированного/.test(devs["kur_status/alarms"]));
  // питание вернулось при t 8 °C: ступень А сразу, Б — через 60 с
  devs["wb-mcm8_11/Input 7"] = 1; fakeNow += 10000; intervalFn();
  assert(devs["wb-mr6c_21/K1"] === true && devs["wb-mr6c_21/K2"] === false, "Б ждёт ступенчатого пуска");
  assert(devs["wb-mr6c_21/K6"] === true, "решётка закрыта (привод под питанием)");
  fakeNow += 61000; intervalFn();
  assert(devs["wb-mr6c_21/K2"] === true, "Б включилась через 60 с");
  // промывка в 13:00 не даёт ложной тревоги «утечка»
  fakeNow = new Date(2026, 0, 16, 12, 55, 0).getTime();
  for (let s2 = 0; s2 < 6 * 30; s2++) {
    fakeNow += 10000;
    const m = new Date(fakeNow).getMinutes(), hh = new Date(fakeNow).getHours();
    if (hh === 13 && m < 3) devs["wb-mcm8_11/Input 2 counter"] += 1;     // 6 л/мин во время промывки
    devs["wb-msw-v4_31/Temperature"] = 10.2;
    intervalFn();
    assert(!/утечка/.test(devs["kur_status/alarms"]), "промывка не считается утечкой");
  }
  console.log(`     сутки при −25: t мин ${tMin.toFixed(1)} °C, макс ${tMaxSeen.toFixed(1)} °C, нагреватель А ${(onA / steps * 100).toFixed(0)} % времени, вент. ср. ${(ventSum / steps).toFixed(0)} м³/ч, CO₂ ср. ${(co2Sum / steps).toFixed(0)} ppm`);
});

console.log(`\nВсего тестов: ${passed}, все пройдены.`);
