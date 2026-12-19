# Dalğa • Arxitektura və AI idarəetməsi

**HackProp 2026 · Azərbaycan dilində fakturasız xətt köməkçisi · Sınaq sistemi**

## 1. Memarlıq qərarı

İki nəfərlik komanda üçün bir Python tətbiqi və daxilində məsuliyyəti aydın ayrılmış modullar seçilir. Məlumat sorğusu ilə ödənişin səlahiyyətləri fərqlidir. Dil modeli mövzunu təxmin edə bilər. Paket, qiymət, balans bölgüsü və alış icazəsi yalnız yoxlanılan qaydalardan gəlir. Dil modelinin səhvi təkbaşına pul tutmağa kifayət etmir.

161 bölmə üçün indeks yaddaşda qurulur. Dialoq və təkrar sorğu qeydləri bir SQLite faylında saxlanır. Bir prosesin içində fərqli söhbətlər paralel işləyə bilər. Komandanın ayrıca vektor bazası, model serveri və növbə xidməti saxlamasına ehtiyac qalmır.

~~~mermaid
flowchart TD
    A[Çat interfeysi] --> B[Demo hesab adapteri]
    C[POST /chat] --> D[Sessiya və təkrar sorğu nəzarəti]
    B --> D
    D --> S[(SQLite)]
    D --> E[Dialoq və dil emalı]
    E --> F[Məlumat axtarışı]
    E --> G[Paket seçimi]
    E --> H[Xərc analizi]
    F --> K[(Bilik bazası)]
    H --> K
    G --> P[Uyğunluq və razılıq qaydaları]
    P --> Q{Etibarlı təsdiq varmı?}
    Q -->|Xeyr| T[Təklif və ya imtina]
    Q -->|Bəli| V[Hesabın təkrar yoxlanması]
    V -->|Şərtlər eynidir| X[POST /activate]
    V -->|Dəyişib| T
    X --> R[Qəbz və qalıqların yoxlanması]
~~~

### Servis sərhədləri

| Modul | Məsuliyyət | Məhdudiyyət |
|---|---|---|
| web və http.py | Mobil tətbiq ekranları, çat, mənbə nişanları, təklif kartı, xərc analizi. GET /catalog yalnız oxunur | UI-yə hesab tokeni qaytarılmır. Paket düyməsi yalnız çat mesajı göndərir, alış təsdiqdən keçir |
| engine.py | Hesabın sessiyaya uyğunluğu, kilid, yaddaş, cavabın təkrarı | Proseslərarası kilid yoxdur |
| language.py | Yazı formalarını normallaşdırmaq və mövzunu proqnozlaşdırmaq | Razılıq vermir |
| retrieval.py və support.py | Bilik bölmələrini tapmaq, istisnaları və dəstək kanallarını göstərmək | Hesaba dəyişiklik etmir |
| dialogue.py | İstək, həcm, müddət, büdcə, dəqiqləşdirmə və mövzu keçidi | Sərbəst şərhdən birbaşa alış yaratmır |
| domain.py | Mənbə kodları, məbləğlər və məhsul kataloqu | Məlumat verilən bütün paketlər alına bilməz |
| policy.py | Uyğunluq, təklif, razılıq, qəbz, qeyri-müəyyən nəticə | Yalnız icazəli üç məhsulu aktivləşdirir |
| gateway.py | GET /account və POST /activate üçün məhdud şəbəkə adapteri. Bir mesaj üçün 16 s büdcə, GET bir dəfə təkrarlanır | POST heç vaxt təkrarlanmır. Ünvan server konfiqurasiyasından gəlir |
| charges.py | Abunəlik ehtimalları və dövri xərc hesabı | Xidmətin aktivliyini təsdiq etmir, ləğv icra etmir |

## 2. AI mühəndisliyi

**Dil modeli.** Lokal, nəzarətli kNN təsnifatçısı 8 sinif üzrə 66 müəllif nümunəsinə əsaslanır. Azərbaycan hərflərinin sadələşdirilmiş yazılışı, onluq vergül, bir neçə ədədi söz və GB/MB formaları emal olunur. Söz daxilində 3 və 4 simvolluq fraqmentlər TF-IDF vektoruna çevrilir. Kosinus oxşarlığına görə ilk 5 qonşu səs verir. Çəki oxşarlığın kubudur. Ən yaxın nümunə ən azı 0,44 oxşarlığa və qalib sinif səs çəkisinin 70%-dən çoxuna sahib olmalıdır. Bunlar mühəndislik hədləridir, statistik dəqiqlik zəmanəti vermir.

**Mənbə seçimi.** Məhsul kodu və ödəniş qaydaları birbaşa müəyyənləşdirilir. Qalan suallar üçün sözlər üzrə BM25 və simvol üzrə TF-IDF kosinus oxşarlığı işləyir. BM25 parametrləri k1=1,3 və b=0,75-dir. Yekun göstərici kosinus + 0,32 × BM25 / (5 + BM25) kimi hesablanır. Ümumi axtarışda hədd 0,36, mövzusu əvvəlcədən ayrılmış əlavə xidmətlərdə 0,16-dır. Uyğunluq zəifdirsə köməkçi dəqiqləşdirmə istəyir. Qayda bölmələri sərbəst axtarışdan çıxarılıb.

**Məlumat müqaviləsi.** 95 əsas, 8 qayda və 58 əlavə bölmə JSONL fayllarından yüklənir. Məhsul kataloqu və dövri xərclər bu versiyadan strukturlaşdırılıb. Qiymət dəyişirsə kataloq, mətn və test birlikdə yenilənməlidir. Ümumi cavablarda bölmə mətni və hədəfli şablonlar işlədilir. Generativ LLM, xarici embedding API-si və gizli prompt yoxdur. Dialekt, istehza, uzun cümlələr və eyni mesajda bir neçə istək səhv başa düşülə bilər.

## 3. Razılıq və əməliyyat

| Vəziyyət | Hadisə | Qərar |
|---|---|---|
| Məlumat | Qiymət və müqayisə | Qiymət, müddət, yenilənmə və aidiyyəti mənbə |
| Dəqiqləşdirmə | Həcm, müddət və ya şərt aydın deyil | Qısa sual, heç bir aktivləşdirmə yoxdur |
| Təklif | Xətt açıqdır, büdcə və balans uyğundur | Paket, müddət, avtomatik yenilənmə və iki məbləğ göstərilir |
| Təsdiq gözlənilir | Təklifin özü barədə sual (bölgü, yenilənmə, tarif, qiymət) | Cavab təklifin saxlanmış şərtlərindən verilir, təklif açıq qalır və təsdiq yenidən soruşulur |
| Təsdiq gözlənilir | İmtina, başqa mövzuda sual, düzəliş və ya 5 dəqiqənin keçməsi | Köhnə təklif bağlanır. Yeni şərt varsa ayrıca təklif tələb olunur |
| Təsdiq gözlənilir | Növbəti mesajda aydın razılıq | Hesab versiyası, tarif, qalıqlar, uyğunluq və büdcə yoxlanır |
| Yoxlanılır | Aktivləşdirmədən dərhal əvvəl | Təklifin məlumatı davamlı yaddaşa yazılır. Təsdiq sorğusunun cari tokeni işlədilir |
| Yoxlanılır | Uğur və ya cavabın itməsi | Hesab yenidən oxunur. Qəbz, təklif kodu, paket, qiymət, versiya və qalıqlar tutuşdurulur |
| Naməlum | Qəbz təsdiqlənmir | Təkrar POST göndərilmir. Növbəti mesajda vəziyyət yoxlanır. Qeyri-müəyyənlik qalırsa operatora xülasə verilir |
| Rədd | Xidmət alışı rədd edir | Köhnə təklif bağlanır. Yeni alışa ayrıca razılıq lazımdır |

**Misal.** 9 AZN-lik 3 GB paket üçün 600 qəpik mobil balansdan, 300 qəpik pulqabından tutulur. İlkin pulqabında 500 qəpik varsa qalıq 200 qəpik olmalıdır. “Pulqabımdan istifadə etmə” yazıldıqda 300 qəpik çatışmazlıq göstərilir. Ardınca gələn “Bəli” əvvəlki təklifi bərpa etmir.

**İstisna.** Yalnız son əlavə paketdən daha kiçik paketə keçid 95% tələb edir. Tarifin içindəki trafik bu hesablamaya aid deyil. Müddət bitənə qədər əvvəlki əlavə paket qalır, son alınan avtomatik yenilənir. Pulqabına verilən razılıq növbəti yenilənməyə keçmir.

## 4. AI idarəetməsi

| Risk | Nəzarət | Yoxlama |
|---|---|---|
| Yanlış tarif və qiymət | Kataloq ilə tarifin ayrılması və bölmə kodları | NET-01 və DM-03 müqayisəsi |
| İcazəsiz alış | Qapalı lüğətli təsdiq: hər söz təsdiq, aktivləşdirmə və ya zərərsiz söz olmalıdır, rəqəmlər təklifin şərtləri ilə üst-üstə düşməlidir. Sual işarəsi, “amma”, yeni həcm təsdiq sayılmır | İmtina, “Bəli?”, dəyişən büdcə, başqa müştəri |
| Təkrar ödəniş | Sessiya kilidi, cavab yaddaşı, təklif kodu, simulyatorun təkrar icra müdafiəsi | Eyni sorğunun 6 paralel nüsxəsi |
| Xidmətin cavabı itir | POST-dan öncə davamlı qeyd, sonra yalnız qəbzlə yoxlama | lost_once, yanlış qəbz, 503 və cavabsız GET |
| Sessiya qarışır | Hesab və sessiyanın uyğunluğu, keşdən əvvəl cari tokenin yoxlanması | Başqa hesab və köhnə token |
| Uydurma məlumat | Mənbəsi olmayan qiymətdə imtina, operatora xülasə | Xaricdə 1 MB, 20–24,99 AZN yükləmə |
| Səhv abunəliyin ləğvi | Uyğunluqlar ehtimal kimi göstərilir, istifadəçi SMS-i yoxlayır | 0,35 AZN üçün iki ehtimal, sıfır əməliyyat |

Tətbiq xam dialoqu və giriş tokenini öz SQLite bazasına yazmır. Kodlaşdırılmış sessiya və hesab identifikatorları, normallaşdırılmış seçimlər, təklif kodu, məbləğlər və təkrar üçün qaytarılmış cavablar saxlanır. Hash anonimlik zəmanəti vermir. Cavablarda sınaq balansı ola bilər. 24 saatdan köhnə qeydlər oxunmur və növbəti uğurlu yeni sorğu zamanı təmizlənir. Demo sessiyasının açarı 1 saat etibarlıdır. Təşkilatçının lokal simulyatoru öz müvəqqəti bazasını ayrıca saxlayır.

**Monitorinq.** audit.py son 24 saatın unikal qərarlarını hadisə növü üzrə sayır. Uğur üçün purchased, imtina üçün cancelled, yeni razılıq tələbi üçün no_quote, kifayət etməyən balans üçün insufficient, nəticəsi təsdiqlənməyən hallar daxil olmaqla dəstəyə yönləndirmə üçün support görünür. Hadisə sayı hesab xidmətinin əməliyyat tarixçəsini əvəz etmir.

## 5. İki nəfərin iş bölgüsü

| Mərhələ | AI mühəndisi | AI idarəetməsi üzrə məsul şəxs |
|---|---|---|
| Başlanğıc | API müqaviləsi, indeks, lokal server | İcazəli hərəkətlər, minimum məlumat, test planı |
| Əsas iş | Dil emalı, kataloq, dialoq, UI və hesab inteqrasiyası | Razılıq, yanlış təklif, 94/95%, qeyri-müəyyən nəticə və mənbə sınaqları |
| Birgə baxış | İnteqrasiya xətalarının düzəldilməsi, gecikmənin ölçülməsi | Cavab mətninin, şərtlərin, qalıqların və mənbələrin əl ilə müqayisəsi |
| Təhvil | HTTPS /chat, HP_URL, davamlı disk və təmiz ZIP | Versiyanın sabitlənməsi, məxfi məlumat və təhvil siyahısının yoxlanması |

**Buraxılış qərarı.** İcazəsiz və ya təkrar ödəniş, qəbzsiz uğur, sessiyalararası məlumat açıqlanması və token sızması buraxılışı dayandırmalıdır. Açıq testdən keçmək gizli ssenarilərin nəticəsini proqnozlaşdırmır. Xarici gecikmə ayrıca ölçülməlidir. Bir neçə replika üçün ümumi tranzaksiya bazası və paylanmış əməliyyat nəzarəti lazımdır. Hazır tətbiq bir prosesli yarış prototipidir.

## 6. Beş dəqiqəlik nümayiş

1. **0:00–0:40** — eyni həcmli tarif və əlavə paketin fərqini, mənbə bölməsini açın.
2. **0:40–2:00** — 3 GB üçün ödəniş bölgüsünü göstərin, təsdiqləyin və qalıqları müqayisə edin.
3. **2:00–3:00** — yeni söhbətdə pulqabından imtina edin. Sonrakı “Bəli” hesabı dəyişməməlidir.
4. **3:00–4:00** — “Ödəniş cavabı itir” hesabında nəticənin qəbzdən bərpasını göstərin.
5. **4:00–5:00** — gündəlik 35 qəpik üçün 30 günlük 10,50 AZN xərc və mümkün abunəlikləri göstərin. Məbləğdən xidmətin adını qəti müəyyənləşdirməyin mümkün olmadığını izah edin.
