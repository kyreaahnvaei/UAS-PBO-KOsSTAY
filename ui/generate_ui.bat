@echo off
REM Jalankan dari folder root project (UAS-PBO-KOsSTAY)
for %%f in (ui\*.ui) do (
  python -m PyQt5.uic.pyuic -x %%f -o ui\%%~nf.py
)
echo Selesai generate semua UI.
pause
