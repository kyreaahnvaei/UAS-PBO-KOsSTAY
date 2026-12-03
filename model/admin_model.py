import hashlib
from model.base_model import BaseModel

class AdminModel(BaseModel):
    def login(self, username, password):
        row = self.fetch_one("SELECT * FROM users WHERE username=%s AND role='admin' AND aktif=1", (username,))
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
            SELECT
                COUNT(*) AS total_kamar,
                COALESCE(SUM(status = 'Terisi'), 0) AS terisi,
                COALESCE(SUM(status = 'Tersedia'), 0) AS tersedia
            FROM kamar
        """)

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
            'total_kamar': kamar['total_kamar'],
            'terisi': kamar['terisi'],
            'tersedia': kamar['tersedia'],
            'total_pembayaran': pembayaran['total_pembayaran'],
            'pending': pembayaran['pending'],
            'lunas': pembayaran['lunas'],
            'ditolak': pembayaran['ditolak'],
            'pemasukan': pembayaran['pemasukan']
        }

    def list_users(self, keyword=''):
        key=f"%{keyword}%"
        return self.fetch_all("SELECT id_user,nama,username,no_telepon,role,aktif FROM users WHERE role='user' AND (nama LIKE %s OR username LIKE %s OR no_telepon LIKE %s) ORDER BY id_user DESC", (key,key,key))

    def save_user(self, data, user_id=None):
        if user_id:
            if data.get('password'):
                self.execute("UPDATE users SET nama=%s,username=%s,no_telepon=%s,role=%s,password_hash=%s WHERE id_user=%s", (data['nama'],data['username'],data.get('no_telepon'),data['role'],hashlib.sha256(data['password'].encode()).hexdigest(),user_id))
            else:
                self.execute("UPDATE users SET nama=%s,username=%s,no_telepon=%s,role=%s WHERE id_user=%s", (data['nama'],data['username'],data.get('no_telepon'),data['role'],user_id))
            return user_id
        if not data.get('password'): raise ValueError('Password wajib diisi untuk user baru.')
        return self.execute("INSERT INTO users(nama,username,no_telepon,role,password_hash) VALUES(%s,%s,%s,%s,%s)", (data['nama'],data['username'],data.get('no_telepon'),data['role'],hashlib.sha256(data['password'].encode()).hexdigest()))[0]

    def delete_user(self, user_id):
        self.execute("UPDATE users SET aktif=0 WHERE id_user=%s AND role='user'", (user_id,))

    def list_rooms(self, keyword=''):
        key=f"%{keyword}%"
        return self.fetch_all("SELECT * FROM kamar WHERE nama_kamar LIKE %s OR tipe LIKE %s ORDER BY id_kamar DESC", (key,key))

    def save_room(self, data, room_id=None):
        vals=(data['nama_kamar'],data['tipe'],data['status'],data['harga'],data.get('fasilitas',''),data.get('deskripsi',''))
        if room_id:
            self.execute("UPDATE kamar SET nama_kamar=%s,tipe=%s,status=%s,harga_per_bulan=%s,fasilitas=%s,deskripsi=%s WHERE id_kamar=%s", vals+(room_id,)); return room_id
        return self.execute("INSERT INTO kamar(nama_kamar,tipe,status,harga_per_bulan,fasilitas,deskripsi) VALUES(%s,%s,%s,%s,%s,%s)", vals)[0]

    def delete_room(self, room_id):
        self.execute("DELETE FROM kamar WHERE id_kamar=%s AND status='Tersedia'", (room_id,))

    def list_pending_payments(self):
        return self.fetch_all("SELECT p.id_pembayaran,p.tanggal_bayar,p.jumlah,p.metode,p.status,u.nama,k.nama_kamar,s.id_penyewaan,p.periode_bulan FROM pembayaran p JOIN penyewaan s ON p.id_penyewaan=s.id_penyewaan JOIN users u ON s.id_user=u.id_user JOIN kamar k ON s.id_kamar=k.id_kamar WHERE p.status='Menunggu Validasi' ORDER BY p.tanggal_bayar")

    def validate_payment(self, payment_id, accepted):
        from model.connectiondb import ConnectionDB
        conn=ConnectionDB.connect()
        try:
            cur=conn.cursor(dictionary=True)
            cur.execute("SELECT p.id_penyewaan,s.id_kamar,s.status status_sewa FROM pembayaran p JOIN penyewaan s ON p.id_penyewaan=s.id_penyewaan WHERE p.id_pembayaran=%s FOR UPDATE",(payment_id,))
            row=cur.fetchone()
            if not row: raise ValueError('Data pembayaran tidak ditemukan.')
            status='Lunas' if accepted else 'Ditolak'
            cur2=conn.cursor()
            cur2.execute("UPDATE pembayaran SET status=%s,divalidasi_pada=NOW() WHERE id_pembayaran=%s",(status,payment_id))
            if accepted:
                cur2.execute("UPDATE penyewaan SET status='Aktif' WHERE id_penyewaan=%s AND status='Menunggu Validasi'",(row['id_penyewaan'],))
                cur2.execute("UPDATE kamar SET status='Terisi' WHERE id_kamar=%s",(row['id_kamar'],))
            elif row['status_sewa']=='Menunggu Validasi':
                cur2.execute("UPDATE penyewaan SET status='Dibatalkan' WHERE id_penyewaan=%s AND status='Menunggu Validasi'",(row['id_penyewaan'],))
                cur2.execute("UPDATE kamar SET status='Tersedia' WHERE id_kamar=%s AND status='Dipesan'",(row['id_kamar'],))
            conn.commit()
        except Exception:
            conn.rollback(); raise
        finally:
            conn.close()

   
    
    def report(self, start_date, end_date, status='Semua'):
        sql = """
            SELECT
                s.id_penyewaan,
                u.nama,
                k.nama_kamar,
                s.tanggal_mulai,
                s.durasi_bulan,
                s.total_harga,
                s.status,
                LEAST(
                    COALESCE(s.total_harga, 0),
                    COALESCE((
                        SELECT SUM(p.jumlah)
                        FROM pembayaran p
                        WHERE p.id_penyewaan = s.id_penyewaan
                        AND p.status = 'Lunas'
                    ), 0)
                ) AS pemasukan
            FROM penyewaan s
            JOIN users u ON s.id_user = u.id_user
            JOIN kamar k ON s.id_kamar = k.id_kamar
            WHERE s.created_at >= %s
            AND s.created_at < DATE_ADD(%s, INTERVAL 1 DAY)
        """

        params = [start_date, end_date]

        if status != 'Semua':
            sql += " AND s.status = %s"
            params.append(status)

        sql += " ORDER BY s.created_at DESC"

        return self.fetch_all(sql, tuple(params))



    def send_notification(self, title, message, target='Semua User'):
        users=self.fetch_all("SELECT id_user FROM users WHERE role='user' AND aktif=1")
        if target=='Semua User': ids=[u['id_user'] for u in users]
        else: ids=[int(target)]
        conn=__import__('model.connectiondb',fromlist=['ConnectionDB']).ConnectionDB.connect()
        try:
            cur=conn.cursor()
            cur.executemany("INSERT INTO notifikasi(id_user,judul,pesan) VALUES(%s,%s,%s)",[(uid,title,message) for uid in ids])
            conn.commit()
        except Exception: conn.rollback(); raise
        finally: conn.close()
