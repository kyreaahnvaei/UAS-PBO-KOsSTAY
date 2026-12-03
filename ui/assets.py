"""Lokasi aset (ikon, logo, maskot) relatif terhadap folder project.

Dipakai oleh file hasil generate (ui/*.py) supaya gambar tetap muncul
di komputer mana pun, tidak bergantung pada path C:\\Users\\... lokal.
"""
import os

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ICON_DIR = os.path.join(ROOT_DIR, "icon")


def icon_path(name):
    """Path absolut ke file di folder icon/ (mis. icon_path('logo.png'))."""
    return os.path.join(ICON_DIR, name)
