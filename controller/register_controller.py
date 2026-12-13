import hashlib
from PyQt5.QtCore import QRegExp
from PyQt5.QtGui import QPixmap, QRegExpValidator
from PyQt5.QtWidgets import QWidget, QMessageBox
from ui.register_ui import Ui_RegisterWindow
from model.connectiondb import ConnectionDB
from ui.assets import icon_path


class RegisterWindow(QWidget):
    def __init__(self, router):  # Menginisialisasi jendela registrasi dengan router
        super().__init__()
        self.router = router
        self.ui = Ui_RegisterWindow()
        self.ui.setupUi(self)
        self.ui.lblMascot.setPixmap(QPixmap(icon_path('mascot_6.png')))  # path lama 'mascot.png' tidak ketemu

        # Batasi input No. HP hanya angka (0-9)
        self.ui.inputHp.setValidator(QRegExpValidator(QRegExp(r'[0-9]*'), self.ui.inputHp))

        # Hubungkan tombol daftar
        self.ui.btnDaftar.clicked.connect(self.daftar)

        # Hubungkan tombol/link "Sudah punya akun? Login"
        # Menggunakan try-except jaga-jaga jika nama widget di UI berbeda
        try:
            if hasattr(self.ui, 'lblLogin'):
                self.ui.lblLogin.linkActivated.connect(self.buka_login)
                # Jika lblLogin adalah QPushButton (bukan QLabel)
                if hasattr(self.ui.lblLogin, 'clicked'):
                    self.ui.lblLogin.clicked.connect(self.buka_login)
        except Exception:
            pass

    def buka_login(self, *_):  # Menutup registrasi dan membuka jendela login
        self.close()
        if hasattr(self.router, 'login_window'):
            self.router.login_window.show()
            self.router.login_window.raise_()
            self.router.current = self.router.login_window

    def daftar(self):  # Memproses pendaftaran akun pengguna baru
        # 1. Ambil data dari form
        nama = self.ui.inputNama.text().strip()
        username = self.ui.inputUsername.text().strip()
        email = self.ui.inputEmail.text().strip()
        hp = self.ui.inputHp.text().strip()
        pw = self.ui.inputPassword.text()
        pw2 = self.ui.inputPassword2.text()

        # 2. Validasi input
        if not all([nama, username, email, hp, pw, pw2]):
            QMessageBox.warning(self, 'Peringatan', 'Semua field wajib diisi.')
            return

        if not hp.isdigit():
            QMessageBox.warning(self, 'Peringatan', 'No. HP hanya boleh berisi angka.')
            return

        if len(pw) < 8:
            QMessageBox.warning(self, 'Peringatan', 'Password minimal 8 karakter.')
            return

        if pw != pw2:
            QMessageBox.warning(self, 'Peringatan', 'Konfirmasi password tidak cocok.')
            return

        if not self.ui.chkSetuju.isChecked():
            QMessageBox.warning(self, 'Peringatan', 'Setujui Syarat & Ketentuan dulu.')
            return

        # 3. Simpan ke database
        conn = None
        try:
            conn = ConnectionDB.connect()
            cur = conn.cursor()

            # Cek apakah username atau email sudah terdaftar
            cur.execute("SELECT id_user FROM users WHERE username=%s OR email=%s", (username, email))
            if cur.fetchone():
                QMessageBox.warning(self, 'Peringatan', 'Username atau Email sudah terdaftar.')
                return

            # Hash password
            pw_hash = hashlib.sha256(pw.encode()).hexdigest()

            # Insert user baru dengan role 'user' dan aktif=1
            cur.execute(
                "INSERT INTO users (nama, username, email, no_telepon, password_hash, role, aktif) "
                "VALUES (%s, %s, %s, %s, %s, 'user', 1)",
                (nama, username, email, hp, pw_hash)
            )
            conn.commit()

            QMessageBox.information(self, 'Registrasi Berhasil', 'Akun berhasil dibuat. Silakan login.')

            # Kosongkan form
            self.ui.inputNama.clear()
            self.ui.inputUsername.clear()
            self.ui.inputEmail.clear()
            self.ui.inputHp.clear()
            self.ui.inputPassword.clear()
            self.ui.inputPassword2.clear()
            self.ui.chkSetuju.setChecked(False)

            # Kembali ke halaman login
            self.buka_login()

        except Exception as e:
            if conn:
                conn.rollback()
            QMessageBox.critical(self, 'Error Database', f"Gagal menyimpan data:\n{str(e)}")
        finally:
            if conn and conn.is_connected():
                cur.close()
                conn.close()