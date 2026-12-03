"""Preview halaman registrasi KOSTAY tanpa compile (langsung baca register.ui).

Jalankan dari folder yang berisi register.ui dan mascot.png:
    python preview_register.py
"""
import sys
from PyQt5 import QtWidgets, uic  # PyQt6: ganti jadi "from PyQt6 import ..."


def main():
    app = QtWidgets.QApplication(sys.argv)
    win = uic.loadUi("register.ui")

    # Contoh hook awal, sambungkan ke controller kamu sendiri nanti
    def on_daftar():
        if win.inputPassword.text() != win.inputPassword2.text():
            QtWidgets.QMessageBox.warning(win, "Registrasi", "Password tidak cocok.")
        elif not win.chkSetuju.isChecked():
            QtWidgets.QMessageBox.warning(win, "Registrasi", "Setujui Syarat & Ketentuan dulu.")
        else:
            QtWidgets.QMessageBox.information(win, "Registrasi", "Form valid (belum disimpan ke DB).")

    win.btnDaftar.clicked.connect(on_daftar)
    win.lblLogin.linkActivated.connect(lambda _: print("Kembali ke halaman login"))

    win.show()
    sys.exit(app.exec_())  # PyQt6: app.exec()


if __name__ == "__main__":
    main()
