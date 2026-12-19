# İş soruları (Grup 08)

Bu dosya `python -m src.analytics.answers` ile üretilir; elle düzenlemeyin.
Sorgular: [sql/is_sorulari.sql](../sql/is_sorulari.sql). Cevap dosyası: [cevaplar.json](../cevaplar.json). Tutarlar TL, gösterim 2 ondalık.

Ortak tanım: satır net tutarı = adet × birim fiyat (TL) × (1 − indirim); iadeler eksi. Birebir tekrarlar, karantina (K1) ve reddedilen satırlar hesaba girmez.

## S1. 2024 yılında net satışı en yüksek şube ve tutarı

Cevap: `sube_kodu` = **SB07**, `net_satis_tl` = **22,962,017.43**

Yöntem: `t.yil = 2024`; tüm satış ve iade satırları (iade eksi); şube bazında `sum(net_tutar_tl)`, en büyüğü. Eşitlikte küçük şube kodu.

| sube_kodu | net_satis_tl |
|---|---|
| SB07 | 22,962,017.43 |
| SB01 | 14,952,394.74 |
| SB06 | 14,699,908.51 |
| SB02 | 12,836,729.04 |
| SB03 | 12,270,104.80 |
| SB05 | 11,843,673.82 |
| SB08 | 9,723,370.87 |
| SB04 | 7,010,012.34 |

## S2. İzmir şubelerinde 2024 2. çeyrekte 2023'ün aynı çeyreğine göre en çok artan kategori

Cevap: `kategori` = **Giyim**, `artis_yuzde` = **84.05**

Yöntem: `s.sehir = 'İzmir'`, `t.ceyrek = 2`; kategori bazında net satış; artış = (2024 − 2023) / 2023 × 100. **Yüzde artışı esastır (K14).** 2023 net satışı sıfır ya da negatif olan kategori sıralamaya girmez.

| kategori | artis_yuzde |
|---|---|
| Giyim | 84.05 |
| Kırtasiye | 83.89 |
| Kozmetik | 69.73 |
| Ev & Yaşam | 57.50 |
| Elektronik | 50.44 |
| Spor & Outdoor | 12.74 |

Alternatif ölçüt (TL artışı): **Elektronik**, 954,522.45 TL (yüzde 50.44). Teslim cevabı yüzde ölçütüdür.

| kategori | artis_tl | artis_yuzde |
|---|---|---|
| Elektronik | 954,522.45 | 50.44 |
| Giyim | 826,941.42 | 84.05 |
| Kozmetik | 447,168.19 | 69.73 |
| Ev & Yaşam | 203,745.83 | 57.50 |
| Kırtasiye | 133,110.43 | 83.89 |
| Spor & Outdoor | 65,735.44 | 12.74 |

## S3. Öğrenci segmentinin 2024 ortalama sipariş tutarı

Cevap: `ortalama_siparis_tl` = **4,131.46**

Yöntem: Yalnız `SATIS`; `t.yil = 2024`; kişinin segmenti `Öğrenci`; önce `siparis_no` bazında toplam, sonra siparişlerin ortalaması. İndirim uygulanmış tutar. Anonim satışlar segmentsizdir.

| ortalama_siparis_tl | siparis_sayisi |
|---|---|
| 4,131.46 | 2285 |

## S4. Ocak 2023 – Haziran 2025 iade oranı en yüksek kategori

Cevap: `kategori` = **Giyim**, `iade_orani_yuzde` = **10.17**

Yöntem: İşlem tarihi 2023-01-01 – 2025-06-30; iade oranı = `IADE` mutlak toplamı / `SATIS` toplamı × 100 (tutar bazında, adet değil). İade, gerçekleştiği tarihe yazılır.

| kategori | iade_orani_yuzde |
|---|---|
| Giyim | 10.17 |
| Ev & Yaşam | 6.71 |
| Elektronik | 4.63 |
| Spor & Outdoor | 2.91 |
| Kırtasiye | 2.38 |
| Kozmetik | 2.18 |

## S5. 2024 tatil günlerinin günlük ortalama net satışı diğer günlerden yüzde kaç farklı

Cevap: `fark_yuzde` = **-9.17**

Yöntem: 2024'ün her takvim günü (hafta sonu dahil, satışsız gün 0); tatil = `resmi_tatiller` dosyasındaki gün; fark = (tatil ort. − diğer ort.) / diğer ort. × 100. Negatif değer düşüştür.

| fark_yuzde | tatil_ortalama | normal_ortalama | tatil_gun | normal_gun |
|---|---|---|---|---|
| -9.17 | 264,719.32 | 291,454.95 | 14 | 352 |

## S6. 2024'te en az bir satış yapan tekil müşteri

Cevap: `tekil_musteri` = **1721**

Yöntem: Yalnız `SATIS`; `t.yil = 2024`; anonim ve CRM'de doğrulanmamış numaralar hariç (K13); aynı kişinin kayıtları tek sayılır (K3).

| tekil_musteri |
|---|
| 1721 |

## Duyarlılık: karantinadaki satırlar dahil edilseydi (K1)

Geçici bir ambarda hesaplanır; teslim cevabı değildir.

| Soru | Teslim cevabı | Karantina dahil |
|---|---|---|
| S1 | SB07; 22,962,017.43 | SB07; 25,356,530.52 |
| S2 | Giyim; 84.05 | Giyim; 84.05 |
| S3 | 4,131.46 | 4,131.46 |
| S4 | Giyim; 10.17 | Giyim; 9.99 |
| S5 | -9.17 | -12.79 |
| S6 | 1721 | 1721 |
