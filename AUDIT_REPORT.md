# DALĞA audit qeydləri

## Əhatə

İlkin Git versiyası `1790720`. Mənbələr `kit/API.md`, `kit/submission/`, hesab xidməti, açıq ssenarilər, 95 əsas, 58 əlavə və 8 siyasət bölməsidir. Reponun bu versiyasında ayrıca PDF yoxdur. JSONL-dəki PDF istinadları müstəqil sənəd kimi yoxlanmayıb. Özəl qiymətləndirmə məlumatı axtarılmayıb.

## Maliyyə riskləri

| Müşahidə | Nəticə | Yoxlama |
|---|---|---|
| Məbləğlərin təklifdəki istənilən ədədə uyğunluğu kifayət edirdi | 6+6 və tərs bölgü keçirdi | consent, test_terms |
| “Aktiv”, “Sadəcə” müstəqil əmr sayılırdı | Təsadüfi alış | test_terms |
| PIN silindikdən sonra qalan “Bəli” emal edilirdi | Həssas mesaj alış yaradırdı | privacy, test_sensitive_approval |
| Diaqnostikadan sonra köhnə təklifə “Bəli” çatırdı | Başqa suala cavab ödənişə çevrilirdi | context, test_quote_followups |
| Pulqabı limiti sonrakı icazə ilə silinirdi | Xərc həddi itirdi | test_wallet_scope |
| Qəbzin qiyməti yoxdursa kataloq qiyməti göstərilirdi | Təsdiqlənməyən ödəniş iddiası | test_incomplete_receipt_cannot_prove_payment |

İlkin 89 test və 18 açıq texniki yoxlama keçsə də, müstəqil sınaqların 62-də gözlənilməyən alış oldu. Hamısı lokal simulyatorda baş verib. Reponun öz `test_f1_diagnosis_keeps_open_offer` testi yeni tələblə ziddiyyət təşkil edirdi. Köhnə sınaq diaqnostikadan sonrakı “Bəli” ilə alış tələb edirdi. Yenilənmiş sınaq həmin nöqtədə sıfır alış və ayrıca maliyyə əmri ilə bir alış tələb edir. Təşkilatçının sınaqları dəyişdirilməyib.

## Qalan məhdudiyyətlər

- Razılıq qrammatikası şübhəli ifadələri rədd edir. Müştəri bəzən əmri yenidən yazmalı ola bilər. Sərbəst nitq, mürəkkəb şərtlər, istehza və dialektlər tam əhatə olunmur.
- 300 saniyəlik təklif müddəti və 24 saatlıq sessiya saxlanması tətbiqin əvvəlki daxili seçimləridir. API ayrıca saniyə həddi göstərmir.
- Bir proses daxilində sessiya kilidləri və SQLite WAL istifadə edilir. Bir neçə müstəqil server arasında kilid paylaşılmır. Qeyri-müəyyən əməliyyatdan sonra alış bloklanır, operator yoxlaması lazım ola bilər.
- HTTP vaxtları lokal mühit üçündür. Təşkilatçının uzaq xidməti, real trafik və özəl qiymətləndirmə yoxlanmayıb.
- Mənbə yoxlaması kataloq faktlarını, məlum istinadları və ssenaridə tələb edilən iddiaları əhatə edir. Bütün sərbəst mətnlərin semantik doğruluğuna zəmanət vermir.
