# Boyutsal veri modeli (Aşama 2)

Şemanın kaynağı `sql/schema.sql`, görünümlerin kaynağı `sql/views.sql` dosyasıdır. Diyagram:
[star_schema.png](star_schema.png) · [star_schema.pdf](star_schema.pdf) (2. sayfa denetim tabloları).
Granülarite: [granularity.md](granularity.md). Sütun tabloları `python tools/sema_belgele.py` ile üretilir.

## Tabloların amacı, granülaritesi ve yükleme stratejisi

| Tablo | Amaç | Bir satır | Doğal anahtar → yapay anahtar | Artımlı yükleme; yeni ve değişen kayıt |
|---|---|---|---|---|
| `fact_satis` | Satış ve iade olayları | Bir işlem olayı | sipariş, satır, tip (+ zaman, içerik) → `satis_key` | Yalnız ekleme. Aynısı varsa atlanır; farklı içerik `etl_cakisma`ya (K12). Kabul edilmiş satır onaysız değişmez |
| `dim_tarih` | Kesintisiz takvim | Bir gün | `tarih` → `tarih_key` (yyyymmdd) | `takvim()` ile tam yıllar eklenir; tatil bayrakları `v_tatil_gunluk`ten güncellenir |
| `dim_urun` | Ürün | Bir ürün kodu | `urun_kodu` → `urun_key` | Yeni kod eklenir; bilinen kodun nitelikleri üzerine yazılır (SCD 1) |
| `dim_sube` | Şube | Bir şube | `sube_kodu` → `sube_key` | Aynı. `Subeler` sayfası yoksa mevcutlar korunur |
| `dim_musteri` | Tekil kişi | Bir kişi; ek olarak iki özel üye | `kisi_no` → `musteri_key` | Yeni kişi eklenir; verilmiş anahtar değişmez; nitelikler SCD 1 |
| `musteri_esleme` | CRM kaydı → kişi ve orijinal CRM değerleri | Bir CRM kaydı | `musteri_no` | Yeni kayıt eklenir ya da güncellenir. Kayıt iki mevcut kişiyi birleştirecekse otomatik birleşmez (`inceleme`) |
| `ref_kur` | Aylık USD/TRY | Bir ay | `donem` | Güncellenmiş dosya ayın kurunu değiştirir; yüklenmiş fact satırlarının `kur`u **değişmez** |
| `ref_tatil` | Ham tatil listesi | Gün + tatil adı | `tarih`, `tatil_adi` | Birleştirilir; dosyadan çıkarılan tatil silinmez |
| `etl_calistirma` | Koşu günlüğü | Bir koşu | `calistirma_key` | Ekleme |
| `etl_kaynak_dosya` | Okunan dosyalar | Koşu + dosya | koşu, dosya adı → `dosya_key` | Ekleme; `sha256` aynı dosyayı tanımaya yarar |
| `etl_mutabakat` | Sessiz kayıp denetimi | Koşu + satış dosyası | koşu, dosya | Ekleme; CHECK okunan = sonuçların toplamı |
| `etl_red` | Karantina ve reddedilen ham satırlar | Bir ham satır içeriği | `icerik_ozeti` | Bir kez yazılır; referans gelince yeniden işlenip `yuklendi` olur (K11) |
| `etl_cakisma` | Aynı kimlik, farklı içerik | Bir çakışan yeni kayıt | `yeni_icerik_ozeti` | Bir kez yazılır; karar `durum` alanında (K12) |
| `etl_duzeltme` | Yapılan değer düzeltmeleri | Kayıt + alan + değişim | tablo, kimlik, alan, eski, yeni | Aynı düzeltme ikinci kez yazılmaz |
| `etl_uyari` | İnceleme ve kritik uyarılar | Bir uyarı | `uyari_key` | Yalnız yeni yüklenen satırlar için eklenir |
| `fact_tahmin` | Tem–Eyl 2025 tahmini | Bir ay | `ay` | Yalnız `tahmin.py` (`sql/tahmin_schema.sql`); ETL dokunmaz |

Karantina etkisi ve yükleme etkisi ayrı tabloda tutulmaz: `etl_red` ile `v_etl_etki` görünümünden türetilir.

## İlişkiler ve kardinaliteler

| İlişki | Kardinalite | Zorlama |
|---|---|---|
| `dim_tarih`, `dim_urun`, `dim_sube`, `dim_musteri` → `fact_satis` | 1 : N | FOREIGN KEY |
| `dim_musteri` → `musteri_esleme` | 1 : N (özel üyelerin kaydı yoktur) | FOREIGN KEY |
| `fact_satis` satış → iadeleri | 1 : 0..N | Mantıksal; `v_kalite_iade_bagi`, `v_kalite_iade_asimi` boş olmalı |
| `etl_calistirma` → `etl_kaynak_dosya`, `etl_mutabakat`, `etl_duzeltme`, `etl_uyari` | 1 : N | FOREIGN KEY |
| `etl_kaynak_dosya` → `fact_satis`, `etl_red`, `etl_cakisma`, `etl_mutabakat` | 1 : N | FOREIGN KEY |
| `fact_satis` → `etl_cakisma`, `etl_uyari` | 1 : 0..N | Mantıksal |

**Neden bazı bağlar FOREIGN KEY değil:** DuckDB 1.5'te bir fact satırına başka satır ya da tablodan FK ile
başvuruluyorsa, o satırın anahtar sütunları güncellenemiyor. Sonradan gelen müşteriyi bağlamak (E3) ve
kontrollü düzeltme (K12) bunu gerektirdiği için bu bağlar kalite görünümleri ve testlerle denetlenir.

## Müşteri modeli

- `musteri_esleme`: **2.049 orijinal CRM kaydı** (`v_kontrol_musteri` buradan).
- `dim_musteri`: **1.998 tekil kişi** ve iki özel üye: `-1` anonim satış, `-2` CRM'de bulunamayan numara.
- Bilinmeyen müşteride numara `fact_satis.crm_musteri_no` içinde kalır; kayıt gelince satır gerçek kişiye
  bağlanır. Anonimde numara boştur. İkisi CHECK kısıtıyla ayrıdır.
- Segment ve şehir kişinin niteliğidir; çelişen kayıtlar birleşmediği için (K3) tektir.

## Para tipleri ve döviz

[para_hassasiyeti.md](para_hassasiyeti.md) tipleri aynen kullanılır. `kur` ve `birim_fiyat_tl` fact satırında
saklanır: geçmiş tutar, sonradan güncellenen kur dosyasından etkilenmez. TRY satırında `kur = 1` zorunludur.

## Zorunlu kontrol görünümleri

| Görünüm | Sütunlar (tip) | Kaynak |
|---|---|---|
| `v_kontrol_aylik` | `ay` DATE, `net_satis` DECIMAL(18,2) | fact + tarih |
| `v_kontrol_sube_ay` | `ay` DATE, `sube_kodu` VARCHAR, `net_satis` DECIMAL(18,2) | fact + tarih + şube |
| `v_kontrol_islem` | `ay` DATE, `islem_tipi` VARCHAR, `satir_sayisi` BIGINT | fact + tarih |
| `v_kontrol_urun` | `urun_kodu` VARCHAR | `dim_urun` |
| `v_kontrol_musteri` | `musteri_no` INTEGER | `musteri_esleme` |

Satışı olmayan ay görünümlerde satır üretmez. Aylık toplam kuruşa burada yuvarlanır.

## Grup 08 iş soruları

Sorgular: `sql/is_sorulari.sql`; her biri sentetik veriyle sınanır (`tests/test_views.py`). Gerçek cevaplar
henüz hesaplanmadı.

| Soru | Tablolar ve sütunlar | Hesap | Dikkat |
|---|---|---|---|
| 1. 2024'te en yüksek net satışlı şube | fact (`net_tutar_tl`), tarih (`yil`), şube (`sube_kodu`) | Şube bazında toplam, en büyüğü | İadeler düşülür |
| 2. İzmir Ç2 kategori artışı 2023→2024 | + şube (`sehir`), tarih (`ceyrek`), ürün (`kategori`) | (2024 − 2023) / 2023 × 100 | **Yüzdesel** en büyük artış; 2023 tabanı ≤ 0 olan kategori dışarıda |
| 3. Öğrenci ortalama sipariş tutarı 2024 | fact (`siparis_no`, `islem_tipi`), müşteri (`segment`) | Önce sipariş toplamı, sonra ortalama | Satır değil sipariş; yalnız satış |
| 4. En yüksek iade oranlı kategori | fact, ürün, tarih (`tarih`) | iade tutarı / satış tutarı | İki tutar ayrı toplanır; dönem 01.2023–06.2025 ile sınırlı |
| 5. Tatil / normal gün günlük ortalama farkı 2024 | tarih (`resmi_tatil`) **LEFT JOIN** fact | (tatil − normal) / normal × 100 | Satışsız gün 0 sayılır; aynı gündeki iki tatil tek gündür |
| 6. 2024 tekil müşteri | fact, müşteri (`uye_turu`) | `COUNT(DISTINCT kişi)` | Anonim hariç; aynı kişinin kayıtları tek |

## Değerlendirilen alternatifler

| Konu | Seçilen | Alternatif | Neden |
|---|---|---|---|
| Şema biçimi | Yıldız | Kar tanesi (kategori, şehir ayrı tablo) | 77 ürün ve 8 şube için ek join gereksiz |
| Boyut tarihçesi | SCD 1 | SCD 2 | Soruların hiçbiri tarihçe istemiyor; ham değerler ayrıca saklanıyor. Bedeli: segment ya da kategori değişirse geçmiş yeni değerle raporlanır |
| CRM kayıtları | `musteri_esleme` tek tablo | Ayrı CRM staging + eşleme | Aynı granülarite |
| Tatil | `dim_tarih` bayrağı + `ref_tatil` | Fact'e tatil bağlantı tablosu | Çoklu tatil satışları çoğaltırdı |
| Ödeme tipi | fact'te sütun | `dim_odeme` | Tek niteliği var |
| Red ve karantina | Tek `etl_red`, `durum` ile | İki tablo | Sütunlar aynı |

## ETL'ye (Aşama 3) devredilen kurallar

Şema bunları zorlar ya da taşıyacak yer sağlar; uygulaması henüz yazılmadı.

| Konu | Şemadaki karşılığı | ETL'nin yapacağı |
|---|---|---|
| Aynı dosyanın tekrar yüklenmesi | `satis_satiri` UNIQUE; `etl_red` ve `etl_cakisma` özetleri UNIQUE | Ambardaki satırları `identity` karşılaştırmasına önce vermek; aynısını `zaten_yuklu` saymak |
| E1 satışsız iade | İadede `orijinal_satis_key` zorunlu | Satışı ambarda ve yeni dosyada aramak; yoksa `etl_red` |
| E2 adedi aşan iade | `v_kalite_iade_asimi` | İlk iade dahil toplamı denetlemek; fazlasını `etl_cakisma` ya da `etl_red` |
| E3 bilinmeyen müşteri | `musteri_key = -2`, `crm_musteri_no` | Ciroya katıp `etl_uyari` yazmak; kayıt gelince yeniden bağlamak |
| E4, E5, E6 | CHECK kısıtları | Yüklemeden önce reddedip `etl_red`e yazmak (kısıt hatasıyla koşu düşmemeli) |
| K2 fiyat düzeltme | `birim_fiyat_ham`, `birim_fiyat`, `etl_duzeltme` | Referansa ambar geçmişini de katmak |
| K11 sonradan gelen referans | `etl_red.cozum_durumu` | Bekleyenleri `pending` olarak yeniden işlemek |
| K12 onaylı düzeltme | `etl_cakisma.durum` | Onaylı kaydı uygulamak, eskisini `etl_duzeltme`ye yazmak |
| USD yuvarlama | `net_tutar_tl` DECIMAL(18,4) | `cleaning.py` 4. haneye çift sayıya yuvarlıyor; yarım yukarıya çevrilmeli |
| Tahmin koruması | ETL betikleri `fact_tahmin` içermez (testli) | `tahmin_schema.sql` çalıştırmamak |

Şema `IF NOT EXISTS` ile kurulur: ileride sütun değişirse eski ambar kendiliğinden güncellenmez.

## Sütunlar

<!-- tablolar:başla -->

### `fact_satis`

| Sütun | Tip | Anahtar / kısıt | Açıklama |
|---|---|---|---|
| `satis_key` | BIGINT | PK, NOT NULL, varsayılan nextval('seq_satis') | yapay anahtar |
| `siparis_no` | VARCHAR | NOT NULL | sipariş numarası |
| `satir_no` | INTEGER | NOT NULL | sipariş satırı |
| `islem_tipi` | VARCHAR | NOT NULL | işlem tipi (E6) |
| `satis_satiri` | VARCHAR | UNIQUE | yalnız SATIS: "siparis_no\|satir_no"; iadede boş |
| `orijinal_satis_key` | BIGINT |  | yalnız IADE: iade edilen satışın satis_key değeri (E1) |
| `tarih_key` | INTEGER | FK → dim_tarih, NOT NULL | işlem günü |
| `islem_zamani` | TIMESTAMP | NOT NULL | işlem zamanı |
| `saat_biliniyor` | BOOLEAN | NOT NULL | kaynakta saat var mı |
| `sube_key` | INTEGER | FK → dim_sube, NOT NULL | şube |
| `urun_key` | INTEGER | FK → dim_urun, NOT NULL | ürün |
| `musteri_key` | INTEGER | FK → dim_musteri, NOT NULL | kişi, anonim ya da bilinmeyen |
| `crm_musteri_no` | INTEGER |  | satıştaki CRM numarası; anonimde boş (E3) |
| `adet` | INTEGER | NOT NULL | adet; iadede de pozitif (E4) |
| `birim_fiyat_ham` | DECIMAL(18,2) | NOT NULL | kaynaktaki fiyat |
| `birim_fiyat` | DECIMAL(18,2) | NOT NULL | düzeltilmiş fiyat (K2) |
| `para_birimi` | VARCHAR | NOT NULL | kaynak para birimi |
| `kur` | DECIMAL(10,4) | NOT NULL | yükleme anında uygulanan kur |
| `birim_fiyat_tl` | DECIMAL(18,6) | NOT NULL | birim_fiyat x kur |
| `indirim_orani` | DECIMAL(5,4) | NOT NULL | indirim (E5) |
| `odeme_tipi` | VARCHAR |  | ödeme yöntemi |
| `net_tutar_tl` | DECIMAL(18,4) | NOT NULL | işaretli net tutar; iade negatif |
| `uyari_seviyesi` | VARCHAR | NOT NULL, varsayılan 'normal' | K6 |
| `inceleme_notu` | VARCHAR |  | uyarı açıklaması |
| `icerik_ozeti` | VARCHAR | NOT NULL | normalleştirilmiş içeriğin özeti |
| `dosya_key` | INTEGER | FK → etl_kaynak_dosya, NOT NULL | ilk geldiği dosya |
| `kaynak_satir` | INTEGER | NOT NULL | dosyadaki satır no |
| `ilk_kabul_zamani` | TIMESTAMP | NOT NULL, varsayılan current_timestamp | ilk yükleme (K12) |

CHECK kısıtları:

- `CHECK((siparis_no != ''))`
- `CHECK((satir_no > 0))`
- `CHECK((islem_tipi IN ('SATIS', 'IADE')))`
- `CHECK((adet > 0))`
- `CHECK((birim_fiyat >= 0))`
- `CHECK((para_birimi IN ('TRY', 'USD')))`
- `CHECK((kur > 0))`
- `CHECK((indirim_orani BETWEEN 0 AND 1))`
- `CHECK((uyari_seviyesi IN ('normal', 'inceleme', 'kritik')))`
- `CHECK((satis_satiri IS NOT DISTINCT FROM CASE WHEN ((islem_tipi = 'SATIS')) THEN (((siparis_no || '|') || CAST(satir_no AS VARCHAR))) ELSE NULL END))`
- `CHECK(((islem_tipi = 'IADE') = (orijinal_satis_key IS NOT NULL)))`
- `CHECK(((musteri_key = -1) = (crm_musteri_no IS NULL)))`
- `CHECK(((para_birimi != 'TRY') OR (kur = 1)))`
- `CHECK((((islem_tipi = 'SATIS') AND (net_tutar_tl >= 0)) OR ((islem_tipi = 'IADE') AND (net_tutar_tl <= 0))))`
- `CHECK((abs((abs(net_tutar_tl) - ((adet * birim_fiyat_tl) * (1 - indirim_orani)))) <= 0.0001))`

### `dim_tarih`

| Sütun | Tip | Anahtar / kısıt | Açıklama |
|---|---|---|---|
| `tarih_key` | INTEGER | PK, NOT NULL | yyyymmdd biçiminde anahtar |
| `tarih` | DATE | UNIQUE, NOT NULL | takvim günü (doğal anahtar) |
| `yil` | INTEGER | NOT NULL | yıl |
| `ceyrek` | INTEGER | NOT NULL | çeyrek |
| `ay` | INTEGER | NOT NULL | ay numarası |
| `ay_baslangic` | DATE | NOT NULL | ayın ilk günü (kontrol görünümlerinin ay alanı) |
| `ay_adi` | VARCHAR | NOT NULL | Türkçe ay adı |
| `gun` | INTEGER | NOT NULL | ayın günü |
| `haftanin_gunu` | INTEGER | NOT NULL | 1 = pazartesi |
| `hafta_sonu` | BOOLEAN | NOT NULL | cumartesi veya pazar |
| `resmi_tatil` | BOOLEAN | NOT NULL, varsayılan CAST('f' AS BOOLEAN) | resmî tatil bayrağı |
| `tatil_adi` | VARCHAR |  | aynı gündeki adlar "; " ile |
| `tatil_turu` | VARCHAR |  | aynı gündeki türler "; " ile |
| `tatil_sayisi` | INTEGER | NOT NULL, varsayılan 0 | gündeki tatil sayısı |

CHECK kısıtları:

- `CHECK((ceyrek BETWEEN 1 AND 4))`
- `CHECK((ay BETWEEN 1 AND 12))`
- `CHECK((haftanin_gunu BETWEEN 1 AND 7))`
- `CHECK((tatil_sayisi >= 0))`
- `CHECK((resmi_tatil = (tatil_sayisi > 0)))`
- `CHECK((tarih_key = ((("year"(tarih) * 10000) + ("month"(tarih) * 100)) + "day"(tarih))))`

### `dim_urun`

| Sütun | Tip | Anahtar / kısıt | Açıklama |
|---|---|---|---|
| `urun_key` | INTEGER | PK, NOT NULL, varsayılan nextval('seq_urun') | yapay anahtar |
| `urun_kodu` | VARCHAR | UNIQUE, NOT NULL | doğal anahtar (P0045) |
| `urun_adi` | VARCHAR | NOT NULL | ürün adı |
| `kategori` | VARCHAR | NOT NULL | standart kategori yazımı |
| `kategori_ham` | VARCHAR |  | kaynaktaki yazım |
| `alt_kategori` | VARCHAR |  | alt kategori |
| `marka` | VARCHAR |  | marka |
| `baz_fiyat_tl` | DECIMAL(18,2) |  | liste fiyatı |
| `baz_maliyet_tl` | DECIMAL(18,2) |  | maliyet; boş olabilir, doldurulmaz |
| `lansman_tarihi` | DATE |  | satışa çıkış tarihi |
| `durum` | VARCHAR |  | ürün durumu |
| `guncellenme_zamani` | TIMESTAMP | NOT NULL, varsayılan current_timestamp | son yazım |

CHECK kısıtları:

- `CHECK((urun_kodu != ''))`

### `dim_sube`

| Sütun | Tip | Anahtar / kısıt | Açıklama |
|---|---|---|---|
| `sube_key` | INTEGER | PK, NOT NULL, varsayılan nextval('seq_sube') | yapay anahtar |
| `sube_kodu` | VARCHAR | UNIQUE, NOT NULL | doğal anahtar (SB01) |
| `sube_adi` | VARCHAR | NOT NULL | şube adı |
| `sehir` | VARCHAR | NOT NULL | şehir |
| `ilce` | VARCHAR |  | ilçe |
| `bolge` | VARCHAR |  | bölge |
| `acilis_tarihi` | DATE |  | açılış tarihi |
| `guncellenme_zamani` | TIMESTAMP | NOT NULL, varsayılan current_timestamp | son yazım |

CHECK kısıtları:

- `CHECK(regexp_full_match(sube_kodu, 'SB[0-9]{2,}'))`

### `dim_musteri`

| Sütun | Tip | Anahtar / kısıt | Açıklama |
|---|---|---|---|
| `musteri_key` | INTEGER | PK, NOT NULL, varsayılan nextval('seq_musteri') | yapay anahtar; -1 anonim, -2 CRM'de yok |
| `kisi_no` | INTEGER | UNIQUE | kişi kimliği: birleşen kayıtların en küçük CRM numarası |
| `uye_turu` | VARCHAR | NOT NULL | üye türü |
| `ad_soyad` | VARCHAR |  | kişinin adı |
| `segment` | VARCHAR |  | Bireysel / Öğrenci / Kurumsal |
| `sehir` | VARCHAR |  | şehir |
| `ulke` | VARCHAR |  | ülke |
| `eposta` | VARCHAR |  | normalleştirilmiş e-posta |
| `telefon` | VARCHAR |  | 10 haneli telefon |
| `kayit_tarihi` | DATE |  | kişinin en erken kayıt tarihi |
| `dogum_yili` | INTEGER |  | doğum yılı |
| `cinsiyet` | VARCHAR |  | cinsiyet |
| `guncellenme_zamani` | TIMESTAMP | NOT NULL, varsayılan current_timestamp | son yazım |

CHECK kısıtları:

- `CHECK((uye_turu IN ('KAYITLI', 'ANONIM', 'BILINMEYEN')))`
- `CHECK(((uye_turu = 'KAYITLI') = ((kisi_no IS NOT NULL) AND (musteri_key > 0))))`
- `CHECK(((uye_turu = 'ANONIM') = (musteri_key = -1)))`
- `CHECK(((uye_turu = 'BILINMEYEN') = (musteri_key = -2)))`

### `musteri_esleme`

| Sütun | Tip | Anahtar / kısıt | Açıklama |
|---|---|---|---|
| `musteri_no` | INTEGER | PK, NOT NULL | orijinal CRM kayıt numarası |
| `musteri_key` | INTEGER | FK → dim_musteri, NOT NULL | bağlı kişi |
| `eslesme_durumu` | VARCHAR | NOT NULL | K3 sonucu |
| `eslesme_kurali` | VARCHAR |  | eşleşmeyi öneren kural |
| `celiski_alanlari` | VARCHAR |  | birleşmeyi engelleyen alanlar |
| `ad_soyad_ham` | VARCHAR |  | CRM'deki ad |
| `segment_ham` | VARCHAR |  | CRM'deki segment |
| `sehir_ham` | VARCHAR |  | CRM'deki şehir |
| `ulke` | VARCHAR |  | CRM'deki ülke |
| `eposta_ham` | VARCHAR |  | CRM'deki e-posta |
| `telefon_ham` | VARCHAR |  | CRM'deki telefon |
| `kayit_tarihi_ham` | VARCHAR |  | CRM'deki kayıt tarihi |
| `dogum_yili` | INTEGER |  | CRM'deki doğum yılı |
| `cinsiyet` | VARCHAR |  | CRM'deki cinsiyet |
| `guncellenme_zamani` | TIMESTAMP | NOT NULL, varsayılan current_timestamp | son yazım |

CHECK kısıtları:

- `CHECK((musteri_no > 0))`
- `CHECK((musteri_key > 0))`
- `CHECK((eslesme_durumu IN ('tekil', 'birlestirildi', 'inceleme')))`

### `ref_kur`

| Sütun | Tip | Anahtar / kısıt | Açıklama |
|---|---|---|---|
| `donem` | VARCHAR | PK, NOT NULL | YYYY-MM |
| `usd_try` | DECIMAL(10,4) | NOT NULL | aylık ortalama USD/TRY |
| `kaynak_dosya` | VARCHAR |  | son geldiği dosya |
| `guncellenme_zamani` | TIMESTAMP | NOT NULL, varsayılan current_timestamp | son yazım |

CHECK kısıtları:

- `CHECK(regexp_full_match(donem, '[0-9]{4}-(0[1-9]|1[0-2])'))`
- `CHECK((usd_try > 0))`

### `ref_tatil`

| Sütun | Tip | Anahtar / kısıt | Açıklama |
|---|---|---|---|
| `tarih` | DATE | PK, NOT NULL | tatil günü |
| `tatil_adi` | VARCHAR | PK, NOT NULL | tatil adı |
| `tur` | VARCHAR |  | tatil türü |
| `kaynak_dosya` | VARCHAR |  | son geldiği dosya |

Bileşik PRIMARY KEY: (tarih, tatil_adi)

CHECK kısıtları:

- `CHECK((tatil_adi != ''))`

### `etl_calistirma`

| Sütun | Tip | Anahtar / kısıt | Açıklama |
|---|---|---|---|
| `calistirma_key` | INTEGER | PK, NOT NULL, varsayılan nextval('seq_calistirma') | koşu numarası |
| `baslangic_zamani` | TIMESTAMP | NOT NULL, varsayılan current_timestamp | başlama |
| `bitis_zamani` | TIMESTAMP |  | bitiş |
| `durum` | VARCHAR | NOT NULL, varsayılan 'calisiyor' | sonuç |
| `girdi_klasoru` | VARCHAR | NOT NULL | --girdi değeri |
| `hata_mesaji` | VARCHAR |  | hata varsa |

CHECK kısıtları:

- `CHECK((durum IN ('calisiyor', 'basarili', 'hatali')))`

### `etl_kaynak_dosya`

| Sütun | Tip | Anahtar / kısıt | Açıklama |
|---|---|---|---|
| `dosya_key` | INTEGER | PK, NOT NULL, varsayılan nextval('seq_dosya') | yapay anahtar |
| `calistirma_key` | INTEGER | FK → etl_calistirma, NOT NULL | koşu |
| `kaynak_turu` | VARCHAR | NOT NULL | kaynak türü |
| `dosya_adi` | VARCHAR | NOT NULL | dosya adı (yol değil) |
| `sha256` | VARCHAR | NOT NULL | içerik özeti |
| `boyut_bayt` | BIGINT | NOT NULL | dosya boyutu |

Bileşik UNIQUE: (calistirma_key, dosya_adi)

CHECK kısıtları:

- `CHECK((kaynak_turu IN ('satislar', 'musteriler', 'urunler', 'doviz_kurlari', 'resmi_tatiller')))`
- `CHECK((length(sha256) = 64))`
- `CHECK((boyut_bayt >= 0))`

### `etl_mutabakat`

| Sütun | Tip | Anahtar / kısıt | Açıklama |
|---|---|---|---|
| `calistirma_key` | INTEGER | PK, FK → etl_calistirma, NOT NULL | koşu |
| `dosya_key` | INTEGER | PK, FK → etl_kaynak_dosya, NOT NULL | satış dosyası |
| `okunan` | INTEGER | NOT NULL | dosyadaki satır |
| `kabul` | INTEGER | NOT NULL | ilk kez yüklenen |
| `zaten_yuklu` | INTEGER | NOT NULL | ambarda aynısı olan |
| `tekrar` | INTEGER | NOT NULL | aynı koşuda tekrar |
| `cakisma` | INTEGER | NOT NULL | aynı kimlik, farklı içerik |
| `reddedilen` | INTEGER | NOT NULL | reddedilen |
| `karantina` | INTEGER | NOT NULL | karantinaya alınan |

Bileşik PRIMARY KEY: (calistirma_key, dosya_key)

CHECK kısıtları:

- `CHECK((okunan >= 0))`
- `CHECK((kabul >= 0))`
- `CHECK((zaten_yuklu >= 0))`
- `CHECK((tekrar >= 0))`
- `CHECK((cakisma >= 0))`
- `CHECK((reddedilen >= 0))`
- `CHECK((karantina >= 0))`
- `CHECK((okunan = (((((kabul + zaten_yuklu) + tekrar) + cakisma) + reddedilen) + karantina)))`

### `etl_red`

| Sütun | Tip | Anahtar / kısıt | Açıklama |
|---|---|---|---|
| `red_key` | BIGINT | PK, NOT NULL, varsayılan nextval('seq_red') | yapay anahtar |
| `durum` | VARCHAR | NOT NULL | neden dışarıda |
| `kural_id` | VARCHAR | NOT NULL | uygulanan kural |
| `gerekce` | VARCHAR | NOT NULL | açıklama |
| `siparis_no` | VARCHAR |  | ham değer |
| `satir_no` | VARCHAR |  | ham değer |
| `islem_tipi` | VARCHAR |  | ham değer |
| `tarih` | VARCHAR |  | ham değer |
| `sube_kodu` | VARCHAR |  | ham değer |
| `musteri_id` | VARCHAR |  | ham değer |
| `urun_kodu` | VARCHAR |  | ham değer |
| `adet` | VARCHAR |  | ham değer |
| `birim_fiyat` | VARCHAR |  | ham değer |
| `para_birimi` | VARCHAR |  | ham değer |
| `indirim_orani` | VARCHAR |  | ham değer |
| `odeme_tipi` | VARCHAR |  | ham değer |
| `icerik_ozeti` | VARCHAR | UNIQUE, NOT NULL | aynı satır ikinci kez yazılmaz |
| `dosya_key` | INTEGER | FK → etl_kaynak_dosya, NOT NULL | ilk geldiği dosya |
| `kaynak_satir` | INTEGER | NOT NULL | dosyadaki satır no |
| `tespit_zamani` | TIMESTAMP | NOT NULL, varsayılan current_timestamp | ilk tespit |
| `cozum_durumu` | VARCHAR | NOT NULL, varsayılan 'bekliyor' | yeniden işleme (K11) |
| `cozum_zamani` | TIMESTAMP |  | çözüm zamanı |

CHECK kısıtları:

- `CHECK((durum IN ('reddedildi', 'karantina')))`
- `CHECK((cozum_durumu IN ('bekliyor', 'yuklendi', 'kapatildi')))`

### `etl_cakisma`

| Sütun | Tip | Anahtar / kısıt | Açıklama |
|---|---|---|---|
| `cakisma_key` | BIGINT | PK, NOT NULL, varsayılan nextval('seq_cakisma') | yapay anahtar |
| `satis_key` | BIGINT | NOT NULL | korunan fact satırı (mantıksal bağ) |
| `orijinal_kayit` | JSON | NOT NULL | kabul edilmiş kayıt |
| `yeni_kayit` | JSON | NOT NULL | sonradan gelen kayıt |
| `farkli_alanlar` | VARCHAR | NOT NULL | virgülle ayrılmış alan adları |
| `orijinal_dosya_key` | INTEGER | FK → etl_kaynak_dosya, NOT NULL | ilk dosya |
| `orijinal_satir` | INTEGER | NOT NULL | ilk dosyadaki satır |
| `yeni_dosya_key` | INTEGER | FK → etl_kaynak_dosya, NOT NULL | yeni dosya |
| `yeni_satir` | INTEGER | NOT NULL | yeni dosyadaki satır |
| `yeni_icerik_ozeti` | VARCHAR | UNIQUE, NOT NULL | aynı çakışma ikinci kez açılmaz |
| `tespit_zamani` | TIMESTAMP | NOT NULL, varsayılan current_timestamp | tespit |
| `gerekce` | VARCHAR | NOT NULL | çakışma gerekçesi |
| `durum` | VARCHAR | NOT NULL, varsayılan 'bekliyor' | K12 kararı |
| `karar_zamani` | TIMESTAMP |  | karar zamanı |

CHECK kısıtları:

- `CHECK((durum IN ('bekliyor', 'reddedildi', 'uygulandi')))`

### `etl_duzeltme`

| Sütun | Tip | Anahtar / kısıt | Açıklama |
|---|---|---|---|
| `duzeltme_key` | BIGINT | PK, NOT NULL, varsayılan nextval('seq_duzeltme') | yapay anahtar |
| `calistirma_key` | INTEGER | FK → etl_calistirma, NOT NULL | koşu |
| `tablo` | VARCHAR | NOT NULL | etkilenen tablo |
| `kayit_kimligi` | VARCHAR | NOT NULL | doğal anahtar; satışta içerik özeti |
| `alan` | VARCHAR | NOT NULL | alan |
| `eski_deger` | VARCHAR |  | önceki / ham değer |
| `yeni_deger` | VARCHAR |  | yazılan değer |
| `kural_id` | VARCHAR | NOT NULL | K2, K8, K9, K12... |
| `zaman` | TIMESTAMP | NOT NULL, varsayılan current_timestamp | yazım |

Bileşik UNIQUE: (tablo, kayit_kimligi, alan, eski_deger, yeni_deger)

### `etl_uyari`

| Sütun | Tip | Anahtar / kısıt | Açıklama |
|---|---|---|---|
| `uyari_key` | BIGINT | PK, NOT NULL, varsayılan nextval('seq_uyari') | yapay anahtar |
| `calistirma_key` | INTEGER | FK → etl_calistirma, NOT NULL | koşu |
| `seviye` | VARCHAR | NOT NULL | önem |
| `kural_id` | VARCHAR | NOT NULL | kural |
| `aciklama` | VARCHAR | NOT NULL | açıklama |
| `satis_key` | BIGINT |  | ilgili fact satırı (mantıksal bağ) |
| `kayit_sayisi` | INTEGER | NOT NULL, varsayılan 1 | etkilenen kayıt |

CHECK kısıtları:

- `CHECK((seviye IN ('inceleme', 'kritik')))`
- `CHECK((kayit_sayisi > 0))`

### `fact_tahmin`

| Sütun | Tip | Anahtar / kısıt | Açıklama |
|---|---|---|---|
| `ay` | DATE | PK, NOT NULL | tahmin edilen ayın ilk günü |
| `tahmin` | DECIMAL(18,2) | NOT NULL | net satış tahmini (TL) |
| `alt_sinir` | DECIMAL(18,2) |  | tahmin aralığı alt sınırı |
| `ust_sinir` | DECIMAL(18,2) |  | tahmin aralığı üst sınırı |
| `model` | VARCHAR | NOT NULL | yöntem adı |
| `egitim_son_ayi` | DATE | NOT NULL | eğitimde kullanılan son ay |
| `test_mape` | DECIMAL(9,4) |  | geçmiş dönem testi hatası (%) |
| `olusturma_zamani` | TIMESTAMP | NOT NULL, varsayılan current_timestamp | üretim zamanı |

CHECK kısıtları:

- `CHECK(("day"(ay) = 1))`

<!-- tablolar:bitir -->
