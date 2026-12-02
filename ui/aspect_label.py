from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QLabel, QWidget
from PyQt5.QtGui import QPixmap


class AspectLabel(QLabel):
    """QLabel gambar yang otomatis mengecil/membesar mengikuti ukuran window
    tanpa merusak rasio gambar (tidak gepeng / tidak kepotong)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._orig = QPixmap()
        self.setAlignment(Qt.AlignCenter)

    def setPixmap(self, pixmap):
        self._orig = QPixmap(pixmap)
        self._rescale()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._rescale()

    def _rescale(self):
        if self._orig.isNull():
            return
        scaled = self._orig.scaled(self.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation)
        QLabel.setPixmap(self, scaled)


class StyledContent(QWidget):
    """Wadah konten di dalam QScrollArea.

    Qt menghitung stylesheet widget di dalam QScrollArea sebelum properti
    dinamis (role / card / variant / nav) diset oleh retranslateUi(), sehingga
    selector seperti QLabel[role="title"] tidak kena. Saat pertama kali tampil,
    widget ini memaksa Qt menghitung ulang style semua anak-anaknya.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self._styled = False

    def showEvent(self, event):
        if not self._styled:
            self._styled = True
            self.repolish()
        super().showEvent(event)

    def repolish(self):
        for w in [self] + self.findChildren(QWidget):
            st = w.style()
            st.unpolish(w)
            st.polish(w)
            w.update()
        self.updateGeometry()
