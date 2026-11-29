from model.base_model import BaseModel
class NotifikasiModel(BaseModel):
    def list_user(self,user_id): return self.fetch_all("SELECT * FROM notifikasi WHERE id_user=%s ORDER BY dibuat_pada DESC",(user_id,))
    def mark_read(self,user_id): self.execute("UPDATE notifikasi SET dibaca=1 WHERE id_user=%s",(user_id,))
