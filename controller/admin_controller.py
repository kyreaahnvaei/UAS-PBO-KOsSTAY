import os
from PyQt5.QtCore import Qt, QDate, QRegExp
from PyQt5.QtGui import QPixmap, QRegExpValidator
from PyQt5.QtWidgets import (
    QMainWindow, QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QComboBox, QSpinBox, QTextEdit, QDialogButtonBox, QFileDialog,
    QPushButton, QTableWidget, QTableWidgetItem, QSizePolicy, QWidget
)
from ui.admin_dashboard import Ui_Win_admin_dashboard
from ui.admin_kamar import Ui_Win_admin_kamar
from ui.admin_form_kamar import Ui_Win_admin_form_kamar
from ui.admin_user import Ui_Win_admin_user
from ui.admin_form_user import Ui_Win_admin_form_user
from ui.admin_validasi import Ui_Win_admin_validasi
from ui.admin_laporan import Ui_Win_admin_laporan
from ui.admin_notifikasi import Ui_Win_admin_notifikasi
from model.admin_model import AdminModel
from controller.helpers import fill_table, selected_id, info, error, confirm, set_badge
from controller.images import ImageCover, FILE_FILTER, validate_image, save_room_image, delete_room_image
from ui.assets import icon_path
from ui import responsive


def _resolve_asset_path(filename):  # Mencari path aset gambar yang tersedia
    p = icon_path(filename)
    if p and os.path.exists(p):
        return p
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    for candidate in (
        os.path.join(base_dir, 'images', filename),
        os.path.join(base_dir, 'icon', filename),
        os.path.join(base_dir, 'ui', 'images', filename),
    ):
        if os.path.exists(candidate):
            return candidate
    return None


class AdminController:
    def __init__(self, router):  # Inisialisasi controller dengan router navigasi
        self.router = router
        self.model = AdminModel()

    def _pending_cancel_count(self):  # Menghitung jumlah pengajuan pembatalan menunggu
        try:
            row = self.model.fetch_one(
                "SELECT COUNT(*) AS n FROM penyewaan WHERE status = 'Menunggu Pembatalan'"
            )
            return int((row or {}).get('n') or 0)
        except Exception:
            return 0

    def page(self, key, ui_cls):  # Membuka halaman admin dengan pengaturan umum
        w = QMainWindow()
        ui = ui_cls()
        ui.setupUi(w)
        responsive.apply(w)
        self.router.show_window(key, w)

        nav_targets = [
            ('btnAdminDashboard', 'admin_dashboard'),
            ('btnAdminKamar', 'admin_kamar'),
            ('btnAdminUser', 'admin_user'),
            ('btnAdminValidasi', 'admin_validasi'),
            ('btnAdminLaporan', 'admin_laporan'),
            ('btnAdminNotif', 'admin_notifikasi'),
        ]
        for name, target in nav_targets:
            getattr(ui, name).clicked.connect(
                lambda checked=False, t=target: self.router.open_page(t)
            )

        ui.btnAdminLogout.clicked.connect(
            lambda checked=False, win=w: (
                self.router.logout()
                if confirm(win, 'Apakah Anda yakin ingin logout?')
                else None
            )
        )

        try:
            pending_pay = int(self.model.get_payment_stats()['pending'] or 0)
            pending_cancel = self._pending_cancel_count()
            set_badge(ui.btnAdminValidasi, pending_pay + pending_cancel)
        except Exception:
            pass

        return w, ui

    def dashboard(self):  # Menampilkan halaman dashboard admin lengkap
        w, u = self.page('admin_dashboard', Ui_Win_admin_dashboard)

        try:
            for attr, fname in (('label364', 'logo.png'), ('label361', 'mascot_5.png')):
                if hasattr(u, attr):
                    lbl_img = getattr(u, attr)
                    img_file = _resolve_asset_path(fname)
                    if img_file:
                        pm = QPixmap(img_file)
                        if not pm.isNull():
                            lbl_img.setPixmap(
                                pm.scaled(
                                    lbl_img.size(),
                                    Qt.KeepAspectRatio,
                                    Qt.SmoothTransformation,
                                )
                            )

            s = self.model.dashboard_stats()

            if hasattr(u, 'frame338'):
                u.frame338.hide()

            # Statistik kamar
            u.label330.setText(str(s['total_kamar']))
            u.label331.setText(f"{s['tersedia']} kamar tersedia")

            # Statistik pembayaran
            u.label340.setText(str(s['pending']))
            u.label341.setText(f"Lunas: {s['lunas']} | Ditolak: {s['ditolak']}")

            # Statistik pemasukan
            u.label345.setText('Rp {:,.0f}'.format(s['pemasukan']).replace(',', '.'))
            u.label346.setText("Berdasarkan pembayaran lunas bulan ini")

            # Aktivitas terbaru: perlu divalidasi, sudah divalidasi (Lunas), atau ditolak
            activity_rows = self.model.fetch_all("""
                SELECT p.id_pembayaran, p.tanggal_bayar, p.divalidasi_pada,
                       p.jumlah, p.status, u.nama, k.nama_kamar
                FROM pembayaran p
                JOIN penyewaan s ON p.id_penyewaan = s.id_penyewaan
                JOIN users u ON s.id_user = u.id_user
                JOIN kamar k ON s.id_kamar = k.id_kamar
                WHERE p.status IN ('Menunggu Validasi', 'Lunas', 'Ditolak')
                ORDER BY COALESCE(p.divalidasi_pada, p.tanggal_bayar) DESC, p.id_pembayaran DESC
                LIMIT 15
            """)

            status_map = {
                'Menunggu Validasi': 'Perlu Divalidasi',
                'Lunas': 'Sudah Divalidasi',
                'Ditolak': 'Ditolak',
            }

            u.listAdminRecent.clear()
            if activity_rows:
                for r in activity_rows:
                    nominal = 'Rp {:,.0f}'.format(r['jumlah']).replace(',', '.')
                    ket = status_map.get(r['status'], r['status'])
                    u.listAdminRecent.addItem(
                        f"[{ket}] {r['nama']} - {r['nama_kamar']} - {nominal}"
                    )
            else:
                u.listAdminRecent.addItem("Belum ada aktivitas pembayaran")

            # Tabel pembayaran menunggu (tetap hanya pembayaran yang menunggu validasi)
            rows = self.model.list_pending_payments()[:5]
            u.tblPending.clearContents()
            u.tblPending.setRowCount(0)
            u.tblPending.setColumnCount(3)
            u.tblPending.setHorizontalHeaderLabels(['ID Pembayaran', 'Penyewa', 'Jumlah'])

            for r in rows:
                n = u.tblPending.rowCount()
                u.tblPending.insertRow(n)
                values = [
                    r['id_pembayaran'],
                    r['nama'],
                    'Rp {:,.0f}'.format(r['jumlah']).replace(',', '.'),
                ]
                for c, value in enumerate(values):
                    u.tblPending.setItem(n, c, QTableWidgetItem(str(value)))

            u.btnBukaValidasi.clicked.connect(
                lambda: self.router.open_page('admin_validasi')
            )

        except Exception as e:
            error(w, e)

        return w

    def attach_image_picker(self, fw, fu, room):  # Menambahkan pemilih gambar pada form kamar
        card = fu.cardFormKamar
        lay = card.layout()

        left_box = QWidget(card)
        left_lay = QVBoxLayout(left_box)
        left_lay.setContentsMargins(0, 0, 0, 0)
        left_lay.setSpacing(6)

        lbl = QLabel('Foto Kamar', left_box)
        lbl.setProperty('role', 'fieldlabel')

        preview = ImageCover(left_box, radius=12)
        preview.setMinimumSize(280, 165)
        preview.setMaximumSize(360, 200)
        preview.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

        hint = QLabel('PNG / JPG / WEBP, maks. 5 MB (16:9).', left_box)
        hint.setProperty('role', 'muted')

        btn_pilih = QPushButton('🖼  Pilih Gambar...', left_box)
        btn_pilih.setProperty('variant', 'ghost')

        btn_hapus = QPushButton('Hapus Gambar', left_box)
        btn_hapus.setProperty('variant', 'danger')

        for b in (btn_pilih, btn_hapus):
            b.setCursor(Qt.PointingHandCursor)
            b.setMinimumHeight(36)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)
        btn_row.addWidget(btn_pilih)
        btn_row.addWidget(btn_hapus)
        btn_row.addStretch(1)

        left_lay.addWidget(lbl)
        left_lay.addWidget(preview)
        left_lay.addWidget(hint)
        left_lay.addLayout(btn_row)

        right_box = QWidget(card)
        right_lay = QVBoxLayout(right_box)
        right_lay.setContentsMargins(0, 0, 0, 0)
        right_lay.setSpacing(6)

        lbl_desc = fu.label402
        txt_desc = fu.txtDeskripsi
        lbl_desc.setParent(right_box)
        txt_desc.setParent(right_box)
        txt_desc.setMinimumHeight(215)
        txt_desc.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

        right_lay.addWidget(lbl_desc)
        right_lay.addWidget(txt_desc, 1)

        split_row = QHBoxLayout()
        split_row.setSpacing(18)
        split_row.addWidget(left_box, 0)
        split_row.addWidget(right_box, 1)

        idx_desc = lay.indexOf(fu.label402)
        if idx_desc < 0:
            idx_desc = lay.count()
        lay.insertLayout(idx_desc, split_row)

        for w in (left_box, right_box, lbl, preview, hint, btn_pilih, btn_hapus, lbl_desc, txt_desc):
            w.show()

        current = (room or {}).get('gambar')
        state = {'src': None, 'remove': False}
        preview.set_image(current)

        def pilih():  # Membuka dialog untuk memilih gambar kamar
            path, _ = QFileDialog.getOpenFileName(fw, 'Pilih Gambar Kamar', '', FILE_FILTER)
            if not path:
                return
            try:
                validate_image(path)
            except Exception as e:
                error(fw, e)
                return
            state['src'] = path
            state['remove'] = False
            preview.set_image(path)

        def hapus():  # Menghapus gambar kamar dari preview
            state['src'] = None
            state['remove'] = True
            preview.set_image(None)

        btn_pilih.clicked.connect(pilih)
        btn_hapus.clicked.connect(hapus)

        def commit():  # Menyimpan perubahan gambar kamar
            gambar = None if state['remove'] else current
            if state['src']:
                gambar = save_room_image(state['src'])
            baru = gambar if state['src'] else None

            def selesai(ok):  # Membersihkan file gambar lama atau gagal
                if ok and current and current != gambar:
                    delete_room_image(current)
                if not ok and baru:
                    delete_room_image(baru)

            return gambar, selesai

        return commit

    def kamar(self):  # Mengelola halaman daftar kamar admin
        w, u = self.page('admin_kamar', Ui_Win_admin_kamar)

        def load():  # Memuat ulang data kamar ke tabel
            fill_table(
                u.tblKamar,
                self.model.list_rooms(u.txtCariKamar.text()),
                [
                    ('id_kamar', 'ID'),
                    ('nama_kamar', 'Nama Kamar'),
                    ('tipe', 'Tipe'),
                    ('harga_per_bulan', 'Harga/Bulan'),
                    ('status', 'Status'),
                ],
            )

        def form(room=None):  # Membuka form tambah atau edit kamar
            fw, fu = self.page('admin_form_kamar', Ui_Win_admin_form_kamar)
            if room:
                fu.txtNamaKamar.setText(room['nama_kamar'])
                fu.cmbTipeKamar.setCurrentText(room['tipe'])
                fu.cmbStatusKamar.setCurrentText(
                    {'Terisi': 'Disewa', 'Dipesan': 'Disewa'}.get(room['status'], room['status'])
                )
                fu.spinHarga.setValue(int(room['harga_per_bulan']))
                fu.txtFasilitas.setText(room.get('fasilitas') or '')
                fu.txtDeskripsi.setPlainText(room.get('deskripsi') or '')

            fu.btnBatal.clicked.connect(lambda: self.router.open_page('admin_kamar'))
            commit_gambar = self.attach_image_picker(fw, fu, room)

            def save():  # Menyimpan data kamar yang telah diisi
                selesai = None
                try:
                    d = {
                        'nama_kamar': fu.txtNamaKamar.text().strip(),
                        'tipe': fu.cmbTipeKamar.currentText(),
                        'status': {'Disewa': 'Terisi'}.get(
                            fu.cmbStatusKamar.currentText(),
                            fu.cmbStatusKamar.currentText(),
                        ),
                        'harga': fu.spinHarga.value(),
                        'fasilitas': fu.txtFasilitas.text(),
                        'deskripsi': fu.txtDeskripsi.toPlainText(),
                    }
                    if not d['nama_kamar']:
                        raise ValueError('Nama kamar wajib diisi.')
                    d['gambar'], selesai = commit_gambar()
                    self.model.save_room(d, room['id_kamar'] if room else None)
                    selesai(True)
                    info(fw, 'Data kamar berhasil disimpan.')
                    self.router.open_page('admin_kamar')
                except Exception as e:
                    if selesai:
                        selesai(False)
                    error(fw, e)

            fu.btnSimpan.clicked.connect(save)

        if hasattr(u, 'btnCariKamar'):
            u.btnCariKamar.clicked.connect(load)
        else:
            u.txtCariKamar.textChanged.connect(lambda _: load())

        u.txtCariKamar.textChanged.connect(lambda _: load())
        u.btnTambahKamar.clicked.connect(lambda: form())

        def edit():  # Membuka form edit untuk kamar terpilih
            rid = selected_id(u.tblKamar)
            room = (
                self.model.fetch_one('SELECT * FROM kamar WHERE id_kamar=%s', (rid,))
                if rid else None
            )
            if room:
                form(room)
            else:
                info(w, 'Pilih kamar terlebih dahulu.')

        def delete():  # Menghapus kamar yang dipilih pengguna
            rid = selected_id(u.tblKamar)
            if rid and confirm(w, 'Hapus kamar yang dipilih?'):
                try:
                    lama = self.model.fetch_one('SELECT gambar FROM kamar WHERE id_kamar=%s', (rid,))
                    self.model.delete_room(rid)
                    if self.model.fetch_one('SELECT 1 AS ada FROM kamar WHERE id_kamar=%s', (rid,)):
                        info(w, 'Hanya kamar berstatus Tersedia yang bisa dihapus.')
                    elif lama:
                        delete_room_image(lama.get('gambar'))
                    load()
                except Exception as e:
                    error(w, e)

        u.btnEditKamar.clicked.connect(edit)
        u.btnHapusKamar.clicked.connect(delete)
        u.btnLihatKamar.clicked.connect(edit)
        load()
        return w

    def users(self):  # Mengelola halaman daftar user admin
        w, u = self.page('admin_user', Ui_Win_admin_user)

        def load():  # Memuat ulang data user ke tabel
            fill_table(
                u.tblUser,
                self.model.list_users(u.txtCariUser.text()),
                [
                    ('id_user', 'ID'),
                    ('nama', 'Nama'),
                    ('username', 'Username'),
                    ('no_telepon', 'Telepon'),
                    ('role', 'Role'),
                    ('aktif', 'Aktif'),
                ],
            )

        def form(row=None):  # Membuka form tambah atau edit user
            fw, fu = self.page('admin_form_user', Ui_Win_admin_form_user)
            fu.txtTeleponUser.setValidator(QRegExpValidator(QRegExp(r'[0-9]*'), fu.txtTeleponUser))

            if row:
                fu.txtNamaUser.setText(row['nama'])
                fu.txtUsernameUser.setText(row['username'])
                fu.txtTeleponUser.setText(row.get('no_telepon') or '')

            fu.btnBatal.clicked.connect(lambda: self.router.open_page('admin_user'))

            def save():  # Menyimpan data user yang telah diisi
                try:
                    no_telp = fu.txtTeleponUser.text().strip()
                    if no_telp and not no_telp.isdigit():
                        raise ValueError('No. Telepon hanya boleh berisi angka.')

                    role_val = (row.get('role') if row else 'user') or 'user'
                    d = {
                        'nama': fu.txtNamaUser.text().strip(),
                        'username': fu.txtUsernameUser.text().strip(),
                        'no_telepon': no_telp,
                        'role': str(role_val).lower(),
                        'password': fu.txtPasswordUser.text(),
                    }
                    if not d['nama'] or not d['username']:
                        raise ValueError('Nama dan username wajib diisi.')
                    self.model.save_user(d, row['id_user'] if row else None)
                    info(fw, 'Data user berhasil disimpan.')
                    self.router.open_page('admin_user')
                except Exception as e:
                    error(fw, e)

            fu.btnSimpan.clicked.connect(save)

        def edit():  # Membuka form edit untuk user terpilih
            rid = selected_id(u.tblUser)
            row = (
                self.model.fetch_one('SELECT * FROM users WHERE id_user=%s', (rid,))
                if rid else None
            )
            if row:
                form(row)
            else:
                info(w, 'Pilih user terlebih dahulu.')

        def delete():  # Menghapus atau menonaktifkan user terpilih
            rid = selected_id(u.tblUser)
            if not rid:
                info(w, 'Pilih user terlebih dahulu.')
                return
            if confirm(w, 'Hapus user yang dipilih?'):
                try:
                    hasil = self.model.delete_user(rid)
                    info(
                        w,
                        'User berhasil dihapus.'
                        if hasil == 'dihapus'
                        else 'User punya riwayat sewa, jadi akunnya dinonaktifkan dan tidak tampil lagi.',
                    )
                    load()
                except Exception as e:
                    error(w, e)

        u.txtCariUser.textChanged.connect(lambda _: load())
        u.btnTambahUser.clicked.connect(lambda: form())
        u.btnLihatUser.hide()
        u.btnEditUser.clicked.connect(edit)
        u.btnHapusUser.clicked.connect(delete)
        load()
        return w

    def validasi(self):  # Menampilkan halaman validasi pembayaran admin
        w, u = self.page('admin_validasi', Ui_Win_admin_validasi)

        lbl_batal = QLabel("Pembatalan Penyewaan Menunggu Validasi", u.contentMain)
        lbl_batal.setProperty("role", "section")

        tbl_batal = QTableWidget(u.contentMain)
        tbl_batal.setFocusPolicy(Qt.NoFocus)
        tbl_batal.setMinimumSize(220, 140)
        tbl_batal.setEditTriggers(QTableWidget.NoEditTriggers)
        tbl_batal.setAlternatingRowColors(True)
        tbl_batal.setSelectionBehavior(QTableWidget.SelectRows)
        tbl_batal.setSelectionMode(QTableWidget.SingleSelection)
        tbl_batal.setShowGrid(False)
        tbl_batal.verticalHeader().setVisible(False)
        tbl_batal.setColumnCount(6)
        tbl_batal.setHorizontalHeaderLabels([
            'ID Sewa', 'Penyewa', 'Kamar', 'Tgl Mulai', 'Status Sebelumnya', 'Status'
        ])
        responsive.TableFitter(tbl_batal)

        def update_bold_batal():  # Menebalkan baris pembatalan yang dipilih
            selected_row = tbl_batal.currentRow()
            for r in range(tbl_batal.rowCount()):
                is_selected = (r == selected_row)
                for c in range(tbl_batal.columnCount()):
                    item = tbl_batal.item(r, c)
                    if item is not None:
                        font = item.font()
                        font.setBold(is_selected)
                        item.setFont(font)

        tbl_batal.itemSelectionChanged.connect(update_bold_batal)

        btn_tolak_batal = QPushButton("✖  Tolak Pembatalan", u.contentMain)
        btn_tolak_batal.setProperty("variant", "danger")
        btn_tolak_batal.setCursor(Qt.PointingHandCursor)

        btn_terima_batal = QPushButton("✔  Setujui Pembatalan", u.contentMain)
        btn_terima_batal.setProperty("variant", "primary")
        btn_terima_batal.setCursor(Qt.PointingHandCursor)

        row_batal_btn = QHBoxLayout()
        row_batal_btn.setSpacing(16)
        row_batal_btn.addWidget(btn_tolak_batal)
        row_batal_btn.addWidget(btn_terima_batal)
        row_batal_btn.addStretch(1)

        u.contentLayout.addSpacing(28)
        u.contentLayout.addWidget(lbl_batal)
        u.contentLayout.addSpacing(10)
        u.contentLayout.addWidget(tbl_batal)
        u.contentLayout.addSpacing(14)
        u.contentLayout.addLayout(row_batal_btn)

        def load():  # Memuat data pembayaran dan pembatalan menunggu
            stats = self.model.get_payment_stats()
            u.label475.setText(str(stats['pending'] or 0))
            u.label479.setText(str(stats['diterima'] or 0))
            u.label483.setText(str(stats['ditolak'] or 0))

            rows = self.model.list_pending_payments()
            u.tblValidasi.setRowCount(0)

            for data in rows:
                r = u.tblValidasi.rowCount()
                u.tblValidasi.insertRow(r)
                values = [
                    data.get('id_pembayaran', ''),
                    data.get('nama', ''),
                    data.get('nama_kamar', ''),
                    data.get('jumlah', ''),
                    data.get('tanggal_bayar', ''),
                    data.get('status', ''),
                ]
                for col, value in enumerate(values):
                    u.tblValidasi.setItem(r, col, QTableWidgetItem(str(value or '')))

            cancel_rows = self.model.fetch_all("""
                SELECT s.id_penyewaan, u.nama, k.nama_kamar, s.tanggal_mulai,
                       s.status_sebelum_batal, s.status
                FROM penyewaan s
                JOIN users u ON s.id_user = u.id_user
                JOIN kamar k ON s.id_kamar = k.id_kamar
                WHERE s.status = 'Menunggu Pembatalan'
                ORDER BY s.id_penyewaan DESC
            """)
            tbl_batal.setRowCount(0)

            for data in cancel_rows:
                r = tbl_batal.rowCount()
                tbl_batal.insertRow(r)
                values = [
                    data.get('id_penyewaan', ''),
                    data.get('nama', ''),
                    data.get('nama_kamar', ''),
                    data.get('tanggal_mulai', ''),
                    data.get('status_sebelum_batal') or '-',
                    data.get('status', ''),
                ]
                for col, value in enumerate(values):
                    tbl_batal.setItem(r, col, QTableWidgetItem(str(value or '')))

            update_bold_batal()
            set_badge(u.btnAdminValidasi, len(rows) + len(cancel_rows))

        def proses_pembatalan(accepted):  # Memproses persetujuan atau penolakan pembatalan
            rent_id = selected_id(tbl_batal)
            if not rent_id:
                info(w, 'Pilih pengajuan pembatalan terlebih dahulu.')
                return

            pesan_konfirmasi = (
                'Apakah kamu yakin ingin menyetujui pembatalan penyewaan ini?'
                if accepted else
                'Apakah kamu yakin ingin menolak pembatalan penyewaan ini?'
            )
            if confirm(w, pesan_konfirmasi):
                try:
                    self.model.validate_cancellation(rent_id, accepted)
                    info(
                        w,
                        'Pembatalan penyewaan berhasil disetujui.'
                        if accepted else
                        'Pembatalan penyewaan berhasil ditolak.',
                    )
                    load()
                except Exception as e:
                    error(w, e)

        load()

        u.btnTerimaBayar.clicked.connect(lambda: self.terima_pembayaran(u, load))
        u.btnTolakBayar.clicked.connect(lambda: self.tolak_pembayaran(u, load))
        btn_terima_batal.clicked.connect(lambda: proses_pembatalan(True))
        btn_tolak_batal.clicked.connect(lambda: proses_pembatalan(False))

        return w

    def terima_pembayaran(self, u, load):  # Menerima dan memvalidasi pembayaran terpilih
        payment_id = selected_id(u.tblValidasi)
        if not payment_id:
            info(u.tblValidasi, 'Pilih pembayaran terlebih dahulu.')
            return

        if confirm(u.tblValidasi, 'Apakah kamu yakin ingin menerima pembayaran ini?'):
            try:
                self.model.validate_payment(payment_id, True)
                info(u.tblValidasi, 'Pembayaran berhasil diterima dan divalidasi.')
                load()
            except Exception as e:
                error(u.tblValidasi, e)

    def tolak_pembayaran(self, u, load):  # Menolak pembayaran yang dipilih admin
        payment_id = selected_id(u.tblValidasi)
        if not payment_id:
            info(u.tblValidasi, 'Pilih pembayaran terlebih dahulu.')
            return

        if confirm(u.tblValidasi, 'Apakah kamu yakin ingin menolak pembayaran ini?'):
            try:
                self.model.validate_payment(payment_id, False)
                info(u.tblValidasi, 'Pembayaran berhasil ditolak.')
                load()
            except Exception as e:
                error(u.tblValidasi, e)

    def laporan(self):  # Menampilkan halaman laporan penyewaan admin
        w, u = self.page('admin_laporan', Ui_Win_admin_laporan)
        today = QDate.currentDate()
        u.dateDari.setDate(QDate(today.year(), today.month(), 1))
        u.dateSampai.setDate(today)

        u.cmbStatusLaporan.clear()
        u.cmbStatusLaporan.addItems(['Aktif', 'Selesai'])

        def load():  # Memuat data laporan sesuai filter tanggal
            try:
                rows = self.model.report(
                    u.dateDari.date().toString('yyyy-MM-dd'),
                    u.dateSampai.date().toString('yyyy-MM-dd'),
                    u.cmbStatusLaporan.currentText(),
                )
                fill_table(
                    u.tblLaporan,
                    rows,
                    [
                        ('id_penyewaan', 'ID'),
                        ('nama', 'Penyewa'),
                        ('nama_kamar', 'Kamar'),
                        ('tanggal_mulai', 'Mulai'),
                        ('durasi_bulan', 'Durasi'),
                        ('total_harga', 'Total'),
                        ('status', 'Status'),
                        ('pemasukan', 'Pemasukan'),
                    ],
                )
                total = sum(float(x['pemasukan'] or 0) for x in rows)
                u.lblTotalMasukValue.setText('Rp {:,.0f}'.format(total).replace(',', '.'))
            except Exception as e:
                error(w, e)

        u.btnCariLaporan.clicked.connect(load)
        load()
        return w

    def notifikasi(self):  # Menampilkan halaman kirim notifikasi admin
        w, u = self.page('admin_notifikasi', Ui_Win_admin_notifikasi)
        u.cmbTujuan.clear()
        u.cmbTujuan.addItem('Semua User', 'Semua User')

        try:
            for r in self.model.list_users():
                u.cmbTujuan.addItem(r['nama'], str(r['id_user']))
        except Exception as e:
            error(w, e)

        def send():  # Mengirim notifikasi ke user yang dipilih
            try:
                title = u.txtJudulNotif.text().strip()
                msg = u.txtPesanNotif.toPlainText().strip()
                if not title or not msg:
                    raise ValueError('Judul dan pesan wajib diisi.')
                self.model.send_notification(
                    title, msg, u.cmbTujuan.currentData() or 'Semua User'
                )
                info(w, 'Notifikasi berhasil dikirim.')
                u.txtJudulNotif.clear()
                u.txtPesanNotif.clear()
            except Exception as e:
                error(w, e)

        u.btnKirimNotif.clicked.connect(send)
        return w