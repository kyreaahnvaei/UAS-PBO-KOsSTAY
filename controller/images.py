import os, shutil, time, uuid
from PyQt5.QtCore import Qt, QRectF
from PyQt5.QtGui import QColor, QFont, QPainter, QPainterPath, QPixmap
from PyQt5.QtWidgets import QSizePolicy, QWidget

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UPLOAD_DIR = os.path.join(ROOT_DIR, "uploads", "kamar")
ALLOWED_EXT = (".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif")
FILE_FILTER = "Gambar (*.png *.jpg *.jpeg *.webp *.bmp *.gif)"
MAX_BYTES = 5 * 1024 * 1024


def abs_path(rel):  # Mengubah path relatif menjadi path absolut file
    if not rel:
        return None
    full = os.path.join(ROOT_DIR, rel.replace("/", os.sep))
    return full if os.path.isfile(full) else None


def validate_image(path):  # Memvalidasi file gambar sebelum diproses lebih lanjut
    if not path or not os.path.isfile(path):
        raise ValueError("File gambar tidak ditemukan.")
    if os.path.splitext(path)[1].lower() not in ALLOWED_EXT:
        raise ValueError("Format tidak didukung. Gunakan PNG, JPG, WEBP, BMP, atau GIF.")
    if os.path.getsize(path) > MAX_BYTES:
        raise ValueError("Ukuran gambar maksimal 5 MB.")
    if QPixmap(path).isNull():
        raise ValueError("File tidak bisa dibaca sebagai gambar.")


def save_room_image(src_path):  # Menyimpan gambar kamar ke folder upload
    validate_image(src_path)
    os.makedirs(UPLOAD_DIR, exist_ok=True)
    ext = os.path.splitext(src_path)[1].lower()
    name = "kamar_%d_%s%s" % (int(time.time()), uuid.uuid4().hex[:6], ext)
    shutil.copyfile(src_path, os.path.join(UPLOAD_DIR, name))
    return "uploads/kamar/" + name


def delete_room_image(rel):  # Menghapus file gambar kamar dengan aman
    full = abs_path(rel)
    if not full:
        return
    try:
        if os.path.commonpath([os.path.abspath(full), UPLOAD_DIR]) == UPLOAD_DIR:
            os.remove(full)
    except (OSError, ValueError):
        pass


class ImageCover(QWidget):
    """Gambar memenuhi kotak (crop tengah), sudut membulat."""
    def __init__(self, parent=None, radius=14, placeholder="🛏️"):  # Menginisialisasi widget gambar dengan placeholder
        super().__init__(parent)
        self._pix = QPixmap()
        self._radius = radius
        self._placeholder = placeholder
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

    def set_image(self, rel_or_abs):  # Mengatur gambar dari path relatif absolut
        path = None
        if rel_or_abs:
            path = rel_or_abs if os.path.isabs(rel_or_abs) and os.path.isfile(rel_or_abs) else abs_path(rel_or_abs)
        self._pix = QPixmap(path) if path else QPixmap()
        self.update()

    def has_image(self):  # Memeriksa apakah widget memiliki gambar valid
        return not self._pix.isNull()

    def paintEvent(self, event):  # Menggambar gambar dengan crop tengah membulat
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        rect = QRectF(self.rect())
        clip = QPainterPath()
        clip.addRoundedRect(rect, self._radius, self._radius)
        p.setClipPath(clip)
        if self._pix.isNull():
            p.setPen(QColor("#0B5D73"))
            f = QFont(self.font())
            f.setPointSize(max(14, min(34, int(rect.height() / 4))))
            p.setFont(f)
            p.setOpacity(0.55)
            p.drawText(rect, Qt.AlignCenter, self._placeholder)
            return
        dpr = self.devicePixelRatioF()
        scaled = self._pix.scaled(self.size() * dpr, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
        scaled.setDevicePixelRatio(dpr)
        sw, sh = scaled.width() / dpr, scaled.height() / dpr
        p.drawPixmap(int((rect.width() - sw) / 2), int((rect.height() - sh) / 2), scaled)