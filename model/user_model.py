import hashlib
from model.base_model import BaseModel
class UserModel(BaseModel):
    def login(self, username, password):
        row=self.fetch_one("SELECT * FROM users WHERE username=%s AND role='user' AND aktif=1",(username,))
        if row and row['password_hash']==hashlib.sha256(password.encode()).hexdigest(): return row
        return None
    def get_profile(self,user_id):
        return self.fetch_one("SELECT id_user,nama,username,no_telepon,role FROM users WHERE id_user=%s",(user_id,))
    def update_profile(self,user_id,nama,username,phone,password=''):
        if password:
            self.execute("UPDATE users SET nama=%s,username=%s,no_telepon=%s,password_hash=%s WHERE id_user=%s",(nama,username,phone,hashlib.sha256(password.encode()).hexdigest(),user_id))
        else:
            self.execute("UPDATE users SET nama=%s,username=%s,no_telepon=%s WHERE id_user=%s",(nama,username,phone,user_id))
    def dashboard(self,user_id):
        return self.fetch_one("SELECT COUNT(*) total_sewa, SUM(status='Aktif') aktif FROM penyewaan WHERE id_user=%s",(user_id,))
