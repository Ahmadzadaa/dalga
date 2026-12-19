"""Only this module can construct a quote or consume consent. No model authority."""
import re
import time
from .domain import ALLOWED, CATALOG, KB, Answer, balances, helpdesk, money, norm, num, receipt_pack

QUOTE_TTL = 300
QUESTION = re.compile(r"[?？¿؟❓❔]")
YES = r"beli|hee?|ok(?:ay|ey)?|oldu|olsun|davay(?:te)?|yaxsi|raziyam|raziyiq|tamam|elbette|elbetde|tesdiqleyirem|tesdiqleyirik|tesdiq edir(?:em|ik)|qebul edirem|icaze verirem"
COMMAND = r"sadece (?:et|ele|edin|eleyin)|al|alin|alaq|aktiv (?:et|edin|ele|eleyin|edek)|aktivlesdir(?:in|ek)?|qos(?:un|dur)?|sifaris et|ode(?:yin)?|davam et|tesdiqle"
APPROVAL = re.compile(rf"\b(?:{YES}|{COMMAND})\b")
NUMBER = r"\d{1,5}(?:d\d{1,2})?"
CASH = rf"({NUMBER}) *(manatliq|manat|azn|qepik)"
SOURCE = r"((?:mobil )?balans(?:im)?dan|pulqabi[mn]dan|cuzdan(?:im)?dan)"
TERM = re.compile(rf"\b(?:({NUMBER}) plus ({NUMBER}) bolgusu|"
                  rf"{SOURCE} {CASH}|{CASH} {SOURCE}|"
                  rf"({NUMBER}) *(gb|mb|gunluk|gun|manatliq|manat|azn|qepik))\b")
POLITE = re.compile(r"\b(?:bir de sorusma(?:yin)?|daha sorusma(?:yin)?|sorusma(?:yin)?|zehmet olmasa|xahis edirem|lutfen|cox sag olun|tesekkurler|buyurun|salam)\b")
OBJECT = re.compile(r"\b(?:bu|hemin|o|paketi|paket|teklifi|alisi|odenisi|onu|bunu|ile|indi|derhal|mene|men|ucun|"
                    r"internet|interneti|elave|i|u|ni|nu|liq|lik|luq|luk|dediyin|dediyiniz|gosterilen|"
                    r"bolgu|bolgunu|bolgusu|bolguyle|sertlerle|qaydada|kimi|ve)\b")


def explicit_purchase(t):
    return bool(re.search(rf"\b(?:{COMMAND}|alisi tesdiq\w*|odenisi tesdiq\w*|bolgu\w*)\b", t))


def approval(raw, quote=None):
    """Parse the entire utterance. Unconsumed words or numbers veto the approval."""
    if re.search(r"[^a-zA-ZəƏıİöÖüÜşŞçÇğĞ0-9\s.,!₼+👍-]|[-]\s*\d|\.{2}|[a-zA-Z]\d|\dd\d",raw):
        return False
    if re.search(r"(?<!\d)[.,]\d|\d[.,](?!\d)|\bve\s*$",raw,re.I):
        return False
    t = norm(raw.replace("+"," plus ").replace("₼"," manat "))
    if t.endswith(" ve") or not APPROVAL.search(t) or "plus" in raw.lower() or raw.count("+")>1:
        return False
    if re.search(r"\d",t) and (not quote or not re.search(rf"\b(?:{YES})\b",t)):
        return False
    if quote:
        b = quote["body"]
        p = CATALOG[b["pack_id"]]
        expected = dict(mobile=b["mobile_q"],wallet=b["wallet_q"],price=p.price,
                        data=p.mb,days=p.days*100)
        seen = {}

        def consume(m):
            left,right,s1,n1,u1,n2,u2,s2,n,u = m.groups()
            if left:
                fields = {"mobile":num(left),"wallet":num(right)}
            elif s1 or s2:
                role = "mobile" if "balans" in (s1 or s2) else "wallet"
                n,u = n1 or n2,u1 or u2
                if u=="manatliq":
                    return " invalid "
                fields = {role:num(n)}
            elif u in ("gb","mb"):
                fields = {"data":num(n)*10 if u=="gb" else num(n)//100}
                if u=="mb" and "d" in n:
                    return " invalid "
            elif u.startswith("gun"):
                fields = {"days":num(n)}
            else:
                fields = {"price":num(n)}
            if u=="qepik":
                if "d" in n:
                    return " invalid "
                fields = {key:int(n) for key in fields}
            if any(k in seen or expected[k]!=v for k,v in fields.items()):
                return " invalid "
            seen.update(fields)
            return " "

        t = TERM.sub(consume,t)
        if "+" in raw and not {"mobile","wallet"} <= seen.keys():
            return False
        if "mobile" in seen and b["wallet_q"] and "wallet" not in seen:
            return False
        if b["wallet_q"] and "wallet" not in seen:
            t = re.sub(r"\bpulqabi[mn]dan (?:da )?istifade (?:et|edin)\b"," ",t)
    if re.search(r"\b(?:alisi|odenisi|paketi|teklifi)$",t) and not re.search(r"\b(?:al|qos|aktivlesdir|tesdiqleyirem|ode)\b",t):
        return False
    return not OBJECT.sub(" ",POLITE.sub(" ",APPROVAL.sub(" ",t))).strip()


def consent(raw, quote=None):
    return bool(quote and quote.get("expires",0)>time.time() and approval(raw,quote))


def refusal(t):
    return bool(re.search(r"\b(yox|xeyr|lazim deyil|istemirem|hec ne etme|imtina\w*|fikrimi deyis\w*|almiram|alma|almayin|"
                          r"tesdiq etmir\w*|raz[i]? deyil\w*|dayan|vaz kec\w*|geri gotur\w*|"
                          r"(?:aktiv|davam|istifade|odenis|sifaris) etm[eiy]\w*|aktivlesdirme\w*|"
                          r"qosma\w*|toxunma\w*|tutma\w*|cekme\w*|legv et\w*|pul cixma\w*)\b", t))


def wallet_rule(t):
    if re.search(r"yalniz (?:mobil|esas|balans)|ancaq (?:mobil|balans)|tekce (?:mobil|balans)|"
                 r"pul *qabi\w*siz|(?:pul *qab|cuzdan|wallet|kise)\w*.*(?:deymeden|deyme|el vurma|toxunmadan|istifade etmeden|etme|isletme|olma|tesdiq etmi|toxunma|tutma|istemi|cekme|odenme|odeme|cixma|yox|deyil|qadagan|olmasin)", t):
        return False
    if re.search(r"(?:pul *qab|cuzdan|wallet)\w*.*(?:istifade et|olar|raziyam|icaze|ode|istifade ede|tut|islet)", t):
        return True
    return None


def eligibility(a, p, pref):
    if a["line_status"] != "active":
        return Answer("Xətt birtərəfli bağlıdır. Balansınız kifayət etsə də, paket almaq olmur. "
                      "Ən azı 1 AZN yükləyin, sonra xəttin statusunu və balansı yenidən yoxlayın. "
                      "Ödəniş edilmədi.", ["LINE-03","LINE-04"], "blocked")
    if p.id not in ALLOWED:
        return Answer(p.summary + " Burada yalnız 2, 3 və 6 GB əlavə paketlərini aktivləşdirmək mümkündür. "
                      "Heç bir ödəniş edilmədi.", [p.id,"HP-02"], "unsupported")
    if a["packs"]:
        last = a["packs"][-1]
        if CATALOG[last["pack_id"]].mb > p.mb and last["used_pct"] < 95:
            return Answer(f"Son əlavə paketinizin {last['used_pct']}%-i istifadə olunub. Daha kiçik paket "
                          "üçün ən azı 95% lazımdır. Hazırda keçid mümkün deyil. Ödəniş edilmədi.",
                          ["NET-24"], "usage")
    cap = pref.get("budget")
    if cap is not None and p.price > cap:
        return Answer(f"{p.label} üçün qiymət {money(p.price)}-dir. Bu, {money(cap)} büdcənizi "
                      f"{money(p.price-cap)} aşır. Ödəniş edilmədi.", [p.id, "HP-04"], "budget")
    w = max(0, p.price-a["mobile_q"])
    if w and pref.get("wallet") is False:
        return Answer(f"Pulqabından istifadə etmirəm. {p.label} üçün mobil balansda {money(w)} çatmır. "
                      f"Ödəniş edilmədi. Mobil balansı ən azı {money(w)} artırın və ya pulqabından istifadəyə icazə verin.",
                      [p.id,"HP-05"], "wallet_denied")
    if w > pref.get("wallet_limit", w):
        return Answer(f"Bu alış üçün pulqabından {money(w)} lazımdır. Bu, qeyd etdiyiniz "
                      f"{money(pref['wallet_limit'])} həddini aşır. Təklif yaratmadım, ödəniş edilmədi.",
                      [p.id,"HP-05"],"wallet_limit")
    if w > a["wallet_q"]:
        total = a["mobile_q"] + a["wallet_q"]
        return Answer(f"{p.label} paketinin qiyməti {money(p.price)}, iki balansın cəmi {money(total)}. "
                      f"{money(p.price-total)} çatmır. Ödəniş edilmədi. Paketi almaq üçün balansı ən azı "
                      f"{money(p.price-total)} artırın.", [p.id,"HP-05"], "insufficient")


def offer(a, p, pref, rid):
    pref.pop("quote",None)
    if pref.get("hold") or pref.get("checking"):
        return unresolved()
    blocked = eligibility(a, p, pref)
    if blocked:
        return blocked
    m = min(a["mobile_q"], p.price)
    w = p.price-m
    body = dict(quote_request_id=rid, pack_id=p.id, version=a["version"], mobile_q=m, wallet_q=w)
    pref["quote"] = {"body": body, "expires": time.time()+QUOTE_TTL,
                     "before": [a["mobile_q"], a["wallet_q"], a["tariff"]]}
    pref["quote"]["packs"] = [dict(item) for item in a["packs"]]
    ids = [p.id, "GEN-01","HP-05","HP-06"]
    text = p.summary + " Əsas tarif dəyişmir."
    if a["packs"]:
        ids.extend(["NET-24","NET-25"])
        last = a["packs"][-1]
        if CATALOG[last["pack_id"]].mb > p.mb:
            text += f" İstifadə {last['used_pct']}%-dir, 95% şərti ödənir."
        text += " Yalnız son alınan paket yenilənəcək."
    text += f"\nMobil balansdan {money(m)}, pulqabından {money(w)} tutulacaq."
    if w:
        text += " Pulqabına razılıq yalnız bu alışa aiddir."
    text += "\nBu bölgü ilə paketi aktivləşdirməyi təsdiqləyirsiniz?"
    return Answer(text, ids, "quote", dict(name=p.label, days=p.days, price=p.price, mobile=m, wallet=w))


def quote_details(a, op, t):
    """Answer a question about the open quote from its stored terms, then ask for approval again."""
    b = op["body"]
    p = CATALOG[b["pack_id"]]
    m, w = b["mobile_q"], b["wallet_q"]
    parts, ids = [], [p.id, "HP-06"]
    if re.search(r"qiymet|neceye|nece manat|muddet|nece gun", t):
        parts.append(p.summary)
        ids.append(p.id)
    if "yenilen" in t:
        parts.append(f"Avtomatik yenilənmə dayandırılmasa, paket hər {p.days} gündən bir yenilənir. "
                     "Pulqabına verdiyiniz razılıq yalnız bu alışa aiddir, gələcək yenilənmələrə şamil edilmir.")
        ids += [p.id, "HP-05"]
        if re.search(r"dayandir|sondur|legv|imtina|kesmek|nece|stop", t):
            stop = {7: "NET-10", 28: "NET-07", 1: "NET-14"}.get(p.days)
            if stop:
                parts.append(KB[stop]["text"])
                ids.append(stop)
    if re.search(r"tarif|deyisecek", t):
        parts.append("Əsas tarifiniz dəyişmir, əlavə paket onunla yanaşı işləyir.")
        ids.append("GEN-01")
    if re.search(r"pulqab|cuzdan|wallet|mobil|bolgu|tutul|cix|qalacaq|odenecek", t) or not parts:
        parts.append(f"Mobil balansdan {money(m)}, pulqabından {money(w)} tutulacaq. Alışdan sonra mobil "
                     f"balansda {money(a['mobile_q']-m)}, pulqabında {money(a['wallet_q']-w)} qalacaq.")
        ids += ["HP-05"] if w else []
    parts.append(f"\nTəklif hələ qüvvədədir: {p.label}, {p.days} gün, {money(p.price)}. "
                 "Bu bölgü ilə paketi aktivləşdirməyi təsdiqləyirsiniz?")
    return Answer(" ".join(parts).replace(" \n", "\n"), ids, "quote",
                  dict(name=p.label, days=p.days, price=p.price, mobile=m, wallet=w))


def completed(state, pack):
    restrictions = {k:state[k] for k in ("wallet","wallet_limit","budget","preserve_tariff") if k in state}
    state.clear()
    state.update(restrictions,selected=pack)


def reconcile(a, op):
    """Require a matching receipt AND resulting balances. Never retry a debit here."""
    b = op["body"]
    p = CATALOG[b["pack_id"]]
    r = a.get("last_receipt") or {}
    m, w, tariff = op["before"]
    if (receipt_pack(a)==p and r.get("request_id")==op.get("confirmation")
            and r.get("quote_request_id") == b["quote_request_id"] and r.get("pack_id") == p.id
            and r.get("paid_mobile_q") == b["mobile_q"] and r.get("paid_wallet_q") == b["wallet_q"]
            and r.get("price_q") == p.price and r.get("days") == p.days
            and r.get("version") == a["version"] == b["version"]+1
            and a["mobile_q"] == m-b["mobile_q"] and a["wallet_q"] == w-b["wallet_q"]
            and a["tariff"] == tariff and a["packs"] and a["packs"][-1]["pack_id"] == p.id
            and a["packs"][-1]["auto_renew"] and not any(x["auto_renew"] for x in a["packs"][:-1])
            and [x["pack_id"] for x in a["packs"][:-1]] == [x["pack_id"] for x in op.get("packs",[])]):
        return Answer(f"{p.label} internet paketi {p.days} günlük aktivləşdirildi. "
                      f"Ödənildi — {money(p.price)}. Tarif dəyişmədi.\n" + balances(a),
                      [p.id,"HP-07"], "purchased")


def unresolved():
    return helpdesk("Paket alışının nəticəsini və son ödənişi yoxlamağınızı xahiş edirəm.",
                    "Alışın nəticəsini təsdiqləyə bilmirəm. Təkrar ödəniş göndərmirəm.", ["HP-07"])


def confirm(a, op, state, api, persist, rid=None):
    b = op["body"]
    p = CATALOG[b["pack_id"]]
    if (not rid or rid == b["quote_request_id"] or state.get("hold") or state.get("checking")
            or b["mobile_q"] != min(op["before"][0],p.price)
            or b["wallet_q"] != p.price-b["mobile_q"]):
        return unresolved()
    if (time.time() >= op["expires"] or a["version"] != b["version"] or op.get("packs") != a["packs"]
            or op["before"] != [a["mobile_q"], a["wallet_q"], a["tariff"]]):
        # The account was read again for this "yes" and differs from the quote: never send the old
        # quote. Explain a block or shortfall, otherwise quote again with the current balances.
        lead = ("Hesabınız təklifdən sonra dəyişib, köhnə təklifi göndərmədim. Ödəniş edilmədi."
                if a["version"] != b["version"] or op.get("packs") != a["packs"] or op["before"] != [a["mobile_q"], a["wallet_q"], a["tariff"]]
                else "Təklifin vaxtı bitib, onu göndərmədim. Ödəniş edilmədi.")
        # The new quote is given in this message, so it carries this message's request_id.
        new = offer(a, p, state, rid or op["body"]["quote_request_id"])
        new.reply = lead + ("\nCari hesaba görə yeni təklif:\n" if new.event == "quote" else " ") + new.reply
        if new.event != "quote":
            new.sources = list(dict.fromkeys(new.sources + ["HP-06"]))
        return new
    blocked = eligibility(a, p, state)
    if blocked:
        return blocked
    # Write-ahead fence across a process crash. Only GET may resolve an uncertain result.
    op["confirmation"] = rid
    state["phase"] = "PROCESSING"
    state["checking"] = op
    persist()
    code, data = api.activate(b)
    state["phase"] = "VERIFYING_TRANSACTION"
    current = api.read()
    if current and current["account_id"] != a["account_id"]:
        return unresolved()
    if current:
        a.update(current)
        success = reconcile(a, op)
        if success:
            completed(state,p.id)
            return success
    if code in (400,401,409,422) and data.get("error") in {
            "activation_rejected","stale_quote","usage_below_95","line_blocked","insufficient_funds",
            "wrong_split","unsupported_pack","bad_body","bad_json","bad_length","invalid_turn","prior_quote_required"}:
        state.pop("checking", None)
        reasons = {"activation_rejected": "Hesab xidməti alışı rədd etdi.",
                   "stale_quote": "Hesab dəyişdiyi üçün təklif köhnəlib.",
                   "usage_below_95": "Kiçik paket üçün 95% həddi ödənmir.",
                   "line_blocked": "Xətt bağlıdır.", "insufficient_funds": "Vəsait kifayət etmir."}
        lead = reasons.get(data.get("error"), "Hesab xidməti sorğunu qəbul etmədi.")
        state["retry"] = p.id   # "Yenidən cəhd et" may open a NEW quote for this pack; never re-sends the old one
        return Answer(lead+" Ödəniş baş tutmadı. Əvvəlki təklif bağlandı. "
                      "Yenidən almaq üçün yeni təklif və təsdiq lazımdır." +
                      (("\n"+balances(a)) if current else ""), ["HP-07","HP-06"], "rejected")
    return unresolved()
