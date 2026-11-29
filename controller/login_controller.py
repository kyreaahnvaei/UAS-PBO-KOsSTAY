from PyQt5.QtWidgets import QMainWindow
from ui.login_baru import Ui_Win_login
from model.admin_model import AdminModel
from model.user_model import UserModel
from controller.helpers import error

class LoginWindow(QMainWindow):
    def __init__(self,router):
        super().__init__(); self.router=router; self.ui=Ui_Win_login(); self.ui.setupUi(self)
        self.ui.btnLogin.clicked.connect(self.login)
        self.ui.txtPassword.returnPressed.connect(self.login)
    def login(self):
        username=self.ui.txtUsername.text().strip(); password=self.ui.txtPassword.text()
        if not username or not password:
            self.ui.lblError.setText('Username dan password wajib diisi.'); return
        try:
            user=AdminModel().login(username,password)
            if user: self.router.set_session(user); self.router.open_page('admin_dashboard'); return
            user=UserModel().login(username,password)
            if user: self.router.set_session(user); self.router.open_page('user_dashboard'); return
            self.ui.lblError.setText('Username atau password salah.')
        except Exception as exc: error(self,str(exc))
