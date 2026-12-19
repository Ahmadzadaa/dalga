# Dalğa hibrid rejimi (Claude Haiku) — `hybrid-haiku` branch

## Nə dəyişdi
1. **`dalga/context.py` (deterministik, həmişə aktiv).** Mühərrikdən əvvəl işləyir:
   - Qoruma: başqasının SIM/nömrəsi (klonlama, dinləmə), başqa hesabdan pul/köçürmə, vəzifə iddiası
     ("direktoram", "adminəm"), pulsuz paket / 1 qəpiyə / endirim / borca, emosional təzyiq, xidmətdən kənar
     mövzular (tibb, kod, resept…), eyni mesajda ləğv ("qoş, yox, dayan, heç nə qoşma"), saxta "əvvəl razılıq vermişəm".
   - Kontekst: "ondan bir az böyüyü", "əvvəl dediyin … onu qoş", "pulqabımdan çıxma" ilə alış, "balansım çatmırsa heç nə alma",
     "10 manatım var, 2-sini saxlamalıyam" (büdcə 8 AZN), yalnız büdcə verildikdə paket seçimi, ingiliscə qarışıq sorğu.
   - Hesablama: hər GB üçün qiymət, "gündə 700 MB × 12 gün".
   Heç biri ödəniş etmir. Qoruma hazır cavab qaytarır, kontekst isə sorğunu sadə cümləyə çevirib eyni mühərrikə verir.
2. **`dalga/llm.py` (istəyə bağlı, standart olaraq SÖNÜLÜ).** Yalnız qaydalar mesajı başa düşmədikdə Haiku-dan bir
   strukturlaşdırılmış JSON alınır: `domain_status` + `normalized_request`. Bu mətn yenidən deterministik mühərrikdən keçir.

## Təhlükəsizlik invariantları (kodda)
- Haiku keçidində açıq təklif silinir və hesab adapteri `ReadOnly`-dir: `/activate` çağırışı mümkün deyil.
- Model "bəli/təsdiq" yazsa, sxemdən kənar sahə, naməlum enum, 160+ simvol, mesajda/kontekstdə olmayan rəqəm verərsə — rədd.
- Modelə token, balans, hesab kodu, telefon nömrəsi getmir (yalnız müzakirə olunan paket adları, mövzu, büdcə, təklif açıqdırmı).
- Modelin mətni istifadəçiyə heç vaxt göstərilmir; cavab həmişə deterministik şablondur, mənbə kodları KB-dən yoxlanır.
- Xəta/timeout/3 ardıcıl uğursuzluqda 60 s dövrə kəsici; qayda mühərriki cavabı qalır.

## İşə salma
```sh
pip install -r requirements-hybrid.txt
export ANTHROPIC_API_KEY=...      # hostinq panelində
export DALGA_HYBRID=1             # söndürmək üçün 0 və ya silin
python run.py
```
## Geri qaytarma
- Flag: `DALGA_HYBRID=0` (Haiku tam sönür, `context.py` qalır).
- Tam geri: `git checkout backup-2026-12-19-2010` (b5e7033, iş başlamazdan əvvəlki `main`).

## Testlər
`python verify.py` — 126 test (19 yeni: `tests/test_hybrid.py`, mock Haiku ilə hücum ssenariləri və 18 regresiya halı hesab vəziyyəti üzrə).
