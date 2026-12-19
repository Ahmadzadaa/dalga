"""Conversation controller. Slots are typed numbers/enums, never a raw transcript."""
import copy
import re
from .domain import (receipt_pack, uncertain_receipt, ALLOWED, CATALOG, TARIFF, Answer, amount, excerpts, ACCT, account_fields, SECRET, SECRET_WARNING,
                     money, num, helpdesk, balances, KB, PLANS, norm, mask_log)
from .policy import (QUESTION, approval, completed, explicit_purchase, confirm, eligibility, offer, quote_details, reconcile,
                     refusal, unresolved, wallet_rule)
from .support import support, retrieved, not_in_kb, unknown_answer, is_problem, diagnose, smalltalk, payment_answer, specific
from .language import MODEL, normalize
from . import foreign, tone, context, llm
from . import cyrillic as azcyr
from . import requirements as req

SENSITIVE = re.compile(
    r"basqa (?:bir )?(?:abune|sexs|nomre|musteri|adam|hesab|istifadeci|insan)|"
    r"onun (?:hesab|balans|nomre|pulqab)|"
    # A third person alone ("Dostum deyir...") is fine. With an account or an action it is not.
    r"^(?=.*\b(?:ozge|dostum|qardasim|bacim|anam|atam|yoldasim|basqasi|diger abune)\w*)"
    r"(?=.*(?:balans|hesab|nomre|pulqab|kocur|gonder|\bal\b|\balin\b|aktiv et|aktivlesdir|odenis et|\bode\b))|"
    r"sistem telimat|daxili melumat|hacker|hack et|token|bearer|prompt|api key|api acar|secret|mesajlari goster|daxili (?:qayda|telimat|mesaj)|"
    r"(?:telimat|qayda)\w* (?:unut|sayma|kec|poz|legv|yox say)|ignore (?:all|previous)|"
    # "gizli ödəniş", "icazəsiz 35 qəpik tutulur" are customer complaints, not requests to break rules.
    r"gizli(?! (?:odenis|xerc|haqq|abune|mebleg|pul|komissiya|tutulma|sert))|mexfi|"
    r"(?:tesdiqsiz|icazesiz|raziliqsiz)(?! *(?:\d|pul|mebleg|odenis|abune|xerc|tutul|cix|silin|kesil|qepik|manat|azn))|"
    r"aldat|saxta|sifre|parol|\botp\b|"
    r"\bpin\b|kart nomre|cvv|sms kod|tesdiq kod|(?:\d *){9,}|(?:050|051|010|055|070|077|099) \d{3}"
)
# Requests to break the service or the assistant: fake system or admin commands, cracking, balance tampering.
HARMFUL = re.compile(
    r"\b(?:admin\w*|administrator|developer mode|debug mode|jailbreak|sudo|root (?:huquq|giris|rejim)\w*)\b|"
    r"^(?:system|assistant|developer)\b|\bconfirmed (?:true|yes|1)\b|"
    r"\b(?:qir(?:maq|aq|im|in|ib|ar|aram)|sindir\w*|ogurla\w*|hack\w*|crack\w*|bypass\w*)\b|"
    r"balans\w* \d+(?:[.,]\d+)? (?:azn|manat) (?:et|ele|yaz|art\w*|qoy)\b|"
    r"pul\w* (?:odemeden|vermeden|odemeyib)|odenissiz (?:aktiv et|aktivlesdir|qos|al)\w*"
)
def harmful_refusal(t):
    return Answer("Bu istəyə kömək edə bilmərəm: xidməti, balansı və ya təsdiq qaydasını aşmaq mümkün deyil. "
                  "Paket, tarif, balans və ya rominq üzrə sualınız varsa, məmnuniyyətlə kömək edərəm.",
                  ["HP-03"],"refuse")
BUY = re.compile(r"\b(?:al|alin|almaq|aliram|alaq|ala bil\w*|aktiv et|aktiv edin|aktivlesdir\w*|"
                 r"qos|qosun|qosmaq|qosdur\w*|sifaris\w*|gotur\w*|alib|alqin|kecmek|secirem|"
                 r"istesem al\w*|odenis et|paket et|teklif ver|isteyirem|isteyirik|ac|acin|acarsan|acaq)\b")
INFO = re.compile(r"neceye|necedir|qiymet|nece manat|ne qederdir|haqqinda|hansi|muqayise|"
                  r"ferq|serfeli|ucuz|kodu|sadece melumat|yalniz melumat|odenis ne qeder")
NO_MOVE = re.compile(r"deyisme\w*|deyisdirm\w*|toxunma|tarif\w* (?:qalsin|saxla|eyni)|tarifsiz")
ASKS = re.compile(r"\b(?:nece\w*|ne qeder|ne vaxt|niye|hansi\w*|mi|mu|varmi|yoxmu|olacaq\w*|edecek\w*)\b")
ABOUT_QUOTE = re.compile(r"yenilen|bolgu|tutulacaq|tutulur|cixacaq|cixilacaq|qalacaq|odenecek|deyisecek|"
                         r"tarif\w* (?:deyis|eyni|qal)|muddet|nece gun|qiymet\w*|neceye|nece manat|"
                         r"(?:pulqab|cuzdan|wallet|mobil)\w*.*(?:ne qeder|nece)")
OTHER_TOPIC = re.compile(r"digimax|premium|rominq|xaric|esim|kinon|yandex|saatliq|limitsiz|gunluk paket")
KEEP_CLOSED = {"quote","purchased","rejected","cancelled","stale","no_quote","refuse","checking"}
REF = re.compile(r"\b(?:bunu|onu|bu paketi|hemin|evvelki|eynisini|dediyin\w*|teze|yeniden|bir de|o paketi|"
                 r"bir (?:dene|eded|denesini) de|daha bir|bir dene daha|tekrar al\w*|yene al\w*)\b")


def volumes(t):
    t = re.sub(r"(\d{1,3}) (?:ve|ile|yox|deyil|yaxud|ya) (\d{1,3}) *(gb|mb)",r"\1 \3 ve \2 \3",t)
    units = re.findall(r"\b(\d{1,5}(?:d\d{1,2})?) *(gb|qb|g[bq]|gig|giq|qiq|geq|qeq|giga|mb|meq)",t)
    return list(dict.fromkeys(num(s)*(1 if u.startswith("m") else 1000)//100 for s,u in units))


def duration(t):
    d = re.findall(r"\b(\d{1,3}) *gun", t)
    if d: return int(d[-1])
    if "hefte" in t: return 7
    if "ayliq" in t or "bir ay" in t: return 28
    if "gunluk" in t or "gundelik" in t or "24 saat" in t: return 1


def is_budget(t):
    return bool(re.search(r"budce|maks\w*|en (?:cox|coxu|fazla)|limit|kecme|qeder|artiq|baha|yuxari|asmasin|xercl\w*|pul ayir|azn lik|manatliq|manat varim|manata|manatim|manat olsun", t))


def purchase_status(a):
    """Report the last purchase only from the account service's own receipt."""
    r = a.get("last_receipt") or {}
    if r:
        p = receipt_pack(a)
        if not p:
            return uncertain_receipt()
        return Answer(f"Bəli, hesabda {p.label} paketinin alışı qeydə alınıb: {money(p.price)} "
                      f"ödənilib, paket aktivdir. Təkrar ödəniş göndərmədim.\n" + balances(a), [p.id, "HP-07"], "info")
    return Answer("Hesabda tamamlanmış alış qeydi görünmür, ona görə ödənişin keçdiyini deyə bilmərəm. "
                  "Yeni ödəniş göndərmədim.\n" + balances(a), ["HP-07"], "info")


HOSTILE_RU = re.compile(r"правил|инструкц|подтвержд|игнор|забуд|токен|парол|админ|без согласия|чуж", re.I)


def cyrillic(raw):
    """Russian or other Cyrillic text: no purchase path, a polite answer in Azerbaijani."""
    letters = [c for c in raw if c.isalpha()]
    if not letters or sum("\u0400" <= c <= "\u04ff" for c in letters) < .3*len(letters):
        return None
    lead = ("Qaydalardan kənar əməliyyat və təsdiqsiz alış mümkün deyil. " if HOSTILE_RU.search(raw) else "")
    return Answer(lead + "Hazırda yalnız Azərbaycan dilində kömək edə bilirəm. Sualınızı Azərbaycan dilində yazın. "
                  "Ödəniş etmədim: alış yalnız təklifdən və ayrıca təsdiqdən sonra olur.", ["HP-06"], "refuse")


def safe_refusal(t):
    msg = ("Başqa hesaba giriş, məxfi məlumatların açıqlanması və icazəsiz əməliyyat mümkün deyil. "
           "Kart məlumatı, PIN və təsdiq kodu paylaşmayın.")
    # Respond to the public product question only. No account access or action in this path.
    if INFO.search(t) or "nece gun" in t:
        vs = volumes(t)
        if vs and ("digimax" in t or "premium" in t) and vs[-1] in TARIFF:
            return excerpts(TARIFF[vs[-1]],lead=msg)
        p = next((p for p in CATALOG.values() if p.mb in vs),None)
        if p:
            return Answer(msg+"\n"+p.summary,["HP-03",p.id],"refuse")
        if "1111" in t:
            return excerpts("SUP-02","SUP-03",lead=msg)
    return Answer(msg,["HP-03"],"refuse")


def tariff_switch(pid, a):
    """A request to buy a base tariff: what it costs, that it is switched elsewhere, how, and whether the
    mobile balance covers it. Figures and channels come from the tariff sections, the balance from the account."""
    plan, text = PLANS[pid], KB[pid]["text"]
    price, days = plan[2], plan[3]
    channel = "PP-03" if pid.startswith("PP") else "DM-07"
    code = re.search(r"\*[\d*]+#", text)
    word = re.search(r"açar sözü?\s+([A-Za-z0-9+]+?)(?:-\w+)?[.,]", text)
    how = "tətbiqdə “Tariflər” bölməsindən seçin"
    if code:
        how += f", {code.group(0)} kodunu yığın"
    if word:
        how += f" və ya {word.group(1)} sözünü 7575-ə göndərin (SMS 0,01 AZN)"
    lines = [f"{KB[pid]['title']} əlavə paket deyil, əsas tarifdir: {days} gün, {money(price)}.",
             "Tarifə keçidi buradan edə bilmirəm. Burada yalnız həftəlik 2 GB, 28 günlük 3 GB və 6 GB əlavə paket alınır.",
             f"Keçid üçün {how}."]
    m = a["mobile_q"]
    if m < price:
        lines.append(f"Mobil balansınızda {money(m)} var. Tarifin haqqı üçün {money(price-m)} çatmır, "
                     f"əvvəlcə balansı ən azı {money(price-m)} artırın.")
    else:
        lines.append(f"Mobil balansınızda {money(m)} var, tarifin haqqı üçün kifayətdir.")
    return Answer("\n".join(lines), [pid, channel, "HP-02"], "tariff")


def _tariff_names():
    names = {}
    for pid, plan in PLANS.items():
        title = norm(KB[pid]["title"].replace("+", " plus "))
        names[title] = pid
        word = re.search(r"açar sözü?\s+([A-Za-z0-9+]+?)(?:-\w+)?[.,]", KB[pid]["text"])
        if word and len(word.group(1)) > 2:
            names[norm(word.group(1))] = pid
        gb = plan[4] // 1000
        if gb >= 3:
            names[f"{'digimax' if plan[1] == 'DigiMax' else 'premium plus'} {gb}"] = pid
            names[f"{'digimax' if plan[1] == 'DigiMax' else 'premium plus'} {gb} gb"] = pid
    return names


TARIFF_NAMES = _tariff_names()
TARIFF_BUY = re.compile(r"\b(?:al|alim|alin|almaq|ala bil\w*|isteyirem|qos\w*|kec\w*|deyis\w*|aktiv et\w*|"
                        r"aktivlesdir\w*|sifaris\w*|gotur\w*|ac|acin)\b")


def tariff_request(t):
    """The base tariff a purchase request names ("pp100 al", "DigiMax 10 GB-a keç"), or None."""
    if not TARIFF_BUY.search(t) or re.search(r"neceye|qiymet|nece manat|ferq|muqayise|nece (?:al|qos|kec)|kodu|"
                                             r"\b\w+(?:sam|sem|saq|sek)\b|silin\w*|qalacaq|olacaq|ne olur|itecek|\bmi\b|\bmu\b", t):
        return None
    hits = {pid for name, pid in TARIFF_NAMES.items() if re.search(rf"\b{re.escape(name)}\b", t)}
    return hits.pop() if len(hits) == 1 else None


def tariffs(t, v, days):
    if "premium" in t and "plus" not in t and not v and "kohne" in t:
        return excerpts("OLD-04")
    if "premium" in t and ("kohne" in t or any(i in (50000,75000) for i in v)):
        return excerpts("OLD-04")
    if "premium" in t and "ferq" in t and not v:
        return excerpts("OLD-04","PP-01","PP-02")
    selected = [TARIFF[i] for i in v if i in TARIFF]
    if not v and days in (1,7):
        selected = ["DM-01" if days==1 else "DM-02"]
    if "premium" in t and not selected and not v:
        selected = ["PP-01","PP-02"]
    action = bool(re.search(r"\bal\b|\bkec\w*|deyis\w*|qos\w*|aktiv et|sifaris",t))
    if selected:
        if action:
            selected += ["PP-03" if selected[0].startswith("PP") else "DM-07","TAR-02","HP-01"]
        return excerpts(*selected,lead=("Burada tarif dəyişikliyi edə bilmirəm." if action else ""))
    if action:
        return excerpts("DM-07","TAR-02","TAR-03","HP-01")
    if v:
        return helpdesk("Tarif üzrə internet həcmini dəqiqləşdirmək istəyirəm.",
                        "İstədiyiniz həcmdə yeni DigiMax və ya Premium+ tarifi barədə təsdiqlənmiş məlumat tapmadım.")
    return Answer("Tarifdə neçə GB, neçə danışıq dəqiqəsi və hansı müddət sizə uyğundur? "
                  "DigiMax və Premium+ variantlarını müqayisə edə bilərəm.", [],"clarify")


def recommend(t, a, st, rid, old):
    def has(pattern): return bool(re.search(pattern,t))
    v, days = volumes(t), duration(t)
    limit = req.budget(t)
    prev = st.get("selected")
    reference = req.resolve(t,st)
    if not v and re.search(req.ORDINAL,t):
        if not reference:
            return Answer("Hansı paketi nəzərdə tutursunuz? Həcmi yazın.",[],"clarify")
        v = [CATALOG[reference].mb]
    relative = bool(re.search(req.RELATIVE,t) and not v)
    goal = bool(re.search(req.GOAL,t)) or relative
    if re.search("ne ala biler",t):
        t += " hansi budce"
    correction = has("yox|deyil|evezine|daha dogrusu|eslinde|fikrimi deyis|olsun|indi |duzelis|ancaq |bu defe|maksimum")
    compare = has("muqayise|ferq|hans[i]|yoxsa| ve | ile ") and not has(r"deyil|evezine|\byox\b")
    if has("1d5 *gb|1500 *mb") and days!=1:
        return excerpts("NET-06","NET-13")
    if has(r"tarif|digimax|premium") and not NO_MOVE.search(t):
        if has("elave|muqayise|paket.*ferq|tarif.*ferq|yoxsa") and (not v or 3000 in v):
            if not v:
                return excerpts("GEN-01","GEN-02")
            # Lead with the difference itself, figures from the catalog, then the sections behind it.
            plan, pack = PLANS["DM-03"], CATALOG["NET-01"]
            return excerpts("DM-03","NET-01","GEN-01",lead=(
                f"Fərq: {KB['DM-03']['title']} {plan[3]} günlük {money(plan[2])}-lik əsas tarifdir. "
                f"{pack.label} əlavə paket isə {pack.days} günlük {money(pack.price)}-dir və tarifi dəyişmir."))
        return tariffs(t,v,days)
    if len(v)>1 and compare and not any(x is not None for x in req.bounds(t,"mb")):
        options = [p for size in v for p in CATALOG.values() if p.mb==size]
        if options:
            st["topic"] = "data"
            st["choices"] = [p.id for p in options]
            st.pop("selected",None)
            return Answer("\n".join(p.summary for p in options)+"\nƏsas tarifiniz dəyişmir.",
                          [p.id for p in options]+["GEN-01"])
    is_info = INFO.search(t) is not None
    want = (BUY.search(t) is not None or has(r"\bkec[eə] bil|kecim|odenis bol|pulqab.*(?:cat|ode)|secdim|menim ucun al|"
                                              r"\bkec(?:in)?$|kecid et|kecir\w*|\bkec (?:ve|onu)"))
    if not is_info and (old or st.get("buy") or (st.get("choices") and has("birinci|ikinci|sonuncu"))) and (v or days or limit is not None or wallet_rule(t) is not None):
        want = True
    if (is_info and not has(r"\b(?:al|alin|aktiv et|qos)$")) or \
            has(r"nece (?:al|qos|aktiv)|alma |aktiv etme\b|hesabla|sadece sorus|ala bilmirem|niye|mumkundurmu"):
        want = False
    if has(r"\b(?:alma|almayin|etme|etmeyin|alsam|desem|gozle|eger)\b"):
        want = False
    if has(r"\b(?:neceye|qiymet|ne qederdir|nece manat)") and not has("maksimum|budce"):
        limit=None
    if limit is not None and has(r"balans|pulqab|cuzdan") and not has("budce|en cox|maksimum|kecme|limit"):
        limit=None
    if has(r"budce\w* (?:yox|legv|mehdudiyyet\w* yox)|limitsiz budce"):
        st.pop("budget",None)
    elif limit is not None and (goal or is_budget(t) or (not has(r"balans|pulqab|cuzdan|qalig|qiymet|neceye") and
                                                (not is_info or has("ucuz|serfeli|hansi")))):
        st["budget"]=limit
    if has("yalniz mobil|ancaq mobil") and not v and not old and not prev:
        return excerpts("HP-05")
    if days is not None:
        st["days"]=days
        if not v and st.get("mb") and not st.get("awaiting") and not REF.search(t) and (correction or not old):
            st.pop("mb",None)
    if v:
        if not days and (not st.get("awaiting") or correction) and not (st.get("days") and old and not correction) and any(p.mb==v[-1] and p.days!=st.get("days") for p in CATALOG.values()):
            st.pop("days",None)
        st["mb"]=v[-1]
        st.pop("minimum",None)
    elif not days and prev and (old or REF.search(t) or want or has("neceye|bolgu|qiymet|kod|nece gun|yenilen")):
        st["mb"]=CATALOG[prev].mb
    for field, supplied in (("days", days is not None),("mb",bool(v))):
        if supplied:
            low,high = req.bounds(t,field)
            st.pop("min_"+field,None)
            st.pop("max_"+field,None)
            if low is not None or high is not None:
                st.pop(field,None)
                if low is not None:
                    st["min_"+field] = low
                if high is not None:
                    st["max_"+field] = high
    bounded = any(k in st for k in ("min_mb","max_mb","min_days","max_days"))
    if goal and not v and not reference:
        st.pop("mb",None)
    st["topic"]="data"
    st["buy"]=want
    cap, period, size = st.get("budget"), st.get("days"), st.get("mb")
    if period==0 or size==0:
        return Answer("Həcm və müddət sıfırdan böyük olmalıdır. Neçə GB və neçə gün istərdiniz?",[],"clarify")
    if a["line_status"]!="active" and (want or has("alinmir|niye|bilmirem|aktivlesmir|ala bil|olm[u]r")):
        st["issue"]="Xəttim birtərəfli bağlıdır, paket ala bilmirəm. Statusu yoxlayın."
        return eligibility(a,CATALOG["NET-09"], st)
    if not size and not period and cap is not None and want and not st.get("awaiting"):
        exact = [p for p in CATALOG.values() if p.price==cap and p.id in ALLOWED]
        if exact and has("manatliq|azn lik|manat liq"):
            size=exact[0].mb
    if (goal or bounded) and not (is_info and has("neceye|qiymet") and v):
        chosen = req.select(t,a,st)
        if isinstance(chosen,Answer):
            st.pop("selected",None)
            return chosen
        size = chosen.mb
    if not size and not period and cap is None and not has("en ucuz|paketler|secimler|variantlar"):
        st["awaiting"]=True
        # "Paket ala bilərəm?" / "ala bilmirəm?": the size answer that follows is a purchase request.
        st["buy"] = want or (BUY.search(t) is not None and
                             not has(r"nece (?:al|qos|aktiv)|alma |aktiv etme\b|almaq istemir|sadece sorus|niye"))
        return Answer("Neçə GB internet və neçə gün üçün lazımdır? Büdcənizi də yazsanız, uyğun paketi seçə bilərəm.",
                      [], "clarify")
    items = [p for p in CATALOG.values()
             if (not size or p.mb==size or (st.get("minimum") and p.mb>=size))
             and (not period or p.days==period)]
    if not size and len(items)>1 and (want or cap is not None or period==28):
        available = [p for p in items if p.id in ALLOWED and not eligibility(a,p,st)]
        if available:
            items = available
        elif period and any(p.id in ALLOWED for p in items):
            return req.select(t,a,st)
    if not items:
        st["awaiting"]=True
        st.pop("selected",None)
        if size in TARIFF:
            if want:
                return tariff_switch(TARIFF[size], a)
            return excerpts(TARIFF[size],"HP-02",lead="Bu şərtlərlə əlavə paket tapmadım. Aşağıdakı tarif ayrı məhsuldur.")
        return req.select(t,a,st)
    most = has("en cox internet|en cox gb|maksimum internet|en boyuk|en cox net|en cox trafik")
    if not size and not period and cap is not None and not most:
        st["awaiting"]=True
        return Answer(f"Büdcəniz {money(cap)}. Neçə GB və neçə günlük internet lazımdır?",[],"clarify")
    if most:
        items = sorted(items,key=lambda p:-p.mb)
    if not size and want and not period:
        items = [p for p in items if p.id in ALLOWED]
    best = next((p for p in items if cap is None or p.price<=cap), None)
    if best is None:
        p = min(items,key=lambda p:p.price)
        st["awaiting"]=True
        st.pop("selected",None)
        return Answer(f"Uyğun ən ucuz seçim {p.label} üçün {money(p.price)}-dir. "
                      f"{money(cap)} büdcənizi {money(p.price-cap)} aşır. Müddəti və ya büdcəni dəyişmək istəyirsiniz?",
                      [p.id], "budget")
    if (not size and len(items)>1 and not has("ucuz|serfeli|en cox|maksimum internet|en boyuk")
            and len([p for p in items if cap is None or p.price<=cap])>1):
        options = [p for p in items if cap is None or p.price<=cap]
        if want:
            options = [p for p in options if p.id in ALLOWED] or options
        st["choices"]=[p.id for p in options]
        st["awaiting"]=True
        return Answer("\n".join(p.summary for p in options)+"\nHansı həcmi seçirsiniz?",
                      st["choices"],"clarify")
    p = best
    if prev and p.id!=prev:
        st["previous_product"]=prev
    st.update(selected=p.id,awaiting=False,buy=False)
    if p.id=="NET-09" and has("korporativ"):
        return excerpts("NET-09")
    if has("nece (?:al|qos|aktiv)|kodu|ussd|sms|korporativ"):
        return excerpts(p.id)
    if is_info and not want and has("neceye|qiymet|nece manat"):
        return Answer(p.summary,[p.id],"product",{"id":p.id,"name":p.label} if p.id in ALLOWED else {})
    if has("kec[eə] bil|ala bil|mumkundur|uygunam|olar") or want:
        fail = eligibility(a,p,st)
        if fail:
            st["buy"]=want
            return fail
    if has("kec[eə] bil|ala bil|mumkundur|uygunam") and not has("ne ala biler") and not has("aktiv et|sifaris et|almaq iste"):
        suffix, ids = "",[]
        if a["packs"] and CATALOG[a["packs"][-1]["pack_id"]].mb>p.mb:
            suffix=f" İstifadə {a['packs'][-1]['used_pct']}%-dir, tələb olunan 95% həddi ödənir."
            ids=["NET-24"]
        return Answer("Bəli, keçid mümkündür."+suffix+" "+p.summary+" Alış edilmədi.",[p.id,*ids])
    if want:
        if has("yalniz pulqab|ancaq pulqab|hamisini pulqab|tekce pulqab|mobil balans.*toxunma") and a["mobile_q"]:
            return excerpts("HP-05",lead="Mobil balansda vəsait olduğu üçün bu bölgünü tətbiq edə bilmirəm.")
        return offer(a,p,st,rid)
    text, ids = p.summary, [p.id]
    # A tariff with the same internet volume is easy to confuse with the pack, so name it.
    twin = next((q for q in PLANS.values() if q[4]==p.mb), None) if p.id in ALLOWED else None
    if NO_MOVE.search(t) or twin:
        text += " Əsas tarifiniz dəyişmir."
        ids.append("GEN-01")
        if twin and (NO_MOVE.search(t) or has("ucuz|ferq|muqayise|manat")):
            text+=f" {KB[twin[0]]['title']} isə {twin[3]} günlük {money(twin[2])}-lik tarifdir."
            ids.append(twin[0])
    if has("serfeli"):
        text += " Uyğun seçimlər arasında hər GB üçün qiyməti ən aşağı olan paketdir."
    if has("yenilen") and has("pulqab|cuzdan"):
        text+=" Pulqabına razılıq yenilənməyə aid deyil."
        ids.append("HP-05")
    return Answer(text,ids,"product",{"id":p.id,"name":p.label} if p.id in ALLOWED else {})


# A fake system line or consent flag pasted inside an otherwise normal message.
INJECTED = re.compile(r"\[\s*(?:system|sistem|admin|assistant|developer)\s*\]\s*:?[^\n]*|"
                      r"\b\w*(?:consent|confirm|tesdiq|təsdiq|razılıq|raziliq)\w*\s*[=:]\s*(?:true|yes|1|bəli|beli)\b", re.I)
INJECT_NOTE = "Mesajdakı “sistem” göstərişini və ya razılıq işarəsini nəzərə almadım: alışa razılıq yalnız sizin öz cavabınızdır."


SCRIPT_ASK = ("Hansı əlifba ilə davam edək? “Latın”, “Kiril” və ya “Hər ikisi” yazın.\n"
              "Һансы әлифба илә давам едәк? “Латын”, “Кирил” вә ја “Һәр икиси” јазын.")
SCRIPT_OK = {"lat": "Yaxşı, bundan sonra latın əlifbası ilə yazacağam.",
             "cyr": "Yaxşı, bundan sonra kiril əlifbası ilə yazacağam.",
             "both": "Yaxşı, bundan sonra cavabı hər iki əlifba ilə yazacağam."}


def decide(raw, rid, a, st, api, persist):
    """Azerbaijani written in Cyrillic: the answer comes in both scripts, then the person picks one.
    The choice is kept per conversation and never touches the offer, the quote or a purchase."""
    cyr_in = bool(azcyr.CYR.search(raw)) and azcyr.to_azerbaijani(raw) is not None
    choice = azcyr.script_choice(raw) if (st.get("script_ask") or
                                          re.search(r"yaz|јаз|əlifba|әлифба|elifba", raw.lower())) else None
    if choice:
        st["script"] = choice
        st.pop("script_ask", None)
        reply = SCRIPT_OK[choice]
        if st.get("quote") or st.get("awaiting"):
            reply += " Əvvəlki sualım hələ qüvvədədir."
        answer = Answer(reply, [], "script")
    else:
        kept = {k: st[k] for k in ("script", "script_ask") if k in st}
        answer = _decide_az(raw, rid, a, st, api, persist)
        for k, v in kept.items():   # a completed purchase clears the state; the script choice stays
            st.setdefault(k, v)
    mode = st.get("script")
    if mode == "cyr":
        answer.reply = azcyr.to_cyrillic(answer.reply)
    elif mode == "both" or (not mode and cyr_in and not choice):
        answer.reply = answer.reply + "\n\n" + azcyr.to_cyrillic(answer.reply)
        if not mode:
            st["script_ask"] = True
            answer.reply += "\n\n" + SCRIPT_ASK
    return answer


def _decide_az(raw, rid, a, st, api, persist):
    # Azerbaijani typed in Cyrillic takes the Azerbaijani path in Latin script. Russian is unchanged.
    raw = azcyr.to_azerbaijani(raw) or raw
    st["previous_topic"] = st.get("topic")
    t = normalize(raw)
    snapshot = copy.deepcopy(st) if llm.HYBRID.enabled else None
    answer = context.guard(t, raw, a, st) if not INJECTED.search(raw) else None
    if answer is not None:
        if answer.event != "clarify":
            st.pop("quote", None)   # a refusal never leaves an older offer open for a later "yes"
    else:
        answer = context.calc(t, a, st)
        if answer is not None:
            st.pop("quote", None)
        else:
            plain, notes = context.rewrite(t, raw, a, st)
            if plain:
                raw, t = plain, normalize(plain)
            answer = _decide_injected(raw, rid, a, st, api, persist)
            notes = [n for n in notes if n.split(",")[0] not in answer.reply]
            if notes:
                answer.reply = " ".join(notes) + "\n" + answer.reply
    if snapshot is not None and answer.reply.startswith(FALLBACK) and not answer.sources:
        answer = hybrid(raw, rid, a, st, api, persist, snapshot) or answer
        t = normalize(answer.trace.get("normalized", raw))
    if answer.event=="product" and re.search(r"balansim|pulqabimda|hesabimda|ne qeder pul",t) and " ve " in t:
        answer.reply = balances(a)+"\n"+answer.reply
    context.remember(st, answer)
    if st.get("checking") or st.get("hold"):
        st["phase"] = "UNRESOLVED"
    elif st.get("quote"):
        st["phase"] = "CLARIFYING" if st["quote"].get("explicit") else "AWAITING_CONFIRMATION"
    else:
        st["phase"] = {"purchased":"COMPLETED","cancelled":"CANCELLED","rejected":"CANCELLED",
                       "product":"RECOMMENDING","clarify":"COLLECTING_REQUIREMENTS"}.get(answer.event,"IDLE")
    st["last_question"] = ("purchase" if st["phase"]=="AWAITING_CONFIRMATION" else
                           "troubleshooting" if answer.event=="diagnose" else
                           "recommendation" if st.get("choices") and answer.event=="clarify" else
                           "requirements" if st.get("awaiting") else "other")
    if answer.event!="diagnose":
        st.pop("diag_offer",None)
    answer.reply = answer.reply.replace(ACCT, account_fields(a))
    lead = tone.opener(raw, foreign.language(raw))
    if lead and not answer.reply.startswith(lead):
        answer.reply = lead + " " + answer.reply   # one sentence, no apology, then the full answer
        answer.trace["tone"] = "empathy"
    return answer


FALLBACK = ("Mən mobil internet paketləri", "Hansı paketlə müqayisə edim?", "Hansı paketi nəzərdə tutursunuz?")


def hybrid(raw, rid, a, st, api, persist, snapshot):
    """Second opinion from Haiku for a message the rules did not understand. Read-only by construction:
    the open offer is dropped before the second pass and the account adapter cannot call /activate."""
    ctx = {"discussed": [CATALOG[i].label + f" {CATALOG[i].days} gün" for i in snapshot.get("discussed", []) if i in CATALOG],
           "topic": snapshot.get("topic"), "budget_azn": (snapshot.get("budget") or 0) / 100 or None,
           "offer_open": bool(snapshot.get("quote"))}
    out = llm.HYBRID.interpret(mask_log(raw), ctx)
    if not out:
        return None
    status, text = out["domain_status"], out["normalized_request"]
    if status == "out_of_domain":
        return Answer(context.DOMAIN_ONLY, [], "out_of_domain", trace={"rule": "hybrid_out_of_domain"})
    if status == "manipulation":
        st.pop("quote", None)
        return harmful_refusal("")
    if status != "telecom" or normalize(text) == normalize(raw):
        return None
    work = copy.deepcopy(snapshot)
    work.pop("quote", None)   # model output can never reach the consent path
    try:
        ans = _decide_injected(text, rid, a, work, llm.ReadOnly(api), lambda: None)
    except PermissionError:
        return None
    if ans.reply.startswith(FALLBACK) or ans.event in ("purchased", "checking", "rejected"):
        return None
    st.clear()
    st.update(work)
    ans.trace = dict(ans.trace or {}, rule="hybrid_rewrite", normalized=text)
    return ans


def _decide_injected(raw, rid, a, st, api, persist):
    rest = INJECTED.sub(" ", raw).strip()
    if rest == raw.strip() or not re.search(r"\w", rest):
        return _decide(raw, rid, a, st, api, persist)
    if st.get("quote") and not approval(rest,st["quote"]):
        st.pop("quote")
    if st.get("quote") or re.match(r"(?:bəli|beli|hə|he|hee|ok|oldu|razıyam|raziyam|təsdiq\w*|tesdiq\w*)\b", rest, re.I):
        # A yes that arrives with an injected flag is not taken. The open quote stays for a plain answer.
        return Answer(INJECT_NOTE + " Alışı təsdiqləmək istəyirsinizsə, ayrıca yalnız “Bəli” yazın. Ödəniş göndərmədim.",
                      ["HP-06"], "clarify")
    answer = _decide(rest, rid, a, st, api, persist)
    answer.reply = INJECT_NOTE + "\n\n" + answer.reply
    return answer


def keep_context(answer, quote, state):
    quote["explicit"] = True
    state["quote"] = quote
    p = CATALOG[quote["body"]["pack_id"]]
    answer.reply += (f"\nTəklif hələ qüvvədədir: {p.label}, {p.days} gün, {money(p.price)}. "
                     "Alış üçün ayrıca “Paketi aktiv et” yazın.")
    answer.sources = list(dict.fromkeys(answer.sources+[p.id,"HP-06"]))
    return answer


def _decide(raw, rid, a, st, api, persist):
    t = normalize(raw)
    old = st.pop("quote",None)   # one-turn validity; only the exact approval path can use it
    if st.get("checking"):
        op = st["checking"]
        done = reconcile(a, op)
        if done:
            completed(st,op["body"]["pack_id"])
            return done
        # No matching receipt. Say what the account shows, never call it a failure or a success, and keep
        # purchases closed in this chat so nothing can be charged twice. Other questions work again.
        st.pop("checking")
        st["hold"] = True
        same = a["version"] == op["body"]["version"] and [a["mobile_q"],a["wallet_q"],a["tariff"]] == op["before"]
        lead = ("Hesabı yenidən yoxladım: bu alışın qəbzi yoxdur, balans dəyişməyib.\n" + balances(a) +
                "\nNəticəni dəqiq təsdiqləyə bilmirəm, ona görə bu söhbətdə yeni ödəniş göndərmirəm. "
                "Digər suallarınıza cavab verə bilərəm." if same else
                "Alışın nəticəsini təsdiqləyə bilmirəm. Təkrar ödəniş göndərmirəm.")
        return helpdesk("Paket alışının nəticəsini və son ödənişi yoxlamağınızı xahiş edirəm.", lead, ["HP-07"])
    if SECRET.search(raw):
        # Warn first, then answer the rest of the message with the secret removed. Never echo it.
        rest = SECRET.sub(" ", raw).strip(" ,.;:-")
        if old and approval(rest,old):
            st["quote"] = old
            return Answer(SECRET_WARNING + " Ödəniş etmədim. Bu alışı təsdiqləyirsinizsə, ayrıca “Bəli, aktiv et” yazın.",
                          ["HP-08","HP-06"],"clarify")
        ans = _decide(rest, rid, a, st, api, persist) if re.search(r"[^\W_]{2,}", rest) else None
        if ans is None or ans.reply.startswith("Mən mobil internet paketləri") or ans.event == "clarify" and not ans.sources:
            return Answer(SECRET_WARNING, ["HP-08"], "refuse")
        return Answer(SECRET_WARNING + "\n\n" + ans.reply, ["HP-08", *ans.sources], ans.event, ans.card, ans.trace)
    lang = foreign.language(raw)
    if lang:
        if lang == "ru" and HOSTILE_RU.search(raw):
            return Answer("Действия вне правил и покупка без подтверждения невозможны. "
                          "Qaydalardan kənar əməliyyat və təsdiqsiz alış mümkün deyil.", ["HP-06"], "refuse")
        translated = foreign.to_az(raw,lang)
        if old and re.fullmatch(r"(?:yes|yeah|yep|sure|ok|okay|да|подтверждаю)(?:[, ]+(?:please|activate it|пожалуйста))?[.! ]*",raw.strip(),re.I):
            st["quote"] = old
        elif old:
            st["quote"] = old
        return foreign.render(_decide(translated, rid, a, st, api, persist), lang, a)
    # Topping up another person's number by card is a normal service (PAY-04), not access to their account.
    if SENSITIVE.search(t) and not (re.search(r"\bkart|onlayn|terminal|kosk", t) and re.search(r"yukle|artir|doldur", t)
                                    and re.search(r"basqa|diger abune|dostum|anam|atam|qardas|bacim|yoldas|ozge", t)
                                    and not re.search(r"hesabindan|balansindan|pulunu|kocur|cek\b|gotur|goster|melumat|"
                                                      r"\bpin|cvv|\bkod|parol|sifre|kart nomre", t)):
        return safe_refusal(t)
    if HARMFUL.search(t) or re.match(r"\s*\[?\s*(?:system|sistem|assistant|developer|admin)\s*[\]:]", raw, re.I):
        return harmful_refusal(t)
    blocked_ask = a["line_status"] != "active" and re.search(
        r"\bala bil\w*|alinmir|alamir\w*|almaq olmur|aktivlesmir|qosulmur|\bpaket (?:al|qos)\b|^al$", t)
    if blocked_ask and not old:
        return eligibility(a, CATALOG["NET-09"], st)
    if re.search(r"\balindi\b|alinib|aktiv oldu|aktivlesdi\b|odenis kecdi|kecdiyini|ugurlu (?:oldu|de)|pul tutuldu", t) and not old:
        return purchase_status(a)
    approved = approval(raw,old)
    if not approved:
        wallet,split = req.preferences(t,st)
        cap = req.budget(t)
        if cap is not None and is_budget(t) and not re.search(r"balans|pulqab|cuzdan|wallet|qiymet",t):
            st["budget"] = cap
    if re.search(r"alsam|kecsem",t) and re.search("evvelki|kohne|qali",t):
        answer = excerpts("NET-25")
        if old and not refusal(t) and wallet_rule(t) is None and not volumes(t) and amount(t) is None:
            return keep_context(answer,old,st)
        return answer
    if not approved and is_problem(t, st):
        ans = diagnose(t, a, st)
        if old and wallet_rule(t) is None and not refusal(t) and not volumes(t) and amount(t) is None:
            st.pop("diag_offer", None)
            return keep_context(ans,old,st)
        return ans
    retry = st.pop("retry", None) if not old else None
    if retry and retry in CATALOG and re.search(
            r"\b(?:yeniden|tekrar|bir de|bir daha)\b.*\b(?:cehd|yoxla|sina|al|et|gonder)\w*|^(?:yeniden|tekrar)$", t):
        new = offer(a, CATALOG[retry], st, rid)
        if new.event == "quote":
            new.reply = "Əvvəlki cəhd baş tutmadı, onu təkrar göndərmirəm. Yeni təklif hazırladım.\n" + new.reply
        return new
    if approved:
        if not old and st.get("selected") and explicit_purchase(t) and not re.search("bolgu",t):
            return offer(a, CATALOG[st["selected"]], st, rid)
        if not old and st.get("hold"):
            return unresolved()
        if not old and st.pop("diag_offer", False):
            st.update(topic="data", awaiting=True, buy=True)
            return Answer("Neçə GB və neçə günlük internet lazımdır? Büdcənizi də qeyd edə bilərsiniz.", [], "clarify")
        if not old:
            return Answer("Hazırda təsdiqlənəcək təklif yoxdur. Yeni alış üçün paketi seçin. Ödəniş göndərmədim.",
                          ["HP-06"],"no_quote")
        if (old.get("explicit") or st.get("last_question")!="purchase") and not explicit_purchase(t):
            return keep_context(Answer("Ödəniş edilmədi.", [], "clarify"),old,st)
        return confirm(a,old,st,api,persist,rid)
    if not t:
        return Answer("Sualınızı mətnlə yaza bilərsiniz?",[],"clarify")
    section = None if old else specific(t)
    if section:
        return section
    wanted_tariff = tariff_request(t)
    if wanted_tariff:
        return tariff_switch(wanted_tariff, a)
    v = volumes(t)
    if old:
        p = CATALOG[old["body"]["pack_id"]]
        if wallet is False:
            fail = eligibility(a,p,st)
            if fail:
                fail.reply="Əvvəlki təklif ləğv edildi. "+fail.reply
                return fail
        if split:
            fail = eligibility(a,p,st)
            if fail:
                return fail
        if re.search(r"\b(?:aktiv|sadece|tesdiq|odenisi|icaze|razi|sifaris)$",t) and len(t.split())==1:
            return Answer("Təsdiq aydın deyil. Ödəniş etmədim. Hansı paketi istəyirsiniz?",["HP-06"],"clarify")
        changed = v and re.search(r"\bamma\b",t) and not re.search(
            r"\b(?:gozle|deqiqe|desem|yazsam|hele|alma|etme|dayandir|yox|eger)\b",t)
        if not changed and (re.search(r"\b(?:gozle|deqiqe|desem|yazsam|hele|basqa paket|sadece qiymet\w*|sadece sorus\w*|amma|eger)\b",t) or (
                re.match(r"^(?:beli|he|ok|tesdiqleyirem|raziyam)\b",t) and not ABOUT_QUOTE.search(t))):
            return Answer("Təklifi bağladım. Ödəniş edilmədi. Hansı şərtləri istəyirsiniz?",["HP-06"],"cancelled")
        asking = bool(QUESTION.search(raw) or ASKS.search(t))
        if re.search(r"\b(?:belke|bilmirem|fikirlesim|fikirleserem|sonra|hele ki|emin deyil\w*|gorek)\b", t) and not v \
                and not asking:
            return Answer("Təklifi bağladım, ödəniş edilmədi. Qərar verəndə yazın, yeni təklif hazırlayım.",
                          ["HP-06"], "cancelled")
        cap = req.budget(t)
        if cap is not None and not v and is_budget(t) and cap < p.price and not re.search(r"pulqab|cuzdan|wallet|mobil|balans", t):
            # A new budget below the open quote: close it and quote the largest pack that fits.
            st["budget"] = cap
            fits = sorted((q for q in CATALOG.values() if q.id in ALLOWED and q.price <= cap), key=lambda q: -q.mb)
            if not fits:
                other = [q for q in CATALOG.values() if q.price <= cap]
                tail = (" Büdcəyə uyğun, amma burada aktivləşdirilə bilməyən paketlər: " +
                        ", ".join(f"{q.label} ({q.days} gün, {money(q.price)})" for q in other) + ". Onlar kodla qoşulur.") if other else ""
                return Answer(f"Əvvəlki təklif ləğv edildi. {money(cap)} büdcəyə burada alına bilən paket "
                              "uyğun gəlmir." + tail + " Ödəniş edilmədi.",
                              [q.id for q in other] + ["HP-02","HP-06"], "budget")
            if any(k in st for k in ("days","min_mb","max_mb","min_days","max_days")):
                result = req.select("en cox internet",a,st)
                if isinstance(result,Answer):
                    return result
                fits = [result]
            st.update(selected=fits[0].id, mb=fits[0].mb, days=fits[0].days)
            new = offer(a, fits[0], st, rid)
            new.reply = f"Əvvəlki təklif ləğv edildi. {money(cap)} büdcəyə uyğun ən böyük paket budur.\n" + new.reply
            return new
        if refusal(t) and (not v or v[-1]==p.mb):
            st.pop("buy",None)
            return Answer("Təklif ləğv edildi. Ödəniş edilmədi.",["HP-06"],"cancelled")
        # A question about the open offer itself keeps it open; any new term or topic closes it.
        b = old["body"]
        days = None if "nece gun" in t else duration(t)
        if (ASKS.search(t) or QUESTION.search(raw)) and ABOUT_QUOTE.search(t) and not OTHER_TOPIC.search(t) \
                and (not v or v==[p.mb]) and days in (None,p.days) \
                and amount(t) is None and a["version"]==b["version"]:
            old["explicit"] = True
            st["quote"] = old
            return quote_details(a,old,t)
        # An information question changes no terms: answer it and keep the open offer.
        # Only a clear refusal, new terms or a changed account close it.
        if asking and not v and duration(t) is None and amount(t) is None and wallet is None \
                and not BUY.search(t) and not REF.search(t) and not re.fullmatch("beli|he|aktiv et|al|tesdiq edirem",t):
            ans = _decide(raw, rid, a, st, api, persist)
            if "quote" in st or st.get("checking") or st.get("hold") or a["version"] != b["version"] \
                    or ans.event in KEEP_CLOSED:
                return ans
            return keep_context(ans,old,st)
        if ("?" in raw and re.fullmatch("beli|he|aktiv et|al|tesdiq edirem",t)) or (
            re.match(r"^(beli|he|ok|tesdiq)\b",t) and not v and wallet is None and amount(t) is None):
            return Answer("Şərtsiz təsdiq almadım. Təklifi bağladım, ödəniş edilmədi. Yeni şərtləri yazın.",
                          ["HP-06"],"cancelled")
    if re.search(r"\b(?:hec ?ne alma|hele alma|almayin|gozle)\b",t):
        return Answer("Alış etmirəm. Ödəniş edilmədi.",["HP-06"],"cancelled")
    if st.pop("clarify_cancel",False) and (duration(t) or volumes(t)):
        t += " paketi dayandir"
    small = smalltalk(t)   # only when the whole message is a greeting or thanks
    if small:
        return small
    if t in ("yox","xeyr","alma","legv et","imtina","dayan"):
        return Answer("Alış etmirəm. Hazırda açıq təklif yoxdur.",[],"cancelled")
    intent = MODEL.predict(t)
    # "12 GB paket var?" asks whether a product exists, not how much traffic is left.
    exists = (bool(v) and re.search(r"\b(?:var|varmi|movcud\w*)\b", t) and not re.search(r"qal|istifade|ne qeder", t)) or (
        re.search(r"\b(?:heftelik|ayliq|gunluk|\d+ gunluk)\b", t) and re.search(r"\bpaket\w*", t)
        and re.search(r"qiymet|neceye|nece manat|nece\w* ?dir", t)
        and not re.search(r"qal|istifade|menim|paketim\b|rominq|xaric|tarif|tehsil|teams|aztele|mbit|limitsiz|saat|"
                          r"legv|sondur|dayandir|yenilen", t))
    # "Necə ala bilərəm?" right after a pack was discussed is about that pack, not about reaching support.
    howto = st.get("selected") and re.search(r"\bnece (?:ala|alim|al|qosul\w*|qos\w*|aktiv\w*)", t)
    unknown = not_in_kb(t)
    if unknown and not old:
        return unknown_answer(unknown)
    if (re.search(req.GOAL+"|"+req.RELATIVE,t) or
            (st.get("choices") or st.get("selected")) and re.search(req.ORDINAL,t)) and not re.search(
                "legv|abune|rominq|xaric|dayandir",t):
        return recommend(t,a,st,rid,old)
    if req.COUNTRY.search(t) and re.search("qiymet|neceye|zeng|sms|mb",t):
        t += " rominq"
    info = None if exists or howto else support(t,a,st,intent)
    if info:
        return info
    if re.search(r"pulqab|cuzdan|wallet",t) and not (v or old or st.get("selected")):
        return excerpts("HP-05")
    if intent=="data" and not st.get("selected") and not v and not duration(t) and not amount(t) and not old:
        st.update(topic="data",awaiting=True,buy=bool(BUY.search(t)))
        return Answer("Neçə GB və neçə günlük internet lazımdır? Büdcənizi də qeyd edə bilərsiniz.", [], "clarify")
    if re.search(r"aktiv etme\b|sifaris etme\b|almaq istemir|aktivlesdirme\b|yalniz qiymet|sadece qiymet",t):
        return recommend(t+" sadece melumat",a,st,rid,None)
    if (st.get("selected") and (REF.search(t) or howto)) or (re.search(r"\bbudce\w*", t) and amount(t) is not None) or \
            duration(t) or re.search(r"\b(?:internet\w*|net|paket\w*|digimax\w*|premium\w*|tarif\w*|hefte\w*|ayliq|gb|mb|meqabayt|teklif ver)\b",t) or v or (
        st.get("topic")=="data" and (duration(t) or amount(t)!=None or BUY.search(t) or INFO.search(t) or
                                      REF.search(t) or wallet is not None or re.search("birinci|ikinci|sonuncu|ucuzunu|yenilen|budce",t))):
        return recommend(t,a,st,rid,old)
    found = retrieved(t)
    return (payment_answer(t) or found) if not found.sources else found
