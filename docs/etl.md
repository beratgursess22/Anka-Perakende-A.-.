# ETL süreci

```bash
python etl.py --girdi data/raw --ambar data/warehouse/anka.duckdb
```

İsteğe bağlı: `--cikti` (denetim CSV'leri, varsayılan `data/exports`), `--gunluk` (koşu raporu,
varsayılan `outputs/logs`), `--kurallar` (kalite kuralları). Başarıda çıkış kodu 0, hatada 1.
ETL yalnız ham dosyaları okur; `data/cleaned` ve `data/exports` girdi değildir.

## Modüller

| Modül | Görev |
|---|---|
| `src/load/pipeline.py` | Akış, transaction, doğrulama |
| `src/load/state.py` | Ambardaki geçmişi, referansları ve bekleyen satırları geri okur |
| `src/load/dimensions.py` | Referans tabloları ve boyutlar |
| `src/load/sales.py` | Fact, red, çakışma, düzeltme, uyarı ve mutabakat yazımı |
| `src/load/outputs.py` | Denetim CSV'leri ve koşu raporu |
| `src/load/corrections.py` | Onaylı kur (K15) ve çakışma (K12) düzeltmeleri |
| `src/validation/field_rules.py` | Satır geçerlilik kuralları |

## İşlem sırası

1. Şema ve görünümler kurulur (`IF NOT EXISTS`; var olan veri silinmez).
2. Koşu `etl_calistirma`ya yazılır; transaction açılır.
3. Dosyalar keşfedilir (`satislar*.csv`, `musteriler*.json/jsonl`, `urunler*.xlsx`,
   `doviz_kurlari*.csv`, `resmi_tatiller*.csv`); adı, boyutu ve SHA-256 değeri kaydedilir.
4. Ambar geçmişi ve bekleyen satırlar, yeni satışlardan **önce** gelecek şekilde birlikte
   sınıflandırılır; ürün, şube, müşteri, kur ve tatil referansları ambardakilerle birleştirilir.
5. Boyutlar yazılır: ürün, şube, kur, tatil ve takvim, müşteri.
6. Fact yazılır: önce satışlar, sonra iadeler (iade satış satırına bağlanır).
7. Red/karantina, çakışma, düzeltme, uyarı ve mutabakat kayıtları yazılır.
8. CRM kaydı gelen eski satışlar gerçek kişiye bağlanır (satır çoğalmaz).
9. Commit öncesi denetim: parasal toplam = önceki toplam + eklenenler; `v_kalite_*` görünümleri boş;
   satır mutabakatı `okunan = kabul + zaten yüklü + tekrar + çakışma + reddedilen + karantina`.
10. Commit; ardından CSV'ler ve rapor üretilir.

Herhangi bir adım hata verirse transaction geri alınır. Ambarda yalnız `durum = 'hatali'` koşu kaydı kalır.

## Geçerlilik kuralları

| Kural | Koşul | Sonuç |
|---|---|---|
| OKUMA | Okunamayan tarih/adet/fiyat, geçersiz satır no ya da müşteri numarası, negatif fiyat | Reddedilir |
| E6 | `SATIS`/`IADE` dışında işlem tipi | Reddedilir |
| E4 | Adet pozitif tam sayı değil | Reddedilir |
| E5 | İndirim 0–1 dışında | Reddedilir |
| REFERANS | Tanımsız şube ya da ürün, kur yok | Bekler; referans gelince yüklenir |
| K1 | Karantina adedi | Fact'e girmez; bağlı iadesi de karantinada |
| E1 | İadenin satışı yok ya da ürün farklı | Bekler; satış gelince yüklenir |
| E2 | İadeler toplamı satılan adedi aşıyor | Fazla olan iade reddedilir |
| E3 | Müşteri numarası CRM'de yok | **Yüklenir** (`musteri_key = -2`), uyarı yazılır, tekil müşteriye sayılmaz (K13) |

Reddedilen satırlar `etl_red`de ham hâliyle durur. `cozum_durumu`: `bekliyor`, `yuklendi`, `kapatildi`.
Bekleyen satır, dosyası klasörden kaldırılmış olsa da sonraki koşularda yeniden değerlendirilir.

## Artımlı yükleme

- **Tekrar denetimi işlem bazlıdır** (sipariş, satır, tip, zaman, içerik); dosya özeti karar vermez.
  Aynı dosya yeniden gelirse satırlar `zaten_yuklu` olur.
- Aynı kimlikli farklı içerik `etl_cakisma`ya yazılır; kabul edilmiş satır değişmez (K12).
- Yeni iade, ambardaki satışa ve önceki iadelere göre denetlenir.
- Yeni ürün/müşteri eklenir; bilinen kodun nitelikleri güncellenir (SCD 1). Verilmiş kişi anahtarı
  değişmez. `Subeler` sayfası olmayan ürün dosyasında şubeler korunur.
- Kur dosyası `ref_kur`u günceller; yüklenmiş satışların kuru değişmez ve koşu uyarı verir (K15).
- Tatiller birleştirilir; dosyadan çıkarılan tatil silinmez.
- `fact_tahmin`e hiçbir ETL SQL'i dokunmaz.
- Mutabakat yalnız o koşuda **dosyalardan okunan** satırları sayar; beklemeden yeniden işlenenler
  raporda ayrı gösterilir.

## Onaylı düzeltmeler

Kur düzeltmesi önce etkisini gösterir; `--uygula` ile yazar:

```bash
python -m tools.duzelt kur --ambar data/warehouse/anka.duckdb --donem 2024-03 --kur 32.1500 --gerekce "kaynak belge"
```

Çakışma kararı (`--karar uygula` ya da `reddet`):

```bash
python -m tools.duzelt cakisma --ambar data/warehouse/anka.duckdb --no 1 --karar uygula --gerekce "kaynak sistemden doğrulandı"
```

Her değişikliğin eski ve yeni değeri `etl_duzeltme`de, gerekçesi `etl_uyari`da saklanır.

## Bilinen sınırlamalar

- Referans bekleyen satır, yalnız `etl_red`de saklanan 12 ham sütundan yeniden kurulur.
- İade kimliği kaynakta olmadığından [karar kayıtlarındaki](decisions.md) sınırlamalar geçerlidir.
- Şema sürüm geçişi yoktur: sütun ya da kısıt değişirse ambar yeniden kurulmalıdır.
- Aynı ambara iki ETL aynı anda çalıştırılamaz (DuckDB dosyayı kilitler).
- Karantina kuralı gevşetilirse önceden karantinaya alınan satırlar kendiliğinden yüklenmez;
  ambar yeniden kurulmalıdır.
