# Tasarım Kararı Kayıtları

Karar raporu için: yapay zekânın önerisi, alternatifler ve **grubun** nihai kararı.
"Karar" ve "Kendi gerekçemiz" sütunlarını grup doldurur.

## Veri kararları

| No | Konu | Claude'un ilk önerisi | Grubun kararı | Uygulama | Kanıt | Kendi gerekçemiz |
|---|---|---|---|---|---|---|
| K1 | `adet = 999` (10 satır, 8.373.727,89 TL) | Karantina | **Onaylanmadı, karar bekliyor** (detaylı inceleme istendi) | Hiçbir satır silinmedi veya değiştirilmedi | [k1_adet_999.md](k1_adet_999.md) | |
| K2 | 100 kat fiyat (9 satır) | 100'e böl, bayrakla | **Koşullu onay:** aynı ürün, fiyat dönemi, para birimi doğrulaması; ham fiyat korunsun; gerekçe kaydedilsin | `src/transform/price_correction.py`; 9/9 doğrulandı | [k2_fiyat_duzeltme.md](k2_fiyat_duzeltme.md) | |
| K3 | Kişi eşleme | E-posta veya telefon eşitliği yeterli | **Değiştirildi:** tek başına yeterliliği sorgulandı; çelişkili kayıt otomatik birleşmesin, eşleme tablosu olsun | `src/transform/entity_resolution.py`; 51 kişi birleşti, 0 inceleme | [k3_musteri_eslestirme.md](k3_musteri_eslestirme.md) | |
| K4 | 2025 Tem–Eyl tatilleri yok | Ambara ekleme, modelde değerlendir | **Onaylandı** | Manuel veri eklenmedi | DQ-21 | |
| K5 | Ham veri git'te olmasın | `.gitignore` | **Onaylandı**; teslim paketinin çalıştırılabilirliği ayrıca denetlenecek | `.gitignore`; denetim listesi `CALISTIR.md` | | |

## Aşama 1'de uygulanan teknik kararlar

| No | Karar | Alternatif | Gerekçe |
|---|---|---|---|
| T1 | Kalite sayıları koddan üretiliyor | Excel'i elle doldurmak | Tekrarlanabilir, testle korunur |
| T2 | `duckdb<2` | DuckDB 2.x | Değerlendirici eski sürümle ambar dosyasını açabilmeli (temkin; sınanmadı) |
| T3 | Sürüm aralıkları, tam sabitleme değil | `==` sabitleme | Farklı Python sürümlerinde kurulabilsin |
| T4 | Kodlama: önce UTF-8, sonra cp1254 | Sabit cp1254 | Yeni dosyalar UTF-8 gelebilir |

## Claude önerilerinde düzeltme/netleştirme

Grubun fark ettiği yanlış veya eksik öneriler buraya yazılır (rapor en az iki örnek istiyor).

- K3: Claude "e-posta veya telefon yeterli" dedi; grup ortak iletişim bilgisi riskine dikkat çekti.
  Kural, kimlik alanlarında çelişki denetimi içerecek biçimde sıkılaştırıldı. Sonuç sayısı bu veride
  değişmedi (1.998 kişi); fark, yeni veride ortaya çıkar.
- K1: Claude karantina önerdi; grup kanıt görmeden onaylamadı.
- `PLAN.md` ön taraması aykırı fiyatı "medyanın 80–107 katı" diye veriyordu. Referans olarak aynı
  ürün-ay medyanı kullanılınca oran tam 100 çıkıyor.
- `PLAN.md` 268 boş doğum yılını veri sorunu gibi listeliyordu; tamamı Kurumsal müşteri.
