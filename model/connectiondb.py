
import mysql.connector
from mysql.connector import Error


class ConnectionDB:
    """Pengelola koneksi MySQL KosStay."""

    CONFIG = {
        "host": "localhost",
        "port": 3306,
        "user": "root",
        "password": "",
        "database": "koststay_db",
        "autocommit": False,
    }

    @classmethod
    def connect(cls):
        try:
            return mysql.connector.connect(
                **cls.CONFIG,
                use_pure=True
            )
        except Error as exc:
            raise RuntimeError(
                "Koneksi MySQL gagal. Pastikan MySQL aktif, "
                "database koststay_db sudah ada tidak typo, "
                f"dan konfigurasi model/connectiondb.py benar. "
                f"Detail: {exc}"
            ) from exc

    @classmethod
    def test_connection(cls):
        conn = cls.connect()
        conn.close()
        return True
