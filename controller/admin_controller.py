from PyQt5.QtWidgets import QMainWindow, QDialog, QVBoxLayout, QLabel, QLineEdit, QComboBox, QSpinBox, QTextEdit, QDialogButtonBox
from ui.admin_dashboard import Ui_Win_admin_dashboard
from ui.admin_kamar import Ui_Win_admin_kamar
from ui.admin_form_kamar import Ui_Win_admin_form_kamar
from ui.admin_user import Ui_Win_admin_user
from ui.admin_form_user import Ui_Win_admin_form_user
from ui.admin_validasi import Ui_Win_admin_validasi
from ui.admin_laporan import Ui_Win_admin_laporan
from ui.admin_notifikasi import Ui_Win_admin_notifikasi
from model.admin_model import AdminModel
from controller.helpers import fill_table,selected_id,info,error,confirm

class AdminController:
    def __init__(self,router): self.router=router; self.model=AdminModel()
    def page(self,key,ui_cls):
        w=QMainWindow(); ui=ui_cls(); ui.setupUi(w); self.router.show_window(key,w)
        for name,target in [('btnAdminDashboard','admin_dashboard'),('btnAdminKamar','admin_kamar'),('btnAdminUser','admin_user'),('btnAdminValidasi','admin_validasi'),('btnAdminLaporan','admin_laporan'),('btnAdminNotif','admin_notifikasi')]:
            getattr(ui,name).clicked.connect(lambda checked=False,t=target:self.router.open_page(t))
        ui.btnAdminLogout.clicked.connect(self.router.logout)
        return w,ui
    def dashboard(self):
        w, u = self.page(
            'admin_dashboard',
            Ui_Win_admin_dashboard
        )

        try:
            s = self.model.dashboard_stats()

            # Statistik kamar
            u.label330.setText(str(s['total_kamar']))
            u.label335.setText(str(s['terisi']))
            u.label331.setText(
                f"{s['tersedia']} kamar tersedia"
            )

            # Statistik pembayaran
            u.label340.setText(str(s['pending']))
            u.label341.setText(
                f"Lunas: {s['lunas']} | Ditolak: {s['ditolak']}"
            )

            # Statistik pemasukan
            u.label345.setText(
                'Rp {:,.0f}'.format(
                    s['pemasukan']
                ).replace(',', '.')
            )
            u.label346.setText(
                "Berdasarkan pembayaran lunas bulan ini"
            )

            # Aktivitas pembayaran terbaru
            rows = self.model.list_pending_payments()[:5]

            u.listAdminRecent.clear()

            if rows:
                for r in rows:
                    u.listAdminRecent.addItem(
                        f"{r['nama']} - {r['nama_kamar']} "
                        f"- Rp {r['jumlah']:,.0f}"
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

            from PyQt5.QtWidgets import QTableWidgetItem

            for r in rows:
                n = u.tblPending.rowCount()
                u.tblPending.insertRow(n)

                values = [
                    r['id_pembayaran'],
                    r['nama'],
                    'Rp {:,.0f}'.format(
                        r['jumlah']
                    ).replace(',', '.')
                ]

                for c, value in enumerate(values):
                    u.tblPending.setItem(
                        n, c,
                        QTableWidgetItem(str(value))
                    )

            u.btnBukaValidasi.clicked.connect(
                lambda: self.router.open_page('admin_validasi')
            )

        except Exception as e:
            error(w, e)

        return w
    def kamar(self):
        w,u=self.page('admin_kamar',Ui_Win_admin_kamar)
        def load(): fill_table(u.tblKamar,self.model.list_rooms(u.txtCariKamar.text()),[('id_kamar','ID'),('nama_kamar','Nama Kamar'),('tipe','Tipe'),('harga_per_bulan','Harga/Bulan'),('status','Status')])
        def form(room=None):
            fw,fu=self.page('admin_form_kamar',Ui_Win_admin_form_kamar)
            if room:
                fu.txtNamaKamar.setText(room['nama_kamar']); fu.cmbTipeKamar.setCurrentText(room['tipe']); fu.cmbStatusKamar.setCurrentText({'Terisi':'Disewa','Dipesan':'Disewa'}.get(room['status'],room['status'])); fu.spinHarga.setValue(int(room['harga_per_bulan'])); fu.txtFasilitas.setText(room.get('fasilitas') or ''); fu.txtDeskripsi.setPlainText(room.get('deskripsi') or '')
            fu.btnBatal.clicked.connect(lambda:self.router.open_page('admin_kamar'))
            def save():
                try:
                    d={'nama_kamar':fu.txtNamaKamar.text().strip(),'tipe':fu.cmbTipeKamar.currentText(),'status':({'Disewa':'Terisi'}.get(fu.cmbStatusKamar.currentText(),fu.cmbStatusKamar.currentText())),'harga':fu.spinHarga.value(),'fasilitas':fu.txtFasilitas.text(),'deskripsi':fu.txtDeskripsi.toPlainText()}
                    if not d['nama_kamar']: raise ValueError('Nama kamar wajib diisi.')
                    self.model.save_room(d,room['id_kamar'] if room else None); info(fw,'Data kamar berhasil disimpan.'); self.router.open_page('admin_kamar')
                except Exception as e: error(fw,e)
            fu.btnSimpan.clicked.connect(save)
        u.btnCariKamar.clicked.connect(load) if hasattr(u,'btnCariKamar') else u.txtCariKamar.textChanged.connect(lambda _:load())
        u.txtCariKamar.textChanged.connect(lambda _:load()); u.btnTambahKamar.clicked.connect(lambda:form())
        def edit():
            rid=selected_id(u.tblKamar); room=self.model.fetch_one('SELECT * FROM kamar WHERE id_kamar=%s',(rid,)) if rid else None
            if room: form(room)
            else: info(w,'Pilih kamar terlebih dahulu.')
        def delete():
            rid=selected_id(u.tblKamar)
            if rid and confirm(w,'Hapus kamar yang dipilih?'):
                try: self.model.delete_room(rid); load()
                except Exception as e: error(w,e)
        u.btnEditKamar.clicked.connect(edit); u.btnHapusKamar.clicked.connect(delete); u.btnLihatKamar.clicked.connect(edit); load(); return w
    def users(self):
        w,u=self.page('admin_user',Ui_Win_admin_user)
        def load(): fill_table(u.tblUser,self.model.list_users(u.txtCariUser.text()),[('id_user','ID'),('nama','Nama'),('username','Username'),('no_telepon','Telepon'),('role','Role'),('aktif','Aktif')])
        def form(row=None):
            fw,fu=self.page('admin_form_user',Ui_Win_admin_form_user)
            if row:
                fu.txtNamaUser.setText(row['nama']); fu.txtUsernameUser.setText(row['username']); fu.txtTeleponUser.setText(row.get('no_telepon') or ''); fu.cmbRoleUser.setCurrentText(row['role'].capitalize())
            fu.btnBatal.clicked.connect(lambda:self.router.open_page('admin_user'))
            def save():
                try:
                    d={'nama':fu.txtNamaUser.text().strip(),'username':fu.txtUsernameUser.text().strip(),'no_telepon':fu.txtTeleponUser.text().strip(),'role':fu.cmbRoleUser.currentText().lower(),'password':fu.txtPasswordUser.text()}
                    if not d['nama'] or not d['username']: raise ValueError('Nama dan username wajib diisi.')
                    self.model.save_user(d,row['id_user'] if row else None); info(fw,'Data user berhasil disimpan.'); self.router.open_page('admin_user')
                except Exception as e: error(fw,e)
            fu.btnSimpan.clicked.connect(save)
        def edit():
            rid=selected_id(u.tblUser); row=self.model.fetch_one('SELECT * FROM users WHERE id_user=%s',(rid,)) if rid else None
            if row: form(row)
            else: info(w,'Pilih user terlebih dahulu.')
        def delete():
            rid=selected_id(u.tblUser)
            if rid and confirm(w,'Nonaktifkan user yang dipilih?'): self.model.delete_user(rid); load()
        u.txtCariUser.textChanged.connect(lambda _:load()); u.btnTambahUser.clicked.connect(lambda:form()); u.btnEditUser.clicked.connect(edit); u.btnLihatUser.clicked.connect(edit); u.btnHapusUser.clicked.connect(delete); load(); return w

    def validasi(self):
        w, u = self.page(
            'admin_validasi',
            Ui_Win_admin_validasi
        )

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
                    data.get('status', '')
                ]

                for col, value in enumerate(values):
                    from PyQt5.QtWidgets import QTableWidgetItem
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
        w,u=self.page('admin_laporan',Ui_Win_admin_laporan)
        def load():
            try:
                rows=self.model.report(u.dateDari.date().toString('yyyy-MM-dd'),u.dateSampai.date().toString('yyyy-MM-dd'),{'Semua Status':'Semua'}.get(u.cmbStatusLaporan.currentText(),u.cmbStatusLaporan.currentText()))
                fill_table(u.tblLaporan,rows,[('id_penyewaan','ID'),('nama','Penyewa'),('nama_kamar','Kamar'),('tanggal_mulai','Mulai'),('durasi_bulan','Durasi'),('total_harga','Total'),('status','Status'),('pemasukan','Pemasukan')])
                total=sum(float(x['pemasukan'] or 0) for x in rows); u.lblTotalMasukValue.setText('Rp {:,.0f}'.format(total).replace(',','.'))
            except Exception as e: error(w,e)
        u.btnCariLaporan.clicked.connect(load); load(); return w
    def notifikasi(self):
        w,u=self.page('admin_notifikasi',Ui_Win_admin_notifikasi)
        u.cmbTujuan.clear(); u.cmbTujuan.addItem('Semua User','Semua User')
        try:
            for r in self.model.list_users(): u.cmbTujuan.addItem(r['nama'],str(r['id_user']))
        except Exception as e: error(w,e)
        def send():
            try:
                title=u.txtJudulNotif.text().strip(); msg=u.txtPesanNotif.toPlainText().strip()
                if not title or not msg: raise ValueError('Judul dan pesan wajib diisi.')
                self.model.send_notification(title,msg,u.cmbTujuan.currentData() or 'Semua User'); info(w,'Notifikasi berhasil dikirim.'); u.txtJudulNotif.clear(); u.txtPesanNotif.clear()
            except Exception as e: error(w,e)
        u.btnKirimNotif.clicked.connect(send); return w
