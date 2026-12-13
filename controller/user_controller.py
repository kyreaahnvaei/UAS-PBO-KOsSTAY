import calendar
from datetime import date, datetime
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QPixmap
from PyQt5.QtWidgets import (
    QMainWindow, QVBoxLayout, QHBoxLayout, QFrame, QLabel,
    QPushButton, QSpacerItem, QSizePolicy, QAbstractSpinBox
)
from ui.user_dashboard import Ui_Win_user_dashboard
from ui.user_katalog import Ui_Win_user_katalog
from ui.user_detail_kamar import Ui_Win_user_detail_kamar
from ui.user_penyewaan import Ui_Win_user_penyewaan
from ui.user_pembayaran import Ui_Win_user_pembayaran
from ui.user_notifikasi import Ui_Win_user_notifikasi
from ui.user_profil import Ui_Win_user_profil
from model.kamar_model import KamarModel
from model.user_model import UserModel
from model.penyewaan_model import PenyewaanModel
from model.pembayaran_model import PembayaranModel
from model.notifikasi_model import NotifikasiModel
from controller.helpers import (
    fill_table, info, error, confirm, rupiah, set_badge, notice
)
from controller.images import ImageCover
from ui.assets import icon_path
from ui import responsive
from ui.responsive import make_elided, LabelFitter


def _to_date(v):  # Mengubah berbagai format nilai menjadi objek date
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    return datetime.strptime(str(v)[:10], '%Y-%m-%d').date()


def _add_months(d, n):  # Menambahkan sejumlah bulan ke tanggal tertentu
    m = d.month - 1 + n
    y = d.year + m // 12
    m = m % 12 + 1
    return date(y, m, min(d.day, calendar.monthrange(y, m)[1]))


def pesan_status(status):  # Menyusun pesan teks status kamar tidak tersedia
    """Teks pop-up bila user mencoba menyewa kamar yang tidak berstatus Tersedia."""
    return {
        'Terisi': 'Maaf, kamar ini sudah terisi.',
        'Dipesan': 'Maaf, kamar ini sedang dipesan penghuni lain.',
        'Perbaikan': 'Maaf, kamar ini sedang dalam perbaikan.',
    }.get(status, 'Maaf, kamar ini sedang tidak tersedia.')


def dialog_status(parent, status):  # Menampilkan dialog bertema untuk kamar tidak tersedia
    """Dialog bertema untuk kamar yang tidak bisa disewa (Terisi / Perbaikan / Dipesan)."""
    judul, ikon = {
        'Terisi': ('Kamar Sudah Terisi', '🔒'),
        'Perbaikan': ('Kamar Sedang Diperbaiki', '🛠️'),
        'Dipesan': ('Kamar Sedang Dipesan', '⏳'),
    }.get(status, ('Kamar Tidak Tersedia', '🚫'))
    notice(
        parent,
        judul,
        pesan_status(status) + '\nSilakan pilih kamar lain yang berstatus Tersedia.',
        ikon,
    )


def _fmt(d):  # Memformat objek tanggal menjadi string dd/mm/yyyy
    return d.strftime('%d/%m/%Y')


class UserController:
    def __init__(self, router):  # Menginisialisasi controller user dengan semua model
        self.router = router
        self.kamar = KamarModel()
        self.user = UserModel()
        self.sewa = PenyewaanModel()
        self.bayar = PembayaranModel()
        self.notif = NotifikasiModel()
        self.selected_room = None

    @property
    def uid(self):  # Mengambil ID user dari sesi yang aktif
        return self.router.session['id_user']

    def _has_active_or_pending_rental(self):  # Memeriksa ada sewa aktif atau menunggu
        rows = self.sewa.list_user(self.uid)
        return any(
            r['status'] in ('Menunggu Validasi', 'Aktif', 'Menunggu Pembatalan')
            for r in rows
        )

    def page(self, key, ui_cls):  # Membuka halaman user dengan pengaturan umum
        w = QMainWindow()
        u = ui_cls()
        u.setupUi(w)
        w.setMinimumSize(960, 600)
        w.resize(1100, 680)
        responsive.apply(w)
        self.router.show_window(key, w)

        nav_targets = [
            ('btnUserDashboard', 'user_dashboard'),
            ('btnUserKatalog', 'user_katalog'),
            ('btnUserPenyewaan', 'user_penyewaan'),
            ('btnUserPembayaran', 'user_pembayaran'),
            ('btnUserNotifikasi', 'user_notifikasi'),
            ('btnUserProfil', 'user_profil'),
        ]
        for name, target in nav_targets:
            getattr(u, name).clicked.connect(
                lambda checked=False, t=target: self.router.open_page(t)
            )

        u.btnUserLogout.clicked.connect(
            lambda checked=False, win=w: (
                self.router.logout()
                if confirm(win, 'Apakah Anda yakin ingin logout?')
                else None
            )
        )

        try:
            set_badge(u.btnUserNotifikasi, self.notif.count_unread(self.uid))
        except Exception:
            pass

        return w, u

    def dashboard(self):  # Menampilkan halaman dashboard user lengkap
        w, u = self.page('user_dashboard', Ui_Win_user_dashboard)
        try:
            sess = self.router.session or {}
            if sess.get('nama'):
                u.label63.setText('Halo, %s!' % sess['nama'])

            rows = self.sewa.list_user(self.uid)
            active = [r for r in rows if r['status'] == 'Aktif']
            pending = [r for r in rows if r['status'] == 'Menunggu Validasi']
            today = date.today()

            u.label30.setText(str(len(active)))
            u.label31.setText(active[0]['nama_kamar'] if active else 'Belum ada kamar aktif')

            bill = self.bayar.next_bill(self.uid)
            if bill:
                due = _add_months(_to_date(bill['mulai']), bill['periode'] - 1)
                u.label35.setText(rupiah(bill['jumlah']))
                u.label36.setText('Jatuh tempo ' + _fmt(due))
            else:
                u.label35.setText('Rp 0')
                u.label36.setText('Tidak ada tagihan')

            notes = self.notif.list_user(self.uid)
            unread = [n for n in notes if not n['dibaca']]
            u.label40.setText(str(len(unread)))
            u.listNotifMini.clear()
            for n in notes[:4]:
                u.listNotifMini.addItem(n['judul'])

            if active:
                r = active[0]
                start = _to_date(r['tanggal_mulai'])
                dur = int(r['durasi_bulan'])
                end = _add_months(start, dur)
                elapsed = (
                    (today.year - start.year) * 12
                    + (today.month - start.month)
                    - (1 if today.day < start.day else 0)
                )
                elapsed = max(0, min(dur, elapsed))
                sisa = dur - elapsed

                u.label45.setText('%d Bulan' % sisa)
                u.label46.setText('Berakhir ' + _fmt(end))
                u.label51.setText(r['nama_kamar'] + ' • ' + r['tipe'])
                u.label52.setText(f"Mulai {_fmt(start)} | Status: {r['status']}")
                u.progSewa.setValue(int(elapsed * 100 / max(1, dur)))
                u.label53.setText(f'Masa sewa berjalan {elapsed} dari {dur} bulan')
            else:
                u.label45.setText('0 Bulan')
                u.label46.setText('Belum ada sewa aktif')
                u.progSewa.setValue(0)
                if pending:
                    r = pending[0]
                    u.label51.setText(r['nama_kamar'] + ' • ' + r['tipe'])
                    u.label52.setText('Menunggu validasi pembayaran oleh admin.')
                    u.label53.setText('Masa sewa belum dimulai')
                else:
                    u.label51.setText('Belum ada penyewaan aktif')
                    u.label52.setText('Silakan pilih kamar di katalog.')
                    u.label53.setText('Belum ada masa sewa berjalan')

            u.btnBayarTagihan.clicked.connect(lambda: self.router.open_page('user_pembayaran'))
            u.btnLihatRiwayat.clicked.connect(lambda: self.router.open_page('user_penyewaan'))
        except Exception as e:
            error(w, e)
        return w

    def _make_room_card(self, u, n):  # Membuat kartu kamar dinamis untuk katalog
        grid = u.scrollInner144
        card = QFrame(grid)
        card.setObjectName('roomCard%d' % n)
        card.setMinimumHeight(300)
        card.setProperty('card', 'white')

        lay = QVBoxLayout(card)
        lay.setContentsMargins(17, 17, 16, 18)
        lay.setSpacing(0)

        img = QFrame(card)
        img.setObjectName('roomImg%d' % n)
        img.setMinimumHeight(120)
        img.setMaximumHeight(120)
        img.setProperty('card', 'roomimg')
        lay.addWidget(img)
        lay.addSpacing(9)

        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(12)

        name = QLabel(card)
        name.setMinimumHeight(21)
        name.setProperty('role', 'roomname')

        status = QLabel(card)
        status.setMinimumSize(77, 27)
        status.setMaximumHeight(27)
        status.setAlignment(Qt.AlignCenter)
        status.setProperty('role', 'chip_green')

        row.addWidget(name, 1, Qt.AlignVCenter)
        row.addWidget(status, 0, Qt.AlignVCenter)
        lay.addLayout(row)
        lay.addSpacing(9)

        fac = QLabel(card)
        fac.setMinimumHeight(17)
        fac.setProperty('role', 'muted')
        lay.addWidget(fac)
        lay.addSpacing(8)

        price = QLabel(card)
        price.setMinimumHeight(25)
        price.setProperty('role', 'price')
        lay.addWidget(price)
        lay.addSpacing(9)

        brow = QHBoxLayout()
        brow.setContentsMargins(0, 0, 0, 0)
        brow.setSpacing(8)

        bd = QPushButton('Detail', card)
        bd.setMinimumSize(85, 41)
        bd.setMaximumHeight(41)
        bd.setCursor(Qt.PointingHandCursor)
        bd.setProperty('variant', 'ghost')

        bs = QPushButton('Sewa', card)
        bs.setMinimumSize(76, 39)
        bs.setMaximumHeight(39)
        bs.setCursor(Qt.PointingHandCursor)
        bs.setProperty('variant', 'primary')

        brow.addWidget(bd, 0, Qt.AlignVCenter)
        brow.addWidget(bs, 0, Qt.AlignVCenter)
        brow.addStretch(1)
        lay.addLayout(brow)
        lay.addStretch(1)

        setattr(u, 'roomCard%d' % n, card)
        setattr(u, 'roomImg%d' % n, img)
        return {
            'frame': card,
            'img': img,
            'name': name,
            'fac': fac,
            'price': price,
            'status': status,
            'detail': bd,
            'sewa': bs,
        }

    def katalog(self):  # Menampilkan halaman katalog kamar user
        w, u = self.page('user_katalog', Ui_Win_user_katalog)
        base = [
            (1, 'roomCard1', 'label83', 'label88', 'label85', 'btnDetail1', 'btnSewa1'),
            (2, 'roomCard2', 'label93', 'label98', 'label95', 'btnDetail2', 'btnSewa2'),
            (3, 'roomCard3', 'label103', 'label108', 'label105', 'btnDetail3', 'btnSewa3'),
            (4, 'roomCard4', 'label113', 'label118', 'label115', 'btnDetail4', 'btnSewa4'),
            (5, 'roomCard5', 'label123', 'label128', 'label125', 'btnDetail5', 'btnSewa5'),
            (6, 'roomCard6', 'label133', 'label138', 'label135', 'btnDetail6', 'btnSewa6'),
        ]
        cards = []
        for n, frame, nm, price, status, detail, sewa in base:
            cards.append({
                'frame': getattr(u, frame),
                'img': getattr(u, 'roomImg%d' % n),
                'name': getattr(u, nm),
                'fac': getattr(u, 'label%d' % (int(nm[5:]) + 4)),
                'price': getattr(u, price),
                'status': getattr(u, status),
                'detail': getattr(u, detail),
                'sewa': getattr(u, sewa),
            })

        def attach_cover(c):  # Menambahkan widget cover gambar pada kartu kamar
            frame = c['img']
            lay = frame.layout() or QVBoxLayout(frame)
            lay.setContentsMargins(0, 0, 0, 0)
            c['cover'] = ImageCover(frame, radius=14)
            lay.addWidget(c['cover'])
            make_elided(c['fac'])

        for c in cards:
            attach_cover(c)

        grid = u.scrollInner144

        def ensure_cards(total):  # Memastikan jumlah kartu kamar mencukupi
            added = False
            while len(cards) < total:
                c = self._make_room_card(u, len(cards) + 1)
                attach_cover(c)
                cards.append(c)
                added = True
            if added:
                grid._cards = []
                grid._cols = 0
                grid._update_cols()

        state = {'first': True}

        def load():  # Memuat data kamar sesuai filter yang dipilih
            try:
                if state['first']:
                    state['first'] = False
                    top = self.kamar.fetch_one("SELECT MAX(harga_per_bulan) AS m FROM kamar")
                    if top and top['m']:
                        u.spinHargaMax.setValue(
                            max(
                                u.spinHargaMax.value(),
                                int(-(-int(top['m']) // 100000) * 100000),
                            )
                        )

                rooms = self.kamar.katalog(
                    {'Semua Tipe': 'Semua'}.get(
                        u.cmbFilterTipe.currentText(),
                        u.cmbFilterTipe.currentText(),
                    ),
                    u.spinHargaMin.value(),
                    u.spinHargaMax.value(),
                )
                ensure_cards(len(rooms))

                for idx, c in enumerate(cards):
                    c['frame'].setVisible(idx < len(rooms))
                    if idx < len(rooms):
                        r = rooms[idx]
                        c['cover'].set_image(r.get('gambar'))
                        c['fac'].setText(
                            '  •  '.join(
                                x.strip()
                                for x in (r.get('fasilitas') or '-').split(',')
                                if x.strip()
                            ) or '-'
                        )
                        c['name'].setText(r['nama_kamar'] + ' • ' + r['tipe'])
                        c['price'].setText(
                            'Rp {:,.0f} / bulan'.format(r['harga_per_bulan']).replace(',', '.')
                        )
                        c['status'].setText(r['status'])
                        ok = r['status'] == 'Tersedia'
                        c['status'].setProperty('role', 'chip_green' if ok else 'chip_orange')
                        c['status'].style().unpolish(c['status'])
                        c['status'].style().polish(c['status'])

                        for key in ('detail', 'sewa'):
                            button = c[key]
                            try:
                                button.clicked.disconnect()
                            except TypeError:
                                pass

                        c['detail'].clicked.connect(
                            lambda checked=False, rid=r['id_kamar']: self.detail(rid)
                        )

                        def klik_sewa(checked=False, rid=r['id_kamar'], st=r['status']):  # Menangani klik tombol sewa kamar
                            if st != 'Tersedia':
                                dialog_status(w, st)
                            elif self._has_active_or_pending_rental():
                                notice(
                                    w,
                                    'Batas Pemesanan Kamar',
                                    'Kamu sudah memiliki pesanan atau penyewaan aktif.\n'
                                    '1 user hanya dapat memesan 1 kamar.',
                                    '⚠️',
                                )
                            else:
                                self.detail(rid)

                        c['sewa'].clicked.connect(klik_sewa)
            except Exception as e:
                error(w, e)

        u.btnFilter.clicked.connect(load)
        u.btnResetFilter.clicked.connect(
            lambda: (
                u.spinHargaMin.setValue(0),
                u.spinHargaMax.setValue(10000000),
                u.cmbFilterTipe.setCurrentIndex(0),
                load(),
            )
        )
        load()
        return w

    def detail(self, room_id):  # Menampilkan halaman detail kamar yang dipilih
        self.selected_room = room_id
        w, u = self.page('user_detail_kamar', Ui_Win_user_detail_kamar)
        try:
            r = self.kamar.detail(room_id)
            if not r:
                raise ValueError('Kamar tidak ditemukan.')

            cover = ImageCover(u.roomImgDetail, radius=14)
            cover.setMinimumHeight(230)
            cover.set_image(r.get('gambar'))
            if cover.has_image():
                lay = u.roomImgDetail.layout()
                lay.setContentsMargins(0, 0, 0, 0)
                u.label162.hide()
                lay.insertWidget(0, cover, 1)
            else:
                cover.deleteLater()

            u.label172.setText(r['nama_kamar'] + ' • ' + r['tipe'])
            u.label174.setText(r['status'])
            u.label176.setText(
                'Rp {:,.0f} / bulan'.format(r['harga_per_bulan']).replace(',', '.')
            )
            u.label170.setText(r.get('deskripsi') or '-')

            for attr in ('label164', 'label165', 'label166', 'label167'):
                if hasattr(u, attr):
                    lbl_old = getattr(u, attr)
                    lbl_old.hide()
                    lbl_old.setParent(None)
                    lbl_old.deleteLater()

            while u.ly14.count():
                item = u.ly14.takeAt(0)
                if item.widget():
                    item.widget().hide()
                    item.widget().setParent(None)
                    item.widget().deleteLater()

            raw_fac = r.get('fasilitas') or ''
            seen_fac = set()
            fac_items = []
            for part in raw_fac.split(','):
                clean = ' '.join(part.strip().split())
                key = clean.lower()
                if clean and key not in seen_fac:
                    seen_fac.add(key)
                    fac_items.append(clean)

            if not fac_items:
                fac_items = ['-']

            for idx, fac_text in enumerate(fac_items):
                if idx > 0:
                    u.ly14.addSpacing(8)
                chip = QLabel(fac_text, u.cardDetailKiri)
                chip.setMinimumHeight(29)
                chip.setMaximumHeight(29)
                chip.setAlignment(Qt.AlignCenter)
                chip.setProperty('role', 'chip_mint')
                chip.style().unpolish(chip)
                chip.style().polish(chip)
                u.ly14.addWidget(chip, 0, Qt.AlignVCenter)

            u.ly14.addStretch(1)

            for f in u.lblTotalHarga.findChildren(LabelFitter):
                f.start = 20
                f.min = 20
                f._last = None
                f.schedule()

            u.cardTotalHarga.setFixedHeight(88)
            u.spinDurasi.setButtonSymbols(QAbstractSpinBox.NoButtons)
            u.spinDurasi.setKeyboardTracking(False)

            def total():  # Menghitung total harga sesuai durasi sewa
                u.lblTotalHarga.setText(
                    'Rp {:,.0f}'.format(int(r['harga_per_bulan']) * u.spinDurasi.value()).replace(',', '.')
                )

            u.spinDurasi.valueChanged.connect(total)
            total()

            u.btnKembali.clicked.connect(lambda: self.router.open_page('user_katalog'))

            def rent():  # Memproses pembuatan penyewaan kamar baru
                if r['status'] != 'Tersedia':
                    dialog_status(w, r['status'])
                    return
                if self._has_active_or_pending_rental():
                    notice(
                        w,
                        'Batas Pemesanan Kamar',
                        'Kamu sudah memiliki pesanan atau penyewaan aktif.\n'
                        '1 user hanya dapat memesan 1 kamar.',
                        '⚠️',
                    )
                    return
                if confirm(w, 'Buat penyewaan dan lanjutkan ke pembayaran'):
                    try:
                        rid, amount = self.sewa.create(
                            self.uid,
                            room_id,
                            u.dateMulai.date().toString('yyyy-MM-dd'),
                            u.spinDurasi.value(),
                        )
                        info(
                            w,
                            f'Penyewaan dibuat. Total: Rp {amount:,.0f}. Silakan lakukan pembayaran.',
                        )
                        self.router.open_page('user_pembayaran')
                    except Exception as e:
                        error(w, e)

            u.btnSewaSekarang.clicked.connect(rent)
        except Exception as e:
            error(w, e)
        return w

    def penyewaan(self):  # Menampilkan halaman riwayat penyewaan user
            w, u = self.page('user_penyewaan', Ui_Win_user_penyewaan)
            try:
                action_row = QHBoxLayout()
                lbl_hint = QLabel(
                    "Pilih penyewaan berstatus 'Menunggu Validasi' atau 'Aktif' untuk mengajukan pembatalan.",
                    u.contentMain,
                )
                lbl_hint.setProperty("role", "muted")

                btn_batal = QPushButton("✖  Batalkan Penyewaan", u.contentMain)
                btn_batal.setProperty("variant", "danger")
                btn_batal.setCursor(Qt.PointingHandCursor)
                btn_batal.setEnabled(False)

                action_row.addWidget(lbl_hint, 1)
                action_row.addWidget(btn_batal, 0)
                u.contentLayout.addSpacing(14)
                u.contentLayout.addLayout(action_row)

                rows = []

                def load():  # Memuat ulang data penyewaan ke tabel
                    nonlocal rows
                    rows = self.sewa.list_user(self.uid) or []
                    display_rows = []
                    for r in rows:
                        item = dict(r)
                        durasi = int(item.get('durasi_bulan') or 0)
                        lunas = int(item.get('bulan_lunas') or 0)
                        lunas_tampil = min(lunas, durasi) if durasi > 0 else lunas
                        item['durasi_progres'] = f"{lunas_tampil}/{durasi}"
                        display_rows.append(item)

                    fill_table(
                        u.tblPenyewaan,
                        display_rows,
                        [
                            ('id_penyewaan', 'ID'),
                            ('nama_kamar', 'Kamar'),
                            ('tipe', 'Tipe'),
                            ('tanggal_mulai', 'Mulai'),
                            ('durasi_progres', 'Durasi (bulan)'),
                            ('total_harga', 'Total'),
                            ('status', 'Status'),
                        ],
                    )
                    u.label214.setText(str(len([r for r in rows if r['status'] == 'Selesai'])))
                    u.label206.setText(str(len(rows)))
                    u.label210.setText(str(len([r for r in rows if r['status'] == 'Aktif'])))
                    update_cancel_button()

                def update_cancel_button():  # Memperbarui status aktif tombol pembatalan
                    r_idx = u.tblPenyewaan.currentRow()
                    if 0 <= r_idx < len(rows):
                        st = rows[r_idx]['status']
                        btn_batal.setEnabled(st in ('Menunggu Validasi', 'Aktif'))
                    else:
                        btn_batal.setEnabled(False)

                def batalkan():  # Mengajukan pembatalan penyewaan terpilih
                    r_idx = u.tblPenyewaan.currentRow()
                    if r_idx < 0 or r_idx >= len(rows):
                        info(w, 'Pilih penyewaan terlebih dahulu.')
                        return
                    selected = rows[r_idx]
                    if selected['status'] not in ('Menunggu Validasi', 'Aktif'):
                        info(
                            w,
                            'Hanya penyewaan berstatus Menunggu Validasi atau Aktif yang bisa dibatalkan.',
                        )
                        return
                    if confirm(
                        w,
                        f"Ajukan pembatalan penyewaan untuk {selected['nama_kamar']}?\n"
                        "Pembatalan akan menunggu validasi dari admin.",
                    ):
                        try:
                            self.sewa.request_cancel(self.uid, selected['id_penyewaan'])
                            info(
                                w,
                                'Pengajuan pembatalan berhasil dikirim dan sedang menunggu validasi admin.',
                            )
                            load()
                        except Exception as e:
                            error(w, e)

                u.tblPenyewaan.itemSelectionChanged.connect(update_cancel_button)
                btn_batal.clicked.connect(batalkan)
                load()
            except Exception as e:
                error(w, e)
            return w

    def pembayaran(self):  # Menampilkan halaman pembayaran tagihan user
        w, u = self.page('user_pembayaran', Ui_Win_user_pembayaran)
        try:
            u.label238.hide()
            u.spinPeriode.hide()
            rents = []
            for r in self.bayar.unpaid_rentals(self.uid):
                per = self.bayar.next_period(r['id_penyewaan'])
                if per:
                    r['periode'] = per
                    rents.append(r)

            u.cmbPilihSewa.clear()
            for r in rents:
                u.cmbPilihSewa.addItem(
                    f"{r['nama_kamar']} (#{r['id_penyewaan']}) - bulan ke-{r['periode']}",
                    r['id_penyewaan'],
                )

            def amount():  # Menghitung jumlah tagihan yang harus dibayar
                r = next(
                    (x for x in rents if x['id_penyewaan'] == u.cmbPilihSewa.currentData()),
                    None,
                )
                monthly = (r['total_harga'] / max(1, r['durasi_bulan'])) if r else 0
                u.lblJumlahBayar.setText('Rp {:,.0f}'.format(monthly).replace(',', '.'))

            u.cmbPilihSewa.currentIndexChanged.connect(amount)
            rows = self.bayar.list_user(self.uid)
            fill_table(
                u.tblRiwayatBayar,
                rows,
                [
                    ('id_pembayaran', 'ID'),
                    ('nama_kamar', 'Kamar'),
                    ('periode_bulan', 'Periode'),
                    ('tanggal_bayar', 'Tanggal'),
                    ('jumlah', 'Jumlah'),
                    ('metode', 'Metode'),
                    ('status', 'Status'),
                ],
            )

            u.tblRiwayatBayar.setMinimumHeight(min(480, max(320, 46 + 46 * len(rows))))

            u.cardBayar.layout().setContentsMargins(22, 14, 22, 14)
            u.cmbPilihSewa.setMinimumHeight(38)
            u.cmbPilihSewa.setMaximumHeight(38)
            u.cmbMetode.setMinimumHeight(42)
            u.cmbMetode.setMaximumHeight(42)
            u.cardJumlah.setFixedHeight(66)
            u.cardJumlah.layout().setContentsMargins(16, 8, 16, 8)
            u.lblJumlahBayar.setMinimumHeight(0)
            u.btnBayar.setFixedHeight(42)

            # Pastikan opsi E-Wallet tidak ada, hanya Transfer Bank dan Tunai
            idx_ewallet = u.cmbMetode.findText('E-Wallet', Qt.MatchContains)
            if idx_ewallet >= 0:
                u.cmbMetode.removeItem(idx_ewallet)

            lblRekening = QLabel(
                'No. Rekening: BCA 1234567890 a.n. KOsSTAY',
                u.cardBayar,
            )
            lblRekening.setProperty('role', 'muted')
            lblRekening.setWordWrap(True)
            lblRekening.setVisible(False)

            ly_bayar = u.cardBayar.layout()
            idx_ly21 = ly_bayar.indexOf(u.ly21)
            if idx_ly21 >= 0:
                ly_bayar.insertWidget(idx_ly21 + 1, lblRekening)
            else:
                ly_bayar.addWidget(lblRekening)

            def toggle_rekening(teks):
                lblRekening.setVisible('transfer bank' in teks.lower())

            u.cmbMetode.currentTextChanged.connect(toggle_rekening)
            toggle_rekening(u.cmbMetode.currentText())

            for f in u.lblJumlahBayar.findChildren(LabelFitter):
                f.start = 16
                f.min = 11
                f._last = None
                f.schedule()

            amount()

            def pay():  # Memproses pembayaran simulasi tagihan user
                try:
                    rid = u.cmbPilihSewa.currentData()
                    if rid is None:
                        raise ValueError('Belum ada tagihan yang harus dibayar.')
                    per = self.bayar.next_period(rid)
                    if per is None:
                        raise ValueError('Semua periode penyewaan ini sudah dibayar.')
                    self.bayar.pay(self.uid, rid, per, u.cmbMetode.currentText())
                    info(
                        w,
                        'Pembayaran berhasil dicatat dan menunggu validasi admin.',
                    )
                    self.router.open_page('user_pembayaran')
                except Exception as e:
                    error(w, e)

            u.btnBayar.clicked.connect(pay)
        except Exception as e:
            error(w, e)
        return w
        
    def notifikasi(self):  # Menampilkan halaman notifikasi milik user
        w, u = self.page('user_notifikasi', Ui_Win_user_notifikasi)
        try:
            rows = self.notif.list_user(self.uid)
            u.listNotifUser.clear()
            for n in rows:
                u.listNotifUser.addItem(
                    ('● ' if not n['dibaca'] else '○ ') + n['judul'] + ' — ' + n['pesan']
                )
            u.btnTandaiBaca.clicked.connect(
                lambda: (
                    self.notif.mark_read(self.uid),
                    self.router.open_page('user_notifikasi'),
                )
            )
        except Exception as e:
            error(w, e)
        return w

    def profil(self):  # Menampilkan halaman profil dan pengaturannya
        w, u = self.page('user_profil', Ui_Win_user_profil)
        try:
            p = self.user.get_profile(self.uid)
            aktif = next(
                (x for x in self.sewa.list_user(self.uid) if x['status'] == 'Aktif'),
                None,
            )
            u.label288.setText(p['nama'])
            u.label289.setText('@' + p['username'])
            u.label291.setText(aktif['nama_kamar'] if aktif else 'Belum menyewa')

            u.label285.setScaledContents(False)
            u.label285.setFixedSize(140, 140)
            u.label285.setAlignment(Qt.AlignCenter)
            u.label285.setPixmap(
                QPixmap(icon_path('ic_profil.png')).scaled(
                    120, 120, Qt.KeepAspectRatio, Qt.SmoothTransformation
                )
            )

            lay = u.cardAvatar.layout()
            lay.setContentsMargins(24, 24, 24, 24)
            lay.setAlignment(u.label285, Qt.AlignHCenter)
            lay.insertStretch(0, 1)
            u.label291.setMinimumWidth(150)

            u.txtProfNama.setText(p['nama'])
            u.txtProfUser.setText(p['username'])
            u.txtProfHp.setText(p.get('no_telepon') or '')
            u.btnProfBatal.clicked.connect(lambda: self.router.open_page('user_dashboard'))

            def save():  # Menyimpan perubahan data profil user
                try:
                    self.user.update_profile(
                        self.uid,
                        u.txtProfNama.text().strip(),
                        u.txtProfUser.text().strip(),
                        u.txtProfHp.text().strip(),
                        u.txtProfPass.text(),
                    )
                    info(w, 'Profil berhasil diperbarui.')
                    self.router.open_page('user_profil')
                except Exception as e:
                    error(w, e)

            u.btnProfSimpan.clicked.connect(save)
        except Exception as e:
            error(w, e)
        return w