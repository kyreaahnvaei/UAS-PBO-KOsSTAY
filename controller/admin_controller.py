from PyQt5.QtCore import Qt, QDate
from PyQt5.QtWidgets import (
    QMainWindow, QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QComboBox, QSpinBox, QTextEdit, QDialogButtonBox, QFileDialog,
    QPushButton, QTableWidgetItem, QSizePolicy, QWidget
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
from ui import responsive


class AdminController:
    def __init__(self, router):
        self.router = router
        self.model = AdminModel()

    def page(self, key, ui_cls):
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

        ui.btnAdminLogout.clicked.connect(self.router.logout)

        try:
            set_badge(
                ui.btnAdminValidasi,
                int(self.model.get_payment_stats()['pending'] or 0)
            )  # pembayaran menunggu validasi
        except Exception:
            pass

        return w, ui

    def dashboard(self):
        w, u = self.page('admin_dashboard', Ui_Win_admin_dashboard)

        try:
            s = self.model.dashboard_stats()

            # Statistik kamar
            u.label330.setText(str(s['total_kamar']))
            u.label335.setText(str(s['terisi']))
            u.label336.setText("user")
            u.label331.setText(f"{s['tersedia']} kamar tersedia")

            # Statistik pembayaran
            u.label340.setText(str(s['pending']))
            u.label341.setText(
                f"Lunas: {s['lunas']} | Ditolak: {s['ditolak']}"
            )

            # Statistik pemasukan
            u.label345.setText(
                'Rp {:,.0f}'.format(s['pemasukan']).replace(',', '.')
            )
            u.label346.setText("Berdasarkan pembayaran lunas bulan ini")

            # Aktivitas pembayaran terbaru
            rows = self.model.list_pending_payments()[:5]
            u.listAdminRecent.clear()

            if rows:
                for r in rows:
                    u.listAdminRecent.addItem(
                        f"{r['nama']} - {r['nama_kamar']} - Rp {r['jumlah']:,.0f}"
                    )
            else:
                u.listAdminRecent.addItem(
                    "Belum ada pembayaran menunggu validasi"
                )

            # Tabel pembayaran pending
            u.tblPending.clearContents()
            u.tblPending.setRowCount(0)
            u.tblPending.setColumnCount(3)
            u.tblPending.setHorizontalHeaderLabels(
                ['ID Pembayaran', 'Penyewa', 'Jumlah']
            )

            for r in rows:
                n = u.tblPending.rowCount()
                u.tblPending.insertRow(n)

                values = [
                    r['id_pembayaran'],
                    r['nama'],
                    'Rp {:,.0f}'.format(r['jumlah']).replace(',', '.')
                ]

                for c, value in enumerate(values):
                    u.tblPending.setItem(n, c, QTableWidgetItem(str(value)))

            u.btnBukaValidasi.clicked.connect(
                lambda: self.router.open_page('admin_validasi')
            )

        except Exception as e:
            error(w, e)

        return w

    def attach_image_picker(self, fw, fu, room):
        """Susun 'Foto Kamar' di sebelah kiri dan 'Deskripsi' di sebelah kanan
        agar preview foto kamar terlihat jelas saat form diinput.
        Mengembalikan fungsi commit() -> (gambar_untuk_db, selesai(sukses))."""
        card = fu.cardFormKamar
        lay = card.layout()

        # Kolom kiri: Foto Kamar (lebih ringkas agar muat berdampingan dengan Deskripsi)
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

        # Kolom kanan: Label & field Deskripsi yang sudah ada di UI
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

        # Gabungkan kiri (foto) & kanan (deskripsi) secara horizontal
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

        def pilih():
            path, _ = QFileDialog.getOpenFileName(
                fw, 'Pilih Gambar Kamar', '', FILE_FILTER
            )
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

        def hapus():
            state['src'] = None
            state['remove'] = True
            preview.set_image(None)

        btn_pilih.clicked.connect(pilih)
        btn_hapus.clicked.connect(hapus)

        def commit():
            gambar = None if state['remove'] else current
            if state['src']:
                gambar = save_room_image(state['src'])
            baru = gambar if state['src'] else None

            def selesai(ok):
                if ok and current and current != gambar:
                    delete_room_image(current)  # buang file lama
                if not ok and baru:
                    delete_room_image(baru)  # batalkan file baru

            return gambar, selesai

        return commit

    def kamar(self):
        w, u = self.page('admin_kamar', Ui_Win_admin_kamar)

        def load():
            fill_table(
                u.tblKamar,
                self.model.list_rooms(u.txtCariKamar.text()),
                [
                    ('id_kamar', 'ID'),
                    ('nama_kamar', 'Nama Kamar'),
                    ('tipe', 'Tipe'),
                    ('harga_per_bulan', 'Harga/Bulan'),
                    ('status', 'Status'),
                ]
            )

        def form(room=None):
            fw, fu = self.page('admin_form_kamar', Ui_Win_admin_form_kamar)
            if room:
                fu.txtNamaKamar.setText(room['nama_kamar'])
                fu.cmbTipeKamar.setCurrentText(room['tipe'])
                fu.cmbStatusKamar.setCurrentText(
                    {'Terisi': 'Disewa', 'Dipesan': 'Disewa'}.get(
                        room['status'], room['status']
                    )
                )
                fu.spinHarga.setValue(int(room['harga_per_bulan']))
                fu.txtFasilitas.setText(room.get('fasilitas') or '')
                fu.txtDeskripsi.setPlainText(room.get('deskripsi') or '')

            fu.btnBatal.clicked.connect(
                lambda: self.router.open_page('admin_kamar')
            )
            commit_gambar = self.attach_image_picker(fw, fu, room)

            def save():
                selesai = None
                try:
                    d = {
                        'nama_kamar': fu.txtNamaKamar.text().strip(),
                        'tipe': fu.cmbTipeKamar.currentText(),
                        'status': {'Disewa': 'Terisi'}.get(
                            fu.cmbStatusKamar.currentText(),
                            fu.cmbStatusKamar.currentText()
                        ),
                        'harga': fu.spinHarga.value(),
                        'fasilitas': fu.txtFasilitas.text(),
                        'deskripsi': fu.txtDeskripsi.toPlainText(),
                    }
                    if not d['nama_kamar']:
                        raise ValueError('Nama kamar wajib diisi.')
                    d['gambar'], selesai = commit_gambar()
                    self.model.save_room(
                        d, room['id_kamar'] if room else None
                    )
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

        def edit():
            rid = selected_id(u.tblKamar)
            room = (
                self.model.fetch_one('SELECT * FROM kamar WHERE id_kamar=%s', (rid,))
                if rid else None
            )
            if room:
                form(room)
            else:
                info(w, 'Pilih kamar terlebih dahulu.')

        def delete():
            rid = selected_id(u.tblKamar)
            if rid and confirm(w, 'Hapus kamar yang dipilih?'):
                try:
                    lama = self.model.fetch_one(
                        'SELECT gambar FROM kamar WHERE id_kamar=%s', (rid,)
                    )
                    self.model.delete_room(rid)
                    if self.model.fetch_one(
                        'SELECT 1 AS ada FROM kamar WHERE id_kamar=%s', (rid,)
                    ):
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

    def users(self):
        w, u = self.page('admin_user', Ui_Win_admin_user)

        def load():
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
                ]
            )

        def form(row=None):
            fw, fu = self.page('admin_form_user', Ui_Win_admin_form_user)
            if row:
                fu.txtNamaUser.setText(row['nama'])
                fu.txtUsernameUser.setText(row['username'])
                fu.txtTeleponUser.setText(row.get('no_telepon') or '')
                fu.cmbRoleUser.setCurrentText(row['role'].capitalize())

            fu.label448.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)  # label 'Role' sejajar dengan field
            fu.btnBatal.clicked.connect(
                lambda: self.router.open_page('admin_user')
            )

            def save():
                try:
                    d = {
                        'nama': fu.txtNamaUser.text().strip(),
                        'username': fu.txtUsernameUser.text().strip(),
                        'no_telepon': fu.txtTeleponUser.text().strip(),
                        'role': fu.cmbRoleUser.currentText().lower(),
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

        def edit():
            rid = selected_id(u.tblUser)
            row = (
                self.model.fetch_one('SELECT * FROM users WHERE id_user=%s', (rid,))
                if rid else None
            )
            if row:
                form(row)
            else:
                info(w, 'Pilih user terlebih dahulu.')

        def delete():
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
                        else 'User punya riwayat sewa, jadi akunnya dinonaktifkan dan tidak tampil lagi.'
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

    def validasi(self):
        w, u = self.page('admin_validasi', Ui_Win_admin_validasi)

        def load():
            # Ambil statistik pembayaran dari database
            stats = self.model.get_payment_stats()
            u.label475.setText(str(stats['pending'] or 0))
            u.label479.setText(str(stats['diterima'] or 0))
            u.label483.setText(str(stats['ditolak'] or 0))

            # Ambil pembayaran yang menunggu validasi
            rows = self.model.list_pending_payments()

            # Kosongkan tabel contoh dari Qt Designer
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
                    item = QTableWidgetItem(str(value or ''))
                    u.tblValidasi.setItem(r, col, item)

        load()

        # Hubungkan tombol validasi
        u.btnTerimaBayar.clicked.connect(
            lambda: self.terima_pembayaran(u, load)
        )
        u.btnTolakBayar.clicked.connect(
            lambda: self.tolak_pembayaran(u, load)
        )

        return w

    def terima_pembayaran(self, u, load):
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

    def tolak_pembayaran(self, u, load):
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

    def laporan(self):
        w, u = self.page('admin_laporan', Ui_Win_admin_laporan)
        # Rentang awal: tanggal 1 bulan ini s/d hari ini (sebelumnya terkunci di 26/11/2026,
        # sehingga penyewaan/pembayaran terbaru tidak ikut terhitung).
        today = QDate.currentDate()
        u.dateDari.setDate(QDate(today.year(), today.month(), 1))
        u.dateSampai.setDate(today)

        # >>> PERUBAHAN: pilihan status laporan disederhanakan jadi Aktif & Selesai
        u.cmbStatusLaporan.clear()
        u.cmbStatusLaporan.addItems(['Aktif', 'Selesai'])

        def load():
            try:
                # >>> PERUBAHAN: tidak ada lagi opsi "Semua Status", jadi nilai combobox dipakai langsung
                rows = self.model.report(
                    u.dateDari.date().toString('yyyy-MM-dd'),
                    u.dateSampai.date().toString('yyyy-MM-dd'),
                    u.cmbStatusLaporan.currentText()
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
                    ]
                )
                total = sum(float(x['pemasukan'] or 0) for x in rows)
                u.lblTotalMasukValue.setText(
                    'Rp {:,.0f}'.format(total).replace(',', '.')
                )
            except Exception as e:
                error(w, e)

        u.btnCariLaporan.clicked.connect(load)
        load()
        return w

    def notifikasi(self):
        w, u = self.page('admin_notifikasi', Ui_Win_admin_notifikasi)
        u.cmbTujuan.clear()
        u.cmbTujuan.addItem('Semua User', 'Semua User')

        try:
            for r in self.model.list_users():
                u.cmbTujuan.addItem(r['nama'], str(r['id_user']))
        except Exception as e:
            error(w, e)

        def send():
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