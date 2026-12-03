from model.base_model import BaseModel


class PembayaranModel(BaseModel):
    def list_user(self, user_id):
        return self.fetch_all(
            """SELECT p.*, k.nama_kamar
               FROM pembayaran p
               JOIN penyewaan s ON p.id_penyewaan=s.id_penyewaan
               JOIN kamar k ON s.id_kamar=k.id_kamar
               WHERE s.id_user=%s
               ORDER BY p.tanggal_bayar DESC""",
            (user_id,)
        )

    def unpaid_rentals(self, user_id):
        return self.fetch_all("""
            SELECT
                s.id_penyewaan,
                s.total_harga,
                s.durasi_bulan,
                k.nama_kamar
            FROM penyewaan s
            JOIN kamar k ON s.id_kamar = k.id_kamar
            WHERE s.id_user = %s
            AND s.status IN ('Menunggu Validasi', 'Aktif')
            AND (
                SELECT COUNT(DISTINCT p.periode_bulan)
                FROM pembayaran p
                WHERE p.id_penyewaan = s.id_penyewaan
                AND p.status = 'Lunas'
                AND p.periode_bulan BETWEEN 1 AND s.durasi_bulan
            ) < s.durasi_bulan
            ORDER BY s.created_at DESC
        """, (user_id,))

    
    def pay(self, user_id, rent_id, period, method):
        from model.connectiondb import ConnectionDB

        period = int(period)
        conn = ConnectionDB.connect()

        try:
            cur = conn.cursor(dictionary=True)

            # 1. Ambil dan kunci data penyewaan
            cur.execute(
                """
                SELECT total_harga, durasi_bulan, status
                FROM penyewaan
                WHERE id_penyewaan=%s AND id_user=%s
                FOR UPDATE
                """,
                (rent_id, user_id)
            )

            rental = cur.fetchone()

            if not rental:
                raise ValueError('Penyewaan tidak ditemukan.')

            if rental['status'] not in ('Menunggu Validasi', 'Aktif'):
                raise ValueError('Penyewaan ini tidak dapat dibayar.')

            duration = int(rental['durasi_bulan'])

            # 2. Validasi periode pembayaran
            if period < 1 or period > duration:
                raise ValueError(
                    f'Periode pembayaran hanya tersedia dari bulan 1 sampai {duration}.'
                )

            # 3. Ambil riwayat pembayaran
            cur.execute(
                """
                SELECT id_pembayaran, periode_bulan, status
                FROM pembayaran
                WHERE id_penyewaan=%s
                FOR UPDATE
                """,
                (rent_id,)
            )

            payment_rows = cur.fetchall()
            

            # Hanya hitung periode yang benar-benar berada
            # dalam rentang durasi penyewaan.
            paid_periods = {
                int(row['periode_bulan'])
                for row in payment_rows
                if row['status'] == 'Lunas'
                and 1 <= int(row['periode_bulan']) <= duration
            }
            

            # 4. Pastikan seluruh periode yang sah sudah lunas
            all_periods_paid = all(
                month in paid_periods
                for month in range(1, duration + 1)
            )

            if all_periods_paid:
                raise ValueError(
                    'Seluruh masa sewa sudah lunas. '
                    'Tidak dapat melakukan pembayaran lagi.'
                )

            # 5. Pastikan periode sebelumnya sudah lunas
            for month in range(1, period):
                if month not in paid_periods:
                    raise ValueError(
                        f'Bayar dan tunggu validasi bulan ke-{month} terlebih dahulu.'
                    )

            # 6. Periksa pembayaran pada periode yang dipilih
            existing = next(
                (
                    row for row in payment_rows
                    if int(row['periode_bulan']) == period
                ),
                None
            )

            monthly_amount = rental['total_harga'] / duration
            cur2 = conn.cursor()

            if existing:
                if existing['status'] == 'Lunas':
                    raise ValueError(
                        f'Pembayaran bulan ke-{period} sudah lunas.'
                    )

                if existing['status'] == 'Menunggu Validasi':
                    raise ValueError(
                        f'Pembayaran bulan ke-{period} masih menunggu validasi admin.'
                    )

                if existing['status'] == 'Ditolak':
                    cur2.execute(
                        """
                        UPDATE pembayaran
                        SET jumlah=%s,
                            metode=%s,
                            status='Menunggu Validasi',
                            tanggal_bayar=NOW(),
                            divalidasi_pada=NULL
                        WHERE id_pembayaran=%s
                        """,
                        (
                            monthly_amount,
                            method,
                            existing['id_pembayaran']
                        )
                    )
                else:
                    raise ValueError('Status pembayaran tidak dikenali.')

            else:
                cur2.execute(
                    """
                    INSERT INTO pembayaran
                    (
                        id_penyewaan,
                        periode_bulan,
                        jumlah,
                        metode,
                        status
                    )
                    VALUES (%s, %s, %s, %s, 'Menunggu Validasi')
                    """,
                    (rent_id, period, monthly_amount, method)
                )

            conn.commit()

        except Exception:
            conn.rollback()
            raise

        finally:
            conn.close()
