-- Yalnız tahmin.py çalıştırır. ETL bu dosyayı çalıştırmaz ve fact_tahmin'e dokunmaz.
CREATE TABLE IF NOT EXISTS fact_tahmin (
    ay DATE PRIMARY KEY CHECK (day(ay) = 1), -- tahmin edilen ayın ilk günü
    tahmin DECIMAL(18,2) NOT NULL, -- net satış tahmini (TL)
    alt_sinir DECIMAL(18,2), -- tahmin aralığı alt sınırı
    ust_sinir DECIMAL(18,2), -- tahmin aralığı üst sınırı
    model VARCHAR NOT NULL, -- yöntem adı
    egitim_son_ayi DATE NOT NULL, -- eğitimde kullanılan son ay
    test_mape DECIMAL(9,4), -- geçmiş dönem testi hatası (%)
    olusturma_zamani TIMESTAMP NOT NULL DEFAULT current_timestamp -- üretim zamanı
);
