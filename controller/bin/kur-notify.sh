#!/bin/sh
# kur-notify.sh "текст" — отправка в Telegram с очередью на случай отсутствия интернета.
# Токен и chat_id: /etc/kuryatnik/telegram.env (права 600), формат:
#   TG_TOKEN=123456:ABC...
#   TG_CHAT=123456789
# Очередь: /var/lib/kuryatnik/outbox (досылается при каждом вызове и по cron раз в 5 мин: kur-notify.sh --flush)
set -u
ENV=/etc/kuryatnik/telegram.env
Q=/var/lib/kuryatnik/outbox
mkdir -p "$Q"
[ -f "$ENV" ] && . "$ENV"
if [ "${1:-}" != "--flush" ] && [ -n "${1:-}" ]; then
  printf '%s %s\n' "$(date '+%d.%m %H:%M')" "$1" > "$Q/$(date +%s%N).msg"
fi
[ -z "${TG_TOKEN:-}" ] && exit 0
for f in $(ls "$Q"/*.msg 2>/dev/null | sort); do
  if curl -s -m 15 -o /dev/null -w '%{http_code}' \
       --data-urlencode "chat_id=${TG_CHAT}" --data-urlencode "text@${f}" \
       "https://api.telegram.org/bot${TG_TOKEN}/sendMessage" | grep -q 200; then
    rm -f "$f"
  else
    break   # нет связи — остальное позже
  fi
done
# очередь не растёт бесконечно: храним последние 500 сообщений
ls -t "$Q"/*.msg 2>/dev/null | tail -n +501 | xargs -r rm -f
