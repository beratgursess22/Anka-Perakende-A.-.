# Veri Sözlüğü (Grup 08)

Bu dosya `python -m src.validation.report` ile üretilir; elle düzenlemeyin.

Tür sütunu, dolu değerlerden çıkarılan mantıksal türdür (CSV alanları metin okunur).

## satislar.csv — CSV (virgül ayraçlı)

67030 satır, 12 sütun, kodlama: cp1254.

| Sütun | Tür | Eksik | Benzersiz | Tarih aralığı | Örnek |
|---|---|---|---|---|---|
| siparis_no | metin | 0 | 37061 |  | SP0000001 |
| satir_no | tamsayı | 0 | 4 |  | 1 |
| islem_tipi | metin | 0 | 2 |  | SATIS |
| tarih | tarih (metin) | 0 | 46592 | 2023-01-01 → 2025-06-30 | 2023-01-01 12:01:47 |
| sube_kodu | metin | 0 | 32 |  | Şube 1 |
| musteri_id | metin | 0 | 2005 |  | 278 |
| urun_kodu | metin | 0 | 77 |  | P0042 |
| adet | tamsayı | 0 | 16 |  | 10 |
| birim_fiyat | ondalık | 0 | 1597 |  | 378.90 |
| indirim_orani | ondalık | 0 | 6 |  | 0.00 |
| odeme_tipi | metin | 0 | 4 |  | Kredi Kartı |
| para_birimi | metin | 0 | 1 |  | TRY |

## musteriler.jsonl — JSON Lines, iç içe nesne

2049 satır, 10 sütun, kodlama: utf-8.

| Sütun | Tür | Eksik | Benzersiz | Tarih aralığı | Örnek |
|---|---|---|---|---|---|
| musteri_no | metin | 0 | 2049 |  | MUS-000001 |
| ad_soyad | metin | 0 | 971 |  | (gizlendi) |
| segment | metin | 0 | 9 |  | Bireysel |
| kayit_tarihi | tarih (metin) | 0 | 1438 | 2021-06-01 → 2025-06-30 | 2021-06-01 |
| dogum_yili | ondalık | 268 | 52 |  | 1966.0 |
| cinsiyet | metin | 268 | 2 |  | K |
| iletisim.eposta | metin | 0 | 2014 |  | pi***t@gmail.com |
| iletisim.telefon | metin | 69 | 1968 |  | 054*****09 |
| adres.sehir | metin | 0 | 45 |  | Bursa |
| adres.ulke | metin | 0 | 1 |  | Türkiye |

## urunler_subeler.xlsx — Excel, sayfa `Urunler`

77 satır, 9 sütun.

| Sütun | Tür | Eksik | Benzersiz | Tarih aralığı | Örnek |
|---|---|---|---|---|---|
| urun_kodu | metin | 0 | 77 |  | P0001 |
| urun_adi | metin | 0 | 77 |  | Arka Kulaklık T8 |
| kategori | metin | 0 | 18 |  | Elektronik |
| alt_kategori | metin | 0 | 24 |  | Kulaklık |
| marka | metin | 0 | 12 |  | Arka |
| baz_fiyat_tl | ondalık | 0 | 77 |  | 2153.9 |
| baz_maliyet_tl | ondalık | 4 | 73 |  | 1426.71 |
| lansman_tarihi | tarih | 0 | 7 | 2023-01-01 → 2024-09-01 | 2023-01-01 00:00:00 |
| durum | metin | 0 | 1 |  | Aktif |

## urunler_subeler.xlsx — Excel, sayfa `Subeler`

8 satır, 7 sütun.

| Sütun | Tür | Eksik | Benzersiz | Tarih aralığı | Örnek |
|---|---|---|---|---|---|
| sube_kodu | metin | 0 | 8 |  | SB01 |
| sube_adi | metin | 0 | 8 |  | Karşıyaka |
| sehir | metin | 0 | 7 |  | İzmir |
| ilce | metin | 0 | 8 |  | Karşıyaka |
| bolge | metin | 0 | 5 |  | Ege |
| acilis_tarihi | tarih | 0 | 7 | 2013-04-01 → 2024-03-01 | 2019-01-01 00:00:00 |
| metrekare | tamsayı | 0 | 8 |  | 309 |

## resmi_tatiller.csv — CSV

39 satır, 3 sütun, kodlama: utf-8.

| Sütun | Tür | Eksik | Benzersiz | Tarih aralığı | Örnek |
|---|---|---|---|---|---|
| tarih | tarih (metin) | 0 | 38 | 2023-01-01 → 2025-06-09 | 2023-01-01 |
| tatil_adi | metin | 0 | 14 |  | Yılbaşı |
| tur | metin | 0 | 2 |  | Ulusal |

## doviz_kurlari.csv — CSV

30 satır, 2 sütun, kodlama: utf-8.

| Sütun | Tür | Eksik | Benzersiz | Tarih aralığı | Örnek |
|---|---|---|---|---|---|
| donem | metin | 0 | 30 |  | 2023-01 |
| usd_try_ortalama | ondalık | 0 | 30 |  | 18.8001 |

## JSON iç içe yapısı (`musteriler`)

```
{ musteri_no, ad_soyad,
  iletisim: { eposta, telefon },
  adres:    { sehir, ulke },
  segment, kayit_tarihi, dogum_yili, cinsiyet }
```

İç alanlar yukarıda `iletisim.eposta` biçiminde düzleştirilmiştir.

## Excel `Subeler` sayfasının içeriği

| sube_kodu | sube_adi | sehir | ilce | bolge | acilis_tarihi | metrekare |
|---|---|---|---|---|---|---|
| SB01 | Karşıyaka | İzmir | Karşıyaka | Ege | 2019-01-01 | 309 |
| SB02 | Ortahisar | Trabzon | Ortahisar | Karadeniz | 2014-01-01 | 202 |
| SB03 | Kızılay | Ankara | Çankaya | İç Anadolu | 2017-10-01 | 310 |
| SB04 | Tepebaşı | Eskişehir | Tepebaşı | İç Anadolu | 2014-01-01 | 252 |
| SB05 | Nilüfer | Bursa | Nilüfer | Marmara | 2017-05-01 | 319 |
| SB06 | Bornova | İzmir | Bornova | Ege | 2013-04-01 | 299 |
| SB07 | Beşiktaş | İstanbul | Beşiktaş | Marmara | 2022-11-01 | 371 |
| SB08 | Seyhan | Adana | Seyhan | Akdeniz | 2024-03-01 | 257 |

## Excel `Urunler` sayfasının içeriği

77 ürün, 24 alt kategori, 12 marka. Üstte 2 açıklama ve 1 boş satır var.

| Kategori (ham yazım) | Ürün sayısı |
|---|---|
| 'Elektronik' | 13 |
| 'Ev & Yaşam' | 11 |
| 'Giyim' | 9 |
| 'Kozmetik' | 9 |
| 'Spor & Outdoor' | 9 |
| 'Kırtasiye' | 7 |
| 'ELEKTRONİK' | 3 |
| 'Kırtasiye ' | 3 |
| 'Elektronik ' | 2 |
| 'Giyim ' | 2 |
| 'Spor ve Outdoor' | 2 |
| 'elektronik' | 1 |
| 'EV & YAŞAM' | 1 |
| 'Ev ve Yaşam' | 1 |
| 'giyim' | 1 |
| 'Kozmetik ' | 1 |
| 'kırtasiye' | 1 |
| 'SPOR & OUTDOOR' | 1 |

## Potansiyel birincil anahtarlar

| Kaynak | Aday anahtar | Tekrar sayısı | Not |
|---|---|---|---|
| satislar | siparis_no + satir_no + islem_tipi | 0 | Ham veride tekrar var; tekilleştirme sonrası tekil |
| musteriler | musteri_no | 0 | Kayıt anahtarıdır, kişi anahtarı değil |
| Urunler | urun_kodu | 0 |  |
| Subeler | sube_kodu | 0 |  |
| resmi_tatiller | tarih | 1 | (tarih, tatil_adi) tekil |
| doviz_kurlari | donem | 0 | Aylık |

## Dosyalar arası ilişkiler

| İlişki | Eşleşen satır oranı |
|---|---|
| satislar.urun_kodu → Urunler.urun_kodu | %100.00 |
| satislar.sube_kodu (normalize) → Subeler.sube_kodu | %100.00 |
| satislar.musteri_id → musteriler.musteri_no (ANONIM hariç) | %100.00 |
| satislar.tarih (ay) → doviz_kurlari.donem | %100.00 |

`satislar.tarih` (gün) → `resmi_tatiller.tarih` isteğe bağlı ilişkidir. `IADE` satırları aynı `siparis_no + satir_no`'lu `SATIS` satırına başvurur.
