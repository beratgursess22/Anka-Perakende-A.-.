# Tasarım Kararı Kayıtları

Karar raporu için: yapay zekânın önerisi, alternatifler ve **grubun** nihai kararı.
"Karar" ve "Kendi gerekçemiz" sütunlarını grup doldurur.

## Veri kararları

| No | Konu | Claude'un ilk önerisi | Grubun kararı | Uygulama | Kanıt | Kendi gerekçemiz |
|---|---|---|---|---|---|---|
| K1 | `adet = 999` (10 satır, 8.373.727,89 TL) | Karantina | **İlk turda onaylanmadı, detaylı inceleme sonrası B (karantina) onaylandı** | `config/kalite_kurallari.json`, `src/validation/quarantine.py`; kayıt silinmedi | [k1](k1_adet_999.md), [mutabakat](karantina_mutabakat.md) | 16–998 aralığında hiçbir satış yok; müşteri tiplerine göre normal adetler çok daha düşük |
| K2 | 100 kat fiyat (9 satır) | 100'e böl, bayrakla | **Onaylandı** (önce koşullu): aynı ürün, fiyat dönemi, para birimi doğrulaması; ham fiyat korunsun; gerekçe kaydedilsin | `src/transform/price_correction.py`; 9/9 doğrulandı | [k2_fiyat_duzeltme.md](k2_fiyat_duzeltme.md) | |
| K3 | Kişi eşleme | E-posta veya telefon eşitliği yeterli | **Onaylandı** (öneri değiştirilerek): tek başına yeterliliği sorgulandı; çelişkili kayıt otomatik birleşmesin, eşleme tablosu olsun | `src/transform/entity_resolution.py`; 51 kişi birleşti, 0 inceleme | [k3_musteri_eslestirme.md](k3_musteri_eslestirme.md) | |
| K4 | 2025 Tem–Eyl tatilleri yok | Ambara ekleme, modelde değerlendir | **Onaylandı** | Manuel veri eklenmedi | DQ-21 | |
| K5 | Ham veri git'te olmasın | `.gitignore` | **Onaylandı**; teslim paketinin çalıştırılabilirliği ayrıca denetlenecek | `.gitignore`; denetim listesi `CALISTIR.md` | | |

## Aşama 2 öncesi kurallar

| No | Konu | Claude'un önerisi | Grubun yönlendirmesi | Sonuç |
|---|---|---|---|---|
| K6 | 9999 gibi yeni aşırı değerler | Yalnız inceleme işareti | Yetersiz bulundu; normal, inceleme, kritik seviyeleri ayrılsın; kanıtsız karantina eşiği olmasın | Üç seviye eklendi; kritik satır varsayılan olarak toplamda kalır ve açıkça raporlanır |
| K7 | Parasal tipler | (FLOAT ile rapor) | DECIMAL değerlendirilsin, yuvarlama belgelensin | [para_hassasiyeti.md](para_hassasiyeti.md) |

**Açık risk (K6):** değerlendirmede `9999` gibi bir satır gelirse, biri karar verene kadar toplama dahildir.

## Aşama 1.1 temizleme kuralları (Claude uyguladı, grup onayı bekliyor)

| No | Kural | Alternatif | Gerekçe | Karar |
|---|---|---|---|---|
| K8 | Şehirler 81 il listesine eşlenir (`config/referans.json`) | En sık yazımı seçmek | Yeni veride de tutarlı; tanınmayan değer tahmin edilmez | Bekliyor |
| K9 | Tamamı büyük harfli 26 ad Türkçe İ/I kuralıyla baş harfi büyük yapılır | Olduğu gibi bırakmak | Birleşen kişilerin adları iki kayıtta aynı çıkıyor | Bekliyor |
| K10 | Aynı satırın farklı yazımlı kopyası da tekrar sayılır | Yalnız birebir kopya | Yeni dosyada çift sayımı önler; bu veride ek satır yok | Bekliyor |
| K11 | Tanımsız ürün, desteklenmeyen para birimi veya kuru olmayan USD satırı reddedilir | İşaretleyip kabul etmek | Tutar ve referans güvenilir olmaz; bu veride 0 satır | Bekliyor |

## K1'in otomatik değerlendirme üzerindeki belirsizliği

Değerlendiricinin 999'lu satırları beklenen değerlere katıp katmadığı **bilinmiyor**. `BENIOKU.md` ve
`STANDARTLAR.md` yalnızca birebir tekrarların sayılmamasını istiyor; aykırı adet için kural yok.
Beklenen değerler bu satırları içeriyorsa karantina kararı şu sapmalara yol açar:

- Toplam net satış 8.373.727,89 TL (yaklaşık %3,4) düşük çıkar; ödevin toleransı ±%1.
- Etkilenen aylarda fark çok daha büyüktür (Haziran 2024: beklenen toplamın yaklaşık %18,6'sı).
- `v_kontrol_islem` SATIS satır sayısı toplam 10 eksik olur.
- İş soruları 1, 4 ve 5 etkilenebilir.

Beklenen değerler satırları içermiyorsa tersi geçerlidir: kayıtları tutmak aynı büyüklükte sapma yaratır.
Geri dönüş: `config/kalite_kurallari.json` içinde `eylem` değerini `kabul` yapıp süreci yeniden çalıştırmak.
Ambar oluştuktan sonra bunun için ambarın yeniden kurulması gerekebilir (ETL tasarımında ele alınacak).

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
- K1: Claude karantina önerdi; grup kanıt görmeden onaylamadı, incelemeden sonra onayladı.
- `PLAN.md` ön taraması aykırı fiyatı "medyanın 80–107 katı" diye veriyordu. Referans olarak aynı
  ürün-ay medyanı kullanılınca oran tam 100 çıkıyor.
- `PLAN.md` 268 boş doğum yılını veri sorunu gibi listeliyordu; tamamı Kurumsal müşteri.
