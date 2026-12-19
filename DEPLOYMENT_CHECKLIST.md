# İşə salma və təhvil

## Lokal yoxlanıb

- [x] Python 3.13.9 ilə standart kitabxanada lokal server və testlər.
- [x] Docker image qurulub. Python 3.12-slim, Waitress 3.0.2, imtiyazsız istifadəçi.
- [x] Xarici şəbəkəsiz konteynerdə HP_URL lokal rəsmi simulyatora yönəldilib. GET /health uğurlu olub.
- [x] Endpoint_Example.json mesajı ilə POST /chat dörd giriş və iki çıxış sahəsi üzrə yoxlanıb.
- [x] Eyni /data diski ilə konteyner yenidən yaradılıb. Təklif bərpa edilib, təsdiq və texniki təkrardan sonra bir alış qeydə alınıb.
- [x] Brauzer demosu lokal simulyatorda qalır. /chat üçün HP_URL server konfiqurasiyasından gəlir.

## Təşkilatçının mühitində

1. Təşkilatçının hesab xidməti baza ünvanını HP_URL kimi verin. İstifadəçi mesajından URL götürülmür. Hosted rejim bu dəyər olmadan başlamır.
2. Bir server prosesi və davamlı /data diski işlədin. Yedəkləri, SQLite fayllarını və trace.jsonl jurnalını ictimai girişdən qoruyun.
3. HTTPS üzərindən yalnız tələb olunan çıxışları açın. Giriş kodları və sorğu mətnləri proksi jurnallarına yazılmamalıdır.
4. Təşkilatçının açıq yoxlamasını istəyin. Son ünvan tam HTTPS /chat olmalıdır.
5. `kit/submission/README_AZ.md` üzrə komanda kodu, ad və ünvanla `make_submission.py --check` işlədin. Arxivə real açar və tarixçə daxil etməyin. Rəsmi son vaxtdan sonra versiyanı dəyişməyin.

```powershell
docker build -t dalga .
docker run --rm -p 8080:8080 -v dalga-data:/data -e HP_URL dalga
```

Bu iş zamanı xarici serverə yerləşdirmə və yarışa göndəriş edilməyib.
