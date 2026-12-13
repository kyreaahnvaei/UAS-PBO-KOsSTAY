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

        if hasattr(ui, 'btnAdminValidasi'):
            ui.btnAdminValidasi.setText("💳   Validasi Sewa")

        nav_targets = [
            ('btnAdminDashboard', 'admin_dashboard'),
            ('btnAdminKamar', 'admin_kamar'),
            ('btnAdminUser', 'admin_user'),
            ('btnAdminValidasi', 'admin_validasi'),
            ('btnAdminLaporan', 'admin_laporan'),
            ('btnAdminNotif', 'admin_notifikasi'),
        ]
        for name, target in nav_targets:
            if hasattr(ui, name):
                getattr(ui, name).clicked.connect(
                    lambda checked=False, t=target: self.router.open_page(t)
                )

        if hasattr(ui, 'btnAdminLogout'):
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
            if hasattr(ui, 'btnAdminValidasi'):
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

        def load():  # Memuat ulang data user ke tabel tanpa kolom role
            fill_table(
                u.tblUser,
                self.model.list_users(u.txtCariUser.text()),
                [
                    ('id_user', 'ID'),
                    ('nama', 'Nama'),
                    ('username', 'Username'),
                    ('no_telepon', 'Telepon'),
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

    def validasi(self):  # Menampilkan halaman validasi sewa dan pembatalan admin
        w, u = self.page('admin_validasi', Ui_Win_admin_validasi)

        u.btnAdminValidasi.setText("💳   Validasi Sewa")
        u.label489.setText("Validasi Sewa & Pembatalan 💳")
        u.label490.setText(
            "Periksa pembayaran masuk serta pengajuan pembatalan penyewaan, lalu terima atau tolak."
        )

        u.contentLayout.setSpacing(10)
        u.ly24.setSpacing(16)

        lbl_bayar = QLabel("Pembayaran Menunggu Validasi", u.contentMain)
        lbl_bayar.setProperty("role", "section")

        idx_tbl_bayar = u.contentLayout.indexOf(u.tblValidasi)
        if idx_tbl_bayar >= 0:
            u.contentLayout.insertWidget(idx_tbl_bayar, lbl_bayar)
            u.contentLayout.insertSpacing(idx_tbl_bayar + 1, 8)
        else:
            u.contentLayout.addWidget(lbl_bayar)
            u.contentLayout.addSpacing(8)
            u.contentLayout.addWidget(u.tblValidasi)

        lbl_bayar.show()
        u.tblValidasi.show()
        u.tblValidasi.setFocusPolicy(Qt.NoFocus)
        u.tblValidasi.setSelectionMode(QTableWidget.SingleSelection)
        u.tblValidasi.setMinimumHeight(180)
        u.btnTolakBayar.setMinimumHeight(40)
        u.btnTerimaBayar.setMinimumHeight(40)

        def update_bold_bayar():  # Menebalkan baris pembayaran yang dipilih
            selected_row = u.tblValidasi.currentRow()
            for r in range(u.tblValidasi.rowCount()):
                is_selected = (r == selected_row)
                for c in range(u.tblValidasi.columnCount()):
                    item = u.tblValidasi.item(r, c)
                    if item is not None:
                        font = item.font()
                        font.setBold(is_selected)
                        item.setFont(font)

        u.tblValidasi.itemSelectionChanged.connect(update_bold_bayar)

        lbl_batal = QLabel("Pembatalan Penyewaan Menunggu Validasi", u.contentMain)
        lbl_batal.setProperty("role", "section")

        tbl_batal = QTableWidget(u.contentMain)
        tbl_batal.setFocusPolicy(Qt.NoFocus)
        tbl_batal.setMinimumSize(220, 150)
        tbl_batal.setEditTriggers(QTableWidget.NoEditTriggers)
        tbl_batal.setAlternatingRowColors(True)
        tbl_batal.setSelectionBehavior(QTableWidget.SelectRows)
        tbl_batal.setSelectionMode(QTableWidget.SingleSelection)
        tbl_batal.setShowGrid(False)
        tbl_batal.verticalHeader().setVisible(False)
        tbl_batal.horizontalHeader().setStretchLastSection(True)
        tbl_batal.verticalHeader().setDefaultSectionSize(46)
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
        btn_tolak_batal.setMinimumHeight(40)

        btn_terima_batal = QPushButton("✔  Setujui Pembatalan", u.contentMain)
        btn_terima_batal.setProperty("variant", "primary")
        btn_terima_batal.setCursor(Qt.PointingHandCursor)
        btn_terima_batal.setMinimumHeight(40)

        row_batal_btn = QHBoxLayout()
        row_batal_btn.setContentsMargins(0, 4, 0, 0)
        row_batal_btn.setSpacing(16)
        row_batal_btn.addWidget(btn_tolak_batal, 0, Qt.AlignVCenter)
        row_batal_btn.addWidget(btn_terima_batal, 0, Qt.AlignVCenter)
        row_batal_btn.addStretch(1)

        u.contentLayout.addSpacing(12)
        u.contentLayout.addWidget(lbl_batal)
        u.contentLayout.addSpacing(8)
        u.contentLayout.addWidget(tbl_batal)
        u.contentLayout.addLayout(row_batal_btn)

        filter_state = {'status': None}

        def _selected_row_id(tbl):  # Mengambil ID pada baris tabel yang sedang dipilih
            row = tbl.currentRow()
            if row < 0:
                return None
            item = tbl.item(row, 0)
            if not item:
                return None
            raw = item.text().strip().lstrip('#')
            try:
                return int(raw)
            except ValueError:
                return raw

        def load(status_filter=None):  # Memuat ulang kartu statistik dan antrean pembayaran
            if status_filter is not None:
                if filter_state['status'] == status_filter:
                    filter_state['status'] = None
                else:
                    filter_state['status'] = status_filter

            all_pay_rows = self.model.fetch_all("""
                SELECT p.id_pembayaran, usr.nama, k.nama_kamar,
                       p.jumlah, p.tanggal_bayar, p.status
                FROM pembayaran p
                JOIN penyewaan s ON p.id_penyewaan = s.id_penyewaan
                JOIN users usr ON s.id_user = usr.id_user
                JOIN kamar k ON s.id_kamar = k.id_kamar
                ORDER BY p.id_pembayaran DESC
            """) or []

            pending_rows = [r for r in all_pay_rows if r.get('status') == 'Menunggu Validasi']
            diterima_rows = [r for r in all_pay_rows if r.get('status') == 'Lunas']
            ditolak_rows = [r for r in all_pay_rows if r.get('status') == 'Ditolak']

            n_pending = len(pending_rows)
            n_diterima = len(diterima_rows)
            n_ditolak = len(ditolak_rows)

            if filter_state['status'] == 'diterima':
                displayed_rows = diterima_rows
                lbl_bayar.setText("Pembayaran Diterima (Lunas)")
            elif filter_state['status'] == 'ditolak':
                displayed_rows = ditolak_rows
                lbl_bayar.setText("Pembayaran Ditolak")
            else:
                displayed_rows = pending_rows
                lbl_bayar.setText("Pembayaran Menunggu Validasi")

            u.label475.setText(str(n_pending))
            u.label479.setText(str(n_diterima))
            u.label483.setText(str(n_ditolak))

            fill_table(
                u.tblValidasi,
                displayed_rows,
                [
                    ('id_pembayaran', 'ID Bayar'),
                    ('nama', 'Penyewa'),
                    ('nama_kamar', 'Kamar'),
                    ('jumlah', 'Jumlah'),
                    ('tanggal_bayar', 'Tgl Bayar'),
                    ('status', 'Status'),
                ],
            )
            u.tblValidasi.show()
            update_bold_bayar()

            cancel_rows = self.model.fetch_all("""
                SELECT s.id_penyewaan, u.nama, k.nama_kamar,
                       s.tanggal_mulai, s.status_sebelum_batal, s.status
                FROM penyewaan s
                JOIN users u ON s.id_user = u.id_user
                JOIN kamar k ON s.id_kamar = k.id_kamar
                WHERE s.status = 'Menunggu Pembatalan'
                ORDER BY s.id_penyewaan DESC
            """)
            fill_table(
                tbl_batal,
                cancel_rows,
                [
                    ('id_penyewaan', 'ID Sewa'),
                    ('nama', 'Penyewa'),
                    ('nama_kamar', 'Kamar'),
                    ('tanggal_mulai', 'Tgl Mulai'),
                    ('status_sebelum_batal', 'Status Sebelumnya'),
                    ('status', 'Status'),
                ],
            )
            tbl_batal.show()
            update_bold_batal()

            try:
                pending_cancel = self._pending_cancel_count()
                set_badge(u.btnAdminValidasi, n_pending + pending_cancel)
            except Exception:
                pass

        for widget_name, st_key in (
            ('label475', 'pending'),
            ('label479', 'diterima'),
            ('label483', 'ditolak'),
        ):
            if hasattr(u, widget_name):
                lbl_card = getattr(u, widget_name)
                lbl_card.setCursor(Qt.PointingHandCursor)
                lbl_card.mousePressEvent = lambda event, k=st_key: load(k)

        def act_bayar(accepted):  # Memproses terima atau tolak pembayaran terpilih
            pid = _selected_row_id(u.tblValidasi)
            if pid is None:
                info(w, 'Pilih data pembayaran terlebih dahulu.')
                return
            aksi_label = 'menerima' if accepted else 'menolak'
            if not confirm(w, f'Yakin ingin {aksi_label} pembayaran #{pid}?'):
                return
            try:
                self.model.validate_payment(pid, accepted)
                info(
                    w,
                    'Pembayaran berhasil diterima.' if accepted else 'Pembayaran berhasil ditolak.',
                )
                filter_state['status'] = None
                load()
            except Exception as e:
                error(w, e)

        def act_batal(accepted):  # Memproses setujui atau tolak pembatalan penyewaan terpilih
            sid = _selected_row_id(tbl_batal)
            if sid is None:
                info(w, 'Pilih pengajuan pembatalan penyewaan terlebih dahulu.')
                return
            aksi_label = 'menyetujui' if accepted else 'menolak'
            if not confirm(w, f'Yakin ingin {aksi_label} pembatalan penyewaan #{sid}?'):
                return
            try:
                self.model.validate_cancellation(sid, accepted)
                info(
                    w,
                    'Pembatalan penyewaan disetujui.' if accepted else 'Pembatalan penyewaan ditolak.',
                )
                load()
            except Exception as e:
                error(w, e)

        u.btnTerimaBayar.clicked.connect(lambda: act_bayar(True))
        u.btnTolakBayar.clicked.connect(lambda: act_bayar(False))
        btn_terima_batal.clicked.connect(lambda: act_batal(True))
        btn_tolak_batal.clicked.connect(lambda: act_batal(False))

        load()
        return w

    def laporan(self):  # Menampilkan halaman laporan penyewaan dan pemasukan admin
            w, u = self.page('admin_laporan', Ui_Win_admin_laporan)

            if u.cmbStatusLaporan.count() == 0:
                u.cmbStatusLaporan.addItems([
                    'Semua', 'Aktif', 'Menunggu Validasi',
                    'Menunggu Pembatalan', 'Dibatalkan', 'Selesai',
                ])
            elif 'Semua' not in [
                u.cmbStatusLaporan.itemText(i) for i in range(u.cmbStatusLaporan.count())
            ]:
                u.cmbStatusLaporan.insertItem(0, 'Semua')
                u.cmbStatusLaporan.setCurrentIndex(0)

            # Set rentang tanggal default ke awal bulan berjalan s/d hari ini (sekali saja saat init)
            if not getattr(w, '_tanggal_diinisialisasi', False):
                today = QDate.currentDate()
                first_of_month = QDate(today.year(), today.month(), 1)
                u.dateDari.setDate(first_of_month)
                u.dateSampai.setDate(today)
                w._tanggal_diinisialisasi = True

            def format_durasi(row):
                durasi = int(row.get('durasi_bulan') or 0)
                lunas = int(row.get('bulan_lunas') or 0)
                lunas_tampil = min(lunas, durasi) if durasi > 0 else lunas
                return f"{lunas_tampil}/{durasi}"

            def format_rupiah(nominal):
                return 'Rp {:,.0f}'.format(float(nominal or 0)).replace(',', '.')

            def load():  # Memuat data laporan sesuai filter tanggal dan status
                tgl_dari = u.dateDari.date().toString('yyyy-MM-dd')
                tgl_sampai = u.dateSampai.date().toString('yyyy-MM-dd')
                status = u.cmbStatusLaporan.currentText().strip() or 'Semua'

                rows = self.model.report(tgl_dari, tgl_sampai, status) or []
                u.tblLaporan.clearContents()
                u.tblLaporan.setRowCount(0)
                u.tblLaporan.setColumnCount(7)
                u.tblLaporan.setHorizontalHeaderLabels([
                    'ID Sewa', 'Penyewa', 'Kamar', 'Tgl Mulai', 'Durasi', 'Status', 'Pemasukan',
                ])

                total_pemasukan = 0.0
                for r in rows:
                    idx = u.tblLaporan.rowCount()
                    u.tblLaporan.insertRow(idx)

                    nominal = float(r.get('pemasukan') or 0)
                    total_pemasukan += nominal

                    vals = [
                        r.get('id_penyewaan'),
                        r.get('nama'),
                        r.get('nama_kamar'),
                        r.get('tanggal_mulai'),
                        format_durasi(r),
                        r.get('status'),
                        format_rupiah(nominal),
                    ]
                    for col, val in enumerate(vals):
                        u.tblLaporan.setItem(idx, col, QTableWidgetItem(str(val)))

                total_fmt = format_rupiah(total_pemasukan)
                for attr_name in dir(u):
                    widget = getattr(u, attr_name, None)
                    if isinstance(widget, QLabel):
                        txt = widget.text().strip()
                        if '24.000.000' in txt or txt.startswith('Rp ') or txt == 'Rp 0':
                            widget.setText(total_fmt)

            if not getattr(w, '_cari_terhubung', False):
                u.btnCariLaporan.clicked.connect(load)
                w._cari_terhubung = True

            load()
            return w

    def notifikasi(self):  # Menampilkan halaman kirim notifikasi admin ke user
        w, u = self.page('admin_notifikasi', Ui_Win_admin_notifikasi)

        users = self.model.list_users('') or []
        u.cmbTujuan.clear()
        u.cmbTujuan.addItem('Semua User', 'Semua User')
        for usr in users:
            label = f"{usr.get('nama')} ({usr.get('username')})"
            u.cmbTujuan.addItem(label, str(usr.get('id_user')))

        def kirim():  # Memvalidasi dan mengirim notifikasi ke target user terpilih
            title = u.txtJudulNotif.text().strip()
            message = u.txtPesanNotif.toPlainText().strip()
            if not title:
                info(w, 'Judul notifikasi wajib diisi.')
                return
            if not message:
                info(w, 'Isi pesan notifikasi wajib diisi.')
                return

            target_data = u.cmbTujuan.currentData()
            target = str(target_data) if target_data is not None else 'Semua User'

            try:
                self.model.send_notification(title, message, target=target)
                info(w, 'Notifikasi berhasil dikirim.')
                u.txtJudulNotif.clear()
                u.txtPesanNotif.clear()
            except Exception as e:
                error(w, e)

        u.btnKirimNotif.clicked.connect(kirim)
        return w