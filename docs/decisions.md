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

## Aşama 1.1 temizleme kuralları

| No | Kural | Alternatif | Gerekçe | Karar |
|---|---|---|---|---|
| K8 | Şehirler 81 il listesine eşlenir; ham değer `sehir_ham` sütununda kalır | En sık yazımı seçmek | Yeni veride de tutarlı; tanınmayan değer tahmin edilmez | Onaylandı (16.12.2026) |
| K9 | Tamamı büyük harfli adlar Türkçe İ/I kuralıyla düzeltilir; ham ad korunur | Olduğu gibi bırakmak | Birleşen kişilerin adları aynı çıkıyor | Onaylandı (16.12.2026) |
| K10 | Kimlik: sipariş no + satır no + işlem tipi. İçerik ve zaman aynıysa tekrar; farklıysa çakışma; farklı zamanlı iadeler ayrı iade | Gün + içerik eşitliği (Claude'un ilk hâli) | İlk hâli saate bakmıyordu: aynı gün iki kısmi iade tek sayılabilirdi | Koşullu onaylandı; koşullar uygulandı |
| K11 | Referanslar satıştan önce işlenir; eksik referanslı satır reddedilir, saklanır, sonra yeniden işlenir; TRY için kur aranmaz | Yalnız yeni dosyalardaki referanslara bakmak | Artımlı yüklemede referans ambarda ya da sonraki dosyada olabilir | Koşullu onaylandı; koşullar uygulandı |
| K12 | Çakışmada ilk kabul edilen kayıt korunur; sonraki silinmeden saklanır; düzeltme yalnız doğrulanınca uygulanır | Çakışanların hepsini toplam dışında tutmak | Geçmiş toplamlar kendiliğinden değişmez | Koşullu onaylandı (16.12.2026) |

İade araştırması: mevcut veride her satış satırının en fazla 1 iadesi var (3.404), bunların 353'ü kısmi.
Kısmi iade olduğu için ikinci iade mümkündür; iadelere benzersizlik kısıtı konmadı. Tek sınır:
iadelerin toplamı satılan adedi aşarsa fazlası çakışma olarak raporlanır. Saat bilgisi olmayan iki
kopya (aynı gün, aynı içerik) ayrı iade olarak ayırt edilemez ve tekrar sayılır.

## Aşama 2 tasarım kararları

| No | Karar | Alternatif | Gerekçe | Durum |
|---|---|---|---|---|
| K13 | CRM'de bulunmayan müşterili satış ciroya katılır (`musteri_key = -2`), anonimle karışmaz, doğrulanana kadar tekil müşteri sayılmaz; CRM kaydı gelince aynı satır bağlanır | Satırı reddetmek | Satış gerçekleşmiştir; BENIOKU net satışı tüm satışlar üzerinden tanımlar | Onaylandı (19.12.2026) |
| K14 | İş sorusu 2'de artış hem TL hem yüzde olarak hesaplanır; yüzde esas alınır, iki ölçüt farklı kategori verirse grup karar verir | Yalnız TL ya da yalnız yüzde | Sorunun istediği sonuç "artış oranı" | Koşullu onaylandı (19.12.2026) |
| K15 | Fact satırı işlem kurunu saklar; güncellenen kur dosyası geçmişi değiştirmez; doğrulanmış düzeltme `tools/duzelt.py` ile denetlenebilir biçimde yapılır | Geçmiş tutarları kendiliğinden yeniden hesaplamak | K12 ile aynı ilke; bu veride USD satır yok | Onaylandı (19.12.2026) |
| K16 | Satışıyla çelişen iade (önce gerçekleşen, farklı müşteri, yüksek birim tutar, farklı para birimi) reddedilip ham hâliyle saklanır; düşük tutarlı ya da yalnız bir tarafı anonim iade kabul edilip incelemeye işaretlenir | Fiyatı satışa eşitlemek; hepsini kabul etmek | Kanıtsız silme ve değiştirme yapılmaz; Grup 08'deki 3.404 iade etkilenmez | Denetim bulgusu (19.12.2026) |
| K17 | Müşteri no ve satır no kimlik karşılaştırmasından önce standartlaştırılır (`001` = `1`); ham değer `etl_red` ve `etl_duzeltme`de korunur | Metin olarak karşılaştırmak | Sahte çakışma oluşuyordu | Denetim bulgusu (19.12.2026) |
| K18 | Kontrol görünümleri tutarı 4 haneyle verir; 2 haneye yuvarlama gösterimde yapılır (rapor, dashboard, `cevaplar.json`) | Görünümde kuruşa yuvarlamak | Aylık, şube-ay ve genel toplam aynı çıkar | Denetim önerisi (19.12.2026) |
| K19 | Referans dosyalarında temel adlı dosya önce, ekler ada göre sonra okunur; aynı anahtarda son okunan geçerlidir | Yalnız ada göre sıralamak | `musteriler-guncel.jsonl` temel dosyaya yeniliyordu | Uygulandı |
| K20 | Aynı kimlikte düzeltilmiş kayıt yüklenince bekleyen ret/karantina kaydı `kapatildi` olur (silinmez); iadede zaman da aynı olmalı, değilse elle kapatılır (`duzelt ret`). Onaylı satış düzeltmesi bağlı iadelerle çelişirse geri alınır | Ret kaydını silmek; farklı zamanlı iadeyi düzeltme saymak | Farklı kısmi iadeler birleşmesin; denetim izi kalsın | Denetim bulgusu (19.12.2026) |
| K21 | Tahmin: Holt-Winters (toplamsal eğilim, çarpımsal mevsim). Ölçüt: mevsimsel ve yakınsayan modeller içinde en düşük Ocak–Haziran 2025 WAPE; 1 puan içinde sade olan. Teslim tahmini tabloda doluysa korunur | Regresyon, SARIMA, büyümeli Seasonal Naive | WAPE %12,34; diğerleri %15,95 ve üstü. Test dönemi seçimde kullanıldı; 24 gözleme 17 parametre riski var | Onay bekliyor (19.12.2026) |
| T5 | İade→satış ve denetim→fact bağları FOREIGN KEY değil | FK tanımlamak | DuckDB, başvurulan satırın anahtar sütunlarını güncelletmiyor (E3, K12) | Uygulandı |
| T7 | FOREIGN KEY ile başvurulan boyutlarda (`dim_tarih`, `dim_musteri`) tablo düzeyi CHECK yok; kural `v_kalite_boyut` ile commit öncesi denetlenir | CHECK'i korumak, FK'leri kaldırmak | DuckDB 1.5.6 bu tablolarda güncellemeyi reddediyor (sınandı) | Uygulandı |
| T6 | Boyutlar SCD 1; yıldız (kar tanesi değil) | SCD 2 | Sorular tarihçe istemiyor | Uygulandı |

## Aşama 3 onayları (19.12.2026)

Üç tasarım değişikliği onaylandı: `dim_tarih`/`dim_musteri` tablo CHECK'lerinin `v_kalite_boyut` ve commit
öncesi denetime taşınması (T7); adedi aşan iadenin çakışma yerine reddedilmesi (E2); tekil müşteri
sorgusunun doğrulanmamış numaraları saymaması (K13).

## K14 bulgusu: iş sorusu 2'de iki ölçüt farklı sonuç veriyor

İzmir şubeleri, 2023 2. çeyrek → 2024 2. çeyrek (gerçek ambar, TL):

| Kategori | 2023 Ç2 | 2024 Ç2 | TL artışı | Yüzde artışı |
|---|---|---|---|---|
| **Elektronik** | 1.892.255,4600 | 2.846.777,9050 | **954.522,4450** | 50,4436 |
| **Giyim** | 983.823,8600 | 1.810.765,2750 | 826.941,4150 | **84,0538** |
| Kırtasiye | 158.677,2950 | 291.787,7250 | 133.110,4300 | 83,8875 |

Karar: hocadan farklı bir açıklama gelmedikçe **yüzdesel artış** yorumu (Giyim) geçici olarak korunur.
Not: Giyim ile Kırtasiye arasındaki fark yalnız 0,17 puandır; iade ya da karantina kurallarındaki küçük
bir değişiklik bu cevabı değiştirebilir.

## K12 koşulları

- Ambara kabul edilmiş kayıt, sonradan gelen çakışmalı kayıt yüzünden otomatik değişmez. Varsayılan budur.
- Dosya adı ve satır sırası yalnız henüz yüklenmemiş kayıtlar arasında öncelik belirler.
- Çakışan kayıt silinmez; orijinal kayıt, yeni kayıt, farklı alanlar, iki kaynak dosya (ve satır no), tespit zamanı ve gerekçe saklanır.
- Kaydın gerçek düzeltme olduğu doğrulanırsa kontrollü güncelleme yapılabilir; eski değer saklanır.
- Aynı dosyanın yeniden yüklenmesi yeni çakışma ya da tekrar kaydı üretmez.
- Birden fazla kısmi iade geçerli olabilir.

Durum: Aşama 3'te uygulandı (`etl_cakisma`, `tools/duzelt.py cakisma`; bkz. [etl.md](etl.md)).

## Benzersiz iade kimliği olmamasının sınırlamaları

Kaynakta iadeye özel bir numara yoktur; iadeler sipariş no, satır no, zaman ve içerikten ayırt edilir.

| Durum | Sistemin davranışı | Olası hata |
|---|---|---|
| Aynı satışın aynı anda, aynı adetle iki gerçek iadesi | Biri tekrar sayılır | İade eksik sayılır |
| Saatsiz kayıt, aynı gün ve içerikte ikinci iade | Tekrar sayılır | İade eksik sayılır |
| Bir iadenin tarihi ya da saati düzeltilerek yeniden gelmesi | Ayrı iade sayılır (satılan adet aşılmadıkça) | İade iki kez düşülür |
| Aynı zamanlı iadenin adedi ya da fiyatı farklı gelmesi | Çakışma | Gerçek ikinci iade ise onay bekler |
| İadenin satışı ne yüklemede ne ambarda | İade reddedilip bekletilir (E1) | Satış dosyası hiç gelmezse iade toplama girmez |

Mevcut veride her satış satırının en fazla bir iadesi olduğu için bu sınırlamalar bugünkü toplamları etkilemiyor.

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
Ambar oluştuktan sonra bunun için ambar yeniden kurulmalıdır.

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
