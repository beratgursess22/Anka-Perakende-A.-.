# Sistem Mimarisi

Durum: Aşama 1. Yıldız şema ve ETL tasarımı henüz kesinleşmedi; aşağıdaki akış hedef mimaridir.

## Veri akışı

```mermaid
flowchart LR
  R[Ham dosyalar<br/>--girdi] --> E[extract]
  E --> T[transform]
  T --> V{validation}
  V -- geçerli --> L[load]
  V -- reddedilen + neden --> X[(red tablosu<br/>data/rejected)]
  L --> W[(DuckDB ambar)]
  W --> A[analytics<br/>SQL]
  W --> F[forecasting<br/>tahmin.py]
  F --> P[(fact_tahmin)]
  A --> D[Streamlit dashboard]
  P --> D
```

## Bileşen sorumlulukları

| Bileşen | Sorumluluk | Yapmadığı | Durum |
|---|---|---|---|
| `etl.py` | Argümanları okur, adımları sırayla çağırır, günlük tutar | İş mantığı; `fact_tahmin`'e erişim | İskelet |
| `tahmin.py` | `src/forecasting` çağırır, `fact_tahmin`'i yazar | Diğer tabloları değiştirme | İskelet |
| `src/extract` | Dosya keşfi, kodlama tespiti, ham okuma | Değer dönüştürme | Hazır |
| `src/transform` | Tarih, şube, metin, iletişim normalizasyonu; kişi eşleme | Ambara yazma | Saf fonksiyonlar hazır |
| `src/validation` | Kalite kontrolleri, profil, raporlar; ileride yükleme öncesi kurallar | Veriyi sessizce düzeltme | Keşif kısmı hazır |
| `src/load` | Artımlı, idempotent yükleme; referans bütünlüğü | Temizleme kuralı tanımlama | Aşama 3 |
| `src/analytics` | Altı iş sorusu, `cevaplar.json` | Sayıları elle yazma | Aşama 4 |
| `src/forecasting` | Modeller, geçmiş dönem testi | ETL | Aşama 5 |
| `dashboard/` | Ambarı salt okunur sorgulayan sayfalar | Hesap mantığını kopyalama | Aşama 6 |
| `sql/` | Şema ve kontrol görünümleri | | Aşama 2–3 |

## ETL'nin karşılaması gereken gereksinimler (tasarım ilkeleri)

| Gereksinim | Yaklaşım |
|---|---|
| Dinamik dosya keşfi | `src/extract/discovery.py` içindeki desenler |
| Artımlı yükleme ve idempotency | İş anahtarı (`siparis_no, satir_no, islem_tipi`) ambardakiyle karşılaştırılır |
| Tekrar tespiti | Hem dosya içinde hem ambara karşı; aynı anahtar farklı içerikle gelirse reddedilip raporlanır |
| Doğrulama ve "sessiz kayıp yok" | Her koşuda: okunan = yüklenen + zaten var + tekrar + reddedilen |
| Referans bütünlüğü | Boyutlar fact'ten önce yüklenir; bilinmeyen kod reddedilir |
| Kişi eşleme | İletişim eşitliği aday üretir, çelişki yoksa birleşir ([kural](k3_musteri_eslestirme.md)); verilmiş kişi anahtarı değişmez |
| Karantina (K1) | Kural `config/kalite_kurallari.json`; hesaplamalar yalnız `quarantine.accepted` satırlarını kullanır ([mutabakat](karantina_mutabakat.md)) |
| Fiyat düzeltme | Ham ve düzeltilmiş fiyat ayrı sütun, gerekçe kayıtlı ([kural](k2_fiyat_duzeltme.md)) |
| Hata günlüğü | `outputs/logs/` ve ambarda yükleme günlüğü |
| `fact_tahmin` koruması | ETL bu tabloya hiç SQL göndermez; testle doğrulanacak |

## Temizleme katmanı

`load_dataset` (oku, sınıflandır) ve `transform/cleaning.py` (kaynak başına temizle) ETL'nin de
kullanacağı yoldur. `validation/export_cleaned.py` aynı fonksiyonların sonucunu `data/cleaned/` altına
denetim için yazar; ETL bu dosyaları **okumaz**.

## ETL sırası ve referanslar (K10, K11)

1. Girdi klasöründeki tüm dosyalar keşfedilir.
2. Ürün, şube, müşteri, kur ve tatil tabloları ambardakilerle birleştirilir (`load_dataset(known=...)`).
3. Bekleyen reddedilmiş satırlar (`pending=...`) ve yeni satışlar birlikte sınıflandırılır.

Aşama 2'de ambarda kalıcı bir reddedilen/çakışan satır tablosu gerekir. Yeni satırın ambardaki
işlemle tekrar ya da çakışma olup olmadığı da aynı `transform/identity.py` kurallarıyla denetlenecektir;
bu bağlantı henüz yazılmadı.

## Artımlı yükleme ve çakışma tasarımı (K12, Aşama 2 girdisi)

- Ambardaki kabul edilmiş işlemler `identity` karşılaştırmasında her zaman yeni satırlardan **önce** gelir;
  dosya adı sırası yalnız yeni satırlar arasında geçerlidir. Geçmiş kayıtlar yeniden önceliklendirilmez.
- Fact satırı kaynak dosya, kaynak satır ve ilk kabul zamanını taşır. İade kimliğinde zaman da gerekir;
  bu yüzden fact tablosunda (sipariş no, satır no, işlem tipi) benzersiz kısıtı **olamaz**.
- Çakışma tablosu: orijinal kayıt, yeni kayıt, farklı alanlar, iki kaynak dosya ve satır, tespit zamanı,
  gerekçe, durum (bekliyor / reddedildi / uygulandı). Yeni kaydın içerik özeti benzersizdir: aynı dosya
  yeniden gelince ikinci çakışma kaydı açılmaz. Fact ile birebir aynı satır hiçbir tabloya yazılmaz.
- Kontrollü güncelleme yalnız açık onayla (kayıt bazlı karar) yapılır; eski değerler çakışma tablosunda kalır.
- Gerekli testler: aynı klasörü iki kez yükleme; alfabetik olarak önce gelen yeni dosyanın geçmişi
  değiştirmemesi; ikinci kısmi iadenin eklenmesi.

## ETL aşamasında giderilecek doğrulama görevleri

Bağımsız incelemede bildirildi ve sentetik veriyle doğrulandı (19.12.2026): aşağıdaki satırlar bugün
**kabul** ediliyor. Mevcut ham veride bilinen toplamları değiştirmiyorlar; yeni dosyalarda değiştirebilirler.
Her görevin otomatik testi ETL aşamasında eklenecek.

| No | Açık | ETL'de beklenen davranış |
|---|---|---|
| E1 | Satışı bulunmayan iade | Satış yeni dosyalarda **ve ambardaki geçmişte** aranır; yoksa satır saklanır, satış gelince yeniden işlenir |
| E2 | Tek başına satılan adedi aşan iade | Sınır ilk iadeye de uygulanır; ambardaki satış ve önceki iadeler toplama katılır |
| E3 | CRM'de olmayan müşteri numarası | `ANONIM` ile karıştırılmaz; eksik referans olarak işaretlenir, müşteri gelince yeniden bağlanır |
| E4 | Sıfır ya da negatif adet | Reddedilir ve gerekçesiyle saklanır |
| E5 | İndirim oranı 0–1 aralığı dışında | Reddedilir ve gerekçesiyle saklanır |
| E6 | `SATIS` / `IADE` dışındaki işlem tipi | Reddedilir; bugün temizlemede iade gibi eksi tutarla hesaplanıyor |

E3'te satırın ciroya girip girmeyeceği (reddet mi, işaretleyip say mı) ETL aşamasında karara bağlanacak.

## Uyarı seviyeleri

| Seviye | Koşul | Satır toplama girer mi |
|---|---|---|
| normal | adet ≤ tipte gözlenen en yüksek (bireysel, öğrenci, anonim 5; kurumsal 15) | Evet |
| inceleme | sınırın üstü | Evet, işaretli |
| kritik | sınırın 10 katından fazlası, sınırı aşan 99/999/9999 deseni, doğrulanamayan fiyat | Varsayılan evet; denetim raporunda ve konsolda uyarı |
| karantina | yalnız listelenen değerler (999) | Hayır |

10 kat ve desen kuralı veriden türetilmiş karantina eşiği değil, **görünürlük** eşiğidir;
`config/kalite_kurallari.json` içinde değiştirilir. `kritik.eylem` `karantina` yapılırsa bu satırlar da
dışarıda tutulur.

## Karantina ve denetim tabloları (ETL aşamasında ambara yazılacak)

| Tablo | İçerik |
|---|---|
| `karantina` | 12 orijinal sütun, `kayit_kimligi`, `kaynak_dosya`, `kaynak_satir`, `kural_id`, `gerekce` |
| `etl_etki` | Koşu, dosya ve ay başına önceki, eklenen, kritik eklenen, sonraki net satış (`audit.load_impact`) |
| `etl_mutabakat` | Koşu ve dosya başına okunan, tekrar, reddedilen, karantina, kabul (artımlı koşuda ayrıca "zaten yüklü") |
| `denetim_aylik` | Ay, karantina öncesi ve sonrası net satış |

Karantina satırları `fact_satis` tablosuna girmez; böylece kontrol görünümleri, iş soruları ve tahmin
onları göremez. Ambar henüz kurulmadığı için kayıtlar şimdilik `data/rejected/karantina.csv` ve
`data/exports/denetim_aylik.csv` dosyalarındadır.

## Yeni veri geldiğinde dikkat edilecekler

- Yeni dosyadaki iade, **ambarda daha önce yüklenmiş** bir satışa başvurur.
- Aykırı fiyat kontrolü yalnız yeni dosyanın medyanına dayanamaz (bir üründe tek satır olabilir);
  referans ambar geçmişini de içermelidir.
- `Subeler` sayfası olmayan ürün dosyasında mevcut şubeler korunur.
- Güncellenmiş kur ve tatil dosyaları döneme/güne göre güncellenir, çoğaltılmaz.
- USD satır şu an yok; gelirse ayın kuruyla TL'ye çevrilir, kuru olmayan ay reddedilir.

## Önerilen klasör yapısından sapmalar

1. **Kök klasör:** Ayrı bir `Anka-BI-Grup08/` açılmadı; depo kökü proje köküdür. Teslim zip'inin
   kökünde `etl.py` istendiği için.
2. **`__init__.py` dosyaları:** `dashboard/` klasörü ile `dashboard.py` aynı adı taşıyor;
   `dashboard/__init__.py` olmadan `import dashboard.components` modül dosyasına takılır.
3. **Sayfalar:** Streamlit yalnız ana betiğin yanındaki `pages/` klasörünü otomatik bulur;
   `dashboard/pages/` için `st.navigation` kullanılacak.
4. **Ek dosyalar:** `src/validation/report.py` (kalite tablosu), `src/validation/decision_reports.py`
   (K1–K3 raporları), `docs/decisions.md`.
