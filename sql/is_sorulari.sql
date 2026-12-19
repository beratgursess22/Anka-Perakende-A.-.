-- Grup 08 iş soruları (BENIOKU.md). Her sorgu "-- name:" ile başlar.
-- cevaplar.json, docs/is_sorulari.md ve dashboard bu dosyayı kullanır (src/analytics/answers.py).
-- İlk sütun(lar) cevaptır, sonrakiler açıklayıcıdır. "LIMIT 1" kaldırılınca sıralamanın tamamı gelir.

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

-- name: s2_tl
WITH kategori AS (
    SELECT u.kategori,
           sum(f.net_tutar_tl) FILTER (WHERE t.yil = 2023) AS onceki,
           sum(f.net_tutar_tl) FILTER (WHERE t.yil = 2024) AS sonraki
    FROM fact_satis f
    JOIN dim_tarih t USING (tarih_key) JOIN dim_sube s USING (sube_key) JOIN dim_urun u USING (urun_key)
    WHERE s.sehir = 'İzmir' AND t.ceyrek = 2 AND t.yil IN (2023, 2024)
    GROUP BY u.kategori
)
SELECT kategori, round(sonraki - onceki, 2) AS artis_tl,
       round((sonraki - onceki) / onceki * 100, 2) AS artis_yuzde
FROM kategori
WHERE onceki > 0 AND sonraki IS NOT NULL
ORDER BY artis_tl DESC, kategori
LIMIT 1;

-- name: s3
WITH siparis AS (
    SELECT f.siparis_no, sum(f.net_tutar_tl) AS tutar
    FROM fact_satis f JOIN dim_tarih t USING (tarih_key) JOIN dim_musteri m USING (musteri_key)
    WHERE f.islem_tipi = 'SATIS' AND t.yil = 2024 AND m.segment = 'Öğrenci'
    GROUP BY f.siparis_no
)
SELECT round(avg(tutar), 2) AS ortalama_siparis_tl, count(*) AS siparis_sayisi FROM siparis;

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
           avg(net) FILTER (WHERE NOT resmi_tatil) AS normal,
           count(*) FILTER (WHERE resmi_tatil) AS tatil_gun,
           count(*) FILTER (WHERE NOT resmi_tatil) AS normal_gun
    FROM gunluk
)
SELECT round((tatil - normal) / normal * 100, 2) AS fark_yuzde, round(tatil, 2) AS tatil_ortalama,
       round(normal, 2) AS normal_ortalama, tatil_gun, normal_gun
FROM ortalama;

-- name: s6
SELECT count(DISTINCT f.musteri_key) AS tekil_musteri
FROM fact_satis f JOIN dim_tarih t USING (tarih_key) JOIN dim_musteri m USING (musteri_key)
WHERE f.islem_tipi = 'SATIS' AND t.yil = 2024 AND m.uye_turu = 'KAYITLI';  -- K13: anonim ve CRM'de doğrulanmamış numaralar sayılmaz
