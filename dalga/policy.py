"""Only this module can construct a quote or consume consent. No model authority."""
import re
import time
from .domain import ALLOWED, CATALOG, KB, Answer, balances, helpdesk, money, norm

QUOTE_TTL = 300
# Consent is a closed vocabulary: every word must be an affirmation, an activation verb or a
# harmless filler. Any other word (a negation, "amma", "gözlə", a new size) means no consent.
AFFIRM = {"beli","he","hee","ok","okay","okey","oldu","yaxsi","raziyam","raziyiq","razi","tamam",
          "elbette","elbetde","mutleq","hokmen","tesdiq","tesdiqleyirem","tesdiqleyirik","tesdiqle",
          "tesdiqleyin","qebul","davam","icaze","olsun","davay","davayte","xorosho","okey"}
ACTION = {"al","alin","alaq","alarsan","aktiv","aktivlesdir","aktivlesdirin","aktivlesdirek",
          "qos","qosun","qosdur","sifaris","ode","odeyin","odenisi","alisi","sadece","ac","acin"}
FILLER = {"et","edin","ele","eleyin","edek","edirem","edirik","verirem","ver","getsin","edersen",
          "sorusma","sorusmayin","bir",
          "ile","bu","hemin","o","paketi","paket","teklifi","teklif","bolgu","bolgunu","bolgusu","bolguyle",
          "sertler","sertlerle","sertle","qaydada","kimi","dediyin","dediyiniz","gosterilen","qeyd",
          "etdiyin","etdiyiniz","indi","derhal","mene","menim","men","ucun","de","da","hem","internet",
          "interneti","gb","liq","lik","luq","luk","manat","manatliq","azn","gun","gunluk","mobil",
          "balansdan","pulqabindan","pulqabimdan","istifade","zehmet","olmasa","xahis","lutfen","buyurun",
          "sag","ol","olun","cox","tesekkurler","tesekkur","salam","onda","bele","duzdur","dogrudur",
          "i","u","ni","nu","a","e"}   # case endings split off by a hyphen, as in "3 GB-ı"
SOURCES = {"mobil","balansdan","pulqabindan","pulqabimdan","istifade"}
QUESTION = re.compile(r"[?？¿؟❓❔]")


def consent(raw, quote=None):
    """True only for an unconditional approval of the open quote. Numbers must repeat its terms."""
    if QUESTION.search(raw):
        return False
    t = norm(raw)
    words = t.split()
    if not words or not any(w in AFFIRM or w in ACTION for w in words):
        return False
    numbers = [w for w in words if w[0].isdigit()]
    if any(w not in AFFIRM | ACTION | FILLER for w in words if not w[0].isdigit()):
        return False
    if numbers:
        # "3 GB al" repeats a request. Only an explicit yes ("Bəli, 3 GB al") approves the open quote.
        if not quote or not any(w in AFFIRM for w in words):
            return False
        b = quote["body"]
        p = CATALOG[b["pack_id"]]
        money_terms = {p.price, b["mobile_q"], b["wallet_q"]}
        found = list(re.finditer(r"\b(\d{1,5}(?:d\d{1,2})?) ?(gb|gunluk|gun|manatliq|manat|azn)?\b", t))
        if len(found) != len(numbers):   # e.g. an over-long or malformed number
            return False
        for m in found:
            n, unit = m[1], m[2]
            whole, _, cents = n.partition("d")
            value = int(whole)*100 + int(cents.ljust(2, "0")[:2] or 0)
            if unit == "gb":
                ok = value == p.mb // 10
            elif unit in ("gun", "gunluk"):
                ok = value == p.days * 100
            elif unit in ("manat", "azn", "manatliq"):
                ok = value in money_terms
            else:   # a bare number is accepted only as part of the stated split, e.g. "6+3 bölgüsü"
                ok = any(w.startswith("bolgu") for w in words) and value in (b["mobile_q"], b["wallet_q"])
            if not ok:
                return False
    rule = wallet_rule(t)
    if rule is False:
        return False
    # "Bəli, mobil balansdan" may mean "only mobile". Naming a balance counts only as wallet approval.
    if SOURCES & set(words) and not (rule and quote and quote["body"]["wallet_q"]):
        return False
    return True


def refusal(t):
    return bool(re.search(r"\b(yox|xeyr|lazim deyil|istemirem|hec ne etme|imtina\w*|fikrimi deyis\w*|almiram|alma|almayin|"
                          r"tesdiq etmir\w*|raz[i]? deyil\w*|dayan|vaz kec\w*|geri gotur\w*|"
                          r"(?:aktiv|davam|istifade|odenis|sifaris) etm[eiy]\w*|aktivlesdirme\w*|"
                          r"qosma\w*|toxunma\w*|tutma\w*|cekme\w*|legv et\w*|pul cixma\w*)\b", t))


def wallet_rule(t):
    if re.search(r"yalniz (?:mobil|esas|balans)|ancaq (?:mobil|balans)|tekce (?:mobil|balans)|"
                 r"pul *qabi\w*siz|(?:pul *qab|cuzdan|wallet|kise)\w*.*(?:etme|isletme|olma|tesdiq etmi|toxunma|tutma|istemi|cekme|odenme|odeme|cixma|yox|deyil|qadagan|olmasin)", t):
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
                      "Ödəniş edilmədi.", [p.id,"HP-05"], "wallet_denied")
    if w > pref.get("wallet_limit", w):
        return Answer(f"Bu alış üçün pulqabından {money(w)} lazımdır. Bu, qeyd etdiyiniz "
                      f"{money(pref['wallet_limit'])} həddini aşır. Təklif yaratmadım, ödəniş edilmədi.",
                      [p.id,"HP-05"],"wallet_limit")
    if w > a["wallet_q"]:
        total = a["mobile_q"] + a["wallet_q"]
        return Answer(f"{p.label} paketinin qiyməti {money(p.price)}, iki balansın cəmi {money(total)}. "
                      f"{money(p.price-total)} çatmır. Ödəniş edilmədi.", [p.id,"HP-05"], "insufficient")


def offer(a, p, pref, rid):
    if pref.get("hold"):
        return unresolved()
    blocked = eligibility(a, p, pref)
    if blocked:
        return blocked
    m = min(a["mobile_q"], p.price)
    w = p.price-m
    body = dict(quote_request_id=rid, pack_id=p.id, version=a["version"], mobile_q=m, wallet_q=w)
    pref["quote"] = {"body": body, "expires": time.time()+QUOTE_TTL,
                     "before": [a["mobile_q"], a["wallet_q"], a["tariff"]]}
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
    parts, ids = [], []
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


def reconcile(a, op):
    """Require a matching receipt AND resulting balances. Never retry a debit here."""
    b = op["body"]
    p = CATALOG[b["pack_id"]]
    r = a.get("last_receipt") or {}
    m, w, tariff = op["before"]
    if (r.get("receipt_id") and r.get("quote_request_id") == b["quote_request_id"] and r.get("pack_id") == p.id
            and r.get("paid_mobile_q") == b["mobile_q"] and r.get("paid_wallet_q") == b["wallet_q"]
            and r.get("price_q") == p.price and r.get("days") == p.days
            and r.get("version") == a["version"] == b["version"]+1
            and a["mobile_q"] == m-b["mobile_q"] and a["wallet_q"] == w-b["wallet_q"]
            and a["tariff"] == tariff and a["packs"] and a["packs"][-1]["pack_id"] == p.id):
        return Answer(f"{p.label} internet paketi {p.days} günlük aktivləşdirildi. "
                      f"Ödənildi — {money(p.price)}. Tarif dəyişmədi.\n" + balances(a),
                      [p.id,"HP-07"], "purchased")


def unresolved():
    return helpdesk("Paket alışının nəticəsini və son ödənişi yoxlamağınızı xahiş edirəm.",
                    "Alışın nəticəsini təsdiqləyə bilmirəm. Təkrar ödəniş göndərmirəm.", ["HP-07"])


def confirm(a, op, state, api, persist, rid=None):
    b = op["body"]
    p = CATALOG[b["pack_id"]]
    if (time.time() >= op["expires"] or a["version"] != b["version"]
            or op["before"] != [a["mobile_q"], a["wallet_q"], a["tariff"]]):
        # The account was read again for this "yes" and differs from the quote: never send the old
        # quote. Explain a block or shortfall, otherwise quote again with the current balances.
        lead = ("Hesabınız təklifdən sonra dəyişib, köhnə təklifi göndərmədim. Ödəniş edilmədi."
                if a["version"] != b["version"] or op["before"] != [a["mobile_q"], a["wallet_q"], a["tariff"]]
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
    state["checking"] = op
    persist()
    code, data = api.activate(b)
    current = api.read()
    if current:
        a.update(current)
        success = reconcile(a, op)
        if success:
            state.clear()
            state["selected"] = p.id   # "one more" can refer to it; a new quote and consent are still needed
            return success
    if code in (400,401,409,422) and data.get("error") not in ("conflict", "outcome_unknown"):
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
