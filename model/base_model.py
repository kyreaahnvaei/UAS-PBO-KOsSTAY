from model.connectiondb import ConnectionDB

class BaseModel:
    def fetch_all(self, sql, params=()):
        conn = ConnectionDB.connect()
        try:
            cur = conn.cursor(dictionary=True)
            cur.execute(sql, params)
            return cur.fetchall()
        finally:
            cur.close(); conn.close()

    def fetch_one(self, sql, params=()):
        conn = ConnectionDB.connect()
        try:
            cur = conn.cursor(dictionary=True)
            cur.execute(sql, params)
            return cur.fetchone()
        finally:
            cur.close(); conn.close()

    def execute(self, sql, params=()):
        conn = ConnectionDB.connect()
        try:
            cur = conn.cursor()
            cur.execute(sql, params)
            conn.commit()
            return cur.lastrowid, cur.rowcount
        except Exception:
            conn.rollback(); raise
        finally:
            cur.close(); conn.close()
