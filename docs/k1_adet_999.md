# K1 — `adet = 999` incelemesi

Durum: **karar B (karantina) olarak onaylandı**. Bu dosya `python -m src.validation.decision_reports` ile üretilir.

Tabanda birebir tekrarlar atılmış ve onaylanan K2 fiyat düzeltmesi uygulanmıştır. `adet = 99` olan satır sayısı: 0.

## 1. Kayıtlar

| Sipariş | Satır | Tarih | Ürün | Kategori | Müşteri | Tip | Şube | Adet | Birim fiyat | İndirim | Net (TL) | İade |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| SP0012258 | 2 | 30 Kasım 2023 | P0051 Nova Saç Bakımı M7 | Kozmetik | MUS-000015 | Bireysel | SB02 Ortahisar | 999 | 279.90 | 0.00 | 279,620.10 | yok |
| SP0013902 | 1 | 08.01.2024 15:39 | P0020 Pera Mutfak Gereçleri S2 | Ev & Yaşam | MUS-000004 | Bireysel | SB01 Karşıyaka | 999 | 569.90 | 0.00 | 569,330.10 | yok |
| SP0014129 | 3 | 2024-01-14 18:27:32 | P0052 Efes Saç Bakımı R9 | Kozmetik | MUS-000063 | Bireysel | SB06 Bornova | 999 | 127.90 | 0.00 | 127,772.10 | yok |
| SP0019394 | 4 | 2024-05-29 14:55:46 | P0045 Zirve Cilt Bakımı X3 | Kozmetik | MUS-000076 | Bireysel | SB08 Seyhan | 999 | 1,165.90 | 0.00 | 1,164,734.10 | yok |
| SP0020107 | 1 | 2024-06-13 20:59:13 | P0068 Selin Yoga & Fitness S4 | Spor & Outdoor | MUS-000774 | Bireysel | SB07 Beşiktaş | 999 | 2,368.90 | 0.10 | 2,129,877.99 | yok |
| SP0027310 | 1 | 23 Kasım 2024 | P0054 Mavi Ada Saç Bakımı S6 | Kozmetik | ANONIM | Anonim | SB07 Beşiktaş | 999 | 264.90 | 0.00 | 264,635.10 | yok |
| SP0029716 | 1 | 2025-01-07 18:04:59 | P0035 Kuzey Tişört R4 | Giyim | MUS-001352 | Kurumsal | SB03 Kızılay | 999 | 990.90 | 0.00 | 989,909.10 | yok |
| SP0032304 | 1 | 14.03.2025 13:21 | P0012 Lidya Hoparlör V7 | Elektronik | ANONIM | Anonim | SB01 Karşıyaka | 999 | 1,659.90 | 0.00 | 1,658,240.10 | yok |
| SP0036621 | 1 | 2025-06-20 18:29:14 | P0069 Lidya Kamp T4 | Spor & Outdoor | MUS-000852 | Bireysel | SB05 Nilüfer | 999 | 730.90 | 0.00 | 730,169.10 | yok |
| SP0036684 | 1 | 22 Haziran 2025 | P0051 Nova Saç Bakımı M7 | Kozmetik | MUS-001916 | Bireysel | SB06 Bornova | 999 | 459.90 | 0.00 | 459,440.10 | yok |

## 2. Aynı ürünün normal satışlarıyla karşılaştırma

999'lu satırlar hariç, yalnızca `SATIS` satırları.

| Sipariş | Ürün | Ürün satır sayısı | Medyan adet | En yüksek | Aynı tipte en yüksek | Müşterinin en yüksek adedi | Fiyat / ürün-ay medyanı | Tatil günü |
|---|---|---|---|---|---|---|---|---|
| SP0012258 | P0051 | 739 | 1 | 15 | 3 | 5 (151 satır) | 1.00 | hayır |
| SP0013902 | P0020 | 2077 | 1 | 15 | 3 | 5 (240 satır) | 1.00 | hayır |
| SP0014129 | P0052 | 528 | 1 | 15 | 3 | 5 (77 satır) | 1.00 | hayır |
| SP0019394 | P0045 | 1385 | 1 | 15 | 3 | 5 (74 satır) | 1.00 | hayır |
| SP0020107 | P0068 | 496 | 1 | 15 | 3 | 5 (41 satır) | 1.00 | hayır |
| SP0027310 | P0054 | 1036 | 1 | 15 | 3 | geçmiş yok | 1.00 | hayır |
| SP0029716 | P0035 | 330 | 1 | 15 | 15 | 14 (11 satır) | 1.00 | hayır |
| SP0032304 | P0012 | 508 | 1 | 15 | 3 | geçmiş yok | 1.00 | hayır |
| SP0036621 | P0069 | 2183 | 1 | 15 | 3 | 4 (32 satır) | 1.00 | hayır |
| SP0036684 | P0051 | 739 | 1 | 15 | 3 | 5 (12 satır) | 1.00 | hayır |

### Müşteri tipine göre tüm normal satışlar

| Tip | Satır | En az | Medyan | En çok |
|---|---|---|---|---|
| Anonim | 7588 | 1 | 1 | 5 |
| Bireysel | 38537 | 1 | 1 | 5 |
| Kurumsal | 7668 | 3 | 9 | 15 |
| Öğrenci | 8865 | 1 | 1 | 5 |

### Aynı siparişteki diğer satırlar

| Sipariş | Diğer satır | Ürün×adet |
|---|---|---|
| SP0012258 | 1 | P0064×5 |
| SP0013902 | 0 | tek satır |
| SP0014129 | 2 | P0022×1, P0076×1 |
| SP0019394 | 3 | P0040×1, P0017×1, P0051×1 |
| SP0020107 | 0 | tek satır |
| SP0027310 | 0 | tek satır |
| SP0029716 | 0 | tek satır |
| SP0032304 | 1 | P0069×1 |
| SP0036621 | 1 | P0069×1 |
| SP0036684 | 0 | tek satır |

## 3. Kanıtlar

**Veri hatasını destekleyenler**

- 16 ile 998 arasında adedi olan satır sayısı 0; dağılım 15'te bitip 999'a sıçrıyor.
- Bireysel, öğrenci ve anonim satışlarda normal adet hiç 5'i geçmiyor; 999'lu satırların 9 tanesi bu gruplarda.
- Tek kurumsal satırda da (kurumsal en yüksek 15) değer 60 kattan fazla.
- On satırın adedi birbirinin aynı (999): yer tutucu veya azami değer görünümü.
- Aynı siparişlerdeki diğer satırlar normal adetlerde.

**Hatayı kanıtlamayan veya karşı yönde olanlar**

- İade bulunmaması kanıt değildir: genel iade oranı %5.4, on satırda hiç iade çıkmama olasılığı yaklaşık %57.
- Fiyat ve indirim normal; satırda adet dışında bozukluk yok.
- Satırlar farklı tarih ve şubelere dağılmış; tek bir aktarım hatasına bağlanamıyor.
- Stok, ödeme toplamı veya fiş toplamı verisi yok; gerçek adet doğrulanamıyor.

**Sonuç:** Değerlerin hatalı olduğuna dair güçlü dolaylı kanıt var, kesin kanıt yok. Gerçek adedi gösteren hiçbir alan bulunmadığı için **adet düzeltme senaryosu uygulanmadı**.

## 4. İş kuralları

- `BENIOKU.md`: Satır net tutarı = adet × birim_fiyat × (1 − indirim_orani). Aykırı adet için kural yok.
- `STANDARTLAR.md`: Yalnızca "birebir tekrar eden kaynak satırlar sayılmaz" deniyor; 999 veya aykırı değer dışlaması yok.
- Ödev yönergesi: "hiçbir satır sessizce kaybolmamalı". Karantina seçilirse satır nedeniyle birlikte red tablosunda görünür olmalı.

## 5. Senaryolar

**A** = olduğu gibi korunur. **B** = karantina. **C** (düzeltme) = güvenilir kanıt olmadığı için yok.

| Dönem | A: net satış | B: net satış | Fark (TL) | A, B'den |
|---|---|---|---|---|
| 2023 | 66,092,024.58 | 65,812,404.48 | 279,620.10 | %0.42 |
| 2024 | 110,554,560.91 | 106,298,211.52 | 4,256,349.39 | %4.00 |
| 2025 | 69,153,615.73 | 65,315,857.33 | 3,837,758.40 | %5.88 |
| Toplam | 245,800,201.22 | 237,426,473.33 | 8,373,727.89 | %3.53 |

### Aylık etki

| Ay | A: net satış | B: net satış | Fark (TL) | A, B'den |
|---|---|---|---|---|
| 2023-01 | 3,857,519.83 | 3,857,519.83 | 0.00 | %0.0 |
| 2023-02 | 3,231,303.83 | 3,231,303.83 | 0.00 | %0.0 |
| 2023-03 | 4,602,638.57 | 4,602,638.57 | 0.00 | %0.0 |
| 2023-04 | 5,118,450.42 | 5,118,450.42 | 0.00 | %0.0 |
| 2023-05 | 5,169,617.16 | 5,169,617.16 | 0.00 | %0.0 |
| 2023-06 | 5,585,127.64 | 5,585,127.64 | 0.00 | %0.0 |
| 2023-07 | 5,060,971.25 | 5,060,971.25 | 0.00 | %0.0 |
| 2023-08 | 4,521,020.21 | 4,521,020.21 | 0.00 | %0.0 |
| 2023-09 | 5,779,849.01 | 5,779,849.01 | 0.00 | %0.0 |
| 2023-10 | 6,402,404.42 | 6,402,404.42 | 0.00 | %0.0 |
| 2023-11 | 8,423,597.26 | 8,143,977.16 | 279,620.10 | %3.4 |
| 2023-12 | 8,339,524.99 | 8,339,524.99 | 0.00 | %0.0 |
| 2024-01 | 6,237,021.38 | 5,539,919.18 | 697,102.20 | %12.6 |
| 2024-02 | 6,394,304.97 | 6,394,304.97 | 0.00 | %0.0 |
| 2024-03 | 7,613,280.86 | 7,613,280.86 | 0.00 | %0.0 |
| 2024-04 | 8,962,441.66 | 8,962,441.66 | 0.00 | %0.0 |
| 2024-05 | 9,483,326.90 | 8,318,592.80 | 1,164,734.10 | %14.0 |
| 2024-06 | 11,469,103.22 | 9,339,225.23 | 2,129,877.99 | %22.8 |
| 2024-07 | 7,623,162.02 | 7,623,162.02 | 0.00 | %0.0 |
| 2024-08 | 7,280,418.87 | 7,280,418.87 | 0.00 | %0.0 |
| 2024-09 | 8,629,741.73 | 8,629,741.73 | 0.00 | %0.0 |
| 2024-10 | 9,246,547.28 | 9,246,547.28 | 0.00 | %0.0 |
| 2024-11 | 13,775,527.76 | 13,510,892.66 | 264,635.10 | %2.0 |
| 2024-12 | 13,839,684.23 | 13,839,684.23 | 0.00 | %0.0 |
| 2025-01 | 9,997,460.74 | 9,007,551.64 | 989,909.10 | %11.0 |
| 2025-02 | 7,841,897.96 | 7,841,897.96 | 0.00 | %0.0 |
| 2025-03 | 12,228,491.99 | 10,570,251.88 | 1,658,240.10 | %15.7 |
| 2025-04 | 12,246,691.33 | 12,246,691.33 | 0.00 | %0.0 |
| 2025-05 | 14,713,478.10 | 14,713,478.10 | 0.00 | %0.0 |
| 2025-06 | 12,125,595.62 | 10,935,986.43 | 1,189,609.20 | %10.9 |

`v_kontrol_islem`: A'ya göre B'de SATIS satır sayısı toplam 10 eksik olur.

## 6. İş sorularına olası etki (cevaplar hesaplanmadı)

| Soru | Etkilenir mi |
|---|---|
| 1 (2024 en yüksek şube) | Olabilir: 2024'te SB01, SB06, SB07, SB08'de satır var |
| 2 (İzmir, 2. çeyrek) | Hayır: İzmir şubelerinde 2. çeyrek satırı yok |
| 3 (Öğrenci sipariş tutarı) | Hayır: öğrenci satırı yok |
| 4 (kategori iade oranı) | Evet: ilgili kategorilerin satış tutarı büyür |
| 5 (tatil farkı) | Evet: 2024 satırları tatil olmayan günlerde |
| 6 (tekil müşteri) | Hayır: ilgili müşterilerin başka satışları var |

Tahmin modelinde bu satırlar tek aylık sıçrama olarak görünür.

## 7. Karar

- [ ] A — koru
- [x] B — karantina

Grubun gerekçesi: 16–998 aralığında hiçbir satış kaydı bulunmaması ve müşteri tiplerine göre normal satış miktarlarının çok daha düşük olması.

Uygulama ve mutabakat: [karantina_mutabakat.md](karantina_mutabakat.md).
