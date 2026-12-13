from model.base_model import BaseModel
from model.connectiondb import ConnectionDB


class PenyewaanModel(BaseModel):
    """Model untuk pengelolaan penyewaan kamar oleh user."""

    STATUS_TIDAK_TERSEDIA = {
        'Terisi': 'Maaf, kamar ini sudah terisi.',
        'Dipesan': 'Maaf, kamar ini sedang dipesan penghuni lain.',
        'Perbaikan': 'Maaf, kamar ini sedang dalam perbaikan.',
    }

    def list_user(self, user_id):
            return self.fetch_all(
                "SELECT s.*, k.nama_kamar, k.tipe, "
                "(SELECT COUNT(*) FROM pembayaran p "
                " WHERE p.id_penyewaan = s.id_penyewaan AND p.status = 'Lunas') AS bulan_lunas "
                "FROM penyewaan s "
                "JOIN kamar k ON s.id_kamar = k.id_kamar "
                "WHERE s.id_user = %s "
                "ORDER BY s.created_at DESC",
                (user_id,),
            )
        
    def create(self, user_id, room_id, start_date, duration):
        try:
            duration = int(duration)
        except (TypeError, ValueError):
            raise ValueError('Durasi sewa harus berupa angka 1 sampai 24 bulan.')

        if duration < 1 or duration > 24:
            raise ValueError('Durasi sewa harus 1 sampai 24 bulan.')

        conn = ConnectionDB.connect()
        try:
            cur = conn.cursor(dictionary=True)

            # 1 user hanya bisa memesan / menyewa 1 kamar.
            cur.execute(
                "SELECT COUNT(*) AS n FROM penyewaan "
                "WHERE id_user = %s AND status IN ('Menunggu Validasi', 'Aktif', 'Menunggu Pembatalan')",
                (user_id,),
            )
            if cur.fetchone()['n'] > 0:
                raise ValueError(
                    'Kamu sudah memiliki pesanan atau penyewaan aktif. '
                    '1 akun hanya dapat memesan 1 kamar.'
                )

            # Kunci baris kamar supaya pengecekan di bawah aman dari race condition.
            cur.execute(
                "SELECT * FROM kamar WHERE id_kamar = %s FOR UPDATE",
                (room_id,),
            )
            room = cur.fetchone()
            if not room:
                raise ValueError('Kamar tidak ditemukan.')

            # Cek apakah sudah ada penyewaan yang menunggu validasi / aktif / menunggu pembatalan.
            cur.execute(
                "SELECT COUNT(*) AS n FROM penyewaan "
                "WHERE id_kamar = %s AND status IN ('Menunggu Validasi', 'Aktif', 'Menunggu Pembatalan')",
                (room_id,),
            )
            if cur.fetchone()['n'] > 0:
                raise ValueError('Maaf, kamar ini sudah memiliki penyewa.')

            # Validasi status kamar sebagai pesan error yang lebih spesifik.
            if room['status'] != 'Tersedia':
                raise ValueError(
                    self.STATUS_TIDAK_TERSEDIA.get(
                        room['status'],
                        'Maaf, kamar ini sedang tidak tersedia.',
                    )
                )

            total = int(room['harga_per_bulan']) * duration

            cur2 = conn.cursor()
            cur2.execute(
                "INSERT INTO penyewaan "
                "(id_user, id_kamar, tanggal_mulai, durasi_bulan, total_harga, status) "
                "VALUES (%s, %s, %s, %s, %s, 'Menunggu Validasi')",
                (user_id, room_id, start_date, duration, total),
            )
            rent_id = cur2.lastrowid

            cur2.execute(
                "UPDATE kamar SET status = 'Dipesan' WHERE id_kamar = %s",
                (room_id,),
            )

            conn.commit()
            return rent_id, total

        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def request_cancel(self, user_id, rent_id):
        """Ajukan pembatalan untuk penyewaan berstatus Menunggu Validasi atau Aktif."""
        conn = ConnectionDB.connect()
        try:
            cur = conn.cursor(dictionary=True)
            cur.execute(
                "SELECT s.id_penyewaan, s.status, k.nama_kamar, u.nama "
                "FROM penyewaan s "
                "JOIN kamar k ON s.id_kamar = k.id_kamar "
                "JOIN users u ON s.id_user = u.id_user "
                "WHERE s.id_penyewaan = %s AND s.id_user = %s FOR UPDATE",
                (rent_id, user_id),
            )
            row = cur.fetchone()
            if not row:
                raise ValueError('Data penyewaan tidak ditemukan.')
            if row['status'] not in ('Menunggu Validasi', 'Aktif'):
                raise ValueError(
                    'Hanya penyewaan berstatus Menunggu Validasi atau Aktif yang bisa dibatalkan.'
                )

            cur2 = conn.cursor()
            cur2.execute(
                "UPDATE penyewaan "
                "SET status_sebelum_batal = %s, status = 'Menunggu Pembatalan' "
                "WHERE id_penyewaan = %s",
                (row['status'], rent_id),
            )

            cur.execute("SELECT id_user FROM users WHERE role = 'admin' AND aktif = 1")
            admins = cur.fetchall()
            if admins:
                cur2.executemany(
                    "INSERT INTO notifikasi(id_user, judul, pesan) VALUES(%s, %s, %s)",
                    [
                        (
                            a['id_user'],
                            'Pengajuan Pembatalan Sewa',
                            f"User {row['nama']} mengajukan pembatalan untuk {row['nama_kamar']} (#{rent_id}).",
                        )
                        for a in admins
                    ],
                )

            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()