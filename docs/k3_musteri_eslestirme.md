# K3 — Müşteri eşleştirme

## Kural

E-posta veya telefon eşitliği **tek başına yeterli sayılmaz**; yalnızca aday üretir. Aile bireyi veya şirket hattı gibi ortak iletişim bilgisi mümkündür. Adaylar ad-soyad, müşteri tipi, doğum yılı, cinsiyet, telefon ve e-postada çelişmiyorsa birleştirilir. Bir alan bile çelişirse kümedeki hiçbir kayıt birleştirilmez (`inceleme`). Boş alan çelişki sayılmaz. Yalnız ad benzerliği aday üretmez.

## Sonuç

| Ölçü | Sayı |
|---|---|
| CRM kaydı | 2049 |
| Tekil kişi | 1998 |
| Birleştirilen kişi | 51 |
| Birleştirilen kayıt | 102 |
| İncelemeye ayrılan kayıt | 0 |

## Eşleşen kayıtlar (iletişim bilgileri maskeli)

Maskesiz hali: `data/exports/musteri_eslestirme.csv` (git dışı).

| Kişi no | Kayıt no | İsim | Soyisim | Doğum yılı | Tip | Telefon | E-posta | Eşleşen | Durum | Çelişki |
|---|---|---|---|---|---|---|---|---|---|---|
| 20 | 20 | Tolga | Arslan | 1986 | Bireysel | 556*****12 | to***n@outlook.com | e-posta+telefon | birlestirildi | yok |
| 20 | 2067 | TOLGA | ARSLAN | 1986 | Bireysel | 556*****12 | to***n@outlook.com | e-posta+telefon | birlestirildi | yok |
| 80 | 80 | Ahmet | Aksoy | 1955 | Bireysel | 540*****61 | ah***y@hotmail.com | e-posta+telefon | birlestirildi | yok |
| 80 | 2093 | Ahmet | Aksoy | 1955 | Bireysel | 540*****61 | ah***y@hotmail.com | e-posta+telefon | birlestirildi | yok |
| 101 | 101 | Toros Otelcilik A.Ş. | — |  | Kurumsal | 533*****49 | to***k@firma.com.tr | e-posta+telefon | birlestirildi | yok |
| 101 | 2098 | Toros Otelcilik A.Ş. | — |  | Kurumsal | 533*****49 | to***k@firma.com.tr | e-posta+telefon | birlestirildi | yok |
| 154 | 154 | Güney İnşaat A.Ş. | — |  | Kurumsal | 539*****91 | gu***3@firma.com.tr | e-posta+telefon | birlestirildi | yok |
| 154 | 2066 | GÜNEY İNŞAAT A.Ş. | — |  | Kurumsal | 539*****91 | gu***3@firma.com.tr | e-posta+telefon | birlestirildi | yok |
| 225 | 225 | Gizem | Öztürk | 2005 | Öğrenci | 534*****78 | gi***k@yandex.com | e-posta+telefon | birlestirildi | yok |
| 225 | 2085 | GİZEM | ÖZTÜRK | 2005 | Öğrenci | 534*****78 | gi***k@yandex.com | e-posta+telefon | birlestirildi | yok |
| 230 | 230 | Şeyma | Çelik | 1996 | Bireysel | 548*****64 | se***k@hotmail.com | e-posta+telefon | birlestirildi | yok |
| 230 | 2090 | Şeyma | Çelik | 1996 | Bireysel | 548*****64 | se***k@hotmail.com | e-posta+telefon | birlestirildi | yok |
| 256 | 256 | Ceren | Şahin | 1998 | Öğrenci | 544*****05 | ce***n@hotmail.com | e-posta+telefon | birlestirildi | yok |
| 256 | 2062 | CEREN | ŞAHİN | 1998 | Öğrenci | 544*****05 | ce***n@hotmail.com | e-posta+telefon | birlestirildi | yok |
| 292 | 292 | Tolga | Bulut | 1996 | Bireysel | 548*****38 | to***t@yandex.com | e-posta+telefon | birlestirildi | yok |
| 292 | 2052 | TOLGA | BULUT | 1996 | Bireysel | 548*****38 | to***t@yandex.com | e-posta+telefon | birlestirildi | yok |
| 326 | 326 | Eren | Aksoy | 2004 | Öğrenci | 556*****69 | er***y@hotmail.com | e-posta+telefon | birlestirildi | yok |
| 326 | 2094 | Eren | Aksoy | 2004 | Öğrenci | 556*****69 | er***y@hotmail.com | e-posta+telefon | birlestirildi | yok |
| 328 | 328 | Umut | Kara | 1972 | Bireysel | 550*****38 | um***a@gmail.com | e-posta+telefon | birlestirildi | yok |
| 328 | 2082 | Umut | Kara | 1972 | Bireysel | 550*****38 | um***a@gmail.com | e-posta+telefon | birlestirildi | yok |
| 345 | 345 | Kerem | Koç | 1986 | Bireysel | 546*****52 | ke***c@outlook.com | e-posta+telefon | birlestirildi | yok |
| 345 | 2076 | KEREM | KOÇ | 1986 | Bireysel | 546*****52 | ke***c@outlook.com | e-posta+telefon | birlestirildi | yok |
| 349 | 349 | Murat | Kaya | 1981 | Bireysel | 552*****74 | mu***3@hotmail.com | e-posta+telefon | birlestirildi | yok |
| 349 | 2060 | Murat | Kaya | 1981 | Bireysel | 552*****74 | mu***3@hotmail.com | e-posta+telefon | birlestirildi | yok |
| 359 | 359 | Anadolu Danışmanlık A.Ş. | — |  | Kurumsal | 541*****42 | an***2@firma.com.tr | e-posta+telefon | birlestirildi | yok |
| 359 | 2058 | Anadolu Danışmanlık A.Ş. | — |  | Kurumsal | 541*****42 | an***2@firma.com.tr | e-posta+telefon | birlestirildi | yok |
| 360 | 360 | Şeyma | Koç | 1996 | Bireysel | 539*****34 | se***c@hotmail.com | e-posta | birlestirildi | yok |
| 360 | 2075 | Şeyma | Koç | 1996 | Bireysel | boş | se***c@hotmail.com | e-posta | birlestirildi | yok |
| 438 | 438 | Kerem | Uçar | 1999 | Öğrenci | 553*****90 | ke***r@outlook.com | e-posta+telefon | birlestirildi | yok |
| 438 | 2077 | KEREM | UÇAR | 1999 | Ogrenci | 553*****90 | ke***r@outlook.com | e-posta+telefon | birlestirildi | yok |
| 475 | 475 | Ayşe | Şahin | 1962 | Bireysel | boş | ay***n@outlook.com | e-posta | birlestirildi | yok |
| 475 | 2064 | Ayşe | Şahin | 1962 | Bireysel | 544*****19 | ay***n@outlook.com | e-posta | birlestirildi | yok |
| 523 | 523 | Yusuf | Şahin | 1998 | Bireysel | 559*****81 | yu***n@outlook.com | e-posta+telefon | birlestirildi | yok |
| 523 | 2056 | YUSUF | ŞAHİN | 1998 | Bireysel | 559*****81 | yu***n@outlook.com | e-posta+telefon | birlestirildi | yok |
| 557 | 557 | Merve | Aksoy | 1959 | Bireysel | 534*****17 | me***y@outlook.com | e-posta+telefon | birlestirildi | yok |
| 557 | 2049 | Merve | Aksoy | 1959 | Bireysel | 534*****17 | me***y@outlook.com | e-posta+telefon | birlestirildi | yok |
| 558 | 558 | Burak | Yıldız | 2006 | Öğrenci | 555*****94 | bu***z@yandex.com | e-posta+telefon | birlestirildi | yok |
| 558 | 2059 | Burak | Yıldız | 2006 | Öğrenci | 555*****94 | bu***z@yandex.com | e-posta+telefon | birlestirildi | yok |
| 568 | 568 | Kerem | Kılıç | 2001 | Bireysel | 549*****53 | ke***c@yandex.com | e-posta+telefon | birlestirildi | yok |
| 568 | 2053 | KEREM | KILIÇ | 2001 | BİREYSEL | 549*****53 | ke***c@yandex.com | e-posta+telefon | birlestirildi | yok |
| 573 | 573 | Gizem | Şimşek | 2000 | Öğrenci | 552*****83 | gi***k@gmail.com | e-posta+telefon | birlestirildi | yok |
| 573 | 2091 | GİZEM | ŞİMŞEK | 2000 | Öğrenci | 552*****83 | gi***k@gmail.com | e-posta+telefon | birlestirildi | yok |
| 577 | 577 | Kerem | Özdemir | 1999 | Ogrenci | 547*****29 | ke***r@hotmail.com | e-posta+telefon | birlestirildi | yok |
| 577 | 2079 | Kerem | Özdemir | 1999 | Öğrenci | 547*****29 | ke***r@hotmail.com | e-posta+telefon | birlestirildi | yok |
| 587 | 587 | Zeynep | Aslan | 1975 | Bireysel | 554*****32 | ze***n@outlook.com | e-posta+telefon | birlestirildi | yok |
| 587 | 2080 | Zeynep | Aslan | 1975 | Bireysel | 554*****32 | ze***n@outlook.com | e-posta+telefon | birlestirildi | yok |
| 607 | 607 | Hüseyin | Aydın | 1959 | Bireysel | 544*****58 | hu***n@yandex.com | e-posta+telefon | birlestirildi | yok |
| 607 | 2086 | Hüseyin | Aydın | 1959 | Bireysel | 544*****58 | hu***n@yandex.com | e-posta+telefon | birlestirildi | yok |
| 618 | 618 | Umut | Aksoy | 1968 | Bireysel | 534*****81 | um***y@yandex.com | e-posta+telefon | birlestirildi | yok |
| 618 | 2083 | Umut | Aksoy | 1968 | Bireysel | 534*****81 | um***y@yandex.com | e-posta+telefon | birlestirildi | yok |
| 689 | 689 | Kuzey İnşaat A.Ş. | — |  | Kurumsal | boş | ku***2@firma.com.tr | e-posta | birlestirildi | yok |
| 689 | 2088 | Kuzey İnşaat A.Ş. | — |  | Kurumsal | 558*****53 | ku***2@firma.com.tr | e-posta | birlestirildi | yok |
| 712 | 712 | Eren | Kılıç | 2001 | öğrenci | 551*****62 | er***c@gmail.com | e-posta+telefon | birlestirildi | yok |
| 712 | 2070 | Eren | Kılıç | 2001 | Öğrenci | 551*****62 | er***c@gmail.com | e-posta+telefon | birlestirildi | yok |
| 717 | 717 | Elif | Arslan | 2001 | Öğrenci | 541*****31 | el***n@gmail.com | e-posta | birlestirildi | yok |
| 717 | 2069 | ELİF | ARSLAN | 2001 | öğrenci | boş | el***n@gmail.com | e-posta | birlestirildi | yok |
| 732 | 732 | Dilara | Çetin | 1962 | Bireysel | 546*****72 | di***n@yandex.com | e-posta+telefon | birlestirildi | yok |
| 732 | 2078 | Dilara | Çetin | 1962 | Bireysel | 546*****72 | di***n@yandex.com | e-posta+telefon | birlestirildi | yok |
| 751 | 751 | Şeyma | Aydın | 1958 | Bireysel | 556*****73 | se***2@outlook.com | e-posta+telefon | birlestirildi | yok |
| 751 | 2057 | ŞEYMA | AYDIN | 1958 | Bireysel | 556*****73 | se***2@outlook.com | e-posta+telefon | birlestirildi | yok |
| 779 | 779 | Tolga | Uçar | 1955 | Bireysel | 555*****47 | to***r@outlook.com | e-posta+telefon | birlestirildi | yok |
| 779 | 2089 | TOLGA | UÇAR | 1955 | Bireysel | 555*****47 | to***r@outlook.com | e-posta+telefon | birlestirildi | yok |
| 861 | 861 | Can | Korkmaz | 1994 | Bireysel | 538*****70 | ca***z@yandex.com | e-posta | birlestirildi | yok |
| 861 | 2071 | Can | Korkmaz | 1994 | Bireysel | boş | ca***z@yandex.com | e-posta | birlestirildi | yok |
| 906 | 906 | Emre | Bulut | 1993 | Bireysel | 544*****35 | em***2@yandex.com | e-posta+telefon | birlestirildi | yok |
| 906 | 2051 | Emre | Bulut | 1993 | Bireysel | 544*****35 | em***2@yandex.com | e-posta+telefon | birlestirildi | yok |
| 915 | 915 | Eren | Kara | 1963 | Bireysel | 534*****47 | er***a@yandex.com | e-posta+telefon | birlestirildi | yok |
| 915 | 2050 | Eren | Kara | 1963 | Bireysel | 534*****47 | er***a@yandex.com | e-posta+telefon | birlestirildi | yok |
| 922 | 922 | Ali | Çelik | 1995 | Bireysel | 553*****20 | al***k@hotmail.com | e-posta+telefon | birlestirildi | yok |
| 922 | 2055 | ALİ | ÇELİK | 1995 | Bireysel | 553*****20 | al***k@hotmail.com | e-posta+telefon | birlestirildi | yok |
| 1005 | 1005 | Barış | Çelik | 1973 | Bireysel | 546*****09 | ba***k@yandex.com | e-posta+telefon | birlestirildi | yok |
| 1005 | 2099 | Barış | Çelik | 1973 | Bireysel | 546*****09 | ba***k@yandex.com | e-posta+telefon | birlestirildi | yok |
| 1028 | 1028 | Merve | Aksoy | 1975 | Bireysel | 551*****69 | me***y@gmail.com | e-posta+telefon | birlestirildi | yok |
| 1028 | 2087 | MERVE | AKSOY | 1975 | Bireysel | 551*****69 | me***y@gmail.com | e-posta+telefon | birlestirildi | yok |
| 1103 | 1103 | Deniz | Polat | 1978 | Bireysel | 549*****70 | de***t@outlook.com | e-posta+telefon | birlestirildi | yok |
| 1103 | 2054 | Deniz | Polat | 1978 | BİREYSEL | 549*****70 | de***t@outlook.com | e-posta+telefon | birlestirildi | yok |
| 1166 | 1166 | Hande | Bulut | 2006 | Ogrenci | 553*****43 | ha***t@outlook.com | e-posta+telefon | birlestirildi | yok |
| 1166 | 2092 | HANDE | BULUT | 2006 | Öğrenci | 553*****43 | ha***t@outlook.com | e-posta+telefon | birlestirildi | yok |
| 1189 | 1189 | Murat | Kılıç | 1970 | Bireysel | 552*****85 | mu***c@outlook.com | e-posta+telefon | birlestirildi | yok |
| 1189 | 2081 | MURAT | KILIÇ | 1970 | Bireysel | 552*****85 | mu***c@outlook.com | e-posta+telefon | birlestirildi | yok |
| 1201 | 1201 | Mustafa | Aksoy | 1997 | Bireysel | 553*****98 | mu***y@yandex.com | e-posta+telefon | birlestirildi | yok |
| 1201 | 2097 | MUSTAFA | AKSOY | 1997 | Bireysel | 553*****98 | mu***y@yandex.com | e-posta+telefon | birlestirildi | yok |
| 1217 | 1217 | Çağrı | Doğan | 1996 | Bireysel | 551*****72 | ca***4@hotmail.com | e-posta+telefon | birlestirildi | yok |
| 1217 | 2084 | ÇAĞRI | DOĞAN | 1996 | Bireysel | 551*****72 | ca***4@hotmail.com | e-posta+telefon | birlestirildi | yok |
| 1287 | 1287 | Burak | Aydın | 1966 | BİREYSEL | 540*****14 | bu***n@yandex.com | e-posta+telefon | birlestirildi | yok |
| 1287 | 2096 | BURAK | AYDIN | 1966 | Bireysel | 540*****14 | bu***n@yandex.com | e-posta+telefon | birlestirildi | yok |
| 1296 | 1296 | Ayşe | Arslan | 1991 | Bireysel | 536*****94 | ay***2@yandex.com | e-posta+telefon | birlestirildi | yok |
| 1296 | 2073 | AYŞE | ARSLAN | 1991 | Bireysel | 536*****94 | ay***2@yandex.com | e-posta+telefon | birlestirildi | yok |
| 1335 | 1335 | Hüseyin | Uçar | 2000 | Öğrenci | 538*****11 | hu***2@gmail.com | e-posta+telefon | birlestirildi | yok |
| 1335 | 2074 | HÜSEYİN | UÇAR | 2000 | Öğrenci | 538*****11 | hu***2@gmail.com | e-posta+telefon | birlestirildi | yok |
| 1370 | 1370 | Esra | Doğan | 1971 | Bireysel | 532*****00 | es***2@hotmail.com | e-posta+telefon | birlestirildi | yok |
| 1370 | 2065 | ESRA | DOĞAN | 1971 | Bireysel | 532*****00 | es***2@hotmail.com | e-posta+telefon | birlestirildi | yok |
| 1484 | 1484 | Esra | Kurt | 1966 | Bireysel | 557*****48 | es***2@hotmail.com | e-posta+telefon | birlestirildi | yok |
| 1484 | 2072 | ESRA | KURT | 1966 | bireysel | 557*****48 | es***2@hotmail.com | e-posta+telefon | birlestirildi | yok |
| 1492 | 1492 | Can | Yıldırım | 1995 | BİREYSEL | 531*****25 | ca***2@yandex.com | e-posta+telefon | birlestirildi | yok |
| 1492 | 2068 | Can | Yıldırım | 1995 | Bireysel | 531*****25 | ca***2@yandex.com | e-posta+telefon | birlestirildi | yok |
| 1524 | 1524 | Umut | Özdemir | 1971 | Bireysel | 540*****38 | um***r@yandex.com | e-posta+telefon | birlestirildi | yok |
| 1524 | 2061 | Umut | Özdemir | 1971 | bireysel | 540*****38 | um***r@yandex.com | e-posta+telefon | birlestirildi | yok |
| 1648 | 1648 | Esra | Aslan | 1981 | Bireysel | 540*****34 | es***n@gmail.com | e-posta+telefon | birlestirildi | yok |
| 1648 | 2095 | ESRA | ASLAN | 1981 | bireysel | 540*****34 | es***n@gmail.com | e-posta+telefon | birlestirildi | yok |
| 1668 | 1668 | Ece | Çetin | 1977 | Bireysel | 543*****97 | ec***n@yandex.com | e-posta+telefon | birlestirildi | yok |
| 1668 | 2063 | ECE | ÇETİN | 1977 | Bireysel | 543*****97 | ec***n@yandex.com | e-posta+telefon | birlestirildi | yok |

## Birleştirilmeyen adaşlar (ad, doğum yılı, şehir aynı; iletişim farklı)

| Kayıt no | Ad soyad | Doğum yılı | Telefon | E-posta |
|---|---|---|---|---|
| 98 | Gül Kurt | 1985 | 532*****66 | gu***t@yandex.com |
| 701 | Gül Kurt | 1985 | 550*****97 | gu***3@yandex.com |
| 24 | Murat Kaya | 1991 | 551*****48 | mu***a@hotmail.com |
| 1921 | Murat Kaya | 1991 | 538*****24 | mu***2@yandex.com |
| 235 | Zeynep Bulut | 1986 | 549*****37 | ze***t@gmail.com |
| 1625 | Zeynep Bulut | 1986 | 559*****31 | ze***2@outlook.com |

## Eşleme tablosu tasarımı: `map_musteri_kayit`

| Sütun | Tür | Açıklama |
|---|---|---|
| musteri_no | INTEGER, birincil anahtar | Orijinal CRM numarası (MUS-000123 → 123) |
| kisi_no | INTEGER, dim_musteri'ye başvuru | Kümedeki en küçük kayıt no; tekilse kendisi |
| eslesme_durumu | VARCHAR | tekil / birlestirildi / inceleme |
| eslesme_kurali | VARCHAR | e-posta, telefon veya e-posta+telefon |
| celiski_alanlari | VARCHAR | İncelemeye ayırma nedeni |
| kaynak_dosya | VARCHAR | Kaydın ilk yüklendiği dosya (ETL ekler) |

`v_kontrol_musteri` = `SELECT musteri_no FROM map_musteri_kayit`: birleştirme olsa da her CRM kaydı bir satırdır.

Artımlı yükleme ilkesi: daha önce verilmiş `kisi_no` değişmez. Sonradan gelen çelişkili kayıt incelemeye ayrılır; eski birleştirme kendiliğinden bozulmaz. Bu ilke ETL aşamasında uygulanacak.
