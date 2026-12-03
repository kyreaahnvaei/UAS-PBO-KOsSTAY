from PyQt5.QtWidgets import QMainWindow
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
from controller.helpers import fill_table,info,error,confirm

class UserController:
    def __init__(self,router): self.router=router; self.kamar=KamarModel(); self.user=UserModel(); self.sewa=PenyewaanModel(); self.bayar=PembayaranModel(); self.notif=NotifikasiModel(); self.selected_room=None
    @property
    def uid(self): return self.router.session['id_user']
    def page(self,key,ui_cls):
        w=QMainWindow(); u=ui_cls(); u.setupUi(w)
        w.setMinimumSize(960,600); w.resize(1100,680)
        self.router.show_window(key,w)
        for name,target in [('btnUserDashboard','user_dashboard'),('btnUserKatalog','user_katalog'),('btnUserPenyewaan','user_penyewaan'),('btnUserPembayaran','user_pembayaran'),('btnUserNotifikasi','user_notifikasi'),('btnUserProfil','user_profil')]: getattr(u,name).clicked.connect(lambda checked=False,t=target:self.router.open_page(t))
        u.btnUserLogout.clicked.connect(self.router.logout); return w,u
    def dashboard(self):
        w,u=self.page('user_dashboard',Ui_Win_user_dashboard)
        try:
            rows=self.sewa.list_user(self.uid); active=[r for r in rows if r['status']=='Aktif']; u.label30.setText(str(len(active))); u.label31.setText(active[0]['nama_kamar'] if active else 'Belum ada kamar aktif')
            notes=self.notif.list_user(self.uid); unread=[n for n in notes if not n['dibaca']]; u.label40.setText(str(len(unread))); u.listNotifMini.clear()
            for n in notes[:4]: u.listNotifMini.addItem(n['judul'])
            if active:
                r=active[0]; u.label51.setText(r['nama_kamar']+' • '+r['tipe']); u.label52.setText(f"Mulai {r['tanggal_mulai']} | Status: {r['status']}")
            else: u.label51.setText('Belum ada penyewaan aktif'); u.label52.setText('Silakan pilih kamar di katalog.')
            u.btnBayarTagihan.clicked.connect(lambda:self.router.open_page('user_pembayaran')); u.btnLihatRiwayat.clicked.connect(lambda:self.router.open_page('user_penyewaan'))
        except Exception as e: error(w,e)
        return w
    def katalog(self):
        w,u=self.page('user_katalog',Ui_Win_user_katalog)
        cards=[(1,'roomCard1','label83','label88','label85','btnDetail1','btnSewa1'),(2,'roomCard2','label93','label98','label95','btnDetail2','btnSewa2'),(3,'roomCard3','label103','label108','label105','btnDetail3','btnSewa3'),(4,'roomCard4','label113','label118','label115','btnDetail4','btnSewa4'),(5,'roomCard5','label123','label128','label125','btnDetail5','btnSewa5'),(6,'roomCard6','label133','label138','label135','btnDetail6','btnSewa6')]
        def load():
            try:
                rooms=self.kamar.katalog({'Semua Tipe':'Semua'}.get(u.cmbFilterTipe.currentText(),u.cmbFilterTipe.currentText()),u.spinHargaMin.value(),u.spinHargaMax.value())
                for idx,card in enumerate(cards):
                    _,frame,nm,price,status,detail,sewa=card; getattr(u,frame).setVisible(idx<len(rooms))
                    if idx<len(rooms):
                        r=rooms[idx]; getattr(u,nm).setText(r['nama_kamar']+' • '+r['tipe']); getattr(u,price).setText('Rp {:,.0f} / bulan'.format(r['harga_per_bulan']).replace(',','.')); getattr(u,status).setText(r['status'])
                        
                        for button_name in (detail,sewa):
                            button=getattr(u,button_name)
                            try: button.clicked.disconnect()
                            except TypeError: pass
                            button.clicked.connect(lambda checked=False,rid=r['id_kamar']:self.detail(rid))
            except Exception as e: error(w,e)
        u.btnFilter.clicked.connect(load); u.btnResetFilter.clicked.connect(lambda:(u.spinHargaMin.setValue(0),u.spinHargaMax.setValue(99999999),u.cmbFilterTipe.setCurrentIndex(0),load())); load(); return w
    def detail(self,room_id):
        self.selected_room=room_id; w,u=self.page('user_detail_kamar',Ui_Win_user_detail_kamar)
        try:
            r=self.kamar.detail(room_id)
            if not r: raise ValueError('Kamar tidak ditemukan.')
            u.label172.setText(r['nama_kamar']+' • '+r['tipe']); u.label174.setText(r['status']); u.label176.setText('Rp {:,.0f} / bulan'.format(r['harga_per_bulan']).replace(',','.')); u.label170.setText(r.get('deskripsi') or '-'); u.label165.setText(r.get('fasilitas') or '-')
            def total(): u.lblTotalHarga.setText('Rp {:,.0f}'.format(int(r['harga_per_bulan'])*u.spinDurasi.value()).replace(',','.'))
            u.spinDurasi.valueChanged.connect(total); total()
            u.btnKembali.clicked.connect(lambda:self.router.open_page('user_katalog'))
            def rent():
                if r['status']!='Tersedia': info(w,'Kamar tidak tersedia.'); return
                if confirm(w,'Buat penyewaan dan lanjutkan ke pembayaran simulasi?'):
                    try:
                        rid,amount=self.sewa.create(self.uid,room_id,u.dateMulai.date().toString('yyyy-MM-dd'),u.spinDurasi.value()); info(w,f'Penyewaan dibuat. Total: Rp {amount:,.0f}. Silakan lakukan pembayaran.'); self.router.open_page('user_pembayaran')
                    except Exception as e: error(w,e)
            u.btnSewaSekarang.clicked.connect(rent)
        except Exception as e: error(w,e)
        return w
    def penyewaan(self):
        w,u=self.page('user_penyewaan',Ui_Win_user_penyewaan)
        try:
            rows=self.sewa.list_user(self.uid); fill_table(u.tblPenyewaan,rows,[('id_penyewaan','ID'),('nama_kamar','Kamar'),('tipe','Tipe'),('tanggal_mulai','Mulai'),('durasi_bulan','Durasi (bulan)'),('total_harga','Total'),('status','Status')]); u.label214.setText(str(len([r for r in rows if r['status']=='Selesai']))); u.label206.setText(str(len(rows))); u.label210.setText(str(len([r for r in rows if r['status']=='Aktif'])))
        except Exception as e: error(w,e)
        return w
    def pembayaran(self):
        w, u = self.page('user_pembayaran', Ui_Win_user_pembayaran)
        try:
            rents = self.bayar.unpaid_rentals(self.uid)
            payment_rows = self.bayar.list_user(self.uid)

            u.cmbPilihSewa.clear()
            for rental in rents:
                u.cmbPilihSewa.addItem(
                    f"{rental['nama_kamar']} (#{rental['id_penyewaan']})",
                    rental['id_penyewaan']
                )

            def configure_period():
                rent_id = u.cmbPilihSewa.currentData()
                rental = next(
                    (item for item in rents
                     if item['id_penyewaan'] == rent_id),
                    None
                )

                if not rental:
                    u.spinPeriode.setRange(1, 1)
                    u.spinPeriode.setValue(1)
                    u.spinPeriode.setEnabled(False)
                    u.btnBayar.setEnabled(False)
                    u.lblJumlahBayar.setText('Rp 0')
                    return

                duration = int(rental['durasi_bulan'])
                u.spinPeriode.setRange(1, duration)
                u.spinPeriode.setEnabled(True)

                rental_payments = [
                    item for item in payment_rows
                    if item['id_penyewaan'] == rent_id
                ]
                status_by_period = {
                    int(item['periode_bulan']): item['status']
                    for item in rental_payments
                }

                # Cari periode pertama yang belum Lunas.
                next_period = 1
                while (
                    next_period <= duration
                    and status_by_period.get(next_period) == 'Lunas'
                ):
                    next_period += 1

                if next_period > duration:
                    # Semua periode sudah lunas.
                    u.spinPeriode.setValue(duration)
                    u.spinPeriode.setEnabled(False)
                    u.btnBayar.setEnabled(False)
                else:
                    u.spinPeriode.setValue(next_period)
                    # Jika masih pending, tunggu validasi admin.
                    u.btnBayar.setEnabled(
                        status_by_period.get(next_period) != 'Menunggu Validasi'
                    )

                monthly_amount = rental['total_harga'] / max(1, duration)
                u.lblJumlahBayar.setText(
                    'Rp {:,.0f}'.format(monthly_amount).replace(',', '.')
                )

            def pay():
                try:
                    rent_id = u.cmbPilihSewa.currentData()
                    if rent_id is None:
                        raise ValueError(
                            'Belum ada penyewaan yang dapat dibayar.'
                        )

                    self.bayar.pay(
                        self.uid,
                        rent_id,
                        u.spinPeriode.value(),
                        u.cmbMetode.currentText()
                    )
                    info(
                        w,
                        'Pembayaran simulasi berhasil dicatat. '
                        'Silakan tunggu validasi admin.'
                    )
                    self.router.open_page('user_pembayaran')
                except Exception as e:
                    error(w, e)

            rows = payment_rows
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
                    ('status', 'Status')
                ]
            )

            u.cmbPilihSewa.currentIndexChanged.connect(
                lambda _: configure_period()
            )
            u.btnBayar.clicked.connect(pay)
            configure_period()

        except Exception as e:
            error(w, e)
        return w

    def notifikasi(self):
        w,u=self.page('user_notifikasi',Ui_Win_user_notifikasi)
        try:
            rows=self.notif.list_user(self.uid); u.listNotifUser.clear()
            for n in rows: u.listNotifUser.addItem(('● ' if not n['dibaca'] else '○ ')+n['judul']+' — '+n['pesan'])
            u.btnTandaiBaca.clicked.connect(lambda:(self.notif.mark_read(self.uid),self.router.open_page('user_notifikasi')))
        except Exception as e: error(w,e)
        return w
    def profil(self):
        w,u=self.page('user_profil',Ui_Win_user_profil)
        try:
            p=self.user.get_profile(self.uid); u.txtProfNama.setText(p['nama']); u.txtProfUser.setText(p['username']); u.txtProfHp.setText(p.get('no_telepon') or '')
            u.btnProfBatal.clicked.connect(lambda:self.router.open_page('user_dashboard'))
            def save():
                try: self.user.update_profile(self.uid,u.txtProfNama.text().strip(),u.txtProfUser.text().strip(),u.txtProfHp.text().strip(),u.txtProfPass.text()); info(w,'Profil berhasil diperbarui.'); self.router.open_page('user_profil')
                except Exception as e: error(w,e)
            u.btnProfSimpan.clicked.connect(save)
        except Exception as e: error(w,e)
        return w