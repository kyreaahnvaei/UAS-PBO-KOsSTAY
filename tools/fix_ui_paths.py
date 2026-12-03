"""Perbaiki path gambar di file ui/*.py hasil pyuic.

Qt Designer menyimpan path absolut (C:\\Users\\...) atau path yang salah
(../images/..., Downloads/...). Script ini mengganti semuanya menjadi
icon_path('<nama file>') sehingga gambar dicari di folder icon/ project.

Aman dijalankan berulang kali. Dipanggil otomatis oleh ui/generate_ui.bat.
Jalankan dari folder root project:  python tools/fix_ui_paths.py
"""
import glob
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UI_DIR = os.path.join(ROOT, "ui")
ICON_DIR = os.path.join(ROOT, "icon")
IMPORT_LINE = "from ui.assets import icon_path\n"
FALLBACK_LOGO = "logo.png"  # untuk gambar yang aslinya dari folder Downloads

# QtGui.QPixmap("....")  -> ambil isi string
PIXMAP_RE = re.compile(r'QtGui\.QPixmap\("((?:[^"\\]|\\.)*)"\)')


def _basename(raw):
    path = raw.replace("\\\\", "/").replace("\\", "/")
    return path.rsplit("/", 1)[-1]


def fix_file(path):
    with open(path, "r", encoding="utf-8", newline="") as fh:
        src = fh.read()

    def repl(match):
        name = _basename(match.group(1))
        if not os.path.isfile(os.path.join(ICON_DIR, name)):
            name = FALLBACK_LOGO
        return 'QtGui.QPixmap(icon_path("%s"))' % name

    new = PIXMAP_RE.sub(repl, src)
    if new == src:
        return False
    if IMPORT_LINE.strip() not in new:
        eol = "\r\n" if "\r\n" in new else "\n"
        marker = "from PyQt5 import QtCore, QtGui, QtWidgets"
        new = new.replace(marker, marker + eol + IMPORT_LINE.strip(), 1)
    with open(path, "w", encoding="utf-8", newline="") as fh:
        fh.write(new)
    return True


def main():
    changed = []
    for path in sorted(glob.glob(os.path.join(UI_DIR, "*.py"))):
        if os.path.basename(path) in ("assets.py", "aspect_label.py", "responsive.py", "__init__.py"):
            continue
        if fix_file(path):
            changed.append(os.path.basename(path))
    print("Path gambar diperbaiki di:", ", ".join(changed) if changed else "(tidak ada perubahan)")


if __name__ == "__main__":
    main()
