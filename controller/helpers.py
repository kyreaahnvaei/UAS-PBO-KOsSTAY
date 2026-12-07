from PyQt5 import QtWidgets, QtCore
from PyQt5.QtCore import QEvent, QObject, Qt
from PyQt5.QtWidgets import QDialog, QLabel, QMessageBox, QPushButton, QTableWidgetItem, QVBoxLayout

def info(parent,msg): QMessageBox.information(parent,'KosStay',str(msg))  # Menampilkan dialog informasi kepada pengguna
def error(parent,msg): QMessageBox.critical(parent,'KosStay - Kesalahan',str(msg))  # Menampilkan dialog kesalahan kepada pengguna
def confirm(parent,msg): return QMessageBox.question(parent,'Konfirmasi',msg,QMessageBox.Yes|QMessageBox.No)==QMessageBox.Yes  # Menampilkan dialog konfirmasi ya atau tidak

MONEY_KEYS = {'harga_per_bulan', 'harga', 'total_harga', 'jumlah', 'pemasukan'}

def rupiah(value):  # Mengubah angka menjadi format rupiah Indonesia
    try: return 'Rp {:,.0f}'.format(float(value)).replace(',', '.')
    except (TypeError, ValueError): return '' if value is None else str(value)

def fill_table(table, rows, columns):  # Mengisi tabel dengan data dan format kolom
    """Isi tabel. Kolom uang (harga, total, jumlah, pemasukan) otomatis tampil 'Rp 1.200.000'.
    Lebar kolom diatur otomatis oleh ui.responsive.TableFitter."""
    table.clearContents(); table.setRowCount(0); table.setColumnCount(len(columns)); table.setHorizontalHeaderLabels([c[1] for c in columns])
    for rowdata in rows:
        r=table.rowCount(); table.insertRow(r)
        for c,(key,_) in enumerate(columns):
            val=rowdata.get(key,'')
            text=rupiah(val) if key in MONEY_KEYS and val not in (None,'') else ('' if val is None else str(val))
            item=QTableWidgetItem(text)
            item.setFlags(item.flags() & ~QtCore.Qt.ItemIsEditable)
            table.setItem(r,c,item)

def selected_id(table,col=0):  # Mengambil ID dari baris tabel terpilih
    r=table.currentRow()
    if r<0: return None
    item=table.item(r,col)
    try: return int(item.text()) if item else None
    except ValueError: return None

class _BadgePlacer(QObject):
    """Menjaga badge tetap di sisi kanan tombol saat ukuran tombol berubah."""
    def __init__(self, btn, lbl):  # Menginisialisasi penempat badge pada tombol
        super().__init__(btn); self.btn=btn; self.lbl=lbl
    def eventFilter(self, obj, ev):  # Menangkap event resize dan show tombol
        if ev.type() in (QEvent.Resize, QEvent.Show): self.place()
        return False
    def place(self):  # Menempatkan badge di kanan tengah tombol
        self.lbl.adjustSize()
        self.lbl.move(max(0, self.btn.width()-self.lbl.width()-14), (self.btn.height()-self.lbl.height())//2)
        self.lbl.raise_()

def set_badge(btn, count):  # Menampilkan lencana angka merah pada tombol
    """Tampilkan lencana angka merah di kanan tombol menu. count<=0 -> disembunyikan."""
    lbl=getattr(btn,'_badge',None)
    if lbl is None:
        lbl=QLabel(btn); lbl.setAttribute(Qt.WA_TransparentForMouseEvents, True); lbl.setAlignment(Qt.AlignCenter)
        lbl.setStyleSheet('background:#E5484D; color:#FFFFFF; border-radius:10px; font-weight:800; font-size:9pt; padding:0px 6px;')
        lbl.setFixedHeight(20); lbl.setMinimumWidth(20)
        placer=_BadgePlacer(btn,lbl); btn.installEventFilter(placer); btn._badge=lbl; btn._badge_placer=placer
    if not count or count<=0:
        lbl.hide(); return
    lbl.setText('99+' if count>99 else str(int(count))); lbl.show(); btn._badge_placer.place()

def notice(parent, title, message, icon='ℹ️', button='Mengerti'):  # Menampilkan dialog pemberitahuan bertema aplikasi
    """Dialog pemberitahuan bertema KosStay (ikon besar, judul, pesan, tombol hijau)."""
    dlg=QDialog(parent); dlg.setWindowTitle('KosStay'); dlg.setModal(True); dlg.setMinimumWidth(400)
    dlg.setWindowFlags(dlg.windowFlags() & ~Qt.WindowContextHelpButtonHint)
    dlg.setStyleSheet('QDialog{background:#FFFFFF;} QLabel{background:transparent;}'
        'QPushButton{color:#FFFFFF;font-weight:700;border:none;border-radius:12px;padding:10px 28px;'
        'background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #0B5D73,stop:1 #12A87B);}'
        'QPushButton:hover{background:#0B5D73;}')
    lay=QVBoxLayout(dlg); lay.setContentsMargins(32,28,32,26); lay.setSpacing(10)
    ic=QLabel(icon); ic.setAlignment(Qt.AlignCenter); ic.setStyleSheet('font-size:40pt;')
    tt=QLabel(title); tt.setAlignment(Qt.AlignCenter); tt.setStyleSheet('font-size:15pt;font-weight:800;color:#1B2735;')
    mm=QLabel(message); mm.setAlignment(Qt.AlignCenter); mm.setWordWrap(True); mm.setStyleSheet('font-size:10.5pt;color:#6B7B8C;')
    btn=QPushButton(button); btn.setCursor(Qt.PointingHandCursor); btn.setMinimumHeight(42); btn.setDefault(True); btn.clicked.connect(dlg.accept)
    for w in (ic,tt,mm): lay.addWidget(w)
    lay.addSpacing(12); lay.addWidget(btn)
    dlg.exec_()