# Dəyişikliklər — 2026-12-19

- Təklif yalnız aydın imtina, yeni şərt və ya hesab dəyişəndə bağlanır; "Bəli"də hesab yenidən oxunur, versiya dəyişibsə köhnə təklif göndərilmir, yeni təklif verilir.
- Niyyətlər söz kökləri ilə ümumiləşdirildi: hesabdan oxuma (tarif adı, paket yenilənməsi, son alış), diaqnostika (blok → rominq → paket 100% → restart və dəstək), xərc sualı, ləğv qaydası (NET-07/10/11/14/15/29, HP-01), razılıq formaları, Az-Ru translit.
- Bazada olmayan məhsul və göstəricilər (saat, MB, qısa nömrə, 5G, kampaniya, rəqib operator) üçün qiymət uydurulmur: "Bu məlumat bazada yoxdur" və dəstək (SUP-01, HP-08); optional bölmələrdə qiymətli bölmə seçilir.
- Rus və ingilis dilində qiymət, balans, tarif, təklif və alış üçün qısa şablonlar; mənbə kodları və razılıq qaydası dəyişmir.
- PII (nömrə, kart, FİN, PIN) cavablarda və replay yaddaşında maskalanır; gözlənilməz xətada 5xx əvəzinə 200 dəstək cavabı və ya 400.
