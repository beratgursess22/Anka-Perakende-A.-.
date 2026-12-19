"""Ambarda bulunanları temizleme katmanının okuduğu biçimde geri verir."""
import hashlib

import duckdb
import pandas as pd

HISTORY_FILE = "__ambar__"
RAW_COLUMNS = ["siparis_no", "satir_no", "tarih", "sube_kodu", "musteri_id", "urun_kodu",
               "islem_tipi", "adet", "birim_fiyat", "para_birimi", "indirim_orani", "odeme_tipi"]


def digest(values) -> str:
    return hashlib.sha256("\x1f".join(map(str, values)).encode("utf-8")).hexdigest()


def known_references(con: duckdb.DuckDBPyConnection) -> dict[str, pd.DataFrame]:
    queries = {
        "urunler": "SELECT urun_kodu FROM dim_urun",
        "subeler": "SELECT sube_kodu, sube_adi FROM dim_sube",
        "musteriler": """
            SELECT 'MUS-' || lpad(CAST(musteri_no AS VARCHAR), 6, '0') AS musteri_no,
                   ad_soyad_ham AS ad_soyad, segment_ham AS segment, kayit_tarihi_ham AS kayit_tarihi,
                   dogum_yili, cinsiyet, eposta_ham AS "iletisim.eposta",
                   telefon_ham AS "iletisim.telefon", sehir_ham AS "adres.sehir", ulke AS "adres.ulke"
            FROM musteri_esleme ORDER BY musteri_no""",
        "doviz_kurlari": "SELECT donem, CAST(usd_try AS VARCHAR) AS usd_try_ortalama FROM ref_kur",
        "resmi_tatiller": "SELECT strftime(tarih, '%Y-%m-%d') AS tarih, tatil_adi, tur FROM ref_tatil",
    }
    frames = {name: con.execute(sql).df() for name, sql in queries.items()}
    return {name: frame for name, frame in frames.items() if not frame.empty}


def history_rows(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    """Kabul edilmiş satışlar ham dosya biçiminde; ``_kaynak_satir`` alanı ``satis_key`` taşır."""
    frame = con.execute("""
        SELECT f.siparis_no, CAST(f.satir_no AS VARCHAR) AS satir_no,
               CASE WHEN f.saat_biliniyor THEN strftime(f.islem_zamani, '%Y-%m-%d %H:%M:%S')
                    ELSE strftime(f.islem_zamani, '%Y-%m-%d') END AS tarih,
               s.sube_kodu, coalesce(CAST(f.crm_musteri_no AS VARCHAR), 'ANONIM') AS musteri_id,
               u.urun_kodu, f.islem_tipi, CAST(f.adet AS VARCHAR) AS adet,
               CAST(f.birim_fiyat_ham AS VARCHAR) AS birim_fiyat, f.para_birimi,
               CAST(f.indirim_orani AS VARCHAR) AS indirim_orani, f.odeme_tipi,
               f.satis_key AS _kaynak_satir
        FROM fact_satis f JOIN dim_sube s USING (sube_key) JOIN dim_urun u USING (urun_key)
        ORDER BY f.satis_key""").df()
    return frame.assign(_kaynak_dosya=HISTORY_FILE, _gecmis=True, _dosya_key=None)


def waiting_rows(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    """Referans bekleyen reddedilmiş satırlar (K11); ``_red_key`` ile izlenir."""
    columns = ", ".join(RAW_COLUMNS)
    frame = con.execute(f"""
        SELECT {columns}, r.kaynak_satir AS _kaynak_satir, d.dosya_adi AS _kaynak_dosya,
               r.dosya_key AS _dosya_key, r.icerik_ozeti AS _ham_ozet
        FROM etl_red r JOIN etl_kaynak_dosya d USING (dosya_key)
        WHERE r.durum = 'reddedildi' AND r.cozum_durumu = 'bekliyor' ORDER BY r.red_key""").df()
    return frame.assign(_gecmis=False)
