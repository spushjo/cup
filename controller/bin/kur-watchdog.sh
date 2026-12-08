#!/bin/sh
# kur-watchdog.sh — запускается cron раз в минуту.
# Если сценарий wb-rules не обновлял kur_status/heartbeat больше 180 с (завис движок правил,
# ошибка в цикле или не отвечает брокер MQTT):
#   попытки 1–2 — перезапуск wb-rules;
#   попытка 3 и далее — остановка опроса Modbus (wb-mqtt-serial). Модули WB-MR6C, не получая запросов
#   дольше 60 с, переходят в безопасное состояние: все реле разомкнуты. Тогда нагреватели работают
#   от механических термостатов, EC-вентилятор — на потенциометре, решётки открыты пружиной,
#   летний вентилятор 1 — от термостата +27 °C, реле «норма» разомкнуто → GSM-сигнализация шлёт SMS.
# Этот путь не зависит от MQTT: он срабатывает и при упавшем mosquitto.
# Когда пульс восстановился (владелец починил), опрос Modbus запускается снова.
set -u
STATE=/var/lib/kuryatnik/watchdog.count
STOPPED=/var/lib/kuryatnik/serial.stopped
mkdir -p /var/lib/kuryatnik
HB=$(timeout 8 mosquitto_sub -t '/devices/kur_status/controls/heartbeat' -C 1 -W 5 2>/dev/null || echo 0)
case "$HB" in ''|*[!0-9.]*) HB=0 ;; esac
NOW=$(date +%s)
AGE=$((NOW - ${HB%.*}))
if [ "$AGE" -lt 180 ]; then
  echo 0 > "$STATE"
  if [ -f "$STOPPED" ]; then
    logger -t kur-watchdog "пульс восстановлен, запускаю wb-mqtt-serial"
    systemctl start wb-mqtt-serial && rm -f "$STOPPED"
  fi
  exit 0
fi
N=$(cat "$STATE" 2>/dev/null || echo 0); N=$((N + 1)); echo "$N" > "$STATE"
logger -t kur-watchdog "пульс устарел на ${AGE} с, попытка $N"
if [ "$N" -le 2 ]; then
  systemctl restart mosquitto 2>/dev/null
  systemctl restart wb-rules
elif [ ! -f "$STOPPED" ]; then
  logger -t kur-watchdog "перевожу выходы в аппаратный безопасный режим: останавливаю wb-mqtt-serial"
  systemctl stop wb-mqtt-serial && touch "$STOPPED"
fi
