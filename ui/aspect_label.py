from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QGridLayout, QLabel, QWidget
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


class ResponsiveGrid(QWidget):
    """Grid kartu kamar (roomCard1, roomCard2, ...) yang jumlah kolomnya
    menyesuaikan lebar area: lebar -> 3 kolom, sedang -> 2, sempit -> 1.
    Kartu tidak pernah terpotong di sisi kanan."""

    MIN_CARD = 290
    SPACING = 18

    def __init__(self, parent=None):
        super().__init__(parent)
        self._grid = QGridLayout(self)
        self._grid.setContentsMargins(4, 4, 4, 14)
        self._grid.setHorizontalSpacing(self.SPACING)
        self._grid.setVerticalSpacing(self.SPACING)
        self._cards = []
        self._cols = 0

    def _collect(self):
        if self._cards:
            return
        cards = [c for c in self.children()
                 if isinstance(c, QWidget) and c.objectName().startswith("roomCard")]

        def num(c):
            digits = "".join(ch for ch in c.objectName() if ch.isdigit())
            return int(digits) if digits else 0

        self._cards = sorted(cards, key=num)

    def _relayout(self, cols):
        for c in self._cards:
            self._grid.removeWidget(c)
        for i, c in enumerate(self._cards):
            self._grid.addWidget(c, i // cols, i % cols, Qt.AlignTop)
        for k in range(max(self._grid.columnCount(), cols) + 1):
            self._grid.setColumnStretch(k, 1 if k < cols else 0)
        self._cols = cols

    def _update_cols(self):
        self._collect()
        if not self._cards:
            return
        avail = self.width() - 8
        cols = max(1, min(len(self._cards), (avail + self.SPACING) // (self.MIN_CARD + self.SPACING)))
        if cols != self._cols:
            self._relayout(cols)

    def showEvent(self, event):
        self._cols = 0
        self._update_cols()
        super().showEvent(event)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._update_cols()
