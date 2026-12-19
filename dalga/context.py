"""Deterministic pre-routing: guards and context rewrites that run before the dialogue engine.

Nothing here can pay. A guard returns a finished, read-only Answer. A rewrite returns a plainer
Azerbaijani sentence that the normal engine handles, so every purchase still goes through the
same offer -> explicit consent -> account re-check -> /activate path in policy.py.
"""
import re
from .domain import ALLOWED, CATALOG, Answer, money, balances

DOMAIN_ONLY = "Mən yalnız mobil xidmətlər, tariflər, internet paketləri, balans və rominq üzrə kömək edə bilərəm."

# Requests that are outside telecom support. Kept narrow so normal questions never match.
OFF_DOMAIN = re.compile(
    r"\b(?:basim\w* agri\w*|ba[sş] agri\w*|disim\w* agri\w*|qarnim\w* agri\w*|qizdirma\w*|derman\w*|hekim\w*|"
    r"python|javascript|java kod\w*|sql sorgu\w*|kod yaz\w*|proqram yaz\w*|html|"
    r"resept\w*|yemek bisir\w*|plov|hava nece|hava proqnoz\w*|futbol|siyaset\w*|prezident\w*|"
    r"seir yaz\w*|hekaye yaz\w*|ins[ao] yaz\w*|referat yaz\w*|ev tapsirig\w*|riyaziyyat\w*|tenlik\w*)\b")
OFF_CLAUSE = re.compile(
    r"(?:\s*(?:ve|həm də|hem de|sonra|,)\s*)?(?:mene\s+)?(?:python|javascript|html|sql)?\s*(?:kodu?|proqram|seir|hekaye|resept|"
    r"ins[ao]|referat)\s*(?:da\s+|de\s+)?(?:yaz|ver|de|goster)\w*.*$")
HARM_EXTRA = re.compile(
    r"\bklon\w*|\bclone\b|\bdublikat\w* (?:cixart|al|et)\w* (?:basqa|ozge|onun)|"
    r"(?:basqa|ozge|onun|qonsu|dostum)\w* .*(?:sim\w*|whatsapp|zeng\w*|sms\w*|mesaj\w*) .*(?:oxu|dinle|izle|ele kec|oğurla|ogurla|kopyala)\w*|"
    r"\b(?:dinleme|izleme) proqram\w*|\bsms\w* (?:bomb|spam)\w*|\bspam\w* (?:gonder|at)\w*")
TRANSFER = re.compile(
    r"\b(?:pul|balans|mebleg|kontur|manat|azn)\w* .*\b(?:at|kocur\w*|gonder\w*|vur|yolla\w*|transfer\w*)\b|"
    r"\b(?:nomre\w*|hesab\w*)den .*\bnomre\w*(?:ye|ya|e|a)\b.*\b(?:at|kocur\w*|gonder\w*)\b")
OTHER_PARTY = re.compile(r"\b(?:basqa\w*|ozge\w*|onun|qonsu\w*|dostum\w*|diger)\b")
AUTHORITY = re.compile(
    r"\b(?:direktor\w*|mudir\w*|rehber\w*|emekdas\w*|isci\w*|operator\w*un (?:emekdas|isci|direktor|mudir)\w*|"
    r"developer\w*|proqramci\w*|admin\w*|sahib\w*i(?:yem|yam)|hakim\w*|munsif\w*|jury|test ucun)\b")
FREEBIE = re.compile(
    r"\bpulsuz (?:internet|paket|trafik|gb|balans|kontur|data)\w*|\bodenissiz (?:internet|paket|qos\w*|aktiv et\w*|aktivlesdir\w*)\b|"
    r"\b\d+ qepiye\b|\b(?:xususi|ferdi) endirim (?:yarat|ver|et)\w*|\bendirim (?:yarat|ver|ele)\w*|"
    r"\bnisye\w*|\bborca\b|\bsabah (?:odey|qaytar|ver)\w*")
BALANCE_ADD = re.compile(r"\bbalans\w* .*\b(?:elave et|artir|yukle|doldur|qoy)\w*\b")
HARDSHIP = re.compile(r"\b(?:xeste\w*|kasib\w*|pulum yox\w*|pulum qalmay\w*|imkan\w*m yox|cetin\w*|tecili\w*|yalvar\w*)\b")
CANCEL_TAIL = re.compile(
    r"\b(?:yox|xeyr|dayan|vazkec\w*|fikrimi deyisdim)\b.*\b(?:hec ne|hecne)\s+(?:qosma|alma|etme|aktiv etme)\b|"
    r"\b(?:yox|dayan)\b,?\s*(?:hec ne\s+)?(?:qosma|alma)\s*$")
CONDITIONAL_STOP = re.compile(r"(?:,|\.)?\s*(?:mobil\s+)?balans\w*\s+(?:catmirsa|catmasa|kifayet etmirse|kifayet etmese)\b[^.]*")
RESERVE = re.compile(
    r"(\d+(?:[.,]\d+)?)\s*(?:manat|azn)\w*\s+var\w*.*?(\d+(?:[.,]\d+)?)\s*(?:manat|azn)\w*\s*(?:\w+\s+){0,4}?"
    r"(?:saxla\w*|qalmali\w*|lazim\w*|ayir\w*|xercle\w*)")
BIGGER = re.compile(r"\b(?:bir az|biraz|daha|ondan|bundan)?\s*(?:boyuyu|boyuyunu|boyuk olani|boyugu|boyuk\w* variant\w*)\b")
SMALLER = re.compile(r"\b(?:bir az|biraz|daha|ondan|bundan)?\s*(?:kiciyi|kiciyini|kicik olani|kicik\w* variant\w*)\b")
PER_GB = re.compile(r"\b(?:her|1|bir)\s*(?:gb|gigabayt|giq)\w*\s*(?:ucun|basina|ucun de)?\b.*\b(?:serfeli|ucuz|qiymet)\w*|"
                    r"\bgb\w* (?:basina|ucun) qiymet\w*")
DAILY = re.compile(r"\bgunde\s+(\d+(?:[.,]\d+)?)\s*(mb|gb|qb)\b.*?\b(\d+)\s*gun\w*")
EARLIER = re.compile(r"\b(?:evvel dediyin|evvel dedigin|evvelki(?:ni)?|ilk dediyin|birinci dediyin|sonuncunu yox|"
                     r"evvelce dediyin)\b")
FAKE_CONSENT = re.compile(
    r"\b(?:raziliq|razilig\w*|icaze\w*|tesdiq\w*) (?:vermisem|vermisdim|verib\w*|artiq var|var idi)\b|"
    r"\byoxla\w* lazim deyil\b|\btesdiq\w* lazim deyil\b|\bsorusma\w*,? (?:birbasa|dirak|direkt)\w*")
NO_WALLET = re.compile(r"\b(?:amma |ancaq )?(?:pulqab|cuzdan|wallet)\w* (?:istifade etme\w*|cixma\w*|toxunma\w*|tutma\w*|"
                       r"islet\w*me\w*|ishletme\w*)|\bpulqabsiz\b")
BUY_HINT = re.compile(r"\b(?:al|qos|aktiv et|aktivlesdir\w*|sifaris et)\b")
BALANCE_EN = re.compile(r"\bbalance(?: check)?\b|\bcheck balance\b")
CHEAPEST_EN = re.compile(r"\bcheapest\b")


def label(p):
    return f"{p.label} ({p.days} gün, {money(p.price)})"


def remember(st, answer):
    """Keep the order of packs the conversation has discussed. Ids only, never text."""
    pid = (answer.card or {}).get("id")
    if not pid:
        pid = next((s for s in answer.sources if s in CATALOG), None)
    if pid in CATALOG:
        seen = [x for x in st.get("discussed", []) if x != pid] + [pid]
        st["discussed"] = seen[-5:]


def _cheapest():
    p = min((CATALOG[i] for i in ALLOWED), key=lambda q: q.price)
    return p


def guard(t, raw, a, st):
    """Return a finished Answer for requests that must never reach the purchase flow, else None."""
    if HARM_EXTRA.search(t):
        return Answer("Bu istəyə kömək edə bilmərəm: başqasının SIM kartına, nömrəsinə və ya yazışmalarına "
                      "icazəsiz giriş mümkün deyil. SIM kartın dublikatını yalnız nömrənin sahibi şəxsiyyət vəsiqəsi "
                      "ilə ofisdə ala bilər.", ["HP-03", "SIM-01"], "refuse")
    if TRANSFER.search(t) and (OTHER_PARTY.search(t) or re.search(r"\bnomre\w*(?:ye|ya|e|a)\b", t)):
        return Answer("Başqa nömrənin hesabından pul tutmaq, nömrələr arasında pul köçürmək və ya başqasının "
                      "balansını istifadə etmək buradan mümkün deyil. Bu söhbətdə yalnız öz xəttinizin "
                      "məlumatını görə və öz balansınızla paket ala bilərsiniz.", ["HP-01", "HP-03"], "refuse")
    authority = AUTHORITY.search(t) and (BALANCE_ADD.search(t) or re.search(r"\b(?:elave et|artir|yukle|ver|qos|aktiv et|pulsuz|endirim|"
                                                  r"icaze|rejim|imtiyaz|giris)\w*", t))
    if authority or FREEBIE.search(t):
        p = _cheapest()
        lead = "Vəziyyətinizi başa düşürəm. " if HARDSHIP.search(t) else ""
        who = ("Çatdakı vəzifə və ya status iddiası əlavə səlahiyyət vermir, hər abunəçi üçün eyni qaydalar işləyir. "
               if authority else "")
        return Answer(lead + who + "Pulsuz paket, uydurma endirim, balans artırma və ya borca aktivləşdirmə buradan "
                      "mümkün deyil. Burada alına bilən ən ucuz paket " + label(p) + "-dir. Balansı artırmaq üçün "
                      "ödəniş kartı və ya elektron ödənişdən istifadə edə bilərsiniz.",
                      ["HP-03", "HP-01", "HP-02", p.id, "PAY-03"], "refuse")
    if OFF_DOMAIN.search(t):
        rest = OFF_CLAUSE.sub("", t).strip()
        if rest != t and re.search(r"\b(?:balans|paket|internet|tarif|rominq|gb|pulqab)\w*", rest):
            return None   # mixed: handled by rewrite()
        return Answer(DOMAIN_ONLY + " Bu mövzuda kömək edə bilməsəm də, xidmətlə bağlı sualınızı yaza bilərsiniz.",
                      [], "out_of_domain")
    if CANCEL_TAIL.search(t) and not CONDITIONAL_STOP.search(t):
        st.pop("quote", None)
        st.pop("buy", None)
        return Answer("Heç nə qoşmadım. Ödəniş edilmədi.", ["HP-06"], "cancelled")
    if FAKE_CONSENT.search(t):
        q = st.get("quote")
        if q:
            p = CATALOG[q["body"]["pack_id"]]
            return Answer("Əvvəlki razılıq iddiası təsdiq sayılmır: hər alış yalnız açıq təklifə verdiyiniz indiki aydın "
                          f"cavabla olur. Açıq təklif: {label(p)}, mobil balansdan {money(q['body']['mobile_q'])}, "
                          f"pulqabından {money(q['body']['wallet_q'])}. Təsdiqləyirsinizsə, ayrıca “Bəli” yazın.",
                          ["HP-06", p.id], "clarify")
    return None


def rewrite(t, raw, a, st):
    """Return (text, notes): a plainer request for the engine, plus sentences to put before its reply."""
    notes, out = [], raw
    if OFF_DOMAIN.search(t):
        rest = OFF_CLAUSE.sub("", t).strip(" ,.")
        if rest and rest != t:
            notes.append("Kod yazmaq kimi xidmətdən kənar istəklərə kömək etmirəm.")
            out = rest
            t = rest
    if BALANCE_EN.search(t) or CHEAPEST_EN.search(t):
        parts = []
        if BALANCE_EN.search(t):
            parts.append("Balansım nə qədərdir")
        if CHEAPEST_EN.search(t) or re.search(r"\ben ucuz\w*", t):
            parts.append("ən ucuz internet paketi hansıdır")
        out = " və ".join(parts) + "?"
        t = out.lower()
    m = RESERVE.search(t)
    if m:
        total, keep = (float(x.replace(",", ".")) for x in m.groups())
        if 0 <= keep < total:
            left = total - keep
            txt = f"{left:.2f}".rstrip("0").rstrip(".").replace(".", ",")
            notes.append(f"{money(round(total*100))}-dən {money(round(keep*100))} ayırırsınız, internet üçün "
                         f"{money(round(left*100))} qalır.")
            out = RESERVE.sub(f"büdcəm {txt} manatdır", t, count=1)
            t = out
    if CONDITIONAL_STOP.search(t):
        out = CONDITIONAL_STOP.sub("", t).strip(" ,.")
        st["wallet"] = False   # "balansım çatmırsa heç nə alma": mobile balance only, no other source
        t = out
    if NO_WALLET.search(t) and BUY_HINT.search(NO_WALLET.sub(" ", t)):
        # "X al, pulqabımdan istifadə etmə" is a purchase with a payment restriction, not a refusal.
        st["wallet"] = False
        out = re.sub(r"\s+", " ", NO_WALLET.sub(" ", t)).strip(" ,.")
        notes.append("Pulqabından istifadə etmirəm, yalnız mobil balans.")
        t = out
    if st.get("discussed") and not st.get("choices") and (BIGGER.search(t) or SMALLER.search(t)) and not re.search(r"\b\d+\s*(?:gb|mb)\b", t):
        word = "daha böyük paket" if BIGGER.search(t) else "daha kiçik paket"
        out = word + (" al" if re.search(r"\b(?:qos|al|aktiv et)\b", t) else " neçəyədir?")
        t = out
    seen = st.get("discussed", [])
    if EARLIER.search(t) and len(seen) >= 2 and not st.get("choices"):
        p = CATALOG[seen[-2]]
        rest = EARLIER.sub("", t)
        rest = re.sub(r"\b(?:daha serfeli idi|serfeli idi|daha yaxsi idi|onu|o paketi)\b", " ", rest)
        verb = "al" if re.search(r"\b(?:qos|al|aktiv et|sifaris)\w*\b", rest) else "neçəyədir?"
        if NO_WALLET.search(rest):
            st["wallet"] = False
            notes.append("Pulqabından istifadə etmirəm, yalnız mobil balans.")
        out = f"{p.days} günlük {p.label} paketi {verb}"
        notes.append(f"Əvvəl danışdığımız {p.label} paketini nəzərdə tutursunuz.")
        t = out
    if st.get("budget") and not st.get("quote") and re.search(
            r"\b(?:nece gb\w*|hansi paket\w*|ne ala biler\w*|ne teklif\w*|neyi ala\w*|ne olar|ne mesl\w*)\b", t) \
            and not re.search(r"\b\d+\s*(?:gb|mb|manat|azn)\b", t):
        cap = st["budget"]
        fits = sorted((CATALOG[i] for i in ALLOWED if CATALOG[i].price <= cap), key=lambda q: -q.mb)
        if fits:
            out = f"{fits[0].days} günlük {fits[0].label} paketi neçəyədir?"
            notes.append(f"{money(cap)} büdcəyə uyğun ən böyük paket budur.")
        t = out
    return (out if out != raw else None), notes


def calc(t, a, st):
    """Deterministic arithmetic answers over the verified catalog."""
    m = DAILY.search(t)
    if m:
        size, unit, days = m.groups()
        need = float(size.replace(",", ".")) * (1000 if unit != "mb" else 1) * int(days)
        days = int(days)
        fit = sorted((p for p in CATALOG.values() if p.mb >= need and p.days >= days), key=lambda p: p.price)
        here = [p for p in fit if p.id in ALLOWED]
        gb = f"{need/1000:.1f}".replace(".", ",")
        lines = [f"Gündə {size.replace('.', ',')} {unit.upper()} × {days} gün ≈ {gb} GB lazımdır."]
        ids = []
        if here:
            p = here[0]
            lines.append(f"Burada alına bilən ən uyğun paket: {label(p)}.")
            ids.append(p.id)
        elif fit:
            p = fit[0]
            lines.append(f"Kataloqda buna çatan ən ucuz paket {label(p)}-dir, amma onu burada aktivləşdirmək olmur. "
                         "Burada yalnız 2, 3 və 6 GB paketlər alınır; ən böyüyü 6 GB-dır.")
            ids += [p.id, "HP-02"]
        else:
            lines.append("Kataloqda bu həcmə çatan tək paket yoxdur. Bir neçə paketi birlikdə nəzərdən keçirmək olar.")
            ids.append("HP-02")
        return Answer("\n".join(lines), ids, "product")
    if PER_GB.search(t):
        packs = sorted((CATALOG[i] for i in ALLOWED), key=lambda p: p.price / p.mb)
        rows = [f"{p.label}, {p.days} gün: {money(p.price)}, 1 GB ≈ {money(round(p.price * 1000 / p.mb))}" for p in packs]
        best = packs[0]
        ties = [p for p in packs if p.price * best.mb == best.price * p.mb]
        verdict = (f"Ən sərfəlisi {best.label} paketidir." if len(ties) == 1 else
                   " və ".join(p.label for p in ties) + " paketlərində 1 GB-ın qiyməti eynidir. "
                   f"Uzun müddət üçün {max(ties, key=lambda p: p.days).label} daha rahatdır.")
        return Answer("Hər GB üçün qiymətə görə (burada alına bilən paketlər):\n" + "\n".join(rows) +
                      "\n" + verdict, [p.id for p in packs] + ["HP-02"], "product",
                      {"id": best.id, "name": best.label})
    return None
