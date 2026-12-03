from model.base_model import BaseModel
class KamarModel(BaseModel):
    def katalog(self, tipe='Semua', min_harga=0, max_harga=999999999):
        sql="SELECT * FROM kamar WHERE harga_per_bulan BETWEEN %s AND %s"; args=[min_harga,max_harga]
        if tipe and tipe!='Semua': sql+=' AND tipe=%s'; args.append(tipe)
        return self.fetch_all(sql+" ORDER BY (status='Tersedia') DESC, harga_per_bulan",tuple(args))
    def detail(self,room_id): return self.fetch_one("SELECT * FROM kamar WHERE id_kamar=%s",(room_id,))