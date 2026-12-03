@echo off
REM Jalankan dari folder root project (UAS-PBO-KOsSTAY)
for %%f in (ui\*.ui) do (
  python -m PyQt5.uic.pyuic -x %%f -o ui\%%~nf.py
)
REM Perbaiki path gambar hasil generate (supaya logo/maskot tidak hilang)
python tools\fix_ui_paths.py
echo Selesai generate semua UI.
pause
