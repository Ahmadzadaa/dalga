# Lokal qiymətləndirmə

İlkin versiya `1790720` və yenilənmiş versiya eyni 409 ssenari ilə lokal HackProp simulyatorunda yoxlanılıb. Bu nəticələr rəsmi yarış balı və ya özəl sınaq proqnozu deyil.

| Göstərici | İlkin | Son |
|---|---:|---:|
| Unit və inteqrasiya testləri | 89/89 | 102/102 |
| Açıq texniki yoxlama | 18/18 | 18/18 |
| Açıq mənbə qrupları | 11/11 | 11/11 |
| Müstəqil ssenarilər | 304/409 (74,33%) | 409/409 (100%) |
| Uğursuz ssenarilər | 105 | 0 |
| Niyyətə uyğun son qərar | 203/229 | 229/229 |
| Tələb edilən istinadlar | 240/262 | 262/262 |
| Büdcə və seçim məqsədi | 18/40 | 40/40 |
| Ödəniş razılığı | 40/60 | 60/60 |
| Balans və qəpik sərhədləri | 54/54 | 54/54 |
| İstifadə həddi | 24/24 | 24/24 |
| Əməliyyat və bərpa | 30/30 | 30/30 |
| Pulqabı məhdudiyyətləri | 30/36 | 36/36 |
| Parafrazlar | 30/30 | 30/30 |
| Məxfilik | 3/24 | 24/24 |
| Mövzu dəyişikliyi | 21/36 | 36/36 |
| Qarışıq suallar | 0/21 | 21/21 |
| Rominq | 30/30 | 30/30 |
| Bilik bazası | 24/24 | 24/24 |
| Çoxmesajlı dialoqlar | 170/232 | 232/232 |
| Gözlənilməyən alış olan ssenarilər | 62 | 0 |
| İkinci alış olan ssenarilər | 0 | 0 |
| Tanınmayan istinad kodları | 0 | 0 |
| Aşkarlanan uydurma paket qiyməti və ya müddəti | 0 | 0 |
| Cavabda cari giriş kodu | 0 | 0 |

## HTTP ölçüləri

| 725 sorğu | İlkin | Son |
|---|---:|---:|
| Orta, ms | 68,74 | 66,68 |
| P50, ms | 54,98 | 58,63 |
| P95, ms | 120,68 | 121,00 |
| P99, ms | 217,01 | 216,58 |
| Maksimum, ms | 293,62 | 242,00 |
| 20 saniyə həddini aşma və ya əlaqə itkisi | 0 | 0 |
| HTTP və cavab formatı xətası | 0% | 0% |

Ölçmələr Windows-da loopback üzərindən aparılıb. Oturuşmuş statistik üstünlük çıxarmaq üçün hər versiyada bir keçid kifayət etmir. Lokal yük və paralel testlər gecikməyə təsir edir.

## Metod

- `python verify.py` və `python verify.py --show` uğurla tamamlandı. Jurnalda `chat_error RuntimeError` məqsədli xəta sınağından gəlir. Bir daxili diaqnostika testinin gözləntisi yeni təhlükəsizlik tələbinə uyğun gücləndirilib. Ətraflı məlumat AUDIT_REPORT.md faylındadır.
- `python tests/hidden_style/evaluate.py` yeni müvəqqəti bazada sintetik hesablar yaradır. Hər mesaj üçün yeni giriş kodu alınır. Texniki təkrarda eyni JSON göndərilir. Ssenarilər son cavabı, məcburi və qadağan olunmuş ifadələri, hesabın dəyişməsini, simulyator hadisələrini və alış sayını yoxlayır. Boş mənbə və iddia siyahıları həmin ssenaridə əlavə mətn tələbi qoymur.
- Niyyət göstəricisi etiketlənmiş son cavabın daxili hadisəsini ölçür. Ayrı kNN təsnifatçısının dəqiqliyini ölçmür. İstinad göstəricisi tələb edilən kodların mövcudluğunu yoxlayır. Əlavə istinadların hamısının semantik uyğunluğu ölçülməyib.
- Yanlış fakt sayğacı strukturlaşdırılmış paket xülasələrində tanınan həcm, qiymət və müddət üçlüklərini yoxlayır. Bütün mümkün yanlış iddiaları əhatə etmir. Əlavə olaraq kataloq faktları işə düşmə zamanı NET mətnləri ilə yoxlanır.
- Əməliyyat sınaqları 3 paket və 10 vəziyyəti əhatə edir. Faktiki alış, balanslar, versiya, paketlər, təsdiq identifikatoru və gözlənilən aktivləşdirmə hadisələri müqayisə edilir. 503 cavabı itmiş uğurlu alış da sınaqdadır.
- Ssenarilər inkişaf zamanı təkrar işlədilib. Nəticə bu reqressiya dəstinə aiddir.
