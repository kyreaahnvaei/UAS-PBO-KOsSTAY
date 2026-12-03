import sys
from PyQt5.QtWidgets import QApplication, QMainWindow
from model.connectiondb import ConnectionDB
from model.admin_model import AdminModel
from controller.login_controller import LoginWindow
from controller.admin_controller import AdminController
from controller.user_controller import UserController
from controller.register_controller import RegisterWindow  # <-- Tambahan import
from PyQt5.QtCore import Qt

class KosStayApp:
    def __init__(self):
        self.session=None; self.windows={}; self.admin=AdminController(self); self.user=UserController(self)
        self.login_window=LoginWindow(self)
    
    def set_session(self,user): 
        self.session=user
        
    def show_window(self,key,window):
        prev=getattr(self,'current',None)
        if prev is not None and prev is not window and prev is not self.login_window and window is not self.login_window:
            try:   # pakai posisi & ukuran window sebelumnya supaya tidak loncat
                if prev.isMaximized(): window.setWindowState(window.windowState()|Qt.WindowMaximized)
                else: window.setGeometry(prev.geometry())
            except Exception: pass
        old=self.windows.get(key)
        if old and old is not window: old.close()
        self.windows[key]=window; window.show(); window.raise_()
        if hasattr(self,'current') and self.current and self.current is not window: self.current.hide()
        self.current=window
        
    def logout(self):
        self.session=None
        if hasattr(self,'current') and self.current: self.current.close()
        self.login_window.ui.txtPassword.clear(); self.login_window.ui.lblError.clear(); self.login_window.show(); self.login_window.raise_(); self.current=self.login_window
        
    def buka_register(self):  # <-- Method baru untuk membuka registrasi
        reg_window = RegisterWindow(self)
        self.show_window('register', reg_window)
        
    def open_page(self,key):
        pages={
            'admin_dashboard':self.admin.dashboard,'admin_kamar':self.admin.kamar,'admin_user':self.admin.users,
            'admin_validasi':self.admin.validasi,'admin_laporan':self.admin.laporan,'admin_notifikasi':self.admin.notifikasi,
            'user_dashboard':self.user.dashboard,'user_katalog':self.user.katalog,'user_detail_kamar':lambda:self.user.detail(self.user.selected_room),
            'user_penyewaan':self.user.penyewaan,'user_pembayaran':self.user.pembayaran,'user_notifikasi':self.user.notifikasi,'user_profil':self.user.profil,
            'register': self.buka_register,  # <-- Tambahan halaman register
        }
        if key in pages: pages[key]()

def main():
    app=QApplication(sys.argv); app.setApplicationName('KosStay')
    try:
        # 1. Tes koneksi ke database terlebih dahulu
        ConnectionDB.test_connection()
        
        # 2. Jalankan migrasi otomatis (pastikan kolom gambar sudah ada)
        admin_model = AdminModel()
        admin_model.ensure_schema()
        
    except Exception as exc:
        from PyQt5.QtWidgets import QMessageBox
        QMessageBox.critical(None, 'Koneksi / Migrasi Database', f"Terjadi kesalahan:\n{str(exc)}")
        sys.exit(1) # Hentikan aplikasi jika database gagal

    router=KosStayApp(); router.current=router.login_window; router.login_window.show(); sys.exit(app.exec_())

if __name__=='__main__': main()