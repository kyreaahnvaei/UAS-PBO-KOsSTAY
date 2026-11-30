from PyQt5.QtWidgets import QMainWindow, QMessageBox # <-- QMessageBox ditambahkan di sini
from ui.login_baru import Ui_Win_login
from model.admin_model import AdminModel
from model.user_model import UserModel
from controller.helpers import error

class LoginWindow(QMainWindow):
    def __init__(self, router):
        super().__init__()
        self.router = router
        self.ui = Ui_Win_login()
        self.ui.setupUi(self)
        
        # Mengosongkan label error saat pertama kali dibuka
        self.ui.lblError.setText("")
        
        self.ui.btnLogin.clicked.connect(self.login)
        self.ui.txtPassword.returnPressed.connect(self.login)
        
    def login(self):
        username = self.ui.txtUsername.text().strip()
        password = self.ui.txtPassword.text()
        
        if not username or not password:
            # MENGUBAH: Dari label menjadi Pop-up
            QMessageBox.warning(self, 'Peringatan', 'Username dan password wajib diisi.')
            return
            
        try:
            user = AdminModel().login(username, password)
            if user:
                self.router.set_session(user)
                self.router.open_page('admin_dashboard')
                return
                
            user = UserModel().login(username, password)
            if user:
                self.router.set_session(user)
                self.router.open_page('user_dashboard')
                return
                
            # MENGUBAH: Dari label menjadi Pop-up
            QMessageBox.warning(self, 'Login Gagal', 'Username atau password salah.')
            
        except Exception as exc:
            error(self, str(exc))