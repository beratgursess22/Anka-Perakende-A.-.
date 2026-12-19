# Anka Perakende BI Projesi (Grup 08)

Yüksek lisans İş Zekâsı dersi final projesi: ham satış, CRM ve ana veriyi DuckDB veri ambarında
toplayan, satış tahmini yapan ve Streamlit yönetim paneli sunan uçtan uca BI sistemi.
Veri tamamen sentetiktir.

## Durum

| Aşama | İçerik | Durum |
|---|---|---|
| 1 | Mimari, veri keşfi, kalite analizi, K1–K5 kararları | Tamamlandı |
| 1.1 | Veri temizleme ve doğrulama | Kapatıldı; E1–E6 Aşama 3'te giderildi |
| 2 | Yıldız şema ([model](docs/data_model.md)) | Tamamlandı, onaylandı |
| 3 | ETL ve ilk yükleme ([süreç](docs/etl.md)) | Onaylandı; denetim bulguları ve Temmuz 2025 testleri tamamlandı |
| 4 | İş soruları ([yöntem ve sonuçlar](docs/is_sorulari.md), [cevaplar.json](cevaplar.json)) | Tamamlandı, onay bekliyor |
| 5 | Tahmin | Tamamlandı, onay bekliyor ([belge](docs/tahmin_modeli.md)) |
| 6 | Dashboard | Başlamadı |
| 7 | Karar raporu, teslim | Başlamadı |

## Belgeler

- [Çalıştırma](CALISTIR.md)
- [Mimari](docs/architecture.md) · [ETL süreci](docs/etl.md)
- [Veri sözlüğü](docs/data_dictionary.md)
- [Veri kalitesi tablosu](docs/data_quality.xlsx)
- [Karar kayıtları](docs/decisions.md)
- [Veri modeli](docs/data_model.md), [granülarite](docs/granularity.md), [diyagram](docs/star_schema.pdf)
- [Temizleme mutabakatı](docs/temizleme_mutabakat.md)
- [Parasal tipler ve yuvarlama](docs/para_hassasiyeti.md) · [Konuşma kayıtları](outputs/ai_logs/README.md)
- [Karantina ve satır mutabakatı](docs/karantina_mutabakat.md)
- [K1: adet 999](docs/k1_adet_999.md) · [K2: fiyat düzeltme](docs/k2_fiyat_duzeltme.md) · [K3: müşteri eşleştirme](docs/k3_musteri_eslestirme.md)

## Klasörler

`src/` iş mantığı · `sql/` şema ve görünümler · `dashboard/` panel · `tests/` testler ·
`data/` ham veri ve ambar (git dışı) · `outputs/` ekran görüntüleri, günlükler, AI kayıtları.
