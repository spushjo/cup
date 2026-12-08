#!/bin/sh
# Полный пересчёт пакета: расчёты → модель → пересчёт формул → чертежи (SVG, PNG) → документы Word → тесты контроллера.
set -e
cd "$(dirname "$0")"
python3 calc/thermal.py > calc/out/thermal_report.txt
python3 calc/systems.py > /dev/null
python3 calc/structure.py > /dev/null
python3 calc/spec_data.py > /dev/null
python3 docs/gen_spec.py > /dev/null
python3 model/build_model.py
python3 model/recalc.py model/finmodel.xlsx 120 || echo "пересчёт не выполнен: откройте finmodel.xlsx в Excel/LibreOffice"
python3 drawings/make_drawings.py
node drawings/svg_to_png.js > /dev/null
python3 docs/build_docx.py
node controller/test/test_logic.js | tail -2
