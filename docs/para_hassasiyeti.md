# Parasal veri tipleri ve yuvarlama

Ambar henüz kurulmadı; bu, yıldız şemada kullanılacak tip önerisidir.

## Kaynak dokümanlar ne diyor

- `BENIOKU.md`: satır net tutarı = adet × birim_fiyat (TL) × (1 − indirim_orani); tutarlar TL.
- `STANDARTLAR.md`: tutarlar TL cinsinden **sayı**. `cevaplar.json` örneği iki ondalıklı (`20409439.63`).
- Ödev: tutarlarda ±%1, yüzdelerde ±1 puan tolerans.
- **Hiçbir dokümanda yuvarlama yöntemi veya aşaması tanımlı değil.** Aşağıdaki kurallar bizim seçimimizdir.

## Tipler

| Alan | Tip | Gerekçe |
|---|---|---|
| `adet` | INTEGER | |
| `birim_fiyat_ham`, `birim_fiyat_duzeltilmis` (kaynak para biriminde) | DECIMAL(18,2) | Kaynak iki ondalıklı |
| `kur` (USD/TRY) | DECIMAL(10,4) | Kur dosyası dört ondalıklı |
| `birim_fiyat_tl` | DECIMAL(18,6) | fiyat (2) × kur (4) tam olarak sığar |
| `indirim_orani` | DECIMAL(5,4) | Veride iki ondalık; pay bırakıldı |
| `net_tutar_tl` | DECIMAL(18,4) | TRY satırlarında sonuç en çok 4 ondalık: kayıpsız |

USD satırında çarpım dörtten fazla ondalık üretebilir; bu durumda 4. haneye bir kez yuvarlanır.
Şu anki veride USD satır yoktur.

## Yuvarlama kuralları

1. Satır düzeyinde 2 haneye yuvarlama **yapılmaz**.
2. Toplamlar DECIMAL üzerinden alınır; 2 haneye yalnız çıktıda (kontrol görünümü, `cevaplar.json`,
   dashboard) yuvarlanır. Yöntem: yarım yukarı, sıfırdan uzağa (DuckDB `round`).
3. Ortalama ve oranlar DuckDB'de DOUBLE döner; yalnız en son adımda yuvarlanır.
4. Python'da para FLOAT'a çevrilip yeniden ambara yazılmaz; fiyat kaynak metinden DECIMAL'e alınır.
5. `fact_tahmin.tahmin` model çıktısıdır; DECIMAL(18,2) olarak yazılır.

## Sınama

`tests/test_money_precision.py`: kabul edilen satırların DECIMAL toplamı 237.426.473,33 TL ile
kuruşu kuruşuna aynıdır. Aşama 1 raporları pandas FLOAT kullanır; ambar hesapları DECIMAL olacak.
