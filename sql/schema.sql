-- Anka Perakende yıldız şeması (DuckDB). Tekrar çalıştırılabilir: hiçbir tabloyu silmez,
-- var olan veriye dokunmaz. Sütun açıklamaları docs/data_model.md dosyasına buradan üretilir.
-- fact_tahmin burada YOKTUR; tahmin.py sql/tahmin_schema.sql ile oluşturur.
-- orijinal_satis_key ve denetim tablolarındaki satis_key bilinçli olarak FOREIGN KEY değildir:
-- DuckDB, başka satırdan başvurulan fact satırının anahtar sütunlarını güncelletmiyor.

CREATE SEQUENCE IF NOT EXISTS seq_urun;
CREATE SEQUENCE IF NOT EXISTS seq_sube;
CREATE SEQUENCE IF NOT EXISTS seq_musteri;
CREATE SEQUENCE IF NOT EXISTS seq_satis;
CREATE SEQUENCE IF NOT EXISTS seq_calistirma;
CREATE SEQUENCE IF NOT EXISTS seq_dosya;
CREATE SEQUENCE IF NOT EXISTS seq_red;
CREATE SEQUENCE IF NOT EXISTS seq_cakisma;
CREATE SEQUENCE IF NOT EXISTS seq_duzeltme;
CREATE SEQUENCE IF NOT EXISTS seq_uyari;

-- ---------------------------------------------------------------- Boyutlar

CREATE TABLE IF NOT EXISTS dim_tarih (
    tarih_key INTEGER PRIMARY KEY, -- yyyymmdd biçiminde anahtar
    tarih DATE NOT NULL UNIQUE, -- takvim günü (doğal anahtar)
    yil INTEGER NOT NULL, -- yıl
    ceyrek INTEGER NOT NULL CHECK (ceyrek BETWEEN 1 AND 4), -- çeyrek
    ay INTEGER NOT NULL CHECK (ay BETWEEN 1 AND 12), -- ay numarası
    ay_baslangic DATE NOT NULL, -- ayın ilk günü (kontrol görünümlerinin ay alanı)
    ay_adi VARCHAR NOT NULL, -- Türkçe ay adı
    gun INTEGER NOT NULL, -- ayın günü
    haftanin_gunu INTEGER NOT NULL CHECK (haftanin_gunu BETWEEN 1 AND 7), -- 1 = pazartesi
    hafta_sonu BOOLEAN NOT NULL, -- cumartesi veya pazar
    resmi_tatil BOOLEAN NOT NULL DEFAULT FALSE, -- resmî tatil bayrağı
    tatil_adi VARCHAR, -- aynı gündeki adlar "; " ile
    tatil_turu VARCHAR, -- aynı gündeki türler "; " ile
    tatil_sayisi INTEGER NOT NULL DEFAULT 0 CHECK (tatil_sayisi >= 0), -- gündeki tatil sayısı
    CHECK (resmi_tatil = (tatil_sayisi > 0)),
    CHECK (tarih_key = year(tarih) * 10000 + month(tarih) * 100 + day(tarih))
);

CREATE TABLE IF NOT EXISTS dim_urun (
    urun_key INTEGER PRIMARY KEY DEFAULT nextval('seq_urun'), -- yapay anahtar
    urun_kodu VARCHAR NOT NULL UNIQUE CHECK (urun_kodu <> ''), -- doğal anahtar (P0045)
    urun_adi VARCHAR NOT NULL, -- ürün adı
    kategori VARCHAR NOT NULL, -- standart kategori yazımı
    kategori_ham VARCHAR, -- kaynaktaki yazım
    alt_kategori VARCHAR, -- alt kategori
    marka VARCHAR, -- marka
    baz_fiyat_tl DECIMAL(18,2), -- liste fiyatı
    baz_maliyet_tl DECIMAL(18,2), -- maliyet; boş olabilir, doldurulmaz
    lansman_tarihi DATE, -- satışa çıkış tarihi
    durum VARCHAR, -- ürün durumu
    guncellenme_zamani TIMESTAMP NOT NULL DEFAULT current_timestamp -- son yazım
);

CREATE TABLE IF NOT EXISTS dim_sube (
    sube_key INTEGER PRIMARY KEY DEFAULT nextval('seq_sube'), -- yapay anahtar
    sube_kodu VARCHAR NOT NULL UNIQUE CHECK (regexp_full_match(sube_kodu, 'SB[0-9]{2,}')), -- doğal anahtar (SB01)
    sube_adi VARCHAR NOT NULL, -- şube adı
    sehir VARCHAR NOT NULL, -- şehir
    ilce VARCHAR, -- ilçe
    bolge VARCHAR, -- bölge
    acilis_tarihi DATE, -- açılış tarihi
    guncellenme_zamani TIMESTAMP NOT NULL DEFAULT current_timestamp -- son yazım
);

CREATE TABLE IF NOT EXISTS dim_musteri (
    musteri_key INTEGER PRIMARY KEY DEFAULT nextval('seq_musteri'), -- yapay anahtar; -1 anonim, -2 CRM'de yok
    kisi_no INTEGER UNIQUE, -- kişi kimliği: birleşen kayıtların en küçük CRM numarası
    uye_turu VARCHAR NOT NULL CHECK (uye_turu IN ('KAYITLI', 'ANONIM', 'BILINMEYEN')), -- üye türü
    ad_soyad VARCHAR, -- kişinin adı
    segment VARCHAR, -- Bireysel / Öğrenci / Kurumsal
    sehir VARCHAR, -- şehir
    ulke VARCHAR, -- ülke
    eposta VARCHAR, -- normalleştirilmiş e-posta
    telefon VARCHAR, -- 10 haneli telefon
    kayit_tarihi DATE, -- kişinin en erken kayıt tarihi
    dogum_yili INTEGER, -- doğum yılı
    cinsiyet VARCHAR, -- cinsiyet
    guncellenme_zamani TIMESTAMP NOT NULL DEFAULT current_timestamp, -- son yazım
    CHECK ((uye_turu = 'KAYITLI') = (kisi_no IS NOT NULL AND musteri_key > 0)),
    CHECK ((uye_turu = 'ANONIM') = (musteri_key = -1)),
    CHECK ((uye_turu = 'BILINMEYEN') = (musteri_key = -2))
);

-- Özel üyeler ayrı ifadelerle: DuckDB toplu ON CONFLICT'te boş kisi_no'ları çakışma sayıp birini atıyor.
INSERT INTO dim_musteri (musteri_key, uye_turu, ad_soyad)
SELECT -1, 'ANONIM', 'Anonim satış'
WHERE NOT EXISTS (SELECT 1 FROM dim_musteri WHERE musteri_key = -1);
INSERT INTO dim_musteri (musteri_key, uye_turu, ad_soyad)
SELECT -2, 'BILINMEYEN', 'CRM kaydı bulunamadı'
WHERE NOT EXISTS (SELECT 1 FROM dim_musteri WHERE musteri_key = -2);

CREATE TABLE IF NOT EXISTS musteri_esleme (
    musteri_no INTEGER PRIMARY KEY CHECK (musteri_no > 0), -- orijinal CRM kayıt numarası
    musteri_key INTEGER NOT NULL REFERENCES dim_musteri (musteri_key) CHECK (musteri_key > 0), -- bağlı kişi
    eslesme_durumu VARCHAR NOT NULL CHECK (eslesme_durumu IN ('tekil', 'birlestirildi', 'inceleme')), -- K3 sonucu
    eslesme_kurali VARCHAR, -- eşleşmeyi öneren kural
    celiski_alanlari VARCHAR, -- birleşmeyi engelleyen alanlar
    ad_soyad_ham VARCHAR, -- CRM'deki ad
    segment_ham VARCHAR, -- CRM'deki segment
    sehir_ham VARCHAR, -- CRM'deki şehir
    ulke VARCHAR, -- CRM'deki ülke
    eposta_ham VARCHAR, -- CRM'deki e-posta
    telefon_ham VARCHAR, -- CRM'deki telefon
    kayit_tarihi_ham VARCHAR, -- CRM'deki kayıt tarihi
    dogum_yili INTEGER, -- CRM'deki doğum yılı
    cinsiyet VARCHAR, -- CRM'deki cinsiyet
    guncellenme_zamani TIMESTAMP NOT NULL DEFAULT current_timestamp -- son yazım
);

-- ---------------------------------------------------------------- Referans tabloları

CREATE TABLE IF NOT EXISTS ref_kur (
    donem VARCHAR PRIMARY KEY CHECK (regexp_full_match(donem, '[0-9]{4}-(0[1-9]|1[0-2])')), -- YYYY-MM
    usd_try DECIMAL(10,4) NOT NULL CHECK (usd_try > 0), -- aylık ortalama USD/TRY
    kaynak_dosya VARCHAR, -- son geldiği dosya
    guncellenme_zamani TIMESTAMP NOT NULL DEFAULT current_timestamp -- son yazım
);

CREATE TABLE IF NOT EXISTS ref_tatil (
    tarih DATE NOT NULL, -- tatil günü
    tatil_adi VARCHAR NOT NULL CHECK (tatil_adi <> ''), -- tatil adı
    tur VARCHAR, -- tatil türü
    kaynak_dosya VARCHAR, -- son geldiği dosya
    PRIMARY KEY (tarih, tatil_adi)
);

-- ---------------------------------------------------------------- ETL izleme

CREATE TABLE IF NOT EXISTS etl_calistirma (
    calistirma_key INTEGER PRIMARY KEY DEFAULT nextval('seq_calistirma'), -- koşu numarası
    baslangic_zamani TIMESTAMP NOT NULL DEFAULT current_timestamp, -- başlama
    bitis_zamani TIMESTAMP, -- bitiş
    durum VARCHAR NOT NULL DEFAULT 'calisiyor' CHECK (durum IN ('calisiyor', 'basarili', 'hatali')), -- sonuç
    girdi_klasoru VARCHAR NOT NULL, -- --girdi değeri
    hata_mesaji VARCHAR -- hata varsa
);

CREATE TABLE IF NOT EXISTS etl_kaynak_dosya (
    dosya_key INTEGER PRIMARY KEY DEFAULT nextval('seq_dosya'), -- yapay anahtar
    calistirma_key INTEGER NOT NULL REFERENCES etl_calistirma (calistirma_key), -- koşu
    kaynak_turu VARCHAR NOT NULL CHECK (kaynak_turu IN
        ('satislar', 'musteriler', 'urunler', 'doviz_kurlari', 'resmi_tatiller')), -- kaynak türü
    dosya_adi VARCHAR NOT NULL, -- dosya adı (yol değil)
    sha256 VARCHAR NOT NULL CHECK (length(sha256) = 64), -- içerik özeti
    boyut_bayt BIGINT NOT NULL CHECK (boyut_bayt >= 0), -- dosya boyutu
    UNIQUE (calistirma_key, dosya_adi)
);

CREATE TABLE IF NOT EXISTS etl_mutabakat (
    calistirma_key INTEGER NOT NULL REFERENCES etl_calistirma (calistirma_key), -- koşu
    dosya_key INTEGER NOT NULL REFERENCES etl_kaynak_dosya (dosya_key), -- satış dosyası
    okunan INTEGER NOT NULL CHECK (okunan >= 0), -- dosyadaki satır
    kabul INTEGER NOT NULL CHECK (kabul >= 0), -- ilk kez yüklenen
    zaten_yuklu INTEGER NOT NULL CHECK (zaten_yuklu >= 0), -- ambarda aynısı olan
    tekrar INTEGER NOT NULL CHECK (tekrar >= 0), -- aynı koşuda tekrar
    cakisma INTEGER NOT NULL CHECK (cakisma >= 0), -- aynı kimlik, farklı içerik
    reddedilen INTEGER NOT NULL CHECK (reddedilen >= 0), -- reddedilen
    karantina INTEGER NOT NULL CHECK (karantina >= 0), -- karantinaya alınan
    PRIMARY KEY (calistirma_key, dosya_key),
    CHECK (okunan = kabul + zaten_yuklu + tekrar + cakisma + reddedilen + karantina)
);

-- ---------------------------------------------------------------- Fact

CREATE TABLE IF NOT EXISTS fact_satis (
    satis_key BIGINT PRIMARY KEY DEFAULT nextval('seq_satis'), -- yapay anahtar
    siparis_no VARCHAR NOT NULL CHECK (siparis_no <> ''), -- sipariş numarası
    satir_no INTEGER NOT NULL CHECK (satir_no > 0), -- sipariş satırı
    islem_tipi VARCHAR NOT NULL CHECK (islem_tipi IN ('SATIS', 'IADE')), -- işlem tipi (E6)
    satis_satiri VARCHAR UNIQUE, -- yalnız SATIS: "siparis_no|satir_no"; iadede boş
    orijinal_satis_key BIGINT, -- yalnız IADE: iade edilen satışın satis_key değeri (E1)
    tarih_key INTEGER NOT NULL REFERENCES dim_tarih (tarih_key), -- işlem günü
    islem_zamani TIMESTAMP NOT NULL, -- işlem zamanı
    saat_biliniyor BOOLEAN NOT NULL, -- kaynakta saat var mı
    sube_key INTEGER NOT NULL REFERENCES dim_sube (sube_key), -- şube
    urun_key INTEGER NOT NULL REFERENCES dim_urun (urun_key), -- ürün
    musteri_key INTEGER NOT NULL REFERENCES dim_musteri (musteri_key), -- kişi, anonim ya da bilinmeyen
    crm_musteri_no INTEGER, -- satıştaki CRM numarası; anonimde boş (E3)
    adet INTEGER NOT NULL CHECK (adet > 0), -- adet; iadede de pozitif (E4)
    birim_fiyat_ham DECIMAL(18,2) NOT NULL, -- kaynaktaki fiyat
    birim_fiyat DECIMAL(18,2) NOT NULL CHECK (birim_fiyat >= 0), -- düzeltilmiş fiyat (K2)
    para_birimi VARCHAR NOT NULL CHECK (para_birimi IN ('TRY', 'USD')), -- kaynak para birimi
    kur DECIMAL(10,4) NOT NULL CHECK (kur > 0), -- yükleme anında uygulanan kur
    birim_fiyat_tl DECIMAL(18,6) NOT NULL, -- birim_fiyat x kur
    indirim_orani DECIMAL(5,4) NOT NULL CHECK (indirim_orani BETWEEN 0 AND 1), -- indirim (E5)
    odeme_tipi VARCHAR, -- ödeme yöntemi
    net_tutar_tl DECIMAL(18,4) NOT NULL, -- işaretli net tutar; iade negatif
    uyari_seviyesi VARCHAR NOT NULL DEFAULT 'normal' CHECK (uyari_seviyesi IN ('normal', 'inceleme', 'kritik')), -- K6
    inceleme_notu VARCHAR, -- uyarı açıklaması
    icerik_ozeti VARCHAR NOT NULL, -- normalleştirilmiş içeriğin özeti
    dosya_key INTEGER NOT NULL REFERENCES etl_kaynak_dosya (dosya_key), -- ilk geldiği dosya
    kaynak_satir INTEGER NOT NULL, -- dosyadaki satır no
    ilk_kabul_zamani TIMESTAMP NOT NULL DEFAULT current_timestamp, -- ilk yükleme (K12)
    CHECK (satis_satiri IS NOT DISTINCT FROM
           CASE WHEN islem_tipi = 'SATIS' THEN siparis_no || '|' || CAST(satir_no AS VARCHAR) END),
    CHECK ((islem_tipi = 'IADE') = (orijinal_satis_key IS NOT NULL)),
    CHECK ((musteri_key = -1) = (crm_musteri_no IS NULL)),
    CHECK (para_birimi <> 'TRY' OR kur = 1),
    CHECK ((islem_tipi = 'SATIS' AND net_tutar_tl >= 0) OR (islem_tipi = 'IADE' AND net_tutar_tl <= 0)),
    CHECK (abs(abs(net_tutar_tl) - adet * birim_fiyat_tl * (1 - indirim_orani)) <= 0.0001)
);

-- ---------------------------------------------------------------- Denetim

CREATE TABLE IF NOT EXISTS etl_red (
    red_key BIGINT PRIMARY KEY DEFAULT nextval('seq_red'), -- yapay anahtar
    durum VARCHAR NOT NULL CHECK (durum IN ('reddedildi', 'karantina')), -- neden dışarıda
    kural_id VARCHAR NOT NULL, -- uygulanan kural
    gerekce VARCHAR NOT NULL, -- açıklama
    siparis_no VARCHAR, -- ham değer
    satir_no VARCHAR, -- ham değer
    islem_tipi VARCHAR, -- ham değer
    tarih VARCHAR, -- ham değer
    sube_kodu VARCHAR, -- ham değer
    musteri_id VARCHAR, -- ham değer
    urun_kodu VARCHAR, -- ham değer
    adet VARCHAR, -- ham değer
    birim_fiyat VARCHAR, -- ham değer
    para_birimi VARCHAR, -- ham değer
    indirim_orani VARCHAR, -- ham değer
    odeme_tipi VARCHAR, -- ham değer
    icerik_ozeti VARCHAR NOT NULL UNIQUE, -- aynı satır ikinci kez yazılmaz
    dosya_key INTEGER NOT NULL REFERENCES etl_kaynak_dosya (dosya_key), -- ilk geldiği dosya
    kaynak_satir INTEGER NOT NULL, -- dosyadaki satır no
    tespit_zamani TIMESTAMP NOT NULL DEFAULT current_timestamp, -- ilk tespit
    cozum_durumu VARCHAR NOT NULL DEFAULT 'bekliyor' CHECK (cozum_durumu IN ('bekliyor', 'yuklendi', 'kapatildi')), -- yeniden işleme (K11)
    cozum_zamani TIMESTAMP -- çözüm zamanı
);

CREATE TABLE IF NOT EXISTS etl_cakisma (
    cakisma_key BIGINT PRIMARY KEY DEFAULT nextval('seq_cakisma'), -- yapay anahtar
    satis_key BIGINT NOT NULL, -- korunan fact satırı (mantıksal bağ)
    orijinal_kayit JSON NOT NULL, -- kabul edilmiş kayıt
    yeni_kayit JSON NOT NULL, -- sonradan gelen kayıt
    farkli_alanlar VARCHAR NOT NULL, -- virgülle ayrılmış alan adları
    orijinal_dosya_key INTEGER NOT NULL REFERENCES etl_kaynak_dosya (dosya_key), -- ilk dosya
    orijinal_satir INTEGER NOT NULL, -- ilk dosyadaki satır
    yeni_dosya_key INTEGER NOT NULL REFERENCES etl_kaynak_dosya (dosya_key), -- yeni dosya
    yeni_satir INTEGER NOT NULL, -- yeni dosyadaki satır
    yeni_icerik_ozeti VARCHAR NOT NULL UNIQUE, -- aynı çakışma ikinci kez açılmaz
    tespit_zamani TIMESTAMP NOT NULL DEFAULT current_timestamp, -- tespit
    gerekce VARCHAR NOT NULL, -- çakışma gerekçesi
    durum VARCHAR NOT NULL DEFAULT 'bekliyor' CHECK (durum IN ('bekliyor', 'reddedildi', 'uygulandi')), -- K12 kararı
    karar_zamani TIMESTAMP -- karar zamanı
);

CREATE TABLE IF NOT EXISTS etl_duzeltme (
    duzeltme_key BIGINT PRIMARY KEY DEFAULT nextval('seq_duzeltme'), -- yapay anahtar
    calistirma_key INTEGER NOT NULL REFERENCES etl_calistirma (calistirma_key), -- koşu
    tablo VARCHAR NOT NULL, -- etkilenen tablo
    kayit_kimligi VARCHAR NOT NULL, -- doğal anahtar; satışta içerik özeti
    alan VARCHAR NOT NULL, -- alan
    eski_deger VARCHAR, -- önceki / ham değer
    yeni_deger VARCHAR, -- yazılan değer
    kural_id VARCHAR NOT NULL, -- K2, K8, K9, K12...
    zaman TIMESTAMP NOT NULL DEFAULT current_timestamp, -- yazım
    UNIQUE (tablo, kayit_kimligi, alan, eski_deger, yeni_deger)
);

CREATE TABLE IF NOT EXISTS etl_uyari (
    uyari_key BIGINT PRIMARY KEY DEFAULT nextval('seq_uyari'), -- yapay anahtar
    calistirma_key INTEGER NOT NULL REFERENCES etl_calistirma (calistirma_key), -- koşu
    seviye VARCHAR NOT NULL CHECK (seviye IN ('inceleme', 'kritik')), -- önem
    kural_id VARCHAR NOT NULL, -- kural
    aciklama VARCHAR NOT NULL, -- açıklama
    satis_key BIGINT, -- ilgili fact satırı (mantıksal bağ)
    kayit_sayisi INTEGER NOT NULL DEFAULT 1 CHECK (kayit_sayisi > 0) -- etkilenen kayıt
);

-- ---------------------------------------------------------------- Yardımcılar (veri yazmaz)

CREATE OR REPLACE MACRO takvim(ilk, son) AS TABLE
SELECT CAST(year(g) * 10000 + month(g) * 100 + day(g) AS INTEGER) AS tarih_key,
       g AS tarih, year(g) AS yil, quarter(g) AS ceyrek, month(g) AS ay,
       CAST(date_trunc('month', g) AS DATE) AS ay_baslangic,
       ['Ocak', 'Şubat', 'Mart', 'Nisan', 'Mayıs', 'Haziran', 'Temmuz', 'Ağustos',
        'Eylül', 'Ekim', 'Kasım', 'Aralık'][month(g)] AS ay_adi,
       day(g) AS gun, isodow(g) AS haftanin_gunu, isodow(g) > 5 AS hafta_sonu
FROM (SELECT CAST(unnest(generate_series(CAST(ilk AS DATE), CAST(son AS DATE), INTERVAL 1 DAY))
             AS DATE) AS g);
