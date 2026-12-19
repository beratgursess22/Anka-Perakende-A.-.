-- Zorunlu kontrol görünümleri (STANDARTLAR.md §3) ve denetim görünümleri.
-- Görünümler sorgu anında hesaplanır; yeni yükleme sonrası kendiliğinden günceldir.
-- Tutarlar fact hassasiyetinde (4 hane) verilir; 2 haneye yuvarlama yalnız gösterimde yapılır.

CREATE OR REPLACE VIEW v_kontrol_aylik AS
SELECT t.ay_baslangic AS ay,
       CAST(sum(f.net_tutar_tl) AS DECIMAL(18,4)) AS net_satis
FROM fact_satis f JOIN dim_tarih t USING (tarih_key)
GROUP BY t.ay_baslangic;

CREATE OR REPLACE VIEW v_kontrol_sube_ay AS
SELECT t.ay_baslangic AS ay, s.sube_kodu,
       CAST(sum(f.net_tutar_tl) AS DECIMAL(18,4)) AS net_satis
FROM fact_satis f JOIN dim_tarih t USING (tarih_key) JOIN dim_sube s USING (sube_key)
GROUP BY t.ay_baslangic, s.sube_kodu;

CREATE OR REPLACE VIEW v_kontrol_islem AS
SELECT t.ay_baslangic AS ay, f.islem_tipi, count(*) AS satir_sayisi
FROM fact_satis f JOIN dim_tarih t USING (tarih_key)
GROUP BY t.ay_baslangic, f.islem_tipi;

CREATE OR REPLACE VIEW v_kontrol_urun AS
SELECT urun_kodu FROM dim_urun;

CREATE OR REPLACE VIEW v_kontrol_musteri AS
SELECT musteri_no FROM musteri_esleme;

-- Gün başına tek satır tatil: dim_tarih bayrakları bundan güncellenir, satışlar çoğalmaz.
CREATE OR REPLACE VIEW v_tatil_gunluk AS
SELECT tarih,
       string_agg(tatil_adi, '; ' ORDER BY tatil_adi) AS tatil_adi,
       string_agg(tur, '; ' ORDER BY tatil_adi) AS tatil_turu,
       count(*) AS tatil_sayisi
FROM ref_tatil
GROUP BY tarih;

-- Aşağıdaki iki görünüm her zaman BOŞ olmalıdır (FOREIGN KEY ile korunamayan kurallar).
CREATE OR REPLACE VIEW v_kalite_iade_bagi AS
SELECT i.satis_key, i.siparis_no, i.satir_no
FROM fact_satis i LEFT JOIN fact_satis s ON s.satis_key = i.orijinal_satis_key
WHERE i.islem_tipi = 'IADE'
  AND (s.satis_key IS NULL OR s.islem_tipi <> 'SATIS'
       OR s.siparis_no <> i.siparis_no OR s.satir_no <> i.satir_no OR s.urun_key <> i.urun_key);

CREATE OR REPLACE VIEW v_kalite_iade_asimi AS
SELECT s.satis_key, s.siparis_no, s.satir_no, s.adet AS satilan, sum(i.adet) AS iade_edilen
FROM fact_satis s JOIN fact_satis i ON i.orijinal_satis_key = s.satis_key
GROUP BY s.satis_key, s.siparis_no, s.satir_no, s.adet
HAVING sum(i.adet) > s.adet;

-- Dosya ve ay başına yüklenen tutar (yükleme etkisi).
CREATE OR REPLACE VIEW v_etl_etki AS
SELECT d.calistirma_key, d.dosya_adi, t.ay_baslangic AS ay, count(*) AS satir_sayisi,
       sum(f.net_tutar_tl) AS eklenen,
       sum(f.net_tutar_tl) FILTER (WHERE f.uyari_seviyesi = 'kritik') AS kritik_eklenen
FROM fact_satis f
JOIN etl_kaynak_dosya d USING (dosya_key)
JOIN dim_tarih t USING (tarih_key)
GROUP BY d.calistirma_key, d.dosya_adi, t.ay_baslangic;

-- Boş olmalıdır: boyutlarda tablo düzeyi CHECK yerine geçer.
CREATE OR REPLACE VIEW v_kalite_boyut AS
SELECT 'dim_musteri' AS tablo, musteri_key AS anahtar FROM dim_musteri
WHERE (uye_turu = 'KAYITLI') <> (kisi_no IS NOT NULL AND musteri_key > 0)
   OR (uye_turu = 'ANONIM') <> (musteri_key = -1)
   OR (uye_turu = 'BILINMEYEN') <> (musteri_key = -2)
UNION ALL
SELECT 'dim_tarih', tarih_key FROM dim_tarih
WHERE resmi_tatil <> (tatil_sayisi > 0)
   OR tarih_key <> year(tarih) * 10000 + month(tarih) * 100 + day(tarih);
