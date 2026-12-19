"""Russian and English: map key terms to Azerbaijani, run the same rules, answer with short templates.

The rules, catalogue and consent check stay in one place. Only the wording of the reply changes.
Every word that is not mapped becomes a blocker token, so a Russian or English message can approve
an open quote only when it is a plain yes (for example "да" or "yes, please").
"""
import re
from .domain import CATALOG, KB, PLANS, Answer

CYR = re.compile(r"[\u0400-\u04ff]")
EN_WORDS = {"how", "much", "what", "whats", "is", "the", "my", "price", "cost", "costs", "pack", "package",
            "plan", "tariff", "balance", "buy", "want", "can", "does", "do", "for", "of", "per", "week",
            "weekly", "month", "monthly", "days", "day", "left", "remaining", "cancel", "stop", "activate",
            "yes", "please", "need", "wallet", "which", "on", "am", "i", "me", "have", "a", "an", "data",
            "bundle", "daily", "renew", "renews", "line", "call", "calls", "working", "work", "it", "to", "and",
            "go", "ahead", "sure", "okay", "no", "abroad", "network", "signal", "not", "internet"}
AZ_LETTERS = re.compile(r"[əğıöüşçƏĞİÖÜŞÇ]")


def language(raw):
    letters = [c for c in raw if c.isalpha()]
    if letters and sum(bool(CYR.match(c)) for c in letters) >= .3 * len(letters):
        return "ru"
    if AZ_LETTERS.search(raw):
        return None
    words = re.findall(r"[a-z']+", raw.lower())
    hits = sum(w.replace("'", "") in EN_WORDS for w in words)
    short = {"yes", "yeah", "yep", "no", "please", "thanks", "hi", "hello", "cancel"}
    if (hits >= 2 and hits >= .4 * len(words)) or (words and len(words) <= 2 and set(words) <= short):
        return "en"
    return None


# (pattern, Azerbaijani replacement); applied in order to the lower-cased message.
RU = [
    (r"нет\s+(?:интернета|связи|сети|сигнала)", " internet yoxdur "), (r"за\s+границ\w*|в\s+роуминге", " xaricdəyəm "),
    (r"\bсет[ьи]\b|связ\w*|сигнал\w*", " şəbəkə "),
    (r"(\d+)\s*(?:гб|гиг\w*)", r" \1 gb "), (r"(\d+)\s*мб", r" \1 mb "), (r"гигабайт\w*", " gb "),
    (r"(\d+)\s*(?:дн\w*|день|сут\w*)", r" \1 gün "), (r"(\d+)\s*(?:ман\w*|azn|азн)", r" \1 manat "),
    (r"сколько\s+стои\w*|сколько\s+будет\s+стоить|какая\s+цена|цена|стоимост\w*|почём|почем", " neçəyədir "),
    (r"сколько\s+(?:у меня\s+)?(?:осталось|остал\w*)|остат\w*|осталось", " nə qədər qalıb "),
    (r"недел\w*", " həftəlik "), (r"месяц\w*|месячн\w*", " 28 gün "), (r"суточн\w*|дневн\w*", " günlük "),
    (r"пакет\w*", " paket "), (r"интернет\w*|трафик\w*", " internet "),
    (r"баланс\w*", " balansım "), (r"кошел\w*", " pulqabı "), (r"тариф\w*", " tarif "),
    (r"у меня|мо[йяеи]\b|моего|моём|моем", " mənim "), (r"какой|какая|какие|какое", " hansı "),
    (r"роуминг\w*", " rominq "), (r"продлева\w*|продлен\w*", " yenilənir "),
    (r"не\s+работа\w*|не\s+звонит|не\s+проходит|не\s+идут?|не\s+отправля\w*", " işləmir "),
    (r"звон\w*|звонк\w*", " zəng "), (r"смс|sms|сообщен\w*", " sms "), (r"номер\w*|лини\w*", " xətt "),
    (r"отключ\w*|отмен\w*|деактив\w*", " ləğv et "), (r"останов\w*", " dayandır "), (r"все\b|всех\b|всё\b", " bütün "),
    (r"купи\w*|куплю|подключ\w*|активир\w*|оформ\w*|хочу", " al "),
    (r"^\s*да\b|подтвержда\w*|согласен|согласна|давай\w*|хорошо|\bок\b|окей", " bəli "), (r"\bнет\b|не надо|не нужно", " yox "),
    (r"пожалуйста", " zəhmət olmasa "), (r"\bкак\b", " necə "), (r"почему", " niyə "),
    (r"\b(?:это|его|этот|эту)\b", " bu "),
]
EN = [
    (r"\bno\s+(?:internet|data|signal|network|service|connection)\b", " internet yoxdur "),
    (r"\babroad\b|\boverseas\b", " xaricdəyəm "), (r"\bnetwork\b|\bsignal\b", " şəbəkə "),
    (r"(\d+)\s*(?:gb|gig\w*)\b", r" \1 gb "), (r"(\d+)\s*mb\b", r" \1 mb "),
    (r"(\d+)[\s-]*days?\b", r" \1 gün "), (r"(\d+)\s*(?:azn|manat)\b", r" \1 manat "),
    (r"how\s+much(?:\s+(?:is|does|for|are))?|price\w*|cost\w*|how\s+expensive", " neçəyədir "),
    (r"how\s+much\s+(?:data\s+)?(?:is\s+)?left|remaining|left\b", " nə qədər qalıb "),
    (r"weekly|\bweek\b", " həftəlik "), (r"monthly|\bmonth\b", " 28 gün "), (r"daily", " günlük "),
    (r"packs?\b|packages?\b|bundles?\b|add-?ons?\b", " paket "), (r"\bdata\b|internet", " internet "),
    (r"balance", " balansım "), (r"wallet", " pulqabı "), (r"tariff|\bplan\b", " tarif "),
    (r"\bam\s+i\s+on\b|\bi'?m\s+on\b|\bdo\s+i\s+have\b|\bmy\b", " mənim "), (r"which|\bwhat\b|what's|whats", " hansı "), (r"roaming", " rominq "),
    (r"renew\w*", " yenilənir "),
    (r"(?:is\s+)?not\s+working|doesn'?t\s+work|can'?t\s+(?:call|send)|won'?t\s+(?:call|send)", " işləmir "),
    (r"calls?\b|calling", " zəng "), (r"\bsms\b|messages?\b|texts?\b", " sms "), (r"\bline\b|number", " xətt "),
    (r"cancel\w*|turn\s+off|switch\s+off|disable|unsubscribe", " ləğv et "), (r"\bstop\b", " dayandır "),
    (r"\ball\b", " bütün "),
    (r"\bbuy\b|activate|purchase|subscribe|\bget\b|\border\b|i\s+want|i'?d\s+like", " al "),
    (r"^\s*(?:yes|yeah|yep|ok|okay|sure)\b|\bconfirm\w*|go\s+ahead", " bəli "), (r"^\s*no\b|\bdon'?t\b", " yox "),
    (r"please", " zəhmət olmasa "), (r"\bhow\b", " necə "), (r"\bwhy\b", " niyə "),
    (r"\b(?:it|this|that|the|a|an)\b", " bu "),
]
AZ_TOKEN = re.compile(r"^(?:\d+(?:[.,]\d+)?|gb|mb|gün|manat|neçəyədir|nə|qədər|qalıb|həftəlik|günlük|paket|internet|"
                      r"balansım|pulqabı|tarif|mənim|hansı|rominq|yenilənir|işləmir|zəng|sms|xətt|ləğv|et|"
                      r"dayandır|bütün|al|bəli|yox|zəhmət|olmasa|necə|niyə|bu|xaricdəyəm|şəbəkə|yoxdur|[?!.,]|\*[\d*#]+#?)$")


def to_az(raw, lang):
    t = raw.lower()
    for pattern, repl in (RU if lang == "ru" else EN):
        t = re.sub(pattern, repl, t)
    t = re.sub(r"([?!.,])", r" \1 ", t)
    # Unmapped words become one blocker each: they keep consent closed and carry no meaning.
    return " ".join(w if AZ_TOKEN.match(w) else "x" for w in t.split())


def _m(q, lang):
    s = f"{q // 100}.{q % 100:02d}" if lang == "en" else f"{q // 100},{q % 100:02d}"
    return s + " AZN"


def _gb(mb, lang):
    v = str(mb / 1000).removesuffix(".0")
    return (v + (" GB" if lang == "en" else " ГБ")) if mb >= 1000 else (f"{mb} MB" if lang == "en" else f"{mb} МБ")


def _days(d, lang):
    if lang == "en":
        return f"{d} day" + ("s" if d != 1 else "")
    return f"{d} " + ("день" if d % 10 == 1 and d % 100 != 11 else
                      "дня" if d % 10 in (2, 3, 4) and d % 100 not in (12, 13, 14) else "дней")


T = {
    "ru": dict(
        pack="Пакет {gb} на {days} стоит {price}, продлевается автоматически.",
        split="С мобильного баланса будет списано {m}, из кошелька — {w}. Основной тариф не меняется.",
        confirm="Подтверждаете подключение? Ответьте «да».",
        done="Пакет {gb} на {days} подключён. Оплачено {price}.",
        bal="Мобильный баланс: {m}, кошелёк: {w}.",
        tariff="Ваш тариф: {name} — {price} за {days}, {gb} интернета, {mins} минут, {sms} SMS.",
        packs="Активные пакеты: {list}.", nopacks="Активных дополнительных пакетов нет.",
        cancelled="Предложение отменено, оплата не списана.",
        no_quote="Сейчас нет предложения для подтверждения. Оплата не списана.",
        stale="Предложение устарело или баланс изменился. Оплата не списана, выберите пакет заново.",
        rejected="Покупка не прошла, оплата не списана. Для новой попытки нужно новое предложение.",
        refuse="С этим я помочь не могу. Не сообщайте PIN, коды и данные карты.",
        blocked="Линия заблокирована на исходящие: звонки, SMS и интернет не работают. Пополните баланс минимум на 1 AZN.",
        open="Линия активна.", roam_on="Роуминг включён.", roam_off="Роуминг выключен.",
        shortfall="Средств недостаточно для этой покупки. Оплата не списана.",
        clarify_data="Сколько ГБ и на сколько дней нужно?",
        renew_stop="Чтобы сохранить остаток, отключите только автопродление: *100*00#. "
                   "При немедленной отмене остаток трафика удаляется. Здесь я ничего не отключал.",
        hello="Здравствуйте!", thanks="Пожалуйста! Если будут вопросы, пишите.",
        scope="Я помогаю с мобильным интернетом, тарифами, балансом, состоянием линии и роумингом. Что вас интересует?",
        D1="Линия заблокирована на исходящие: звонки, SMS и интернет не работают, входящие принимаются. Пополните баланс минимум на 1 AZN.",
        D2="Роуминг не активен. Включите его в приложении Azercell и выберите сеть вручную.",
        D3="Роуминг активен. Выберите сеть партнёра вручную. Если не помогло, проверьте SIM в другом телефоне и напишите «Operator» в онлайн-поддержку.",
        D4="Объём пакета закончился. Можно продлить его или купить больший пакет. Предложить новый пакет?",
        D5="Активных дополнительных пакетов нет. Трафик без пакета может списываться с баланса. Предложить пакет?",
        D6="На счёте проблем не видно. Перезагрузите телефон и проверьте мобильные данные. Если не поможет, напишите «Operator» в онлайн-поддержку.",
        checked="Проверено", generic="Подробности на азербайджанском:"),
    "en": dict(
        pack="The {gb} pack for {days} costs {price} and renews automatically.",
        split="{m} will be taken from the mobile balance and {w} from the wallet. Your base tariff does not change.",
        confirm="Do you confirm the activation? Reply “yes”.",
        done="The {gb} pack for {days} has been activated. Paid {price}.",
        bal="Mobile balance: {m}, wallet: {w}.",
        tariff="Your tariff: {name} — {price} for {days}, {gb} of data, {mins} minutes, {sms} SMS.",
        packs="Active packs: {list}.", nopacks="You have no active add-on packs.",
        cancelled="The offer is cancelled. Nothing was charged.",
        no_quote="There is no offer to confirm right now. Nothing was charged.",
        stale="The offer expired or the account changed. Nothing was charged, please choose the pack again.",
        rejected="The purchase did not go through and nothing was charged. A new offer is needed to try again.",
        refuse="I can't help with that. Never share your PIN, codes or card details.",
        blocked="Your line is blocked for outgoing use: calls, SMS and data do not work. Top up at least 1.00 AZN.",
        open="Your line is active.", roam_on="Roaming is on.", roam_off="Roaming is off.",
        shortfall="There is not enough money for this purchase. Nothing was charged.",
        clarify_data="How many GB and for how many days do you need?",
        renew_stop="To keep the remaining data, stop only the auto-renewal: *100*00#. "
                   "Cancelling right away deletes the remaining data. I did not change anything.",
        hello="Hello!", thanks="You are welcome! Write if you have more questions.",
        scope="I can help with mobile data packs, tariffs, balance, line status and roaming. What would you like to know?",
        D1="Your line is blocked for outgoing use: calls, SMS and data do not work, incoming calls still arrive. Top up at least 1.00 AZN.",
        D2="Roaming is off. Turn it on in the Azercell app and select the network manually.",
        D3="Roaming is on. Select a partner network manually. If that fails, try the SIM in another phone and write “Operator” in online support.",
        D4="Your pack's data is used up. You can renew it or buy a bigger pack. Shall I offer a new pack?",
        D5="You have no active add-on pack. Data without a pack may be charged from the balance. Shall I offer a pack?",
        D6="I see no problem on the account. Restart the phone and check mobile data. If it continues, write “Operator” in online support.",
        checked="Checked", generic="Details in Azerbaijani:"),
}


def _pack_line(p, lang):
    return T[lang]["pack"].format(gb=_gb(p.mb, lang), days=_days(p.days, lang), price=_m(p.price, lang))


def render(ans, lang, a):
    """Reply in the user's language from the decision's typed fields; never from free text."""
    L = T[lang]
    card, ev, src = ans.card or {}, ans.event, ans.sources
    pack = next((CATALOG[s] for s in src if s in CATALOG), None)
    bal = L["bal"].format(m=_m(a["mobile_q"], lang), w=_m(a["wallet_q"], lang))
    lines = []
    rule = (ans.trace or {}).get("rule", "")
    if rule.startswith("D") and rule in L:
        ok = lambda c: ("✓ " if c.startswith("✓") else "✗ ")
        line = L["open"] if a["line_status"] == "active" else L["blocked"].split(":")[0]
        lines = [L["checked"] + ": " + ("✓ " if a["line_status"] == "active" else "✗ ") + line, L[rule]]
        return Answer("\n".join(lines), src, ev, card, ans.trace)
    if ev == "quote" and pack:
        lines = [_pack_line(pack, lang), L["split"].format(m=_m(card.get("mobile", 0), lang),
                                                           w=_m(card.get("wallet", 0), lang)), L["confirm"]]
    elif ev == "purchased" and pack:
        lines = [L["done"].format(gb=_gb(pack.mb, lang), days=_days(pack.days, lang), price=_m(pack.price, lang)), bal]
    elif ev == "balance":
        lines = [bal]
    elif ev in ("cancelled", "no_quote", "stale", "rejected", "refuse"):
        lines = [L[ev]]
    elif ev in ("insufficient", "wallet_denied", "wallet_limit") or "çatmır" in ans.reply:
        lines = [L["shortfall"], bal]
    elif ev == "clarify" and ans.reply.startswith("Neçə GB"):
        lines = [L["clarify_data"]]
    elif ev == "greet":
        lines = [L["hello"] + " " + L["scope"]]
    elif ev == "thanks":
        lines = [L["thanks"]]
    elif ans.reply.startswith("Mən mobil internet paketləri"):
        lines = [L["scope"]]
    elif any(s in ("NET-07", "NET-10", "NET-11", "NET-29") for s in src):
        lines = [L["renew_stop"]]
    elif any(s in ("LINE-03", "LINE-04") for s in src) or "Xəttiniz" in ans.reply:
        lines = [L["blocked"] if a["line_status"] != "active" else L["open"],
                 L["roam_on"] if a["roaming_active"] else L["roam_off"], bal]
    elif "NET-28" in src:
        packs = [f"{_gb(CATALOG[x['pack_id']].mb, lang)} — {x['used_pct']}%" for x in a["packs"] if x["pack_id"] in CATALOG]
        lines = [L["packs"].format(list=", ".join(packs)) if packs else L["nopacks"]]
    else:
        plan = next((PLANS[s] for s in src if s in PLANS), None)
        if plan:
            pid, fam, price, days, mb, mins, sms, _ = plan
            lines = [L["tariff"].format(name=KB[pid]["title"], price=_m(price, lang), days=_days(days, lang),
                                        gb=_gb(mb, lang), mins=mins, sms=sms)]
        elif pack:
            lines = [_pack_line(pack, lang)]
    if not lines:
        lines = [L["generic"], ans.reply]
    return Answer("\n".join(lines), src, ev, card)
