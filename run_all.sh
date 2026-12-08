#!/bin/sh
# Полный пересчёт пакета: расчёты → модель → пересчёт формул → чертежи → тесты контроллера.
set -e
cd "$(dirname "$0")"
python3 calc/thermal.py > calc/out/thermal_report.txt
python3 calc/systems.py > /dev/null
python3 calc/structure.py > /dev/null
python3 calc/spec_data.py > /dev/null
python3 docs/gen_spec.py > /dev/null
python3 model/build_model.py
RECALC=${RECALC:-/root/.claude/skills/synced/f51db856-f8ca-4334-b752-d80447f30929_cbc80c7f-2212-418c-b7cb-10efdc9287e3/xlsx/scripts/recalc.py}
[ -f "$RECALC" ] && python3 "$RECALC" model/finmodel.xlsx 120 || echo "recalc.py не найден: откройте finmodel.xlsx в Excel/LibreOffice для пересчёта"
python3 drawings/make_drawings.py
node controller/test/test_logic.js | tail -2
