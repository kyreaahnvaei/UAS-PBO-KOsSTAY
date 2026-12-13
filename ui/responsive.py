import traceback

from PyQt5.QtCore import QEvent, QLocale, QObject, Qt, QTimer
from PyQt5.QtGui import QFont, QFontMetrics
from PyQt5.QtWidgets import (QAbstractItemView, QAbstractSpinBox, QComboBox,
                             QDateEdit, QFrame, QHeaderView, QLabel, QLineEdit,
                             QListWidget, QPushButton, QSizePolicy, QSpinBox,
                             QStyle, QStyledItemDelegate, QTableWidget, QWidget)

# Frame yang tinggi minimumnya sengaja dipertahankan
_KEEP_HEIGHT_PREFIX = ("sidebar", "logoCard", "roomCard", "roomImg")

# role label -> (ukuran font awal pt, ukuran terkecil pt, bold)
_FIT_ROLES = {
    "statvalue": (22, 12, True),
    "statlabel": (10, 8, True),
    "statsub": (9, 7, False),
    "title": (22, 14, True),
    "price": (14, 10, True),
    "roomname": (12, 9, True),
}

_NAV_BOLD_CSS = (
    '\nQPushButton[nav="true"]:checked { font-weight: 800; }'
    '\nQPushButton[nav="true"]:pressed { font-weight: 800; }\n'
)


# --------------------------------------------------------------------------
# Baris terpilih -> bold, tanpa kotak putus-putus
# --------------------------------------------------------------------------
class SelectBoldDelegate(QStyledItemDelegate):
    def initStyleOption(self, option, index):
        super().initStyleOption(option, index)
        if option.state & QStyle.State_Selected:
            font = QFont(option.font)
            font.setBold(True)
            option.font = font
        option.state &= ~QStyle.State_HasFocus


# --------------------------------------------------------------------------
# Kolom tabel menyesuaikan lebar
# --------------------------------------------------------------------------
class TableFitter(QObject):
    """Lebar kolom = lebar isi; bila masih ada sisa ruang, dibagi proporsional.
    Bila ruang kurang, muncul scroll horizontal (tidak berdesakan)."""

    PAD = 20

    def __init__(self, table):
        super().__init__(table)
        self.t = table
        self._pending = False
        self._busy = False
        hdr = table.horizontalHeader()
        hdr.setStretchLastSection(False)
        hdr.setSectionResizeMode(QHeaderView.Interactive)
        hdr.setMinimumSectionSize(60)
        hdr.setDefaultAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        table.setHorizontalScrollMode(QAbstractItemView.ScrollPerPixel)
        table.viewport().installEventFilter(self)
        model = table.model()
        for sig in (model.rowsInserted, model.rowsRemoved, model.columnsInserted,
                    model.modelReset, model.layoutChanged):
            sig.connect(self.schedule)

    def eventFilter(self, obj, ev):
        if ev.type() in (QEvent.Resize, QEvent.Show):
            self.schedule()
        return False

    def schedule(self, *_):
        if not self._pending:
            self._pending = True
            QTimer.singleShot(0, self.fit)

    def fit(self):
        self._pending = False
        t = self.t
        n = t.columnCount()
        if n == 0 or self._busy:
            return
        self._busy = True
        try:
            t.resizeColumnsToContents()
            widths = [t.columnWidth(i) + self.PAD for i in range(n)]
            total = sum(widths)
            avail = t.viewport().width()
            if 0 < total < avail:
                extra = avail - total
                widths = [w + int(extra * w / total) for w in widths]
                widths[-1] += avail - sum(widths)
            for i, w in enumerate(widths):
                t.setColumnWidth(i, w)
        finally:
            self._busy = False


# --------------------------------------------------------------------------
# Teks yang mengecil otomatis bila tidak muat
# --------------------------------------------------------------------------
class LabelFitter(QObject):
    def __init__(self, label, start_pt, min_pt, bold):
        super().__init__(label)
        self.lbl = label
        self.start, self.min, self.bold = start_pt, min_pt, bold
        self._pending = False
        self._last = None
        label.installEventFilter(self)
        # setText() dari controller ikut memicu penyesuaian
        original = label.setText

        def set_text(text, _orig=original, _self=self):
            _orig(text)
            _self.schedule()

        label.setText = set_text
        self.schedule()

    def eventFilter(self, obj, ev):
        if ev.type() in (QEvent.Resize, QEvent.Show):
            self.schedule()
        return False

    def schedule(self):
        if not self._pending:
            self._pending = True
            QTimer.singleShot(0, self.fit)

    def fit(self):
        self._pending = False
        lbl = self.lbl
        text = lbl.text()
        width = lbl.contentsRect().width()
        if not text or width <= 10:
            return
        pt = float(self.start)
        font = QFont(lbl.font())
        font.setBold(self.bold)
        while pt > self.min:
            font.setPointSizeF(pt)
            if QFontMetrics(font).horizontalAdvance(text) <= width - 2:
                break
            pt -= 0.5
        pt = max(pt, float(self.min))
        if pt != self._last:
            self._last = pt
            # stylesheet milik widget sendiri menang atas stylesheet window
            lbl.setStyleSheet("font-size: %spt;" % ("%g" % pt))


# --------------------------------------------------------------------------
# Teks satu baris yang dipotong "..." sesuai lebar (tidak melebarkan kartu)
# --------------------------------------------------------------------------
class _Elider(QObject):
    def __init__(self, label):
        super().__init__(label)
        self.lbl = label
        self.full = label.text()
        self._busy = False
        label.setWordWrap(False)
        label.setSizePolicy(QSizePolicy.Ignored, label.sizePolicy().verticalPolicy())
        label.installEventFilter(self)
        original = label.setText

        def set_text(text, _orig=original, _self=self):
            _self.full = text
            _self.lbl.setToolTip(text)
            _self.render()

        label.setText = set_text
        label.setToolTip(self.full)

    def eventFilter(self, obj, ev):
        if ev.type() == QEvent.Resize:
            self.render()
        return False

    def render(self):
        if self._busy:
            return
        self._busy = True
        try:
            width = max(self.lbl.contentsRect().width(), 1)
            text = QFontMetrics(self.lbl.font()).elidedText(self.full, Qt.ElideRight, width)
            QLabel.setText(self.lbl, text)
        finally:
            self._busy = False


def make_elided(label):
    """Buat QLabel satu baris yang otomatis dipotong '...' bila tidak muat."""
    _Elider(label)


# --------------------------------------------------------------------------
# Entry point
# --------------------------------------------------------------------------
def _relax_sizes(root):
    for w in root.findChildren(QWidget):
        name = w.objectName() or ""
        if isinstance(w, QComboBox):
            w.setMinimumWidth(max(145, min(w.minimumWidth(), 180)))
            w.setSizeAdjustPolicy(QComboBox.AdjustToContents)
            if w.view() is not None:
                w.view().setMinimumWidth(max(145, w.minimumWidth()))
        elif isinstance(w, (QLineEdit, QSpinBox, QDateEdit)):
            if w.minimumWidth() > 110:
                w.setMinimumWidth(110)
            if isinstance(w, QSpinBox) and w.maximum() >= 100000:
                # input harga: pemisah ribuan, tanpa tombol panah yang menimpa border
                w.setLocale(QLocale(QLocale.Indonesian, QLocale.Indonesia))
                w.setGroupSeparatorShown(True)
                w.setButtonSymbols(QAbstractSpinBox.NoButtons)
        elif isinstance(w, QPushButton):
            if w.property("nav") is None and w.minimumWidth() > 0:
                w.setMinimumWidth(0)
        elif type(w) is QFrame and w.layout() is not None:
            if w.minimumHeight() > 0 and not name.startswith(_KEEP_HEIGHT_PREFIX):
                w.setMinimumHeight(0)


def _style_tables(root):
    for table in root.findChildren(QTableWidget):
        table.setItemDelegate(SelectBoldDelegate(table))
        table.setSelectionBehavior(QAbstractItemView.SelectRows)
        table.setSelectionMode(QAbstractItemView.SingleSelection)
        table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        table.setShowGrid(False)
        table.verticalHeader().setVisible(False)
        TableFitter(table)


def _style_lists(root):
    for lst in root.findChildren(QListWidget):
        lst.setItemDelegate(SelectBoldDelegate(lst))


# >>> PERUBAHAN: _tidy_sidebar dirapikan — tanpa rekursi, tanpa _fit_labels di dalamnya
def _tidy_sidebar(root):
    """Sembunyikan teks 'Menu setelah login' dan rapikan badge ADMIN/USER
    (tengah di bawah logo)."""
    for lbl in root.findChildren(QLabel):
        text = lbl.text().strip().lower()
        if text == "menu setelah login":
            lbl.hide()
        elif lbl.property("role") == "roleBadge":
            lbl.setAlignment(Qt.AlignCenter)
            lbl.setMinimumWidth(110)
            parent = lbl.parentWidget()
            if parent is not None and parent.layout() is not None:
                parent.layout().setAlignment(lbl, Qt.AlignHCenter)


# >>> PERUBAHAN: guard agar LabelFitter tidak terpasang ganda bila apply() dipanggil ulang
def _fit_labels(root):
    for lbl in root.findChildren(QLabel):
        role = lbl.property("role")
        if role in _FIT_ROLES and not lbl.property("_fitterInstalled"):
            lbl.setProperty("_fitterInstalled", True)
            LabelFitter(lbl, *_FIT_ROLES[role])


def apply(window):
    """Terapkan semua perbaikan ke satu halaman (QMainWindow)."""
    try:
        root = window.centralWidget() or window
        window.setStyleSheet(window.styleSheet() + _NAV_BOLD_CSS)
        _relax_sizes(root)
        _style_tables(root)
        _style_lists(root)
        _tidy_sidebar(root)   # >>> PERUBAHAN: dipanggil sekali dari sini
        _fit_labels(root)     # >>> PERUBAHAN: tetap sekali, setelah sidebar
    except Exception:  # jangan sampai perbaikan tampilan menjatuhkan aplikasi
        traceback.print_exc()