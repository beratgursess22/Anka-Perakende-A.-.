# Tahmin modeli — yorum ve riskler

Elle yazılmıştır (19.12.2026). Sayıların kaynağı [tahmin_modeli.md](tahmin_modeli.md) dosyasıdır.

## Neden Holt-Winters

Önceden yazılan ölçüte göre Ocak–Haziran 2025 WAPE değeri en düşük mevsimsel modeldir (%12,34).
Sıradaki model (regresyon, %15,95) 1 puanlık eşitlik aralığının dışındadır. Büyümeli Seasonal Naive,
SARIMA ve regresyon test döneminde %12–14 fazla tahmin etti: hepsi 2024'teki yüksek büyümeyi 2025'e
taşıdı. Holt-Winters'ın yanlılığı %3,75'tir.

Ölçüt kodda sonuçlar üretilmeden yazıldı; ancak aylık toplamlar o sırada biliniyordu.

## Ne kadar güvenilmeli

- Geçmiş dönem hatası ortalamada %12'dir; tek ayda %23'e çıkmıştır (Haziran 2025). Temmuz tek ay olarak
  karşılaştırılacağı için ±%20 sapma olağan sayılmalıdır.
- **Aşırı uyum riski yüksektir:** 24 gözleme 17 parametre ve başlangıç durumu. Mevsim bileşeni
  güncellenmiyor (gamma = 0); yani mevsim şekli başlangıç tahminine dayanıyor.
- **Ayrı bir bağımsız test dönemi yoktur.** Test dönemi seçimde kullanıldı; gerçek hata %12'den büyük olabilir.
- Test dönemi Temmuz–Eylül aylarını içermez. Yaz mevsim etkisi ay başına yalnız iki gözleme dayanır.
- 2023–2024 büyümesinin bir kısmı yeni şubeden (SB08, Mart 2024) gelir.

## Ayarlara duyarlılık (seçim sonrası tanı; seçimi değiştirmez)

| Holt-Winters ayarı | Test WAPE | Tem / Ağu / Eyl (milyon TL) |
|---|---|---|
| Teslim edilen (çarpımsal mevsim) | %12,34 | 10,68 / 9,84 / 11,84 |
| Sönümlü eğilim | %12,18 | 10,62 / 9,76 / 11,74 |
| Sezgisel başlangıç | %16,56 | 10,94 / 9,90 / 12,13 |
| Toplamsal mevsim | %25,67 | 11,63 / 11,22 / 12,55 |

Sönümlü eğilim sonradan denendiği için modele alınmadı; farkı 1 puanın altındadır. Toplamsal mevsimde
hatanın iki katına çıkması, sonucun model yapısına duyarlı olduğunu gösterir. Diğer mevsimsel modeller
Temmuz için 10,7 – 11,9 milyon TL aralığında; teslim tahmini bu aralığın alt ucundadır (Seasonal Naive
büyümeyi yok saydığı için hariç).

## Keşifsel analizden çıkanlar

- Eğilim güçlü ve pozitif; büyüme yavaşlıyor (2024: %61,5; 2025 ilk yarı: %41,5).
- Kasım–Aralık yüksek, Ocak–Şubat ve Ağustos düşük. Otokorelasyonda 12. gecikmenin zayıf görünmesi
  eğilimin baskınlığındandır; mevsim ayrıştırmada belirgindir.
- Sağlam z puanı 3,5'i aşan ay yok; Şubat 2024 (3,40) eşiğe yakındır. Hiçbir ay düzeltilmedi.
- Düzey serisi durağan değil; birinci fark durağan görünüyor. Gözlem azlığından testler zayıftır.

## Varsayımlar

Kampanya, fiyat, kur ve tatil gibi dış değişken kullanılmadı. Yeni şube açılışı ya da kapanışı olmayacağı
varsayıldı.
