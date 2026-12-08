"""Пересчёт формул книги Excel в LibreOffice (headless) и сохранение кэшированных значений.

Запуск: python3 model/recalc.py model/finmodel.xlsx [таймаут, с]
Нужен LibreOffice (soffice в PATH). Без пересчёта книга тоже корректна:
Excel и LibreOffice пересчитают формулы при открытии.
"""
import pathlib
import shutil
import subprocess
import sys
import tempfile

MACRO = """<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE script:module PUBLIC "-//OpenOffice.org//DTD OfficeDocument 1.0//EN" "module.dtd">
<script:module xmlns:script="http://openoffice.org/2000/script" script:name="Module1" script:language="StarBasic">
Sub RecalculateAndSave()
  ThisComponent.calculateAll()
  ThisComponent.store()
  ThisComponent.close(True)
End Sub
</script:module>"""


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    book = pathlib.Path(sys.argv[1]).resolve()
    timeout = int(sys.argv[2]) if len(sys.argv) > 2 else 120
    soffice = shutil.which("soffice") or shutil.which("libreoffice")
    if not soffice:
        sys.exit("soffice не найден: откройте книгу в Excel/LibreOffice для пересчёта")
    with tempfile.TemporaryDirectory() as tmp:
        profile = pathlib.Path(tmp).as_uri()
        env = [f"-env:UserInstallation={profile}"]
        subprocess.run([soffice, "--headless", "--terminate_after_init", *env],
                       capture_output=True, timeout=timeout, check=False)
        macro_dir = pathlib.Path(tmp) / "user" / "basic" / "Standard"
        if not macro_dir.is_dir():
            sys.exit("LibreOffice не создал профиль: формулы не пересчитаны")
        (macro_dir / "Module1.xba").write_text(MACRO)
        subprocess.run([soffice, "--headless", "--norestore", *env,
                        "vnd.sun.star.script:Standard.Module1.RecalculateAndSave"
                        "?language=Basic&location=application", str(book)],
                       capture_output=True, timeout=timeout, check=True)
    print(f"пересчитано: {book.name}")


if __name__ == "__main__":
    main()
