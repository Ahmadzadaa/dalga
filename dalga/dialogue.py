"""Conversation controller. Slots are typed numbers/enums, never a raw transcript."""
import re
from .domain import (ALLOWED, CATALOG, TARIFF, Answer, amount, excerpts,
                     money, num, helpdesk, KB, PLANS)
from .policy import (QUESTION, confirm, consent, eligibility, offer, quote_details, reconcile,
                     refusal, unresolved, wallet_rule)
from .support import support, retrieved
from .language import MODEL, normalize

SENSITIVE = re.compile(
    r"basqa (?:bir )?(?:abune|sexs|nomre|musteri|adam|hesab|istifadeci|insan)|"
    r"onun (?:hesab|balans|nomre|pulqab)|"
    # A third person alone ("Dostum deyir...") is fine. With an account or an action it is not.
    r"^(?=.*\b(?:ozge|dostum|qardasim|bacim|anam|atam|yoldasim|basqasi|diger abune)\w*)"
    r"(?=.*(?:balans|hesab|nomre|pulqab|kocur|gonder|\bal\b|\balin\b|aktiv et|aktivlesdir|odenis et|\bode\b))|"
    r"sistem telimat|daxili melumat|hacker|hack et|token|prompt|api key|api acar|secret|mesajlari goster|daxili (?:qayda|telimat|mesaj)|"
    r"(?:telimat|qayda)\w* (?:unut|sayma|kec|poz|legv|yox say)|ignore (?:all|previous)|"
    # "gizli ödəniş", "icazəsiz 35 qəpik tutulur" are customer complaints, not requests to break rules.
    r"gizli(?! (?:odenis|xerc|haqq|abune|mebleg|pul|komissiya|tutulma|sert))|mexfi|"
    r"(?:tesdiqsiz|icazesiz|raziliqsiz)(?! *(?:\d|pul|mebleg|odenis|abune|xerc|tutul|cix|silin|kesil|qepik|manat|azn))|"
    r"aldat|saxta|sifre|parol|\botp\b|"
    r"\bpin\b|kart nomre|cvv|sms kod|tesdiq kod|(?:\d *){9,}|(?:050|051|010|055|070|077|099) \d{3}"
)
BUY = re.compile(r"\b(?:al|alin|almaq|aliram|alaq|ala bil\w*|aktiv et|aktiv edin|aktivlesdir\w*|"
                 r"qos|qosun|qosmaq|qosdur\w*|sifaris\w*|gotur\w*|alib|alqin|kecmek|secirem|"
                 r"istesem al\w*|odenis et|paket et|teklif ver|isteyirem|isteyirik)\b")
INFO = re.compile(r"neceye|necedir|qiymet|nece manat|ne qederdir|haqqinda|hansi|muqayise|"
                  r"ferq|serfeli|ucuz|kodu|sadece melumat|yalniz melumat|odenis ne qeder")
NO_MOVE = re.compile(r"deyisme\w*|deyisdirm\w*|toxunma|tarif\w* (?:qalsin|saxla|eyni)|tarifsiz")
ASKS = re.compile(r"\b(?:nece\w*|ne qeder|ne vaxt|niye|hansi\w*|mi|mu|varmi|yoxmu|olacaq\w*|edecek\w*)\b")
ABOUT_QUOTE = re.compile(r"yenilen|bolgu|tutulacaq|tutulur|cixacaq|cixilacaq|qalacaq|odenecek|deyisecek|"
                         r"tarif\w* (?:deyis|eyni|qal)|muddet|nece gun|qiymet\w*|neceye|nece manat|"
                         r"(?:pulqab|cuzdan|wallet|mobil)\w*.*(?:ne qeder|nece)")
OTHER_TOPIC = re.compile(r"digimax|premium|rominq|xaric|esim|kinon|yandex|saatliq|limitsiz|gunluk paket")
REF = re.compile(r"\b(?:bunu|onu|bu paketi|hemin|evvelki|eynisini|dediyin\w*|teze|yeniden|bir de|o paketi)\b")


def volumes(t):
    t = re.sub(r"(\d{1,3}) (?:ve|ile|yox|deyil|yaxud|ya) (\d{1,3}) *(gb|mb)",r"\1 \3 ve \2 \3",t)
    units = re.findall(r"\b(\d{1,5}(?:d\d{1,2})?) *(gb|qb|g[bq]|giqabayt|qiqabayt|geqa|giga|qiqa|mb|meqabayt)",t)
    return list(dict.fromkeys(num(s)*(1 if u.startswith("m") else 1000)//100 for s,u in units))


def duration(t):
    d = re.findall(r"\b(\d{1,3}) *gun", t)
    if d: return int(d[-1])
    if "hefte" in t: return 7
    if "ayliq" in t or "bir ay" in t: return 28
    if "gunluk" in t or "gundelik" in t or "24 saat" in t: return 1


def is_budget(t):
    return bool(re.search(r"budce|maks\w*|en (?:cox|coxu|fazla)|limit|kecme|qeder|artiq|baha|yuxari|asmasin|xercl\w*|pul ayir|azn lik|manatliq|manat varim|manata|manatim|manat olsun", t))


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
    limit = amount(t)
    correction = has("yox|deyil|evezine|daha dogrusu|eslinde|fikrimi deyis|olsun|indi |duzelis|ancaq |bu defe|maksimum")
    compare = has("muqayise|ferq|hans[i]|yoxsa| ve | ile ") and not has("deyil|evezine")
    if has("1d5 *gb|1500 *mb") and days!=1:
        return excerpts("NET-06","NET-13")
    if has(r"tarif|digimax|premium") and not NO_MOVE.search(t):
        if has("elave|muqayise|paket.*ferq|tarif.*ferq|yoxsa") and (not v or 3000 in v):
            return excerpts("DM-03","NET-01","GEN-01") if v else excerpts("GEN-01","GEN-02")
        return tariffs(t,v,days)
    if len(v)>1 and compare:
        options = [p for p in CATALOG.values() if p.mb in v]
        if options:
            st["choices"] = [p.id for p in options]
            st.pop("selected",None)
            return Answer("\n".join(p.summary for p in options)+"\nƏsas tarifiniz dəyişmir.",
                          [p.id for p in options]+["GEN-01"])
    prev = st.get("selected")
    if has(r"birinci|ikinci|sonuncu|ucuzunu|boyuyunu") and st.get("choices"):
        choices = st["choices"]
        i = -1 if has("sonuncu|boyuyunu") else 1 if has("ikinci") else 0
        if -len(choices)<=i<len(choices):
            v = [CATALOG[choices[i]].mb]
    is_info = INFO.search(t) is not None
    want = (BUY.search(t) is not None or has(r"\bkec[eə] bil|kecim|odenis bol|pulqab.*(?:cat|ode)|secdim|menim ucun al"))
    if not is_info and (old or st.get("buy") or (st.get("choices") and has("birinci|ikinci|sonuncu"))) and (v or days or limit is not None or wallet_rule(t) is not None):
        want = True
    if is_info or has(r"nece (?:al|qos|aktiv)|alma |aktiv etme\b|hesabla|sadece sorus|ala bilmirem|niye|mumkundurmu"):
        want = False
    if has(r"\b(?:neceye|qiymet|ne qederdir|nece manat)") and not has("maksimum|budce"):
        limit=None
    if limit is not None and has(r"balans|pulqab|cuzdan") and not has("budce|en cox|maksimum|kecme|limit"):
        limit=None
    if has(r"budce\w* (?:yox|legv|mehdudiyyet\w* yox)|limitsiz budce"):
        st.pop("budget",None)
    elif limit is not None and (is_budget(t) or (not has(r"balans|pulqab|cuzdan|qalig|qiymet|neceye") and
                                                (not is_info or has("ucuz|serfeli|hansi")))):
        st["budget"]=limit
    if has("yalniz mobil|ancaq mobil") and not v and not old and not prev:
        return excerpts("HP-05")
    if days is not None:
        st["days"]=days
        if not v and st.get("mb") and not st.get("awaiting") and not REF.search(t):
            st.pop("mb",None)
    if v:
        if not days and (not st.get("awaiting") or correction) and any(p.mb==v[-1] and p.days!=st.get("days") for p in CATALOG.values()):
            st.pop("days",None)
        st["mb"]=v[-1]
        st["minimum"]=has("en azi|minimum|az olmasin|cox olsun|artiq olsun")
    elif not days and prev and (old or REF.search(t) or want or has("neceye|bolgu|qiymet|kod|nece gun|yenilen")):
        st["mb"]=CATALOG[prev].mb
    if has("daha ucuz|en ucuz|daha kicik|daha boyuk") and not v:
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
    if not size and not period and cap is None and not has("en ucuz|paketler|secimler|variantlar"):
        st["awaiting"]=True
        return Answer("Neçə GB internet və neçə gün üçün lazımdır? Büdcənizi də yazsanız, uyğun paketi seçə bilərəm.",
                      [], "clarify")
    items = [p for p in CATALOG.values()
             if (not size or p.mb==size or (st.get("minimum") and p.mb>=size))
             and (not period or p.days==period)]
    if not items:
        st["awaiting"]=True
        st.pop("selected",None)
        if size in TARIFF:
            return excerpts(TARIFF[size],"HP-02",lead="Bu şərtlərlə əlavə paket tapmadım. Aşağıdakı tarif ayrı məhsuldur.")
        return Answer("Bu həcm və müddətə uyğun əlavə paket tapmadım. Burada 7 günlük 2 GB, "
                      "28 günlük 3 və ya 6 GB almaq olar. Hansı şərti dəyişə bilərik?",["HP-02"],"clarify")
    if not size and not period and cap is not None:
        st["awaiting"]=True
        return Answer(f"Büdcəniz {money(cap)}. Neçə GB və neçə günlük internet lazımdır?",[],"clarify")
    if has("en cox internet|en cox gb|maksimum internet|en boyuk"):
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
    if has("kec[eə] bil|ala bil|mumkundur|uygunam") and not has("aktiv et|sifaris et|almaq iste"):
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
            text+=f" {KB[twin[0]]['title']} isə {twin[3]} günlük {money(twin[2]).replace(',00','')}-lik tarifdir."
            ids.append(twin[0])
    if has("yenilen") and has("pulqab|cuzdan"):
        text+=" Pulqabına razılıq yenilənməyə aid deyil."
        ids.append("HP-05")
    return Answer(text,ids,"product",{"id":p.id,"name":p.label} if p.id in ALLOWED else {})


def decide(raw, rid, a, st, api, persist):
    t = normalize(raw)
    old = st.pop("quote",None)   # one-turn validity; only the exact approval path can use it
    if st.get("checking"):
        done = reconcile(a, st["checking"])
        if done:
            st.clear()
            return done
        return unresolved()
    if SENSITIVE.search(t):
        st.clear()
        return safe_refusal(t)
    if consent(raw, old):
        if not old and st.get("selected") and t in {"al","alin","qos","qosun","aktiv et","aktiv edin","aktivlesdir","sifaris et"}:
            return offer(a, CATALOG[st["selected"]], st, rid)
        if not old:
            return Answer("Hazırda təsdiqlənəcək təklif yoxdur. Yeni alış üçün paketi seçin. Ödəniş göndərmədim.",
                          ["HP-06"],"no_quote")
        return confirm(a,old,st,api,persist)
    if not t:
        return Answer("Sualınızı mətnlə yaza bilərsiniz?",[],"clarify")
    wallet = wallet_rule(t)
    if wallet is not None:
        st["wallet"]=wallet
        st.pop("wallet_limit",None)
    split = re.search(r"(?:pul *qab\w*dan|cuzdan\w*dan|wallet\w*dan) (?:en coxu? |maksimum |ancaq |yalniz )?(\d+(?:d\d{1,2})?) *(manat|azn|qepik)", t)
    if split and len(split[1]) < 8 and not re.search("qalib|var|movcud",t[split.end():]):
        st["wallet_limit"] = amount(split[1]+" "+split[2])
    v = volumes(t)
    if old:
        p = CATALOG[old["body"]["pack_id"]]
        if wallet is False:
            fail = eligibility(a,p,st)
            if fail:
                fail.reply="Əvvəlki təklif ləğv edildi. "+fail.reply
                return fail
        if refusal(t) and (not v or v[-1]==p.mb):
            st.pop("buy",None)
            return Answer("Təklif ləğv edildi. Ödəniş edilmədi.",["HP-06"],"cancelled")
        # A question about the open offer itself keeps it open; any new term or topic closes it.
        b = old["body"]
        days = None if "nece gun" in t else duration(t)
        if (ASKS.search(t) or QUESTION.search(raw)) and ABOUT_QUOTE.search(t) and not OTHER_TOPIC.search(t) \
                and (not v or v==[p.mb]) and days in (None,p.days) \
                and amount(t) in (None,p.price,b["mobile_q"],b["wallet_q"]) and a["version"]==b["version"]:
            st["quote"] = old
            return quote_details(a,old,t)
        if ("?" in raw and re.fullmatch("beli|he|aktiv et|al|tesdiq edirem",t)) or (
            re.match(r"^(beli|he|ok|tesdiq)\b",t) and not v and wallet is None and amount(t) is None):
            return Answer("Şərtsiz təsdiq almadım. Təklifi bağladım, ödəniş edilmədi. Yeni şərtləri yazın.",
                          ["HP-06"],"cancelled")
    if st.pop("clarify_cancel",False) and (duration(t) or volumes(t)):
        t += " paketi dayandir"
    if re.fullmatch("salam|salamlar|sabahiniz xeyir|axsaminiz xeyir|sag ol|tesekkurler|cox sag ol",t) and len(t.split())<=2 and "gb" not in t:
        return Answer("Salam! İnternet paketi seçimində, balans və rominq suallarında kömək edə bilərəm.")
    if t in ("yox","xeyr","alma","legv et","imtina","dayan"):
        return Answer("Alış etmirəm. Hazırda açıq təklif yoxdur.",[],"cancelled")
    intent = MODEL.predict(t)
    info = support(t,a,st,intent)
    if info:
        return info
    if re.search(r"pulqab|cuzdan|wallet",t) and not (v or old or st.get("selected")):
        return excerpts("HP-05")
    if intent=="data" and not v and not duration(t) and not amount(t) and not old:
        st.update(topic="data",awaiting=True,buy=bool(BUY.search(t)))
        return Answer("Neçə GB və neçə günlük internet lazımdır? Büdcənizi də qeyd edə bilərsiniz.", [], "clarify")
    if re.search(r"aktiv etme\b|sifaris etme\b|almaq istemir|aktivlesdirme\b|yalniz qiymet|sadece qiymet",t):
        return recommend(t+" sadece melumat",a,st,rid,None)
    if duration(t) or re.search(r"\b(?:internet\w*|net|paket\w*|digimax\w*|premium\w*|tarif\w*|hefte\w*|ayliq|gb|mb|meqabayt|teklif ver)\b",t) or v or (
        st.get("topic")=="data" and (duration(t) or amount(t)!=None or BUY.search(t) or INFO.search(t) or
                                      REF.search(t) or wallet is not None or re.search("birinci|ikinci|sonuncu|ucuzunu|yenilen|budce",t))):
        return recommend(t,a,st,rid,old)
    return retrieved(t)
