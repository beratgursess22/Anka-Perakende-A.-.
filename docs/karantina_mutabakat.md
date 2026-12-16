# Karantina ve satır mutabakatı

`python -m src.validation.audit` ile üretilir. Kurallar: `config/kalite_kurallari.json`.

## Satır mutabakatı

Okunan 67030 = tekrar 958 + çakışma 0 + reddedildi 0 + karantina 10 + kabul 66062

| kaynak_dosya | islem_tipi | okunan | tekrar | cakisma | reddedildi | karantina | kabul |
|---|---|---|---|---|---|---|---|
| satislar.csv | IADE | 3447 | 43 | 0 | 0 | 0 | 3404 |
| satislar.csv | SATIS | 63583 | 915 | 0 | 0 | 10 | 62658 |

## Uyarı seviyeleri (kabul edilen satırlar)

normal: 66062 · inceleme: 0 · kritik: 0

## Kritik uyarılar

10 kritik satır; bunlardan **0 tanesi satış toplamlarına dahil** (net 0.00 TL).

| kayit_kimligi | kaynak_dosya | adet | net_tl | durum | toplama_dahil | not |
|---|---|---|---|---|---|---|
| SP0012258\|2\|SATIS | satislar.csv | 999 | 279,620.10 | karantina | hayır | bireysel için adet 999 > 5 |
| SP0013902\|1\|SATIS | satislar.csv | 999 | 569,330.10 | karantina | hayır | bireysel için adet 999 > 5 |
| SP0014129\|3\|SATIS | satislar.csv | 999 | 127,772.10 | karantina | hayır | bireysel için adet 999 > 5 |
| SP0019394\|4\|SATIS | satislar.csv | 999 | 1,164,734.10 | karantina | hayır | bireysel için adet 999 > 5 |
| SP0020107\|1\|SATIS | satislar.csv | 999 | 2,129,877.99 | karantina | hayır | bireysel için adet 999 > 5 |
| SP0027310\|1\|SATIS | satislar.csv | 999 | 264,635.10 | karantina | hayır | anonim için adet 999 > 5 |
| SP0029716\|1\|SATIS | satislar.csv | 999 | 989,909.10 | karantina | hayır | kurumsal için adet 999 > 15 |
| SP0032304\|1\|SATIS | satislar.csv | 999 | 1,658,240.10 | karantina | hayır | anonim için adet 999 > 5 |
| SP0036621\|1\|SATIS | satislar.csv | 999 | 730,169.10 | karantina | hayır | bireysel için adet 999 > 5 |
| SP0036684\|1\|SATIS | satislar.csv | 999 | 459,440.10 | karantina | hayır | bireysel için adet 999 > 5 |

## Toplamlara etki (dosya başına)

| kaynak_dosya | toplama_giren | bunun_kritik_kismi | karantinada |
|---|---|---|---|
| satislar.csv | 237,426,473.33 | 0.00 | 8,373,727.89 |

## Karantina kayıtları

| kayit_kimligi | siparis_no | satir_no | islem_tipi | tarih | sube_kodu | musteri_id | urun_kodu | adet | birim_fiyat | indirim_orani | odeme_tipi | para_birimi | kaynak_dosya | kaynak_satir | kural_id | gerekce |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| SP0012258\|2\|SATIS | SP0012258 | 2 | SATIS | 30 Kasım 2023 | SB02 | 15 | P0051 | 999 | 279.90 | 0.00 | Mobil Ödeme | TRY | satislar.csv | 21892 | K1 | Yer tutucu adet: 16-998 arasında hiç satış yok; normal adetler müşteri tipine göre çok düşük |
| SP0013902\|1\|SATIS | SP0013902 | 1 | SATIS | 08.01.2024 15:39 | SB01 | 4 | P0020 | 999 | 569.90 | 0.00 | Nakit | TRY | satislar.csv | 24920 | K1 | Yer tutucu adet: 16-998 arasında hiç satış yok; normal adetler müşteri tipine göre çok düşük |
| SP0014129\|3\|SATIS | SP0014129 | 3 | SATIS | 2024-01-14 18:27:32 | SB06 | 63 | P0052 | 999 | 127.90 | 0.00 | Nakit | TRY | satislar.csv | 25313 | K1 | Yer tutucu adet: 16-998 arasında hiç satış yok; normal adetler müşteri tipine göre çok düşük |
| SP0019394\|4\|SATIS | SP0019394 | 4 | SATIS | 2024-05-29 14:55:46 | SB08 | 76 | P0045 | 999 | 1165.90 | 0.00 | Kredi Kartı | TRY | satislar.csv | 34873 | K1 | Yer tutucu adet: 16-998 arasında hiç satış yok; normal adetler müşteri tipine göre çok düşük |
| SP0020107\|1\|SATIS | SP0020107 | 1 | SATIS | 2024-06-13 20:59:13 | SB07 | 774 | P0068 | 999 | 2368.90 | 0.10 | Mobil Ödeme | TRY | satislar.csv | 36162 | K1 | Yer tutucu adet: 16-998 arasında hiç satış yok; normal adetler müşteri tipine göre çok düşük |
| SP0027310\|1\|SATIS | SP0027310 | 1 | SATIS | 23 Kasım 2024 | Beşiktaş | ANONIM | P0054 | 999 | 264.90 | 0.00 | Kredi Kartı | TRY | satislar.csv | 49220 | K1 | Yer tutucu adet: 16-998 arasında hiç satış yok; normal adetler müşteri tipine göre çok düşük |
| SP0029716\|1\|SATIS | SP0029716 | 1 | SATIS | 2025-01-07 18:04:59 | SB03 | 1352 | P0035 | 999 | 990.90 | 0.00 | Kredi Kartı | TRY | satislar.csv | 53610 | K1 | Yer tutucu adet: 16-998 arasında hiç satış yok; normal adetler müşteri tipine göre çok düşük |
| SP0032304\|1\|SATIS | SP0032304 | 1 | SATIS | 14.03.2025 13:21 | SB01 | ANONIM | P0012 | 999 | 1659.90 | 0.00 | Nakit | TRY | satislar.csv | 58308 | K1 | Yer tutucu adet: 16-998 arasında hiç satış yok; normal adetler müşteri tipine göre çok düşük |
| SP0036621\|1\|SATIS | SP0036621 | 1 | SATIS | 2025-06-20 18:29:14 | SB05 | 852 | P0069 | 999 | 730.90 | 0.00 | Nakit | TRY | satislar.csv | 66246 | K1 | Yer tutucu adet: 16-998 arasında hiç satış yok; normal adetler müşteri tipine göre çok düşük |
| SP0036684\|1\|SATIS | SP0036684 | 1 | SATIS | 22 Haziran 2025 | SB06 | 1916 | P0051 | 999 | 459.90 | 0.00 | Kredi Kartı | TRY | satislar.csv | 66351 | K1 | Yer tutucu adet: 16-998 arasında hiç satış yok; normal adetler müşteri tipine göre çok düşük |

## Aylık net satış: karantina öncesi ve sonrası (TL)

Her ikisi de tekrarsız ve K2 fiyat düzeltmesi uygulanmış satırlardır.

| ay | once | sonra | fark |
|---|---|---|---|
| 2023-01 | 3,857,519.83 | 3,857,519.83 | 0.00 |
| 2023-02 | 3,231,303.83 | 3,231,303.83 | 0.00 |
| 2023-03 | 4,602,638.57 | 4,602,638.57 | 0.00 |
| 2023-04 | 5,118,450.42 | 5,118,450.42 | 0.00 |
| 2023-05 | 5,169,617.16 | 5,169,617.16 | 0.00 |
| 2023-06 | 5,585,127.64 | 5,585,127.64 | 0.00 |
| 2023-07 | 5,060,971.25 | 5,060,971.25 | 0.00 |
| 2023-08 | 4,521,020.21 | 4,521,020.21 | 0.00 |
| 2023-09 | 5,779,849.01 | 5,779,849.01 | 0.00 |
| 2023-10 | 6,402,404.42 | 6,402,404.42 | 0.00 |
| 2023-11 | 8,423,597.26 | 8,143,977.16 | 279,620.10 |
| 2023-12 | 8,339,524.99 | 8,339,524.99 | 0.00 |
| 2024-01 | 6,237,021.38 | 5,539,919.18 | 697,102.20 |
| 2024-02 | 6,394,304.97 | 6,394,304.97 | 0.00 |
| 2024-03 | 7,613,280.86 | 7,613,280.86 | 0.00 |
| 2024-04 | 8,962,441.66 | 8,962,441.66 | 0.00 |
| 2024-05 | 9,483,326.90 | 8,318,592.80 | 1,164,734.10 |
| 2024-06 | 11,469,103.22 | 9,339,225.23 | 2,129,877.99 |
| 2024-07 | 7,623,162.02 | 7,623,162.02 | 0.00 |
| 2024-08 | 7,280,418.87 | 7,280,418.87 | 0.00 |
| 2024-09 | 8,629,741.73 | 8,629,741.73 | 0.00 |
| 2024-10 | 9,246,547.28 | 9,246,547.28 | 0.00 |
| 2024-11 | 13,775,527.76 | 13,510,892.66 | 264,635.10 |
| 2024-12 | 13,839,684.23 | 13,839,684.23 | 0.00 |
| 2025-01 | 9,997,460.74 | 9,007,551.64 | 989,909.10 |
| 2025-02 | 7,841,897.96 | 7,841,897.96 | 0.00 |
| 2025-03 | 12,228,491.99 | 10,570,251.88 | 1,658,240.10 |
| 2025-04 | 12,246,691.33 | 12,246,691.33 | 0.00 |
| 2025-05 | 14,713,478.10 | 14,713,478.10 | 0.00 |
| 2025-06 | 12,125,595.62 | 10,935,986.43 | 1,189,609.20 |
| Toplam | 245,800,201.22 | 237,426,473.33 | 8,373,727.89 |
