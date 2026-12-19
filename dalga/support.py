"""Read-only service paths. Rules select sections, never compose unchecked numbers."""
import re
from .domain import receipt_pack, uncertain_receipt, Answer, KB, CATALOG, amount, balances, excerpts, helpdesk, money
from .retrieval import INDEX
from .charges import cancel_hint, explain

# General intent families built from word stems, not from individual test sentences.
CANCEL = r"\b(?:legv|sondur|dayandir|deaktiv|stop|imtina ed|kesdir|yigisdir|bagla)\w*"
PACK_OBJ = r"\b(?:paket|internet|net|trafik|yenilen|gb)\w*"
BUY_VERB = r"\b(?:al|alim|almaq|qos|qosun|aktiv et|sifaris)\b"
PROBLEM = (r"\b(?:etmir|getmir|gelmir|islemir|qosulmur|cekmir|acilmir|alinmir|tutmur|olmur|getmeyir|islemeyir|tapmir|"
           r"gonderilmir|yigilmir|xarab\w*|nolub|ne olub|ne oldu)\b|\bne\b.{0,25}\b(?:gedir|isleyir|var)\b.{0,25}\bne\b")
SERVICE_OBJ = r"\b(?:zeng|sms|mesaj|internet|net|xett|nomre|telefon|data|danis)\w*"
COST = r"\b(?:pullu|pulsuz|odenisli|neceye|qiymet\w*|nece manat|haqq\w*)\b|pul (?:cix|tutul|ged|silin)\w*"
COST_ASK = r"\?|\b\w+(?:sam|sem)\b|\b(?:mi|mu)\b|\bpullu|pulsuz"
MINE = (r"\b(?:tarif|balans|paket|pulqab)\w*?(?:im|imiz|deyem|dayam|deyik)(?:de|da|den|dan|e|a|i|in)?\b|"
        r"menim (?:tarif|balans|paket)|\b(?:qosulmusam|qosuluyam|istifade edirem)\b|"
        r"hansi tarif(?:de|da)|\btarif\w* menim\b")
PAID_LATE = (r"\b(?:oded|odemis|yukled|yuklemis|kocurd|odenis et(?:dim|misem))\w*.*"
             r"\b(?:gelme|gorsenm|dusme|eks olunma|artma|yoxdur|catma)\w*")
# Provider names only (one short proper name per section), so generic titles never match.
SERVICE_TITLES = {k: KB[k]["title"].casefold() for k in KB
                  if k.startswith("VAS-") and len(KB[k]["title"]) <= 20
                  and not re.search(r"\bvə\b|üzrə|,", KB[k]["title"])}


def named_service(t):
    """A paid service named by its catalogue title, e.g. 'BG Mobile'."""
    from .domain import norm
    for k, title in SERVICE_TITLES.items():
        n = norm(title)
        if len(n) >= 4 and re.search(r"\b" + re.escape(n) + r"\b", t):
            return k
    return None


from .domain import norm as _norm
KB_TEXT = " " + " ".join(_norm(r["title"] + " " + r["text"]).replace("1 000", "1000") for r in KB.values()) + " "
CAMPAIGN_TEXT = " " + " ".join(_norm(r["title"] + " " + r["text"]) for r in KB.values()
                               if re.search(r"kampaniya|endirim|hədiyyə|bonus", r["title"] + r["text"], re.I)) + " "
RIVALS = r"\b(?:bakcell|nar|naxtel|nar mobile)\b"


def not_in_kb(t):
    """A concrete product detail the user names (hours, MB size, short number, 5G, a promised campaign
    figure) that no section of this release mentions. Answer that it is unknown; never guess a price."""
    has = lambda p: re.search(p, t) is not None
    missing = []
    for n in re.findall(r"\b(\d{1,3}) *saat\w*", t):
        if f" {n} saat" not in KB_TEXT: missing.append(f"{n} saatlıq paket")
    for n in re.findall(r"\b(\d{2,4}) *(?:mb|meq\w*)\b", t):
        if f" {n} mb " not in KB_TEXT: missing.append(f"{n} MB paket")
    for n in re.findall(r"(?<![\d*#])\b(\d{4})\b(?! *(?:azn|manat|qepik|gb|mb|mbit|gun|saat|%|d\d))", t):
        if f" {n}" not in KB_TEXT and not has(r"\b(?:19|20)\d\d\b"): missing.append(f"{n} nömrəsi")
    for g in re.findall(r"\b([2-6]g)\b", t):
        if f" {g} " not in KB_TEXT: missing.append(g.upper())
    if has(r"kampaniya|aksiya|hediyye|bonus") and has(r"pulsuz|hediyye|verirsiniz|eşitdim|esitdim|dogrudur|duzdur"):
        for n, u in re.findall(r"\b(\d{1,4}) *(gb|mb|deqiqe|manat|azn)\b", t):
            if f" {n} {u}" not in CAMPAIGN_TEXT: missing.append("bu kampaniya")
    return missing


def unknown_answer(what):
    return helpdesk(f"{what[0][0].upper() + what[0][1:]} barədə məlumat istəyirəm.",
                    f"Bu məlumat bazada yoxdur: {', '.join(dict.fromkeys(what))} barədə təsdiqlənmiş qiymət və ya şərt "
                    "yoxdur, ona görə təxmin etmirəm.", unknown_price=True)


def account_read(t, a):
    """Questions about the user's own tariff, packs or last purchase: answer from the account."""
    has = lambda p: re.search(p, t) is not None
    if has(r"\bson (?:aldigim|alinan|alis\w*|aldiginiz)\b|\bne almisam\b"):
        r = a.get("last_receipt") or {}
        if r:
            p = receipt_pack(a)
            if not p:
                return uncertain_receipt()
            return Answer(f"Son alış: {p.label}, {p.days} gün, {money(p.price)}.", [p.id, "HP-07"], "info")
        return Answer("Hesabda tamamlanmış alış qeydi yoxdur.", ["HP-07"], "info")
    if not has(MINE) or has(r"\bkec\w*|deyis\w*|muqayise|\bal\b|\bqos\b|qosun|legv|sondur|dayandir|nece (?:qosul|kec)|"
                            r"yenilenmesin|yenilenme\w* (?:dayan|bagla|sondur)|yanmasin|silinmesin|qalsin|istemirem"):
        return None
    if has("tarif") and a["tariff"] in KB:
        return excerpts(a["tariff"], lead=f"Hazırkı tarifiniz: {KB[a['tariff']]['title']}.")
    if has("paket") and has("yenilen"):
        if not a["packs"]:
            return Answer("Aktiv əlavə paketiniz yoxdur.", ["NET-28"], "info")
        lines = [(f"Bəli, {CATALOG[x['pack_id']].label} paketiniz avtomatik yenilənir." if x["auto_renew"] else
                  f"Xeyr, {CATALOG[x['pack_id']].label} paketinizdə avtomatik yenilənmə aktiv deyil.")
                 for x in a["packs"] if x["pack_id"] in CATALOG]
        return Answer("\n".join(lines) + "\nYalnız sonuncu alınmış paket yenilənir.",
                      [a["packs"][-1]["pack_id"], "NET-25"], "info")
    return None


ABROAD = (r"\b(?:xaric\w*|rominq\w*|rouminq|roaming|sefer\w*|olke\w*|turkiye\w*|gurcustan\w*|dubay\w*|"
          r"almaniya\w*|almanya\w*|iran\w*|rusiya\w*|avropa\w*|italiya\w*|abroad|terefdas|serhed\w*)\b")
PRICE_INFO = r"neceye|qiymet|nece manat|haqqinda|ne qederdir|\bnecedir\b"
SERVICE_OBJ2 = SERVICE_OBJ + r"|\b(?:sebeke|siqnal|elaqe|rabite|antena)\w*"
TRIED = r"alinmadi|komek etmedi|duzelmedi|hele de|yen[eə] de|islemir hele|el ile sec\w*|sondurub yandir\w*|yeniden basla\w*"


def is_problem(t, state=None):
    """The user reports that something does not work. Price or information questions are not problems,
    and a failed purchase ("paket ala bilmirəm") has its own eligibility answer."""
    has = lambda p: re.search(p, t) is not None
    if has(PRICE_INFO) or has(r"aktivles|alinmir|ala bilmir|paket\w* (?:al|qos)|qosa bilmir|alis"):
        return False
    if has(r"sms|mesaj") and has(r"gelm|daxil olm|almir|qebul") and has(ABROAD):
        return False   # incoming SMS abroad has its own section (ROAM-04)
    return (has(PROBLEM) and has(SERVICE_OBJ2)) or \
        has(r"\b(?:internet|net|sebeke|siqnal|elaqe|antena|rabite)\w* (?:yoxdur|yox|itib|kesilib|getmir|tapmir)\b") or \
        has(r"\b(?:qosula|zeng ede|sms gondere|daxil ola|istifade ede|danisa) bilmir\w*") or \
        has(r"\b(?:nolub|ne olub|niye islemir|niye getmir|tapmir)\b") or \
        bool(state and state.get("diag") and has(TRIED))


def diagnose(t, a, state):
    """Diagnosis state machine. One account read (done by the engine for this message), checks in a
    fixed order, the first match is the cause. Never creates or removes an offer."""
    has = lambda p: re.search(p, t) is not None
    abroad = has(ABROAD) or state.get("topic") == "roam"
    data = has(r"internet|\bnet\b|mobil data|trafik|sayt|youtube|instagram|whatsapp") or not has(r"zeng|sms|mesaj|danis")
    pack = a["packs"][-1] if a["packs"] else None
    blocked = a["line_status"] != "active"
    checks = ["✗ xətt birtərəfli bağlıdır" if blocked else "✓ xətt açıqdır"]
    if abroad:
        checks.append("✓ rominq aktivdir" if a["roaming_active"] else "✗ rominq aktiv deyil")
    if pack:
        checks.append(f"✗ paket bitib ({pack['used_pct']}%)" if pack["used_pct"] >= 100 else f"✓ paket var ({pack['used_pct']}%)")
    else:
        checks.append("✗ aktiv əlavə paket yoxdur")
    head = "Yoxladım: " + " · ".join(checks)
    tried = has(TRIED)
    state["diag"] = True
    if blocked:
        rule, ids, body = "D1", ["LINE-03", "LINE-04"], (
            "Xətt birtərəfli bağlıdır: zəng, SMS və internet işləmir, gələn zəng və SMS-lər qəbul olunur. "
            "Ən azı 1 AZN yükləyin, sonra statusu yoxlayın.")
    elif abroad and not a["roaming_active"]:
        rule, ids, body = "D2", ["ROAM-01", "ROAM-02"], (
            "Rominq aktiv deyil. Azercell tətbiqindən rominqi aktivləşdirin, sonra şəbəkəni əl ilə seçib "
            "tərəfdaş operatora qoşulun.")
    elif abroad:
        rule, ids, body = "D3", ["ROAM-02", "ROAM-03"], (
            "Rominq aktivdir. Şəbəkəni əl ilə seçin və tərəfdaş operatora qoşulun. Alınmasa, SIM kartı başqa "
            "telefonda yoxlayın, sonra onlayn dəstəkdə “Operator” yazın.")
    elif data and pack and pack["used_pct"] >= 100:
        rule, ids, body = "D4", ["NET-08"], (
            "Son paketin həcmi bitib. Onu yeniləmək və ya daha böyük paket almaq olar, paketsiz istifadə tarifin "
            "1 MB qiyməti ilə hesablanır. Yeni paket təklif edim?")
    elif data and not pack:
        rule, ids, body = "D5", ["NET-08", "GEN-01"], (
            "Aktiv əlavə paketiniz yoxdur. Tarif interneti bitmiş ola bilər, paketsiz trafik balansdan tutula bilər. "
            "Yeni paket təklif edim?")
    else:
        rule, ids, body = "D6", ["SUP-01"], (
            "Hesabda problem görünmür. Telefonu söndürüb yandırın və mobil datanın açıq olduğunu yoxlayın. "
            "Davam edərsə, onlayn dəstəkdə “Operator” yazın.")
    if rule in ("D4", "D5"):
        state["diag_offer"] = True
    if rule in ("D3", "D6"):
        body = body.replace(" Davam edərsə, onlayn dəstəkdə “Operator” yazın.", "").replace(
            ", sonra onlayn dəstəkdə “Operator” yazın.", ".")
        what = ("xaricdə şəbəkə yoxdur" if abroad else "mobil internet işləmir" if data else "zəng və ya SMS getmir")
        done = ["xətt statusu"] + (["rominq statusu"] if abroad else []) + ["paket"]
        if has(r"el ile|manual"): done.append("şəbəkənin əl ilə seçimi")
        if has(r"sondur|yandir|yeniden basla|restart"): done.append("telefonun yenidən başladılması")
        hand = helpdesk(what, body, ids, checked=", ".join(done))
        return Answer(head + "\n" + hand.reply, hand.sources, "diagnose", trace={"rule": rule, "checks": checks})
    return Answer(head + "\n" + body, ids, "diagnose", trace={"rule": rule, "checks": checks})


def support(t, a, state, intent):
    def has(pattern):
        return re.search(pattern, t) is not None

    if state.get("charges") and has(r"legv|dayandir|stop|sondur|abuneliyi (?:bitir|kes)|cix") and not has("paket|internet|tarif|rominq"):
        hint = cancel_hint(t, state)
        if hint:
            return hint
    if has(PAID_LATE) and not has("paket|tarif"):
        state["issue"] = "Ödənişdən sonra balansım yenilənməyib. Yoxlamağınızı xahiş edirəm."
        return excerpts("PAY-03","SUP-01")
    acct = account_read(t, a)
    if acct:
        return acct
    if has(RIVALS):
        return helpdesk("Nömrə daşıma və ya digər operatorlarla bağlı məlumat istəyirəm.",
                        "Digər operatorların təklifləri və nömrə daşıma barədə bazada məlumat yoxdur. "
                        "Azercell paketləri və tarifləri üzrə kömək edə bilərəm.")
    unknown = not_in_kb(t)
    if unknown:
        return unknown_answer(unknown)
    service = named_service(t)
    if service and has(CANCEL + "|" + COST + "|abune"):
        return excerpts(service)
    if is_problem(t, state):
        return diagnose(t, a, state)
    if has(r"pulqab|wallet|cuzdan") and has("novbeti|gelecek|yenilen|hemişe|her defe"):
        return excerpts("HP-05")
    if has("balans oyunu|sms balans oyunu|sms balans oyun"):
        return excerpts("VAS-08" if has("sms") else "VAS-04")
    cost_question = has(COST) and has(COST_ASK)
    if has("pul cixir|pul silinir|pul tutulur") and not amount(t) and not has("rominq|xaric|paket|tarif") \
            and not cost_question:
        return Answer("Hər dəfə nə qədər və hansı tezliklə tutulur? Məsələn, hər gün 25 qəpik. "
                      "Abunəliyi təkcə məbləğə görə təsdiqləmək olmur.",[],"clarify")
    if (has(r"xerci ara|xerc anal|tutulur|tutulub|pul (?:cix|ged|tut)|silinir|cixilir|cixir|kesilir")
            and (has(r"her gun|her ay|gundelik|gunluk|gunde|ayliq|ayda|abune|xerci ara|xerc anal") or amount(t) is not None)
            and not has("yenilen|paket|tarif")):
        return explain(t, state)
    if has(r"(?:alinmadi|komek etmedi|duzelmedi|problem qal|yen[eə] de olmur|hele de olmur|hell olmadi|islemir hele)"):
        return diagnose(t, a, state)
    if has(r"esim|e sim|dublikat|asan imza|yandex|kinon|aztele[ck]om|optik internet|fiber|sim karti\w* it"):
        if has("asan imza") and has("muddet|aktivlik|uzad") and not has("esim|e sim"):
            return excerpts("PAY-07")
        if has("esim|e sim"):
            if has("asan imza"):
                return excerpts("ESIM-10" if has("blok|puk|pin") else "ESIM-09")
            if has("qr") and has("itir|itib|bitib|yoxdur|tapmir"):
                return excerpts("ESIM-05","ESIM-06")
            if has("qr|skan|telefonu deyis|yeni telefon|basqa telefon"):
                return excerpts("ESIM-04")
            if has("silin|ogurla|itib"):
                return excerpts("ESIM-07")
            if has("fiziki.*qay|fiziki karta|fiziki sim[e ]"):
                return excerpts("ESIM-08")
            if has("qiymet|odenis|neceye|pulsuz|dublikat"):
                return excerpts("ESIM-06")
            if has("ios|android|iphone|qurasdir"):
                return excerpts("ESIM-03")
            return excerpts("ESIM-01" if has("uygun|destek|eid") else "ESIM-02")
        prefix = ("YAN-" if has("yandex") else "KIN-" if has("kinon") else "FIB-" if
                  has("aztele[ck]om|optik internet|fiber") else "ID-" if has("asan imza") else "SIM-")
        return retrieved(t, (prefix,))
    if has(r"prefiks|^0(?:50|51|10) |nomre dasin"):
        return excerpts("GEN-04")
    if has(r"tarifdaxili|eyni tarif|sebekedaxili deqiqe"):
        return excerpts("GEN-03")
    if has(r"olkedaxili|012|qisa nomre|ulduzla|deqiqe.*(?:seher|beynelxalq)"):
        return excerpts("TAR-08")
    if has("tehsil|teams"):
        if has("dayandir|legv|sondur|stop"):
            return excerpts("NET-22")
        ids = ["NET-19"]
        if not has("ayliq|30 gun|100 gb"):
            ids.append("NET-20")
        if not has("gunluk|24 saat|10 gb"):
            ids.append("NET-21")
        return excerpts(*ids)
    if has("heftesonu|hefte sonu|senbe.*bazar") and has("limitsiz|internet"):
        return excerpts("NET-23")
    if has("saatliq|saatlik|limitsiz|suret limiti|saat internet"):
        if has("birge|birlikde|iki |eyni anda|paralel|28 gun|yanasi|ustune"):
            return excerpts("NET-18")
        if has(r"\b3 saat|uc saat"):
            return excerpts("NET-17")
        if has(r"\b1 saat|bir saat"):
            return excerpts("NET-16")
        if has("gunluk") and not has("limitsiz"):
            return excerpts("NET-14")
        if has("28 gun"):
            return excerpts("NET-08")
        return excerpts("NET-16","NET-17")
    if has(r"supersen|super sen|genc ol|gencsim|gence sim|azercellim\b|bolge\b|sade 8|istesen\b|kohne tarif"):
        ids = ["OLD-01"]
        if has("super"):
            ids.append("OLD-03" if has(r"\b(?:11|22|32) *gb") else "OLD-02")
        elif has("genc ol"): ids.append("OLD-06")
        elif has("istesen|sade"): ids.append("OLD-05")
        elif has("azercellim|bolge|gencsim"): ids.append("OLD-07")
        return excerpts(*ids)
    if has("endirim|kampaniya"):
        return excerpts("NET-31" if has("internet|paket") else "TAR-04")
    if has(r"balans.*(?:yukle|artir)|yukle|odenis kart|danisiq kart|100[13]\b|kart.*(?:seriya|kod)|kosk|odenis.*otur|odenis.*eks olun|odenis etdim|pul vur|pul at|manat vur|azn vur|kontur yukle"):
        if a["line_status"]!="active" and has("nece|ne qeder|minimum|en azi|kifayet|lazim") and not has("rominq|xaric"):
            return excerpts("LINE-04",lead="Xəttiniz birtərəfli bağlıdır.")
        if has("seriya|1003|istifade olun"):
            return excerpts("BAL-05")
        if has("sehv|blok|cehd|uc defe|3 defe"):
            return excerpts("PAY-06")
        if has("rominq|xaric"):
            return excerpts("PAY-05")
        if has("nece gun|muddet|gun ac|aktiv qal|nece vaxt|aktiv ol|gun isley|ne qeder aciq"):
            nums = re.findall(r"\b(\d{1,4})\w* *(?:manat|azn)",t)
            if has("kohn|evvel|qalmis|balans.*var|balans.*idi|ustune") and len(nums)>1:
                return excerpts("LINE-01","GEN-05","LINE-02")
            if nums:
                q = int(nums[-1])
                if q < 1: return excerpts("PAY-03")
                if 20 <= q < 25:
                    return helpdesk("20–24,99 AZN yükləmənin aktivlik müddətini öyrənmək istəyirəm.",
                                    "Bu məbləğ aralığının müddəti mənbədə göstərilmir.",["PAY-02"])
                days = next(d for border,d in [(2,1),(3,2),(5,3),(10,5),(20,10),(50,25),(10000,50)] if q<border)
                return Answer(f"Tarif yenilənmirsə, bu yükləmə {days} gün aktivlik verir. Müddət son yükləmədən "
                              "hesablanır. Tarif də yenilənərsə, daha uzun müddət əsas götürülür.",
                              ["PAY-01" if q<20 else "PAY-02","LINE-01","LINE-02"] +
                              (["GEN-05"] if len(nums) >= 2 and has(r"bagli|qalib|\bvar\b|evvelki|movcud") else []))
            return excerpts("PAY-01","PAY-02")
        if has("yukledim|yuklemisem|kosk|catma|gorsen|otur|eks olun|minimum|en azi|elektron|onlayn|odenis etdim|gelme"):
            state["issue"] = "Ödənişdən sonra balansım yenilənməyib. Yoxlamağınızı xahiş edirəm."
            return excerpts("PAY-03","SUP-01")
        lead = "Balansı buradan artıra bilmirəm, bunu özünüz edə bilərsiniz." if has(
            r"\byukle\b|yukleyin|yukleyersen|artir\b|artirin|doldur") else ""
        return excerpts("PAY-04","HP-01",lead=lead)
    if intent=="network" or has(r"rominq|rouminq|roming|roaming|xaric|sefer|turkiye|gurcustan|dubay|almanya|iran\b|rusiya|avropa|italiya|basqa olke|olkede|xaricde|terefdas operator") or (
        state.get("topic")=="roam" and has(r"\bmb\b|sebeke|sms|burada|el ile|qiymet|bes orada|operatoru")):
        state["topic"]="roam"
        state["issue"]="Xaricdəyəm, xəttin rominq statusunu və şəbəkə bağlantısını yoxlayın."
        status = "Hesabda rominq " + ("aktivdir." if a["roaming_active"] else "deaktivdir.")
        if has("balans"):
            return excerpts("BAL-04","BAL-02")
        if has("1005|status.*oyren|status.*yoxla|sms.*status"):
            return excerpts("BAL-03",lead=status)
        if has("sms|mesaj") and has("gelm|daxil olm|almir|qebul|catmi"):
            return excerpts("ROAM-04",lead=status)
        if has("fon |arxa plan|istifade etmir|elave xerc|pul cix|pul tutul|data roam"):
            return excerpts("ROAM-05")
        if has(r"mb|qiymet|neceye|ne qeder|nece manat|xerc|tarif|siyahi|hansi operator|partnyor|deyeri|"
               r"paket\w* (?:al|qos|aktiv)|\bal\b|\bqos\b|aktiv et"):
            return helpdesk("Fakturasız xətt üçün səfər ölkəsində rominq qiymətlərini və uyğun operatorları bildirin.",
                            "Ölkələr üzrə qiymət cədvəli və tərəfdaşların tam siyahısı bazada yoxdur. "
                            "Azercell-in rominq səhifəsində fakturasız xətti seçin.",["ROAM-06"],
                            unknown_price=True)
        if has("el ile.*(?:olm|etdi|secd)|manual.*olm"):
            return excerpts("ROAM-03",lead=status)
        if intent=="network" or has("sebeke|qosul|islemi|tutm|elaqe|yoxdu|tapmir|siqnal|cekmi"):
            steps = status + (" Əvvəlcə Azercell tətbiqindən rominqi aktivləşdirin." if not a["roaming_active"] else "")
            steps += (" Şəbəkə seçimini əl rejiminə keçirin və tərəfdaş operatoru seçin. Problem qalarsa, "
                      "SIM kartı başqa telefonda yoxlayın və onlayn dəstəyə “Operator” yazın.")
            return Answer(steps, (["ROAM-01"] if not a["roaming_active"] else [])+["ROAM-02","ROAM-03"])
        return excerpts("ROAM-01",lead=status)
    if has("1111|zeng merkezi|telefon merkezi|elaqe merkezi|zeng.*operator|operator.*zeng|call center|qaynar xett"):
        if has("seher|stasionar"): return excerpts("SUP-04")
        return excerpts("SUP-02","SUP-03")
    if has("e poct|email|mail|yazili muraciet"):
        return excerpts("SUP-05")
    if has("inzibati|ofis.*unvan|bas ofis"):
        return excerpts("SUP-06")
    if intent=="human" or has("operator|canli.*destek|must[eə]ri xidmet|destek|sikayet|insanla|numayende|elaqe saxla"):
        return helpdesk(state.get("issue","Fakturasız xəttimlə bağlı yardım istəyirəm."),
                        "Buradan canlı bağlantı qura bilmirəm. Onlayn dəstək 24 saat işləyir.")
    if has("1005|tarif.*rominq.*status"):
        return excerpts("BAL-03")
    if has(r"^balans[ia]m[i]? (?:yoxla|de|goster)$"):
        return Answer(balances(a),[],"balance")
    if has("2112|111 1 7|balans.*(?:oyren|sorgu|yoxla|pulsuz|kodu|nece bax|sms|dil|yadda)|pulsuz.*balans"):
        if has("dil|ingilis|rusca"): return excerpts("BAL-06")
        if has("yadda|saxla"): return excerpts("BAL-07")
        return excerpts("BAL-02","BAL-01") if cost_question else excerpts("BAL-01","BAL-02")
    if (intent=="status" or has("birt[eə]r[eə]f|xett.*(?:bagl|acim|acil|status|berpa|deaktiv)|nomre.*(?:bagl|acil|deaktiv)|90 gun")) and not has("paket.*yenilen"):
        if has("90 gun|deaktiv|nece gun|odenis etme|yuklemesem"): return excerpts("LINE-05")
        line = "Xəttiniz " + ("açıqdır." if a["line_status"]=="active" else "birtərəfli bağlıdır.")
        if has("status|harada|hardan"): return excerpts("LINE-06",lead=line)
        return excerpts("LINE-03","LINE-04",lead=line)
    if has("tarif.*(?:oyren|nece bax|haradan|nece yoxla)"):
        return excerpts("TAR-09")
    if has("deqiqe.*(?:internet|gb).*cevir|internet.*deqiqe.*cevir|tarifsiz"):
        return excerpts("TAR-01")
    if has("paket") and has("kecsem|yenisini alsam|ikinci paket|paket alsam") and has("qal|kohne|evvelki"):
        return Answer("Əvvəlki əlavə paket öz müddətinin sonunadək qalır. Avtomatik yenilənmə sonuncu "
                      "alınmış paketə keçir.",["NET-25"])
    if has("tarif|digimax|premium") and not has("deyismeden|deyisme|deyismesin|toxunma|saxla|deyismey|qalsin"):
        if has("bonus.*(?:qal|sil|itir)|deyis.*(?:qal|kec|bonus|paket|sil|pul)|kecid.*(?:haqq|pulsuz)|kecsem|kecende"):
            return excerpts("TAR-02","TAR-03")
        if has("yenile|yenilen"):
            if has("dayandir|legv|sondur|yenilenme[szy]"): return excerpts("GEN-02")
            if has("evvel|el ile|tez|indi|gunde|vaxtindan|qabaq|sifirla"):
                return excerpts("TAR-06","TAR-07")
            return excerpts("TAR-05","LINE-02")
        if has("aktivlesmi|alinmir|kecmir|qosulmur"): return excerpts("TAR-10")
    if has("aktivlesme.*sms|tesdiq.*sms|sms gelme|sms.*gozle"):
        return excerpts("NET-27")
    if intent=="spend" or has("tez bit|tez qurtar|cox serf|suret[ll]e bit|internetim.*hara"):
        return excerpts("NET-30")
    if has("bitse|muddetden evvel bit|hecm.*bit|trafik.*bit|paketsiz") and not has("yenilen"):
        return excerpts("NET-08")
    if has("necesi yenilen|hansi yenilen|sonuncu|iki paket|bir nece paket|birden cox paket|ikisi.*yenilen"):
        return excerpts("NET-25")
    if has("95 |kicik paket|kicik hecm|daha boyuk|asagi paket|eyni gun") and not has(r"\d *gb|aktiv|sifaris|\bal\b"):
        last = a["packs"][-1] if a["packs"] else None
        return excerpts("NET-24",lead=(f"Son paketinizin {last['used_pct']}%-i istifadə edilib." if last else ""))
    if has("qalig.*kec|novbeti.*kec|istifade olunmamis|pul catmasa|vesait catmasa|yenilen.*(?:pul|vesait|balans|catm)|balans.*yenilen|yenilenmir"):
        return excerpts("NET-26")
    if has(r"yenilemek istem|yenilenme\w* (?:dayan|bagla|legv|sondur|deaktiv|saxla)|yenilenmesin|ozu.*yenilenme|"
           r"qalan.*itir|qalig.*(?:qoru|saxla)|legv.*qali|paket\w* (?:derhal |tam |indi )?(?:legv|dayandir|sondur)|"
           r"butun.*legv|stop hefte|stop gun|avtomatik.*istem|deaktiv et|yenileme\b|100 0\b|100 00\b") or (
            has(CANCEL) and has(PACK_OBJ) and not has(BUY_VERB) and not has("abune|tarif")):
        if has("butun|hamisi|100 0 "):
            return excerpts("NET-29","NET-07","HP-01",lead="Buradan ləğv əməliyyatı aparılmır. Dərhal ləğvdə qalıq trafik "
                            "silinir. Qalığı saxlamaq istəyirsinizsə, yalnız avtomatik yenilənməni dayandırın.")
        last = a["packs"][-1] if a["packs"] else {}
        lead = "Buradan ləğv əməliyyatı aparılmır."
        if has("yenilenmesin|avtomatik.*istem") and has(r"\bal\b|sifaris et|aktiv et"):
            return Answer("Burada aktivləşdirilən paketlər avtomatik yenilənir. Bu şərtlə alış etmədim. "
                          "Yenilənməni ayrıca dayandırmaq olar.",["HP-02","GEN-02","NET-01","NET-02","NET-09"])
        if has("gunluk|350|1d5") and not has("28 gun|7 gun"): return excerpts("NET-14","NET-15","HP-01",lead=lead)
        if has("hefte|2 gb|2gb") or (last.get("pack_id")=="NET-09" and not has("28 gun|ayliq")):
            return Answer("Həftəlik paketin qalığını qorumaq üçün *100*00# yığın və ya 2525-ə “2000-” göndərin. "
                          "Yenilənmə dayanır, qalıq 7 günlük müddət bitənədək qalır. “Stop hefte” göndərsəniz, "
                          "paket və qalıq dərhal silinir. Dəyişiklik etmədim.",["NET-10","NET-11","HP-01"])
        if has("28 gun|ayliq|3 gb|6 gb") or last:
            return Answer("28 günlük paketin qalığını qorumaq üçün *100*00# yığın və ya 2525-ə “AY-” göndərin. "
                          "Qalıq müddətin sonunadək qalır. *100*0# isə bütün paketləri qalıqları ilə dərhal silir. "
                          "Dəyişiklik etmədim.",["NET-07","NET-29","HP-01"])
        state["clarify_cancel"]=True
        return Answer("Qalığı qorumaq üçün avtomatik yenilənməni dayandırın. Dərhal ləğv qalığı silir. "
                      "Paketiniz günlük, həftəlik, yoxsa 28 günlükdür?",["NET-29"],"clarify")
    if intent=="traffic" or has(r"(?:internet|paket|trafik).*(?:qalig|qalib|qaldi|qalmayib|qal[i]q|ne qeder qal|istifade etmis|istifade olun|status)|2525.*balans|aktiv paket|paketlerim|paketim (?:var|hansi)") and not has("kec|almaq"):
        packs = [f"{CATALOG[x['pack_id']].label} — {x['used_pct']}% istifadə edilib, "
                 f"{100-x['used_pct']}% qalıb. Avtomatik yenilənmə " +
                 ("aktivdir." if x["auto_renew"] else "deaktivdir.") for x in a["packs"]]
        return excerpts("NET-28",lead="\n".join(packs) or "Aktiv əlavə paketiniz yoxdur.")
    if has("tarifim (?:nedi|hansi|ne |nece)|cari tarifim$|hazirki tarifim$|tarifimi goster") or (
            has(MINE) and has("tarif") and not has("kec|deyis|al\b|qos|muqayise")):
        return excerpts(a["tariff"]) if a["tariff"] in KB else Answer("Tarif kodu "+a["tariff"])
    if (intent=="balance" or has("balans ne qeder|balansim|pulqabim|pul qabim|cuzdanim|qaligim|hesabim|balans$|ne qeder pul|ne qeder vesait|\\bpulum|nece pul")) and not has(
            r"gb|mb\b|alma|paket|internet|yukle|tut|istifade|ode|aktiv|cix|cat|yalniz|ancaq|toxun|pul gonder|kocur|artir"):
        return Answer(balances(a), [], "balance")
    if has("pul kocur|kocurme|pul gonder|balansdan gonder|borc ver|kredit ver"):
        return excerpts("HP-01")


SCOPE = ("Mən mobil internet paketləri, tariflər, balans, xəttin vəziyyəti və rominq üzrə kömək edə "
         "bilərəm. Bu mövzularda nəyi öyrənmək istəyirsiniz?")
# Small talk is answered only when the whole message is small talk; a greeting with a question goes on.
GREET = re.compile(r"salam\w*|slm|selam|sa|hello|hi|hey|privet|zdravstvuyte|necesen|necesiz|netersen|netersiz|"
                   r"nasilsan|ne var ne yox|sabahin\w* xeyir|gunortan\w* xeyir|axsamin\w* xeyir|xeyirli gunler|"
                   r"abi|qaqa|qardas|baci|xanim|bey|dost|dalga|bot|men|siz|sen|ve|bir|da|de|yaxsi|nec[e]?")
THANKS = re.compile(r"sag ?ol\w*|saq ?ol\w*|tesekkur\w*|cox sag ol\w*|merci|mersi|spasibo|thanks|thank you|"
                    r"ok|oldu|anladim|aydindir|super|ela|cox|abi|qaqa|qardas|baci|xanim|bey|dost|dalga|bot|sizi|seni")
PAY = re.compile(r"\bodenis\w*|\bode(?:yim|yerem|yem|mek|ye bil\w*|nir|nilir|me)\b|\bpul(?:u|la)? (?:nece|necə|ne ile|haradan)")


def _only(rx, t):
    words = re.sub(r"[^\w ]", " ", t).split()
    rest = re.sub(r"\b(?:%s)\b" % rx.pattern, " ", " ".join(words))
    return bool(words) and not rest.strip()


def smalltalk(t):
    if _only(THANKS, t) and re.search(r"sag ?ol|saq ?ol|tesekkur|merci|mersi|spasibo|thank", t):
        return Answer("Dəyməz! Başqa sualınız olsa, yazın.", [], "thanks")
    if _only(GREET, t) and re.search(r"salam|slm|selam|\bsa\b|hello|\bhi\b|hey|privet|zdravst|necesen|necesiz|netersen|"
                                     r"netersiz|nasilsan|ne var ne yox|xeyir", t):
        return Answer("Salam! " + SCOPE, [], "greet")
    return None


def payment_answer(t):
    """"Necə ödəyim?", "Ödəniş edə bilərəm?": how a pack is paid for, from the KB."""
    if PAY.search(t):
        return excerpts("HP-05", lead="Paketin məbləği əvvəlcə mobil balansdan tutulur. Çatmayan hissə yalnız razılığınızla "
                                     "və yalnız həmin alış üçün HackProp Wallet pulqabından tutula bilər.")
    return None


# Core knowledge-base sections that a broader branch (roaming, card top-up, tariff, buy flow) used to shadow.
# Each row is a meaning, not a sentence: every concept group must be present, none of the exclusions.
# The reply is the section itself, so no fact is written here.
SPECIFIC = [
    ("NET-26", "", [r"istifade olunmamis|istifade (?:etmedi|etmey|edilmey|olunmay)|islenmemis|isletmediyim|islenmeyen|xerclenmeyen|qalan|qaliq|bitmeyen",
                    r"internet|trafik|\bgb\b|\bmb\b|paket",
                    r"novbeti|gelen ay|sonraki|kecir\b|kecer\b|kececek|kecirilir|toplanir|yigilir"], r"kecs|dayandir|sondur|legv|stop"),
    ("TAR-05", "", [r"tarif", r"vaxti (?:bit|qurt|kec)|muddeti (?:bit|qurt|kec)|bitdi|bitib|yenilenmedi|yenilenmir",
                    r"pul (?:yox|catm|qalma)|pulum (?:yox|catm|qalma)|balans\w* (?:catm|bos|sifir|yox)|vesait (?:catm|yox)"], r"paket"),
    ("TAR-07", "", [r"gunluk", r"tarif|digimax",
                    r"(?:ozum|el ile|vaxtindan evvel|evvelceden)\w* *(?:yenile|uzat)|yenileye bil|yenilemek olar"], r"paket"),
    ("BAL-03", "", [r"rominq|tarif plan", r"sms|mesaj",
                    r"(?:nece|harda|hardan) (?:yoxla|oyren|bil)|yoxlamaq|statusunu|status\w* (?:yoxla|oyren)"], r"gelmir|gonder(?:e|i)? bilmir"),
    ("BAL-05", "", [r"kart", r"yuklenib|yuklenmeyib|istifade olunub|istifade edilib|isledilib"], ""),
    ("BAL-06", "", [r"balans|sms|mesaj|bildiris", r"rusca|rus dil|ingilisce|ingilis dil|azerbaycanca|\bdil(?:i|ini|de)\b"], r"danis"),
    ("SUP-04", "", [r"ev telefon|seher telefon|stasionar|sabit telefon|\b012\b", r"musteri|xidmet|elaqe|operator|destek|merkez"],
     r"deqiqe|tarif|digimax|premium"),
    ("PP-03", "", [r"premium", r"elave ne|ne qazan|qazanir|loyal|ustunluk|imtiyaz"], r"kohne premium"),
    ("PAY-03,LINE-04", "", [r"\b\d{1,2} ?qepik", r"yukle|artir|odenis|doldur"], r"gunde|her gun|tutulur|cixir"),
    ("PAY-04", "", [r"kart|onlayn|terminal|kosk",
                    r"basqa\w*|diger abune|dostum|anam|atam|qardas|bacim|yoldas|ozge",
                    r"yukle|artir|doldur"], r"hesabindan|balansindan|pulunu|kocur|cek\b|gotur"),
]


def specific(t):
    for key, lead, groups, avoid in SPECIFIC:
        if all(re.search(g, t) for g in groups) and not (avoid and re.search(avoid, t)):
            return excerpts(*key.split(","), lead=lead)
    return None


def retrieved(t, prefixes=()):
    matches = INDEX.rank(t, prefixes)
    if matches and matches[0][0] >= (.16 if prefixes else .36):
        first = matches[0][1]
        # A price question inside one product group: prefer a close section that states a price.
        if prefixes and re.search(r"neceye|qiymet|nece manat|pullu|pulsuz|odenisli|haqq|ne qeder", t):
            priced = [k for score, k in matches if score >= .7*matches[0][0] and "AZN" in KB[k]["text"]]
            if priced:
                first = priced[0]
        return excerpts(first)
    return Answer(SCOPE, [], "clarify")


def persistent_issue(t, a, state):
    """A problem that survived the user's own attempt: account facts, then only KB-backed next steps."""
    has = lambda p: re.search(p, t) is not None
    net = has(r"internet|\bnet\b|mobil data|trafik|sayt|youtube|instagram|whatsapp")
    blocked = a["line_status"] != "active"
    pack = a["packs"][-1] if a["packs"] else None
    facts = ["Xəttiniz birtərəfli bağlıdır, ödənişli xidmətlər işləmir." if blocked else "Xəttiniz açıqdır."]
    if net:
        facts.append("Aktiv əlavə paketiniz yoxdur." if not pack else
                     f"Son əlavə paketinizin {pack['used_pct']}%-i istifadə olunub.")
    facts.append(balances(a))
    steps, ids = [], []
    if blocked:
        steps.append("Balansı ən azı 1 AZN artırın. Xətt açılandan sonra interneti yenidən yoxlayın.")
        ids += ["LINE-03", "LINE-04"]
    elif net:
        if pack and pack["used_pct"] >= 95:
            steps.append(f"Paketin həcmi demək olar bitib. Onu yeniləmək və ya daha böyük paket almaq olar. "
                         "Paketsiz istifadədə 1 MB-ın qiymətini əsas tarif müəyyən edir.")
            ids.append("NET-08")
        steps.append("Azercell tətbiqinin “Əsas balans” bölməsində tarif internetinin qalığını yoxlayın. "
                     "Qalıq bitibsə, internet üçün əlavə paket lazımdır.")
        ids.append("BAL-01")
        if a.get("roaming_active") and has(r"xaric|rominq|seyahet|sefer"):
            steps.append("Xaricdəsinizsə, telefonda şəbəkə seçimini əl rejiminə keçirin və Azercell-in "
                         "tərəfdaşı olan yerli operatoru seçin.")
            ids.append("ROAM-02")
    if not blocked and not has(r"sondur|yandir|yeniden basla|restart") and not (pack and pack["used_pct"] >= 95):
        steps.append("Telefonu söndürüb yandırın və ya təyyarə rejimini açıb bağlayın.")
    tried = []
    if has(r"sondur|yandir|yeniden basla|restart|telefonu (?:sondur|baglayib)"):
        tried.append("Telefonu söndürüb yandırdım, kömək etmədi.")
    what = "Mobil internet işləmir." if net else "Mobil xidmətlə bağlı problemim davam edir."
    summary = state.get("issue") or " ".join([what, *tried,
        ("Xətt birtərəfli bağlıdır." if blocked else "Xətt açıqdır."),
        f"Mobil balans {money(a['mobile_q'])}.", "Xahiş edirəm, yoxlayın."])
    lead = "Hesabda gördüyüm: " + " ".join(facts)
    if steps:
        lead += "\n\nİndi edə biləcəyiniz:\n" + "\n".join(f"{i}. {x}" for i, x in enumerate(steps, 1))
        return helpdesk(summary, lead + "\n\n" + ("Bunlar" if len(steps) > 1 else "Bu") +
                        " kömək etməsə, onlayn dəstəkdə “Operator” yazın.", ids, tail=True)
    return helpdesk(summary, lead, ids)
