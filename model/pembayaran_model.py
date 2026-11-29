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
            cur.execute("SELECT id_pembayaran FROM pembayaran WHERE id_penyewaan=%s AND periode_bulan=%s",(rent_id,period))
            if cur.fetchone(): raise ValueError('Pembayaran untuk periode ini sudah pernah dibuat.')
            cur2=conn.cursor(); cur2.execute("INSERT INTO pembayaran(id_penyewaan,periode_bulan,jumlah,metode,status) VALUES(%s,%s,%s,%s,'Menunggu Validasi')",(rent_id,period,(s['total_harga']/max(1,s['durasi_bulan'])),method))
            conn.commit(); return cur2.lastrowid
        except Exception: conn.rollback(); raise
        finally: conn.close()
