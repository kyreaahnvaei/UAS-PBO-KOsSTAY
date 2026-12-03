from model.base_model import BaseModel
class PembayaranModel(BaseModel):
    def list_user(self,user_id):
        return self.fetch_all("SELECT p.*,k.nama_kamar FROM pembayaran p JOIN penyewaan s ON p.id_penyewaan=s.id_penyewaan JOIN kamar k ON s.id_kamar=k.id_kamar WHERE s.id_user=%s ORDER BY p.tanggal_bayar DESC",(user_id,))
    def unpaid_rentals(self,user_id):
        return self.fetch_all("SELECT s.id_penyewaan,s.total_harga,s.durasi_bulan,k.nama_kamar FROM penyewaan s JOIN kamar k ON s.id_kamar=k.id_kamar WHERE s.id_user=%s AND s.status IN ('Menunggu Validasi','Aktif') ORDER BY s.created_at DESC",(user_id,))
    def pay(self,user_id,rent_id,period,method):
        conn=__import__('model.connectiondb',fromlist=['ConnectionDB']).ConnectionDB.connect()
        try:
            cur=conn.cursor(dictionary=True)
            cur.execute("SELECT s.total_harga,s.durasi_bulan,s.status FROM penyewaan s WHERE s.id_penyewaan=%s AND s.id_user=%s FOR UPDATE",(rent_id,user_id)); s=cur.fetchone()
            if not s: raise ValueError('Penyewaan tidak ditemukan.')
            if s['status'] not in ('Menunggu Validasi','Aktif'): raise ValueError('Penyewaan ini tidak dapat dibayar.')
            if period<1 or period>s['durasi_bulan']: raise ValueError(f"Periode bulan harus 1 sampai {s['durasi_bulan']}.")
            cur.execute("SELECT id_pembayaran,status FROM pembayaran WHERE id_penyewaan=%s AND periode_bulan=%s ORDER BY id_pembayaran DESC",(rent_id,period)); old=cur.fetchone()
            monthly=s['total_harga']/max(1,s['durasi_bulan'])
            cur2=conn.cursor()
            if old and old['status']!='Ditolak': raise ValueError('Pembayaran untuk periode ini sudah pernah dibuat.')
            if old:   # sebelumnya ditolak admin -> boleh bayar ulang
                cur2.execute("UPDATE pembayaran SET jumlah=%s,metode=%s,status='Menunggu Validasi',tanggal_bayar=NOW(),divalidasi_pada=NULL WHERE id_pembayaran=%s",(monthly,method,old['id_pembayaran']))
                conn.commit(); return old['id_pembayaran']
            cur2.execute("INSERT INTO pembayaran(id_penyewaan,periode_bulan,jumlah,metode,status) VALUES(%s,%s,%s,%s,'Menunggu Validasi')",(rent_id,period,monthly,method))
            conn.commit(); return cur2.lastrowid
        except Exception: conn.rollback(); raise
        finally: conn.close()
    def next_period(self,rent_id):
        """Periode bulan terkecil yang belum dibayar (Lunas / Menunggu Validasi dianggap sudah dibayar).
        None bila semua periode sudah dibayar."""
        s=self.fetch_one("SELECT durasi_bulan FROM penyewaan WHERE id_penyewaan=%s",(rent_id,))
        if not s: return None
        paid={int(x['periode_bulan']) for x in self.fetch_all("SELECT periode_bulan FROM pembayaran WHERE id_penyewaan=%s AND status IN ('Lunas','Menunggu Validasi')",(rent_id,)) if x['periode_bulan'] is not None}
        for per in range(1,int(s['durasi_bulan'])+1):
            if per not in paid: return per
        return None
    def next_bill(self,user_id):
        """Tagihan aktif berikutnya milik user (periode terkecil yang belum dibayar).
        None bila tidak ada tagihan."""
        rents=self.fetch_all("SELECT s.id_penyewaan,s.total_harga,s.durasi_bulan,s.tanggal_mulai,k.nama_kamar FROM penyewaan s JOIN kamar k ON s.id_kamar=k.id_kamar WHERE s.id_user=%s AND s.status IN ('Menunggu Validasi','Aktif') ORDER BY s.tanggal_mulai,s.id_penyewaan",(user_id,))
        for r in rents:
            paid={int(x['periode_bulan']) for x in self.fetch_all("SELECT periode_bulan FROM pembayaran WHERE id_penyewaan=%s AND status IN ('Lunas','Menunggu Validasi')",(r['id_penyewaan'],)) if x['periode_bulan'] is not None}
            for per in range(1,int(r['durasi_bulan'])+1):
                if per not in paid:
                    return {'id_penyewaan':r['id_penyewaan'],'periode':per,'jumlah':float(r['total_harga'])/max(1,int(r['durasi_bulan'])),'mulai':r['tanggal_mulai'],'nama_kamar':r['nama_kamar']}
        return None