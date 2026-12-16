# Anka Perakende BI Projesi — Plan (Grup 08)

## 1. Ne isteniyor

Ham verileri DuckDB ambarında topla, yönetim dashboard'u kur, Temmuz–Eylül 2025 net satışını tahmin et, karar raporu yaz. Süre 3 hafta, tek teslim (zip).

| Bölüm | Bileşen | Pay |
|---|---|---|
| 1 (%30) | Veri kalitesi analizi | %10 |
| | Boyutsal model | %10 |
| | ETL ve ambar (ilk yükleme) | %10 |
| 2 (%70) | **Yeni veriyle ETL testi** | **%25** |
| | Karar raporu + Claude kayıtları | %20 |
| | Dashboard + 6 iş sorusu | %15 |
| | Tahmin modeli | %10 |

## 2. Ne verilmiş

| Dosya | İçerik | Dikkat |
|---|---|---|
| `satislar.csv` | 67.030 satır | cp1254 kodlaması |
| `musteriler.jsonl` | 2.049 CRM kaydı | UTF-8, iç içe JSON |
| `urunler_subeler.xlsx` | 77 ürün, 8 şube | `Urunler` sayfasında başlıktan önce 2 açıklama satırı var |
| `resmi_tatiller.csv` | 2023–2025 tatilleri | 2023-04-23 iki satır |
| `doviz_kurlari.csv` | 30 aylık USD/TRY | |
| `BENIOKU.md`, `STANDARTLAR.md`, `cevaplar_sablon.json` | Tanımlar, teknik kurallar, cevap şablonu | |

## 3. İlk incelemede görülen veri sorunları

Ön taramadır; ETL sırasında doğrulanıp satır sayıları kesinleştirilecek.

| # | Sorun | Etki | Önerilen çözüm |
|---|---|---|---|
| 1 | Birebir tekrar eden satış satırı | 958 fazla satır | Bir kez say |
| 2 | 3 farklı tarih biçimi (ISO, `gg.aa.yyyy`, Türkçe ay adı) | 20.349 + 6.726 ham satır ISO dışı | Hepsini ayrıştır |
| 3 | Şube kodu 32 farklı yazımda (`SB07`, `sb07`, `Şube 7`, `Beşiktaş`) | 8 şube | `SB0x`'e eşle |
| 4 | Birim fiyat ürün medyanının yaklaşık 80–107 katı | 9 satır | 100'e böl ve işaretle |
| 5 | `adet = 999` | 10 satır | Karantinaya al (karar sizin) |
| 6 | Kategori yazımı tutarsız (`ELEKTRONİK`, `Ev ve Yaşam`, sondaki boşluk) | Ürün boyutu | Standart yazıma eşle |
| 7 | Ürün maliyeti boş | P0006, P0010, P0071, P0075 | NULL bırak, belgele |
| 8 | Segment 9 yazımda | 3 gerçek segment | Normalleştir |
| 9 | Şehir adı yazımı tutarsız | 45 yazım | Normalleştir |
| 10 | Aynı kişiye birden fazla CRM kaydı | E-postaya göre 51, telefona göre 46 fazla kayıt | E-posta veya telefonla kişi eşle |
| 11 | Telefon biçimi karışık / boş | 69 boş | Son 10 haneye indir |
| 12 | Kayıt tarihi 2 biçimde | 683 kayıt `gg.aa.yyyy` | Ayrıştır |
| 13 | Doğum yılı boş | 268 kayıt | NULL bırak |

Sorun çıkmayanlar: satışı olmayan iade yok, CRM'de olmayan müşteri yok, `para_birimi` hep TRY. Yine de ETL, yeni dosyada USD gelirse kurla TL'ye çevirebilmeli.

## 4. Tasarım

**Yıldız şema**
- `fact_satis`: granülarite = bir sipariş satırı ve işlem tipi (`siparis_no, satir_no, islem_tipi`). İade ayrı satır, net tutar negatif.
- `dim_tarih` (tatil bayrağı dahil), `dim_urun`, `dim_sube`, `dim_musteri` (kişi düzeyi).
- `map_musteri_kayit` (CRM kayıt no → kişi), `karantina`, `etl_log`.

**Artımlı yükleme**
- Fact iş anahtarıyla tekilleştirilir; aynı dosya iki kez gelse toplam değişmez.
- Yeni ürün ve müşteri boyuta eklenir; `Subeler` sayfası yoksa mevcut şubeler korunur.
- Yüklenemeyen her satır nedeniyle birlikte `karantina`ya yazılır.
- `fact_tahmin`'e yalnızca `tahmin.py` dokunur.

## 5. Adımlar

| Hafta | Adım | Bitti sayılma ölçütü |
|---|---|---|
| 1 | 0. Kurulum: sanal ortam, `requirements.txt`, klasör yapısı, `.gitignore` | Paketler kurulu |
| 1 | 1. Veri keşfini tamamla, kalite tablosunu yaz | Her sorun için satır sayısı ve çözüm |
| 1 | 2. Yıldız şema ve diyagram | Granülarite gerekçesi yazılı |
| 2 | 3. `etl.py` + kontrol görünümleri | Standart komut hatasız çalışır |
| 2 | 4. Artımlı yükleme testi: aynı veri iki kez, sahte Temmuz dosyası, yeni ürün/müşteri | Toplamlar beklenen gibi |
| 2 | 5. 6 iş sorusu SQL'i → `cevaplar.json` | Cevaplar sorgudan üretiliyor |
| 3 | 6. `tahmin.py`: mevsimsel naif, Holt-Winters, SARIMA/regresyon karşılaştırması | Ocak–Haziran 2025 hata oranı (MAPE) |
| 3 | 7. Streamlit dashboard + ekran görüntüleri | 6 soru ve tahmin görünür |
| 3 | 8. Karar raporu (≤5 sayfa), `CALISTIR.md`, zip | Temiz klasörde baştan sona çalışır |

Model seçimi ilk 24 ayın kendi içinde yapılmalı; son 6 ay yalnızca hata raporlamak için kullanılmalı, yoksa hata oranı iyimser çıkar.

## 6. Unutulmaması gerekenler

- **Tüm Claude konuşma kayıtları** teslim edilecek; eksikse rapor puanı yarıya iner.
- Raporda Claude'un önerip sizin değiştirdiğiniz/reddettiğiniz **en az 2 karar** isteniyor.
- Tasarım kararlarını kendi cümlelerinizle gerekçelendirmelisiniz.
- Kodda bilgisayara özel dosya yolu olmamalı.
- Dashboard için Streamlit öneriliyor (Power BI Desktop macOS'ta çalışmaz).
