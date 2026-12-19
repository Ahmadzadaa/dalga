"""Read-only recurring-charge explanation from the optional service catalog."""
from .domain import Answer, amount, money, norm

# price in qəpik, service label, single-service cancellation SMS destination and body, evidence
DAILY = [
    (9,"Rusça Danış","7048","STOP RUS","VAS-12"),
    (15,"Səs dəyişmə","5775","Stop ses","VAS-06"),
    (15,"ZuniGames","7557","Stop","VAS-07"),
    (20,"Tapmaca","4404","Stop Tapmaca","VAS-06"),
    (20,"SMS Balans","8008","Stop","VAS-08"),
    (21,"Tap Qazan","9009","Stop","VAS-07"),
    (21,"Foto Priz","2300","Stopf","VAS-07"),
    (25,"Hesablama","3000","stop","VAS-03"),
    (25,"Krossvord","7117","stop krossvord","VAS-03"),
    (25,"Yandex Plus","5055","Stop gun","YAN-02 YAN-06"),
    (27,"Söz oyunu","9606","STOP","VAS-14"),
    (30,"Oxuman","2404","stop oxuman","VAS-06"),
    (35,"İnanırsan İnanmırsan","6000","stop oyun","VAS-03"),
    (35,"Balans Oyunu","4000","stop mentiq","VAS-04"),
    (40,"az.trainbrain.online","4051","STOP","VAS-10"),
    (40,"LikemeChat","4050","STOP","VAS-10"),
    (40,"Kinon","6606","Stop Kinon","KIN-01 KIN-04"),
    (45,"videoaz.online","4053","STOP","VAS-10"),
    (45,"musicaz.online","4052","STOP","VAS-10"),
    (61,"MobiClub","9858","STOP","VAS-13"),
    (100,"Kinon Plus","6606","Stop Kinon Plus","KIN-01 KIN-04"),
]
MONTHLY = [
    (118,"Brandsbox","2222","STOP","VAS-15"),
    (399,"Yandex Plus","5055","Stop Ay+","YAN-02 YAN-06"),
    (599,"Kinon","6606","Stop Kinon","KIN-01 KIN-04"),
    (1590,"Kinon Plus","6606","Stop Kinon Plus","KIN-01 KIN-04")
]


def explain(t):
    q = amount(t)
    if not q:
        return Answer("Hər dəfə nə qədər tutulur? Məbləği və tezliyi yazın, məsələn, gündə 35 qəpik.")
    if not any(w in t for w in ("ayliq","her ay","ayda","gunluk","her gun","gunde","gundelik")):
        return Answer("Bu məbləğ gündəlik, yoxsa aylıq tutulur? Məbləği də təkrar qeyd edin.")
    daily = not any(w in t for w in ("ayliq","her ay","ayda"))
    when = "gündə" if daily else "ayda"
    hits = [r for r in (DAILY if daily else MONTHLY) if r[0]==q]
    named = [r for r in hits if norm(r[1]) in t or r[2] in t.split()]
    hits = named or hits
    span = "30 gün" if daily else "12 ay"
    total = q * (30 if daily else 12)
    intro = (f"Eyni məbləğ {when} bir dəfə tutulsa, {span} ərzində xərciniz "
             f"{money(total)} olar.")
    ids, lines = [], []
    if hits:
        intro += "\nMəbləğə uyğun mümkün abunəliklər"
        for _, name, phone, sms, keys in hits:
            ids.extend(keys.split())
            lines.append(f"• {name} — ləğv üçün {phone} nömrəsinə “{sms}”")
        lines.append("Hesabda bu xidmətlərin aktiv olduğunu görə bilmirəm. SMS-dəki xidmət adını "
                     "yoxlamadan ləğv əmri göndərməyin. Heç nə ləğv edilməyib.")
    else:
        lines.append("Xərc cədvəlimdə uyğun abunəlik tapmadım.")
    lines.append(f"Əmin deyilsinizsə, onlayn dəstəkdə “Operator” yazın. "
                 f"“Balansımdan {when} {money(q)} tutulur. Xidmətin adını dəqiqləşdirə bilərsiniz?”")
    return Answer("\n".join([intro,*lines]), ids+["SUP-01","HP-01"], "charges",
                  {"span":span,"total":total,"matches":len(hits)})
