# Satış tahmin modeli (Aşama 5)

Bu belge `python -m src.forecasting.report` ile üretilir; elle değiştirmeyin. Yorum bölümü [tahmin_yorum.md](tahmin_yorum.md) dosyasındadır.

## 1. Veri

Kaynak `v_kontrol_aylik`; 30 kesintisiz ay (Ocak 2023 – Haziran 2025). Eğitim: ilk 24 ay. Test: 01.2025 – 06.2025. Sorgu Haziran 2025 ile sınırlıdır; sonradan yüklenen aylar modele girmez.

## 2. Keşifsel analiz

### Eğilim

| Yıl | Ay sayısı | Net satış (TL) | Aynı aylara göre büyüme | Yeni şube hariç büyüme |
|---|---|---|---|---|
| 2023 | 12 | 65.812.404 | — | — |
| 2024 | 12 | 106.298.212 | %61,5 | %46,7 |
| 2025 | 6 | 65.315.857 | %41,5 | %35,6 |

![Aylık seri](../outputs/tahmin/01_aylik_seri.png)
![Yıllara göre](../outputs/tahmin/02_yillara_gore.png)

### Mevsimsellik

| Ay | Katsayı (eğitim, 24 ay) | Katsayı (tümü, 30 ay) |
|---|---|---|
| 1 | 0,77 | 0,77 |
| 2 | 0,87 | 0,87 |
| 3 | 1,00 | 1,00 |
| 4 | 1,14 | 1,14 |
| 5 | 1,02 | 1,01 |
| 6 | 1,08 | 1,08 |
| 7 | 0,91 | 0,88 |
| 8 | 0,78 | 0,79 |
| 9 | 0,96 | 0,94 |
| 10 | 1,02 | 0,98 |
| 11 | 1,23 | 1,28 |
| 12 | 1,21 | 1,27 |

![Mevsim](../outputs/tahmin/03_mevsim_katsayilari.png)
![ACF](../outputs/tahmin/04_otokorelasyon.png)

### Aykırı değer

Yöntem: log eğilim + ay kuklası artıklarında sağlam z puanı, eşik 3,5. Eşiği aşan ay sayısı: 0.

| Ay | Artık (%) | z |
|---|---|---|
| 02.2024 | 17,3 | 3,40 |
| 06.2025 | -14,5 | -2,86 |
| 06.2024 | 12,6 | 2,59 |
| 05.2025 | 11,2 | 2,34 |
| 04.2024 | 8,6 | 1,87 |

Hiçbir ay silinmedi ya da düzeltilmedi.

### Durağanlık

| Seri | Gözlem | ADF p (H0: birim kök) | KPSS p (H0: durağan) |
|---|---|---|---|
| log düzey | 30 | 0,649 | 0,010 |
| log birinci fark | 29 | 0,000 | 0,100 |
| log mevsimsel fark (12) | 18 | 0,008 | 0,038 |

KPSS p değerleri statsmodels tablosunun 0,01–0,10 sınırında kesilir. Bu kadar az gözlemle iki testin de gücü düşüktür.

## 3. Modeller ve seçim ölçütü

**Seçim ölçütü:** 1) Mevsimselliği temsil edemeyen (Naive, Holt), yakınsamayan ya da pozitif/sonlu tahmin üretmeyen modeller seçilemez; yalnız kıyas için raporlanır. 2) Kalanlar arasında Ocak–Haziran 2025 WAPE değeri en düşük olan seçilir. 3) En iyiye 1 puan içinde kalanlar eşit sayılır; bunlardan parametre sayısı az olan, o da eşitse MAPE değeri düşük olan seçilir.

Her modelin yapısı tek sürüm olarak sabitlendi; test sonucuna göre ayar yapılmadı (SARIMA'nın p, q değerleri yalnız eğitim verisinde AICc ile seçilir). **Altı aylık test dönemi model seçiminde kullanılmıştır; ayrı, bağımsız bir test dönemi yoktur.** Seçilen modelin aşağıdaki hatası bu nedenle iyimser olabilir.

## 4. Model karşılaştırması (Ocak–Haziran 2025)

| Model | MAE (TL) | RMSE (TL) | MAPE | WAPE | Yanlılık | Parametre | Seçilebilir |
|---|---|---|---|---|---|---|---|
| Naive | 3.244.973 | 3.691.087 | %34,43 | %29,81 | %27,13 | 0 | hayır (mevsimsiz) |
| Seasonal Naive | 3.191.349 | 3.584.554 | %28,30 | %29,32 | %-29,32 | 0 | evet |
| Büyümeli Seasonal Naive | 1.987.880 | 2.344.334 | %18,92 | %18,26 | %14,17 | 1 | evet |
| Holt | 4.473.535 | 4.811.213 | %45,94 | %41,09 | %41,09 | 4 | yakınsamadı |
| **Holt-Winters** | 1.342.812 | 1.598.462 | %12,06 | %12,34 | %3,75 | 17 | evet |
| SARIMA | 1.992.730 | 2.352.962 | %18,97 | %18,31 | %14,28 | 2 | evet |
| Regresyon (eğilim + ay) | 1.736.163 | 2.028.322 | %16,27 | %15,95 | %12,17 | 13 | evet |

Yanlılık: toplam (tahmin − gerçekleşen) / toplam gerçekleşen; artı işaret fazla tahmin demektir.

Model notları:

- Büyümeli Seasonal Naive: yıllık büyüme katsayısı 1.6152
- Holt: alpha=0.950, beta=0.000; ConvergenceWarning: Optimization failed to converge. Check mle_retvals.
- Holt-Winters: alpha=0.237, beta=0.237, gamma=0.000
- SARIMA: SARIMA(0,0,0)(0,1,0)12, mevsimsel fark sonrası 12 gözlem
- Regresyon (eğilim + ay): aylık eğilim %4.08, R²=0.985, artık serbestlik derecesi 11

### Geçmiş dönem tahmin ve gerçekleşen (TL)

| Ay | Gerçekleşen | Tahmin (Holt-Winters) | Hata |
|---|---|---|---|
| 01.2025 | 9.007.552 | 8.721.607 | %-3,2 |
| 02.2025 | 7.841.898 | 9.095.960 | %16,0 |
| 03.2025 | 10.570.252 | 11.312.294 | %7,0 |
| 04.2025 | 12.246.691 | 13.014.385 | %6,3 |
| 05.2025 | 14.713.478 | 12.195.718 | %-17,1 |
| 06.2025 | 10.935.986 | 13.425.355 | %22,8 |

Tüm modellerin tahminleri: `outputs/tahmin/gecmis_donem_tahminleri.csv`.

![Test](../outputs/tahmin/05_gecmis_donem.png)

## 5. Nihai tahmin (`fact_tahmin`)

Model **Holt-Winters**, 30 ayın tamamıyla yeniden eğitildi (alpha=0.162, beta=0.162, gamma=0.000).

| Ay | Tahmin (TL) | Alt (%80) | Üst (%80) | 2024 aynı ay | Yıllık değişim |
|---|---|---|---|---|---|
| 07.2025 | 10.678.824 | 8.771.539 | 12.586.109 | 7.623.162 | %40,1 |
| 08.2025 | 9.836.735 | 8.079.851 | 11.593.620 | 7.280.419 | %35,1 |
| 09.2025 | 11.840.984 | 9.726.132 | 13.955.836 | 8.629.742 | %37,2 |

Aralık yöntemi: geçmiş dönem testinin göreli RMS hatasından (yaklaşık, ampirik). Aralık, ufuk uzadıkça genişletilmemiştir; model seçimi belirsizliğini ve yapısal değişimi içermez. Kapsama oranı sınanmamıştır.

![Tahmin](../outputs/tahmin/06_nihai_tahmin.png)

### Model belirsizliği: diğer modeller 30 ayla ne derdi (TL)

Yalnız bilgi içindir; seçimde kullanılmaz.

| Model | 07.2025 | 08.2025 | 09.2025 |
|---|---|---|---|
| Naive | 10.935.986 | 10.935.986 | 10.935.986 |
| Seasonal Naive | 7.623.162 | 7.280.419 | 8.629.742 |
| Büyümeli Seasonal Naive | 11.328.457 | 10.819.121 | 12.824.292 |
| Holt | 12.351.108 | 12.634.018 | 12.916.928 |
| Holt-Winters | 10.678.824 | 9.836.735 | 11.840.984 |
| SARIMA | 11.773.328 | 11.243.991 | 13.327.905 |
| Regresyon (eğilim + ay) | 11.886.153 | 10.978.758 | 13.514.935 |

## 6. Yeni şube etkisi

Seri başladıktan sonra açılan şube: SB08. Son 12 aydaki payı %10,9. Açılış, 2023→2024 büyümesini (yukarıdaki tablo) yapay olarak yükseltir; bu büyümenin o kısmı tekrarlanmaz. Kıyas: seçilen model yeni şube hariç seriye kurulup yeni şubenin son 12 ay ortalaması eklenirse:

| Ay | Toplam seriden (TL) | Ayrıştırılmış (TL) | Fark |
|---|---|---|---|
| 07.2025 | 10.678.824 | 10.557.162 | %-1,1 |
| 08.2025 | 9.836.735 | 9.750.694 | %-0,9 |
| 09.2025 | 11.840.984 | 11.212.774 | %-5,3 |

![Yeni şube](../outputs/tahmin/07_yeni_sube.png)

## 7. Karantina kararının (K1) etkisi

Karantinadaki satırlar kabul edilseydi 8 ayın toplamı değişirdi (toplam 8.373.728 TL; en büyük aylık fark %22,8). Seçilen model: **Holt-Winters**, test WAPE %11,89, MAPE %12,18.

| Ay | Teslim (TL) | Karantina dahil (TL) | Fark |
|---|---|---|---|
| 07.2025 | 10.678.824 | 10.656.663 | %-0,2 |
| 08.2025 | 9.836.735 | 9.848.359 | %0,1 |
| 09.2025 | 11.840.984 | 11.734.028 | %-0,9 |

## 8. Yeniden üretim ve koruma

```bash
python tahmin.py --ambar data/warehouse/anka.duckdb
```

`fact_tahmin` üç ay için doluysa `tahmin.py` onu değiştirmez. `--yeniden` ile yeniden hesaplanır; o durumda da eğitim verisi Haziran 2025 ile sınırlıdır. Haziran 2025 ve öncesine sonradan düzeltme yüklenirse `--yeniden` farklı sonuç verebilir. ETL bu tabloya dokunmaz. Test dönemi tahminleri tabloya yazılmaz.
