# fact_satis granülaritesi

## Tanım

**`fact_satis` tablosunda bir satır, kabul edilmiş tek bir işlem olayıdır:** bir sipariş satırının
satışı (`SATIS`) ya da o satış satırına ait tek bir iade (`IADE`).

| Alan | Satışta | İadede |
|---|---|---|
| Doğal kimlik | `siparis_no`, `satir_no`, `islem_tipi` | aynı üçlü + işlem zamanı ve içerik |
| Benzersizlik | `satis_satiri` UNIQUE: satır başına bir satış | kısıt **yok** (K10, K12) |
| `orijinal_satis_key` | boş | iade edilen satışın `satis_key` değeri (zorunlu) |
| `adet` | pozitif | pozitif |
| `net_tutar_tl` | ≥ 0 | ≤ 0 |

## Gerekçe

Kimball yaklaşımında fact tablosu için kaynaktaki en ayrıntılı (atomik) olay seviyesi seçilir; bu bir
**transaction fact** tablosudur. Ayrıntı seviyesinden toplama her zaman yapılabilir, toplanmış veriden
ayrıntıya dönülemez.

- Kategori soruları ürün ayrıntısı ister; sipariş (fiş) granülaritesi ürünü kaybederdi.
- Bir sipariş birden çok satır içerir; sipariş sayısı `COUNT(DISTINCT siparis_no)` ile bulunur.
  `siparis_no` bu yüzden fact içinde **degenerate dimension** olarak durur.
- İade, satıştan ayrı bir tarihte gerçekleşen ayrı bir olaydır. Satış satırının üzerine yazılsaydı
  iade tarihi, kısmi iadeler ve aylık etki kaybolurdu.
- Satır başına günlük özet (aggregate) sipariş sayısını ve tekil müşteriyi bozardı.

## Satış ve iade neden aynı tabloda

İkisi aynı boyutları ve aynı ölçüyü paylaşır. İade negatif tutar taşıdığı için net satış tek bir
`SUM(net_tutar_tl)` ile bulunur ve zorunlu görünüm `v_kontrol_islem` doğrudan üretilir.

| Alternatif | Neden seçilmedi |
|---|---|
| Ayrı `fact_iade` | Her net satış sorgusu `UNION` gerektirir; boyut bağları iki kez kurulur |
| Satış satırında `iade_adedi` sütunu | Birden fazla iade ve iade tarihi temsil edilemez; kabul edilmiş kayıt güncellenirdi (K12) |

Bedeli: satış ve iadeyi ayrı isteyen ölçülerde `islem_tipi` filtresi unutulmamalıdır.

## Ölçüler

| Ölçü | Tanım | Toplanabilirlik |
|---|---|---|
| Net satış | `SUM(net_tutar_tl)` | Tam toplanabilir |
| Satış tutarı | `SUM(net_tutar_tl) FILTER (islem_tipi = 'SATIS')` | Tam toplanabilir |
| İade tutarı | `-SUM(net_tutar_tl) FILTER (islem_tipi = 'IADE')` | Tam toplanabilir |
| Sipariş sayısı | `COUNT(DISTINCT siparis_no)` satış satırlarında | Toplanamaz; her kırılımda yeniden sayılır |
| İade oranı | iade tutarı / satış tutarı | Toplanamaz; oranların ortalaması alınmaz |
| Tekil müşteri | yalnız CRM'de doğrulanmış kişi anahtarı üzerinde `COUNT(DISTINCT)` (K13) | Toplanamaz |

`birim_fiyat`, `kur`, `indirim_orani` satır niteliğidir; toplanmaz.
