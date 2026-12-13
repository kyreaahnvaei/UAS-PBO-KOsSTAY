import hashlib
from model.base_model import BaseModel


class AdminModel(BaseModel):
    def ensure_schema(self):
        """Tambahkan kolom kamar.gambar bila belum ada (otomatis, aman dijalankan berulang)."""
        row = self.fetch_one(
            "SELECT COUNT(*) AS n FROM information_schema.columns "
            "WHERE table_schema=DATABASE() AND table_name='kamar' AND column_name='gambar'"
        )
        if not row or not row['n']:
            self.execute("ALTER TABLE kamar ADD COLUMN gambar VARCHAR(255) NULL")

        # Form registrasi menyimpan email; pastikan kolomnya ada.
        row = self.fetch_one(
            "SELECT COUNT(*) AS n FROM information_schema.columns "
            "WHERE table_schema=DATABASE() AND table_name='users' AND column_name='email'"
        )
        if not row or not row['n']:
            self.execute("ALTER TABLE users ADD COLUMN email VARCHAR(100) NULL")

        # Pastikan penyewaan.status mendukung 'Menunggu Pembatalan' & simpan status sebelumnya.
        col_status = self.fetch_one(
            "SELECT COLUMN_TYPE FROM information_schema.columns "
            "WHERE table_schema=DATABASE() AND table_name='penyewaan' AND column_name='status'"
        )
        if col_status and 'enum' in (col_status['COLUMN_TYPE'] or '').lower():
            if 'menunggu pembatalan' not in col_status['COLUMN_TYPE'].lower():
                self.execute(
                    "ALTER TABLE penyewaan MODIFY COLUMN status "
                    "ENUM('Menunggu Validasi','Aktif','Selesai','Dibatalkan','Menunggu Pembatalan') "
                    "NOT NULL DEFAULT 'Menunggu Validasi'"
                )

        row = self.fetch_one(
            "SELECT COUNT(*) AS n FROM information_schema.columns "
            "WHERE table_schema=DATABASE() AND table_name='penyewaan' AND column_name='status_sebelum_batal'"
        )
        if not row or not row['n']:
            self.execute("ALTER TABLE penyewaan ADD COLUMN status_sebelum_batal VARCHAR(50) NULL")

    def login(self, username, password):
        row = self.fetch_one(
            "SELECT * FROM users WHERE username=%s AND role='admin' AND aktif=1",
            (username,),
        )
        if row and row['password_hash'] == hashlib.sha256(password.encode()).hexdigest():
            return row
        return None

    def get_payment_stats(self):
        return self.fetch_one("""
            SELECT
                COUNT(*) AS total,
                COALESCE(SUM(status = 'Menunggu Validasi'), 0) AS pending,
                COALESCE(SUM(status = 'Lunas'), 0) AS diterima,
                COALESCE(SUM(status = 'Ditolak'), 0) AS ditolak
            FROM pembayaran
        """)

    def dashboard_stats(self):
        kamar = self.fetch_one("""
            SELECT COUNT(*) AS total_kamar,
                   COALESCE(SUM(status = 'Tersedia'), 0) AS tersedia
            FROM kamar
        """)
        terisi = int(
            self.fetch_one(
                "SELECT COUNT(DISTINCT id_kamar) AS n FROM penyewaan WHERE status='Aktif'"
            )['n'] or 0
        )
        total = int(kamar['total_kamar'] or 0)
        okupansi = round(terisi * 100 / total) if total else 0

        pembayaran = self.fetch_one("""
            SELECT
                COUNT(*) AS total_pembayaran,
                COALESCE(SUM(status = 'Menunggu Validasi'), 0) AS pending,
                COALESCE(SUM(status = 'Lunas'), 0) AS lunas,
                COALESCE(SUM(status = 'Ditolak'), 0) AS ditolak,
                COALESCE(SUM(
                    CASE
                        WHEN status = 'Lunas'
                        AND MONTH(tanggal_bayar) = MONTH(CURDATE())
                        AND YEAR(tanggal_bayar) = YEAR(CURDATE())
                        THEN jumlah
                        ELSE 0
                    END
                ), 0) AS pemasukan
            FROM pembayaran
        """)

        return {
            'total_kamar': total,
            'terisi': terisi,
            'tersedia': int(kamar['tersedia'] or 0),
            'okupansi': okupansi,
            'total_pembayaran': pembayaran['total_pembayaran'],
            'pending': pembayaran['pending'],
            'lunas': pembayaran['lunas'],
            'ditolak': pembayaran['ditolak'],
            'pemasukan': pembayaran['pemasukan'],
        }

    def list_users(self, keyword=''):
        key = f"%{keyword}%"
        return self.fetch_all(
            "SELECT id_user,nama,username,no_telepon,role,aktif FROM users "
            "WHERE role='user' AND aktif=1 AND (nama LIKE %s OR username LIKE %s OR no_telepon LIKE %s) "
            "ORDER BY id_user DESC",
            (key, key, key),
        )

    def save_user(self, data, user_id=None):
        role_val = (data.get('role') or 'user').lower()
        if user_id:
            if data.get('password'):
                self.execute(
                    "UPDATE users SET nama=%s,username=%s,no_telepon=%s,role=%s,password_hash=%s WHERE id_user=%s",
                    (
                        data['nama'],
                        data['username'],
                        data.get('no_telepon'),
                        role_val,
                        hashlib.sha256(data['password'].encode()).hexdigest(),
                        user_id,
                    ),
                )
            else:
                self.execute(
                    "UPDATE users SET nama=%s,username=%s,no_telepon=%s,role=%s WHERE id_user=%s",
                    (data['nama'], data['username'], data.get('no_telepon'), role_val, user_id),
                )
            return user_id
        if not data.get('password'):
            raise ValueError('Password wajib diisi untuk user baru.')
        return self.execute(
            "INSERT INTO users(nama,username,no_telepon,role,password_hash) VALUES(%s,%s,%s,%s,%s)",
            (
                data['nama'],
                data['username'],
                data.get('no_telepon'),
                role_val,
                hashlib.sha256(data['password'].encode()).hexdigest(),
            ),
        )[0]

    def delete_user(self, user_id):
        """Hapus user. Bila user belum punya riwayat sewa -> dihapus permanen.
        Bila sudah punya riwayat (relasi penyewaan/pembayaran) -> dinonaktifkan
        (aktif=0) supaya laporan lama tetap utuh; user tidak tampil & tidak bisa login."""
        from model.connectiondb import ConnectionDB
        from mysql.connector import Error
        conn = ConnectionDB.connect()
        try:
            cur = conn.cursor()
            cur.execute("SELECT COUNT(*) FROM penyewaan WHERE id_user=%s", (user_id,))
            punya_riwayat = cur.fetchone()[0] > 0
            if not punya_riwayat:
                try:
                    cur.execute("DELETE FROM notifikasi WHERE id_user=%s", (user_id,))
                    cur.execute("DELETE FROM users WHERE id_user=%s AND role='user'", (user_id,))
                    conn.commit()
                    return 'dihapus'
                except Error:
                    conn.rollback()
            cur.execute("UPDATE users SET aktif=0 WHERE id_user=%s AND role='user'", (user_id,))
            conn.commit()
            return 'dinonaktifkan'
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def list_rooms(self, keyword=''):
        key = f"%{keyword}%"
        return self.fetch_all(
            "SELECT * FROM kamar WHERE nama_kamar LIKE %s OR tipe LIKE %s ORDER BY id_kamar DESC",
            (key, key),
        )

    def save_room(self, data, room_id=None):
        vals = (
            data['nama_kamar'],
            data['tipe'],
            data['status'],
            data['harga'],
            data.get('fasilitas', ''),
            data.get('deskripsi', ''),
            data.get('gambar'),
        )
        if room_id:
            self.execute(
                "UPDATE kamar SET nama_kamar=%s,tipe=%s,status=%s,harga_per_bulan=%s,"
                "fasilitas=%s,deskripsi=%s,gambar=%s WHERE id_kamar=%s",
                vals + (room_id,),
            )
            return room_id
        return self.execute(
            "INSERT INTO kamar(nama_kamar,tipe,status,harga_per_bulan,fasilitas,deskripsi,gambar) "
            "VALUES(%s,%s,%s,%s,%s,%s,%s)",
            vals,
        )[0]

    def delete_room(self, room_id):
        from mysql.connector import IntegrityError
        try:
            self.execute("DELETE FROM kamar WHERE id_kamar=%s AND status='Tersedia'", (room_id,))
        except IntegrityError:
            raise ValueError(
                'Kamar ini punya riwayat penyewaan sehingga tidak bisa dihapus. '
                'Ubah statusnya saja lewat Edit.'
            )

    def list_pending_payments(self):
        return self.fetch_all(
            "SELECT p.id_pembayaran,p.tanggal_bayar,p.jumlah,p.metode,p.status,"
            "u.nama,k.nama_kamar,s.id_penyewaan,p.periode_bulan "
            "FROM pembayaran p "
            "JOIN penyewaan s ON p.id_penyewaan=s.id_penyewaan "
            "JOIN users u ON s.id_user=u.id_user "
            "JOIN kamar k ON s.id_kamar=k.id_kamar "
            "WHERE p.status='Menunggu Validasi' ORDER BY p.tanggal_bayar"
        )

    def validate_payment(self, payment_id, accepted):
        from model.connectiondb import ConnectionDB
        conn = ConnectionDB.connect()
        try:
            cur = conn.cursor(dictionary=True)
            cur.execute(
                "SELECT p.id_penyewaan,s.id_kamar,s.id_user,p.periode_bulan,s.status status_sewa "
                "FROM pembayaran p JOIN penyewaan s ON p.id_penyewaan=s.id_penyewaan "
                "WHERE p.id_pembayaran=%s FOR UPDATE",
                (payment_id,),
            )
            row = cur.fetchone()
            if not row:
                raise ValueError('Data pembayaran tidak ditemukan.')
            status = 'Lunas' if accepted else 'Ditolak'
            cur2 = conn.cursor()
            cur2.execute(
                "UPDATE pembayaran SET status=%s,divalidasi_pada=NOW() WHERE id_pembayaran=%s",
                (status, payment_id),
            )
            if accepted:
                cur2.execute(
                    "UPDATE penyewaan SET status='Aktif' WHERE id_penyewaan=%s AND status='Menunggu Validasi'",
                    (row['id_penyewaan'],),
                )
                cur2.execute(
                    "UPDATE kamar SET status='Terisi' WHERE id_kamar=%s",
                    (row['id_kamar'],),
                )
            elif row['status_sewa'] == 'Menunggu Validasi':
                cur2.execute(
                    "UPDATE penyewaan SET status='Dibatalkan' WHERE id_penyewaan=%s AND status='Menunggu Validasi'",
                    (row['id_penyewaan'],),
                )
                cur2.execute(
                    "UPDATE kamar SET status='Tersedia' WHERE id_kamar=%s AND status='Dipesan'",
                    (row['id_kamar'],),
                )
            judul = 'Pembayaran diterima' if accepted else 'Pembayaran ditolak'
            pesan = (
                f"Pembayaran periode bulan ke-{row['periode_bulan']} sudah divalidasi admin. Terima kasih!"
                if accepted else
                f"Pembayaran periode bulan ke-{row['periode_bulan']} ditolak admin. Silakan lakukan pembayaran ulang."
            )
            cur2.execute(
                "INSERT INTO notifikasi(id_user,judul,pesan) VALUES(%s,%s,%s)",
                (row['id_user'], judul, pesan),
            )
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def validate_cancellation(self, rent_id, accepted):
        from model.connectiondb import ConnectionDB
        conn = ConnectionDB.connect()
        try:
            cur = conn.cursor(dictionary=True)
            cur.execute(
                "SELECT s.id_penyewaan, s.id_kamar, s.id_user, s.status, s.status_sebelum_batal, k.nama_kamar "
                "FROM penyewaan s JOIN kamar k ON s.id_kamar = k.id_kamar "
                "WHERE s.id_penyewaan = %s FOR UPDATE",
                (rent_id,),
            )
            row = cur.fetchone()
            if not row or row['status'] != 'Menunggu Pembatalan':
                raise ValueError('Pengajuan pembatalan tidak ditemukan atau sudah diproses.')

            cur2 = conn.cursor()
            if accepted:
                cur2.execute(
                    "UPDATE penyewaan SET status = 'Dibatalkan', status_sebelum_batal = NULL "
                    "WHERE id_penyewaan = %s",
                    (rent_id,),
                )
                cur.execute(
                    "SELECT COUNT(*) AS n FROM penyewaan "
                    "WHERE id_kamar = %s AND id_penyewaan <> %s "
                    "AND status IN ('Aktif', 'Menunggu Validasi', 'Menunggu Pembatalan')",
                    (row['id_kamar'], rent_id),
                )
                masih_dipakai = int((cur.fetchone() or {}).get('n') or 0) > 0
                if not masih_dipakai:
                    cur2.execute(
                        "UPDATE kamar SET status = 'Tersedia' WHERE id_kamar = %s",
                        (row['id_kamar'],),
                    )
                cur2.execute(
                    "UPDATE pembayaran SET status = 'Ditolak', divalidasi_pada = NOW() "
                    "WHERE id_penyewaan = %s AND status = 'Menunggu Validasi'",
                    (rent_id,),
                )
                judul = 'Pembatalan penyewaan disetujui'
                pesan = f"Pengajuan pembatalan sewa kamar {row['nama_kamar']} telah disetujui admin."
            else:
                prev_status = row.get('status_sebelum_batal') or 'Menunggu Validasi'
                if prev_status not in ('Menunggu Validasi', 'Aktif'):
                    prev_status = 'Menunggu Validasi'
                cur2.execute(
                    "UPDATE penyewaan SET status = %s, status_sebelum_batal = NULL "
                    "WHERE id_penyewaan = %s",
                    (prev_status, rent_id),
                )
                judul = 'Pembatalan penyewaan ditolak'
                pesan = (
                    f"Pengajuan pembatalan sewa kamar {row['nama_kamar']} ditolak admin. "
                    f"Status penyewaan kembali menjadi {prev_status}."
                )

            cur2.execute(
                "INSERT INTO notifikasi(id_user, judul, pesan) VALUES(%s, %s, %s)",
                (row['id_user'], judul, pesan),
            )
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def report(self, start_date, end_date, status='Semua'):
            sql = (
                "SELECT s.id_penyewaan,u.nama,k.nama_kamar,s.tanggal_mulai,s.durasi_bulan,s.total_harga,s.status,"
                "(SELECT COUNT(*) FROM pembayaran pl WHERE pl.id_penyewaan=s.id_penyewaan AND pl.status='Lunas') AS bulan_lunas,"
                "COALESCE(SUM(CASE WHEN p.status='Lunas' AND DATE(p.tanggal_bayar) BETWEEN %s AND %s THEN p.jumlah ELSE 0 END),0) AS pemasukan "
                "FROM penyewaan s JOIN users u ON s.id_user=u.id_user JOIN kamar k ON s.id_kamar=k.id_kamar "
                "LEFT JOIN pembayaran p ON p.id_penyewaan=s.id_penyewaan "
                "WHERE (DATE(s.created_at) BETWEEN %s AND %s OR EXISTS ("
                "SELECT 1 FROM pembayaran px WHERE px.id_penyewaan=s.id_penyewaan AND px.status='Lunas' "
                "AND DATE(px.tanggal_bayar) BETWEEN %s AND %s))"
            )
            params = [start_date, end_date, start_date, end_date, start_date, end_date]
            if status != 'Semua':
                sql += " AND s.status=%s"
                params.append(status)
            sql += (
                " GROUP BY s.id_penyewaan,u.nama,k.nama_kamar,s.tanggal_mulai,s.durasi_bulan,s.total_harga,s.status,s.created_at "
                "ORDER BY s.created_at DESC"
            )
            return self.fetch_all(sql, tuple(params))

    def send_notification(self, title, message, target='Semua User'):
        users = self.fetch_all("SELECT id_user FROM users WHERE role='user' AND aktif=1")
        if target == 'Semua User':
            ids = [u['id_user'] for u in users]
        else:
            ids = [int(target)]
        conn = __import__('model.connectiondb', fromlist=['ConnectionDB']).ConnectionDB.connect()
        try:
            cur = conn.cursor()
            cur.executemany(
                "INSERT INTO notifikasi(id_user,judul,pesan) VALUES(%s,%s,%s)",
                [(uid, title, message) for uid in ids],
            )
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()