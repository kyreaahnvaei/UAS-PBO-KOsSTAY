from PyQt5.QtCore import Qt, QEvent
from PyQt5.QtWidgets import (
    QMainWindow,
    QMessageBox,
    QLabel,
    QAbstractButton,
    QCheckBox,
)
from ui.login_baru import Ui_Win_login
from model.admin_model import AdminModel
from model.user_model import UserModel
from controller.helpers import error


class LoginWindow(QMainWindow):
    def __init__(self, router):  # Menginisialisasi jendela login dengan router
        super().__init__()
        self.router = router
        self.ui = Ui_Win_login()
        self.ui.setupUi(self)

        # Menyembunyikan checkbox "Ingat saya" jika ada di UI
        for chk in self.findChildren(QCheckBox):
            chk.hide()
            chk.setVisible(False)

        # Mengosongkan label error saat pertama kali dibuka
        self.ui.lblError.setText("")

        self.ui.btnLogin.clicked.connect(self.login)
        self.ui.txtPassword.returnPressed.connect(self.login)

        # Panggil method baru dengan eventFilter
        self._hubungkan_tombol_daftar()

    def _hubungkan_tombol_daftar(self):  # Menghubungkan widget teks daftar dengan event
        self._daftar_widgets = []
        for w in self.findChildren(QLabel) + self.findChildren(QAbstractButton):
            if 'daftar' in w.text().lower():
                print(
                    'Widget daftar:',
                    type(w).__name__,
                    w.objectName(),
                    'enabled =',
                    w.isEnabled(),
                    repr(w.text()),
                )
                w.setAttribute(Qt.WA_TransparentForMouseEvents, False)
                w.setCursor(Qt.PointingHandCursor)
                w.installEventFilter(self)
                self._daftar_widgets.append(w)
        if not self._daftar_widgets:
            print('Widget "Daftar di sini" TIDAK ditemukan')

    def eventFilter(self, obj, event):  # Menangani klik pada widget daftar
        if (
            obj in getattr(self, '_daftar_widgets', [])
            and event.type() == QEvent.MouseButtonRelease
            and event.button() == Qt.LeftButton
        ):
            self.buka_registrasi()
            return True
        return super().eventFilter(obj, event)

    def buka_registrasi(self, *_):  # Membuka halaman registrasi pengguna baru
        print('Daftar diklik')
        try:
            self.router.open_page('register')
        except Exception as exc:
            error(self, f'Gagal membuka registrasi: {exc}')

    def login(self):  # Memproses autentikasi pengguna saat login
        username = self.ui.txtUsername.text().strip()
        password = self.ui.txtPassword.text()

        if not username or not password:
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

            QMessageBox.warning(self, 'Login Gagal', 'Username atau password salah.')

        except Exception as exc:
            error(self, str(exc))