from model.base_model import BaseModel
from model.connectiondb import ConnectionDB
class PenyewaanModel(BaseModel):
    def list_user(self,user_id):
        return self.fetch_all("SELECT s.*,k.nama_kamar,k.tipe FROM penyewaan s JOIN kamar k ON s.id_kamar=k.id_kamar WHERE s.id_user=%s ORDER BY s.created_at DESC",(user_id,))
    def create(self,user_id,room_id,start_date,duration):
        duration=int(duration)
        if duration<1 or duration>24: raise ValueError('Durasi sewa harus 1 sampai 24 bulan.')
        conn=ConnectionDB.connect()
        try:
            cur=conn.cursor(dictionary=True)
            cur.execute("SELECT * FROM kamar WHERE id_kamar=%s FOR UPDATE",(room_id,)); room=cur.fetchone()
            if not room: raise ValueError('Kamar tidak ditemukan.')
            if room['status']!='Tersedia':
                raise ValueError({'Terisi':'Maaf, kamar ini sudah terisi.','Dipesan':'Maaf, kamar ini sedang dipesan penghuni lain.','Perbaikan':'Maaf, kamar ini sedang dalam perbaikan.'}.get(room['status'],'Maaf, kamar ini sedang tidak tersedia.'))
            total=int(room['harga_per_bulan'])*duration
            cur2=conn.cursor()
            cur2.execute("INSERT INTO penyewaan(id_user,id_kamar,tanggal_mulai,durasi_bulan,total_harga,status) VALUES(%s,%s,%s,%s,%s,'Menunggu Validasi')",(user_id,room_id,start_date,duration,total))
            rent_id=cur2.lastrowid
            cur2.execute("UPDATE kamar SET status='Dipesan' WHERE id_kamar=%s",(room_id,))
            conn.commit(); return rent_id,total
        except Exception: conn.rollback(); raise
        finally: conn.close()