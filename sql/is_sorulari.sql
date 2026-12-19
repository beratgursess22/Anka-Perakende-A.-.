-- Grup 08 iş soruları (BENIOKU.md). Her sorgu "-- name:" ile başlar.
-- Cevaplar Aşama 4'te bu sorgulardan üretilecek; burada yalnız model doğrulanır.

-- name: s1
SELECT s.sube_kodu, round(sum(f.net_tutar_tl), 2) AS net_satis_tl
FROM fact_satis f JOIN dim_tarih t USING (tarih_key) JOIN dim_sube s USING (sube_key)
WHERE t.yil = 2024
GROUP BY s.sube_kodu
ORDER BY net_satis_tl DESC, s.sube_kodu
LIMIT 1;

-- name: s2
WITH kategori AS (
    SELECT u.kategori,
           sum(f.net_tutar_tl) FILTER (WHERE t.yil = 2023) AS onceki,
           sum(f.net_tutar_tl) FILTER (WHERE t.yil = 2024) AS sonraki
    FROM fact_satis f
    JOIN dim_tarih t USING (tarih_key) JOIN dim_sube s USING (sube_key) JOIN dim_urun u USING (urun_key)
    WHERE s.sehir = 'İzmir' AND t.ceyrek = 2 AND t.yil IN (2023, 2024)
    GROUP BY u.kategori
)
SELECT kategori, round((sonraki - onceki) / onceki * 100, 2) AS artis_yuzde
FROM kategori
WHERE onceki > 0 AND sonraki IS NOT NULL
ORDER BY artis_yuzde DESC, kategori
LIMIT 1;

-- name: s3
WITH siparis AS (
    SELECT f.siparis_no, sum(f.net_tutar_tl) AS tutar
    FROM fact_satis f JOIN dim_tarih t USING (tarih_key) JOIN dim_musteri m USING (musteri_key)
    WHERE f.islem_tipi = 'SATIS' AND t.yil = 2024 AND m.segment = 'Öğrenci'
    GROUP BY f.siparis_no
)
SELECT round(avg(tutar), 2) AS ortalama_siparis_tl FROM siparis;

-- name: s4
WITH kategori AS (
    SELECT u.kategori,
           sum(f.net_tutar_tl) FILTER (WHERE f.islem_tipi = 'SATIS') AS satis,
           coalesce(-sum(f.net_tutar_tl) FILTER (WHERE f.islem_tipi = 'IADE'), 0) AS iade
    FROM fact_satis f JOIN dim_tarih t USING (tarih_key) JOIN dim_urun u USING (urun_key)
    WHERE t.tarih BETWEEN DATE '2023-01-01' AND DATE '2025-06-30'
    GROUP BY u.kategori
)
SELECT kategori, round(iade / satis * 100, 2) AS iade_orani_yuzde
FROM kategori
WHERE satis > 0
ORDER BY iade_orani_yuzde DESC, kategori
LIMIT 1;

-- name: s5
WITH gunluk AS (
    SELECT t.tarih, t.resmi_tatil, coalesce(sum(f.net_tutar_tl), 0) AS net
    FROM dim_tarih t LEFT JOIN fact_satis f USING (tarih_key)
    WHERE t.yil = 2024
    GROUP BY t.tarih, t.resmi_tatil
), ortalama AS (
    SELECT avg(net) FILTER (WHERE resmi_tatil) AS tatil,
           avg(net) FILTER (WHERE NOT resmi_tatil) AS normal
    FROM gunluk
)
SELECT round((tatil - normal) / normal * 100, 2) AS fark_yuzde FROM ortalama;

-- name: s6
SELECT count(DISTINCT CASE m.uye_turu WHEN 'KAYITLI' THEN 'K' || f.musteri_key
                                      ELSE 'C' || f.crm_musteri_no END) AS tekil_musteri
FROM fact_satis f JOIN dim_tarih t USING (tarih_key) JOIN dim_musteri m USING (musteri_key)
WHERE f.islem_tipi = 'SATIS' AND t.yil = 2024 AND m.uye_turu <> 'ANONIM';
