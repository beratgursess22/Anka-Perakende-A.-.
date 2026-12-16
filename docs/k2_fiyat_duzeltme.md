# K2 — 100 kat fiyat düzeltmesi

Durum: **koşullu onaylandı**. Koşul: aynı ürün, fiyat dönemi ve para birimiyle doğrulama.

**Fiyat dönemi takvim ayıdır:** 2190 ürün-ay-para birimi grubunun 2190 tanesinde (düzeltilen satırlar hariç) tek satış fiyatı var.

Kural: fiyat grubun en düşük satış fiyatının 10 katını aşarsa aday olur; yalnız fiyat/100 grupta birebir gözleniyorsa düzeltilir. İade, bağlı satışın sonucunu alır.

| Sipariş | Satır | Ürün | Dönem | PB | Ham fiyat | Düzeltilmiş | Referans satış | Ham net | Düzeltilmiş net |
|---|---|---|---|---|---|---|---|---|---|
| SP0001281 | 3 | P0039 | 2023-02 | TRY | 277,690.00 | 2,776.90 | 16 | 277,690.00 | 2,776.90 |
| SP0001378 | 3 | P0057 | 2023-02 | TRY | 4,790.00 | 47.90 | 77 | 4,790.00 | 47.90 |
| SP0001729 | 2 | P0013 | 2023-02 | TRY | 442,790.00 | 4,427.90 | 39 | 442,790.00 | 4,427.90 |
| SP0017446 | 2 | P0037 | 2024-04 | TRY | 223,690.00 | 2,236.90 | 36 | 447,380.00 | 4,473.80 |
| SP0017789 | 2 | P0069 | 2024-04 | TRY | 51,390.00 | 513.90 | 86 | 51,390.00 | 513.90 |
| SP0019963 | 1 | P0069 | 2024-06 | TRY | 54,290.00 | 542.90 | 96 | 51,575.50 | 515.75 |
| SP0020142 | 2 | P0015 | 2024-06 | TRY | 423,190.00 | 4,231.90 | 28 | 423,190.00 | 4,231.90 |
| SP0033334 | 1 | P0003 | 2025-04 | TRY | 601,590.00 | 6,015.90 | 18 | 571,510.50 | 5,715.10 |
| SP0036893 | 1 | P0030 | 2025-06 | TRY | 47,890.00 | 478.90 | 17 | 95,780.00 | 957.80 |

Düzeltilen: 9 satır. Doğrulanamayan: 0 satır.

Sınır: bir ürünün o ay başka satışı yoksa 100 kat hata bu kuralla yakalanamaz. ETL'de referans ambar geçmişini de içermelidir.
