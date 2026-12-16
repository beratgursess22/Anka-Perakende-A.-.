# Temizleme mutabakatı

`python -m src.validation.export_cleaned --girdi data/raw` ile üretilir.

| kaynak | ham | temiz | duzeltilen | tekrar | birlesen | cakisma | reddedilen | karantina | eksik_deger | aciklanamayan |
|---|---|---|---|---|---|---|---|---|---|---|
| satislar | 67030 | 66062 | 36526 | 958 | 0 | 0 | 0 | 10 | 0 | 0 |
| musteriler | 2049 | 2049 | 2027 | 0 | 51 | 0 | 0 | 0 | 605 | 0 |
| urunler | 77 | 77 | 19 | 0 | 0 | 0 | 0 | 0 | 4 | 0 |
| subeler | 8 | 8 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| resmi_tatiller | 39 | 38 | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 0 |
| doviz_kurlari | 30 | 30 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

- **duzeltilen:** en az bir alanın yazımı veya değeri değişen temiz kayıt (müşteri numarasının sayıya çevrilmesi sayılmaz).
- **birlesen:** musterilerde aynı kişiye bağlanan fazla kayıt (kayıtlar temiz dosyada durur); tatillerde aynı günde tek satıra inen fazla satır.
- **eksik_deger:** ham veride boş hücre sayısı; hiçbiri doldurulmaz.
- **cakisma:** aynı işlem kimliği, farklı içerik; silinmez, `data/rejected/cakisma.csv`.
- **aciklanamayan:** ham − temiz − tekrar − çakışma − reddedilen − karantina − gün içinde birleşen.

## Satış denetimi

- Kabul edilen satır: **66062**
- Net satış (DECIMAL): **237,426,473.33 TL**
- Saati kaynakta olmayan satır: 6633
