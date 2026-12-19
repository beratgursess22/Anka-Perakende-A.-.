# Çalıştırma

Python 3.12 ile sınandı. Komutlar proje kökünden verilir.

## Kurulum

```bash
python3.12 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## Veri ambarını yükleme

```bash
python etl.py --girdi data/raw --ambar data/warehouse/anka.duckdb
```

Aynı komut yeni dosyalarla tekrar çalıştırılır (artımlı). Denetim CSV'leri `data/exports/`, koşu raporu
`outputs/logs/` altına yazılır. Ayrıntı ve onaylı düzeltme komutları: [docs/etl.md](docs/etl.md).

Çıkış kodu: `0` tamam; `1` yükleme başarısız, veri yazılmadı; `2` veri yazıldı ama CSV/rapor üretilemedi.

Temmuz 2025 senaryo testleri (geçici ambarlarda çalışır, `data/warehouse` değişmez):

```bash
python -m pytest tests/test_temmuz_2025.py
```

## İş sorularının cevapları

Ambar yüklendikten sonra:

```bash
python -m src.analytics.answers --ambar data/warehouse/anka.duckdb --duyarlilik data/raw
```

`cevaplar.json` ve `docs/is_sorulari.md` yeniden üretilir. `--duyarlilik` isteğe bağlıdır (karantina
kararının etkisini geçici bir ambarda hesaplar). Elle düzenlemeyin.

## Denetim ve belge komutları

Temizlenmiş denetim dosyaları (`data/cleaned/`, `data/rejected/`; git dışı):

```bash
python -m src.validation.export_cleaned --girdi data/raw
```

Şema diyagramları ve sütun tabloları (şema değişince):

```bash
python tools/sema_belgele.py
```

CSV dosyalarını ve `data/raw` içindekileri Excel'de açıp **kaydetmeyin**: Türkçe bölge ayarında sütun yapısı
ve satırlar bozulur.

Kalite tablosu ve veri sözlüğünü yeniden üretmek (test sonuçları için testleri de çalıştırır):

```bash
python -m src.validation.report --girdi data/raw --cikti docs
```

K1–K3 karar raporları (maskesiz müşteri eşleme tablosu `data/exports/` altına yazılır):

```bash
python -m src.validation.decision_reports --girdi data/raw
```

Karantina ve satır mutabakatı (kayıtlar `data/rejected/`, aylık denetim `data/exports/` altına):

```bash
python -m src.validation.audit --girdi data/raw
```

Karantina kararını değiştirmek için `config/kalite_kurallari.json` düzenlenir. Teslim zip'inde
`config/` klasörü bulunmalıdır.

Claude konuşma kayıtlarını güncellemek:

```bash
python tools/konusma_aktar.py
```

Testler:

```bash
python -m pytest
```

`data/raw` git deposunda yoktur; `grup_08.zip` içindeki dosyaları bu klasöre kopyalayın.
Ham veri yoksa gerçek veriye bağlı testler atlanır.

## Satış tahmini

```bash
python tahmin.py --ambar data/warehouse/anka.duckdb
```

`fact_tahmin` tablosunu yazar (Temmuz–Eylül 2025). Tablo doluysa teslim tahmini korunur; `--yeniden`
aynı eğitim sınırıyla (Haziran 2025) yeniden hesaplar. Tablolar, grafikler ve belge:

```bash
python -m src.forecasting.report --ambar data/warehouse/anka.duckdb --duyarlilik data/raw
```

## Teslim paketi denetimi (son aşamada yapılacak)

Ham veri ve ambar git dışında olduğu için zip, depodan değil hazırlanan klasörden alınmalıdır.

- [ ] Zip boş bir klasöre açıldı, yeni bir sanal ortamda `pip install -r requirements.txt` çalıştı.
- [ ] `etl.py` ve `tahmin.py` standart komutlarla hatasız bitti.
- [ ] Dolu DuckDB ambarı ve `cevaplar.json` pakette.
- [ ] Testler geçti, dashboard açıldı.
- [ ] `.venv`, `__pycache__` pakette yok.
- [ ] `outputs/ai_logs/orijinal/` pakette (git'te yoktur).
