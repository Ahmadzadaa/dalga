# Nələr dəyişdi

## Təsdiq və əməliyyat

`policy.py` açıq razılıq və ya tam əmri axtarır. Mətnin qalan hissəsi də yoxlanır. 6+3 formasında ilk rəqəm mobil balans, ikinci pulqabıdır. Adı çəkilən məbləğ uyğun balansla, ayrıca qiymət paketin qiyməti ilə müqayisə edilir. Təkrar və ziddiyyətli məbləğlər qəbul edilmir. Hesab, paketlər, xətt, versiya, qiymət, məbləğlər və məhdudiyyətlər göndərişdən qabaq yoxlanır.

`dialogue.py` son sualın məqsədini və əməliyyatın mərhələsini saxlayır. Diaqnostika və məlumat sualından sonra tək “Bəli” kifayət etmir. Həssas məlumat olan cavab alışı təsdiqləmir. Aktivləşdirmə öncəsi saxlanan qeyddə təsdiq sorğusunun identifikatoru var. Qəbz, hesab sahibi, paket ardıcıllığı, yenilənmə, tarif və hər iki qalıq yoxlanır. Şübhəli cavab avtomatik təkrar ödəniş yaratmır.

## Paket seçimi

`requirements.py` müddət, həcm, qiymət, pulqabı həddi və əvvəlki seçimləri emal edir. Pul qəpiklə saxlanır. “Ən sərfəli” üçün qiymət/həcm nisbəti dəqiq kəsrlə müqayisə edilir. Bərabərlikdə daha çox internet seçilir. “Ən ucuz” ümumi qiyməti, “ən çox GB” isə həcmi əsas götürür. Alış tövsiyələri HP-02 üzrə üç paketlə məhdudlaşır. Digər məhsullar barədə məlumat soruşmaq mümkündür.

`language.py` təkrarlanan hərfləri, bəzi şifahi vahidləri, danışıq ifadələrini və qarışıq dilli sorğuları normallaşdırır. Ödəniş qrammatikası ilkin mətni ayrıca yoxlayır.

## Mənbələr və model

Kataloq yüklənəndə həcm, müddət, qiymət və yenilənmə NET bölmələri ilə tutuşdurulur. Natamam qəbzdən ödəniş məbləği çıxarılmır. Mövcud BM25 və simvol n-qram axtarışı saxlanılıb. İlkin bilik və rouminq sınaqlarında 54/54 uğur olduğu üçün yeni axtarış infrastrukturu əlavə edilməyib.

Xarici modelin istifadəsinə ayrıca icazə və bu tətbiqdə ölçülmüş üstünlük müəyyən edilmədi. Anthropic adapteri, əlavə açar və ya uzaq model çağırışı əlavə edilməyib. Lokal kNN və qaydalar işləyir.

## Təkrar yoxlama

Layihənin kökündə `python verify.py`, `python verify.py --show` və `python tests/hidden_style/evaluate.py` işlədin. Son əmr müvəqqəti qovluqda lokal simulyator və 409 ssenari yaradır. Uğursuz ssenari olarsa sıfırdan fərqli çıxış kodu qaytarır.
