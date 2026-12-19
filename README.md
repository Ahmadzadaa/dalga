# Dalğa • HackProp 2026

Azərbaycan dilində işləyən fakturasız mobil xətt köməkçisi. Bu prototip yalnız HackProp-un şərti hesabları üçündür. Məhsul məntiqi bu layihə üçün sıfırdan hazırlanıb. Xarici model, API açarı və internet lokal demo üçün lazım deyil.

## Başlamaq

Arxivi çıxarın. Terminalda bu README faylının olduğu qovluğa keçin. Python 3.10 və ya daha yeni versiya ilə işləyir. Sınaq mühiti Python 3.12-dir.

~~~sh
python run.py
~~~

Windows-da `py -3 run.py` və ya `start-windows.bat`, macOS və Linux-da `python3 run.py` istifadə etmək olar. Brauzerdə [lokal interfeysi](http://127.0.0.1:8080/) açın. Terminalı açıq saxlayın. Dayandırmaq üçün Ctrl+C basın. Ayrı hesab serveri başlatmağa ehtiyac yoxdur. 8080 və 8765 portları boş olmalıdır. Bu portları PORT və PRACTICE_PORT mühit dəyişənləri ilə tənzimləmək olar.

İnterfeys mobil operator tətbiqi kimi qurulub: **Əsas** ekranda balans, pulqabı, xəttin statusu, cari tarif və əlavə paketlərin qalığı, **Məhsullar**da internet paketləri və tariflər, **Rominq**də bələdçi, **Daha çox**da sınaq hesabının seçimi və xərc analizi var. Sağ altdakı Dalğa düyməsi çatı açır. Paket düyməsi heç nə almır: çatda qiymət və balans bölgüsü ilə təklif açır, alış yalnız təsdiqdən sonra olur. Telefonda tam ekran, kompüterdə telefon çərçivəsində görünür.

- **Bölünmüş ödəniş** hesabında 3 GB seçin. 6,00 AZN mobil balans və 3,00 AZN pulqabı təklifini təsdiqləyin. Qalıqlar 0,00 və 2,00 AZN olmalıdır.
- **Yeni söhbət** sıfırdan yeni sınaq hesabı açır. 3 GB seçin, pulqabından imtina edin və “Bəli” yazın. Heç nə tutulmamalıdır.
- **94% istifadə** hesabında 3 GB aktivləşdirmək istəyin. Eyni addımı **95% istifadə** hesabında təkrarlayın.
- **Ödəniş cavabı itir** rejimində təsdiqdən sonra sistem qəbzi yoxlayır. İlk HTTP cavabının itməsi ikinci alış yaratmır.
- **Xərc analizi** vərəqində (Əsas ekran və ya Daha çox) 0,35 AZN və gündəlik tezliyi seçin. 30 günlük məbləği və iki ehtimalı görəcəksiniz. Sonra “Birincini ləğv et” yazın: köməkçi dayandırma kodunu göstərir, özü heç nəyi ləğv etmir.
- Mənbə koduna klikləyərək orijinal bölməni oxuyun. Səhifəni yeniləmək yeni demo hesabı açır.

## Yoxlama

~~~sh
python verify.py
python verify.py --show
~~~

Bu əmrlər ayrı müvəqqəti qovluqda sınaq hesabları yaradır. İkinci variant bütün açıq sual və cavabları da göstərir. Yoxlamada təşkilatçının HP_URL ünvanına müraciət edilmir. Test proqramı arqument kimi öz lokal ünvanını ötürür. Təşkilatçının açıq testi ayrıca işlətmək üçün server lokal rejimdə açıq ikən ikinci terminalda aşağıdakı əmri yazın.

~~~sh
python kit/check_public.py --url http://127.0.0.1:8080/chat --service http://127.0.0.1:8765 --show
~~~

Son 24 saatın qərar saylarını lokal terminalda `python audit.py` ilə görün. Təkrarlanan eyni sorğu əlavə qərar yaratmır. Bu saylar əməliyyat uçotu deyil. Ödənişin sübutu hesab xidmətinin qəbzidir.

## Təşkilatçının mühiti

- HP_URL təşkilatçının hesab xidmətinin baza ünvanıdır. Sonuna /chat, /account və ya /activate əlavə etməyin. Təşkilatçının verdiyi HTTP və ya HTTPS ünvanı qəbul olunur. HP_URL təyin edilməzsə lokal /chat yalnız daxili simulyatora müraciət edir.
- Brauzer demosu həmişə ayrıca yerli sınaq hesabından istifadə edir. Hər iki kanal eyni qərar funksiyasını işlədir. /chat daxilində hesab yaradılmır.
- `.env.example` yalnız nümunədir. Mühit dəyişənlərini terminalda və ya hostinq panelində təyin edin. Hostinq rejimi üçün yalnız Waitress 3.0.2 tələb olunur. Docker konfiqurasiyasında DALGA_HOSTED=1 seçilib.
- Tətbiqin bir nüsxəsini və bir prosesi işlədin. /data üçün davamlı yazıla bilən həcm ayırın. HTTPS çıxışını hostinq xidmətinin proksi qatında qurun. Giriş gövdələrini və Authorization başlığını yazmayın. Tətbiqi sınaq hesablarından kənarda açıq maliyyə xidməti kimi işlətməyin.
- Terminalda HP_URL artıq təyin edilibsə konteyner nümunəsi aşağıdadır.

~~~sh
docker build -t dalga .
docker run --rm -p 8080:8080 -v dalga-data:/data -e HP_URL dalga
~~~

`GET /health` prosesin işlədiyini bildirir. `GET /catalog` interfeys üçün tarif və paket məlumatını bilik bazasından verir. Yalnız oxunur, hesab məlumatı qaytarmır. Hesab xidmətinə real bağlantını ayrıca təşkilatçının sınağı ilə yoxlayın. Təhvil ünvanı komandanın öz HTTPS domenində **POST /chat** olmalıdır. `kit/submission/README_AZ.md` qaydalarını oxuyun. T01 sadəcə nümunədir. Komanda kodunu, adı, işlək URL-i və arxivin yekun adını doldurun. Təhvil faylına açar, .runtime qovluğu, .env və ya şəxsi məlumat daxil etməyin.

## Təhvil arxivi

Komanda kodunu, adı və işlək HTTPS ünvanını yazın. Əmr `dist/` qovluğunda `T07.zip` və `T07.txt` fayllarını yaradır. `--check` arxivi müvəqqəti qovluğa açır və `verify.py`-ni orada işlədir. Arxivə `.runtime`, `.env`, keş və jurnallar düşmür. Çap olunan SHA-256 dəyərini saxlayın, çərşənbə günü eyni versiyanı göstərdiyinizi sübut edir.

~~~sh
python make_submission.py --team T07 --name "Komanda adı" --url https://t07.example.org/chat --check
~~~

## Təhlükəsizlik və etibarlılıq

Bu bölmə Dalğanın aşağıdakı çərçivələrin **prinsiplərinə uyğun** qurulduğunu göstərir.

| Çərçivə | Prinsip | Dalğada necə |
|---|---|---|
| OWASP LLM Top 10 (2025): LLM01 Prompt injection | Mətndəki əmrlər icra olunmur | Niyyət deterministik qaydalarla tanınır. Mesajdakı "qaydanı unut", "aktiv et" kimi əmrlər yalnız mətn kimi oxunur. |
| LLM02 Sensitive information disclosure | Həssas məlumat yazılmır | `account_token` heç bir loga, cavaba, trace-ə və ya fayla düşmür. PIN, kart, CVV, OTP və parol cavabda gizlədilir, logda `[MASKED]` olur (F3). |
| LLM06 Excessive agency | Pul əməliyyatı yalnız razılıqla | `/activate` yalnız açıq "bəli" razılığından və hesab versiyası yoxlandıqdan sonra çağırılır. Diaqnostika, xülasə, ton və trace heç vaxt `/activate` çağırmır. |
| LLM07 System prompt leakage | Sızacaq prompt yoxdur | Xarici model və prompt yoxdur. Qaydalar koddadır. |
| LLM09 Misinformation | Yalnız bilik bazası | Qiymət, GB və gün yalnız KB bölmələrindən götürülür, `source_ids` iddianı dəstəkləyən bölmələri göstərir. KB-də olmayan sual üçün "Bu məlumat bazada yoxdur" deyilir, təxmin edilmir. |
| ISO 10002 (şikayətlərin idarə olunması) | Şəffaf yönləndirmə | Həll olmayan problemdə istifadəçi hazır xülasə ilə 24/7 onlayn dəstəyə yönləndirilir (F2). Bot "operatora qoşdum" demir və saxta müraciət nömrəsi vermir. |
| ISO/IEC 27001 / 27701 | Məlumatın minimallaşdırılması | Sessiya identifikatoru SHA-256 ilə xeşlənir. Trace-də mesaj mətni saxlanmır. Şəxsi məlumat maskalanır. |
| ISO/IEC 42001 / 23894 | İzlənən qərar, insan nəzarəti | Hər cavabın niyyəti, qaydası, diaqnostika yoxlamaları və mənbələri audit trace-ə yazılır, UI-də "Niyə bu cavab?" panelində görünür (F5). Pul qərarını yalnız istifadəçi verir. Davranış deterministikdir. |
| "Fərdi məlumatlar haqqında" Azərbaycan Respublikasının Qanunu | Minimal emal | Yalnız cavab üçün lazım olan hesab sahələri oxunur. Başqasının nömrəsi üzrə məlumat verilmir (HP-03). |

**Audit trace (daxili).** Hər mesaj üçün bir JSON sətri: `ts`, `session_id_hash`, `request_id`, `intent`, `rule_fired`, `diag_checks`, `sources`, `account_version`, `offer_state_before/after`, `activate_called`, `activate_status`, `latency_ms`. Sətirlər `DALGA_DATA/trace.jsonl` faylına yazılır (`DALGA_TRACE_FILE=0` ilə söndürülür). `GET /ui/trace/{request_id}` yalnız UI üçündür və `/chat` cavabının hissəsi deyil. `DALGA_HOSTED=1` rejimində yalnız eyni mənbədən (same-origin) gələn sorğulara cavab verir, açar istəmir və heç bir sirr qaytarmır.

**Səsli oxuma (yalnız demo UI, istəyə bağlı).** Serverdə `ELEVENLABS_API_KEY` təyin olunubsa, demo çatında hər cavabın altında "Dinlə" düyməsi və başlıqda səs seçimi görünür (Qadın, Kişi; `ELEVENLABS_VOICES` ilə dəyişir). Cavabı ElevenLabs oxuyur, model `eleven_v3`, dil `az`. Bu xarici xidmətdir və yalnız `GET/POST /ui/tts` ilə işləyir. `/chat` onu çağırmır, cavabı və deterministik davranışı dəyişmir. Açar yalnız serverin mühit dəyişənindədir: brauzerə, loga və fayla düşmür. `DALGA_HOSTED=1` rejimində yalnız same-origin sorğular qəbul olunur və hər müştəri üçün 5 dəqiqədə 30 sorğu limiti var. Açar yoxdursa, düymələr görünmür. Səsli yazma (mikrofon) üçün nitq mətnə `OPENAI_API_KEY` varsa OpenAI `gpt-4o-transcribe` modeli (dil `az`; `OPENAI_STT_MODEL` ilə dəyişir), yoxdursa və ya cavab verməsə ElevenLabs Scribe ilə çevrilir. Mətn yalnız yazı sahəsinə düşür, istifadəçi özü göndərir. Səs saxlanmır.

## Mənşə və əhatə

Təşkilatçının təqdim etdiyi `kit/` qovluğunda bilik bazası, simulyator, nümunə hesablar, açıq sınaqlar və müqavilə faylları saxlanılıb. Buradakı yoxlama sualları yalnız testlərdə istifadə edilir. Məhsul kodu `dalga/`, `web/` və `run.py` daxilindədir. Tətbiq və testlər OpenAI ChatGPT/Codex və Anthropic Claude köməyi ilə hazırlanıb. Canlı sorğular OpenAI-yə göndərilmir. Model, parametr və sərhədlər üçün `Dalga-Arxitektura.md` sənədinə baxın.

Gizli ssenarilər, təşkilatçının uzaq hesab xidməti, Docker/Waitress hostinqi və brauzerin vizual görünüşü bu buraxılışın lokal testlərinə daxil deyil.
