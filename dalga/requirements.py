"""Extract typed limits independently of the read-only intent classifier."""
import re
from fractions import Fraction
from .domain import ALLOWED, CATALOG, Answer, amount, num
from .policy import eligibility, wallet_rule

LIMIT = re.compile(r"\b(?:pul *qab\w*dan|cuzdan\w*dan|wallet(?:dan)?) (?:en coxu? |maksimum |ancaq |yalniz )?"
                   r"(\d{1,5}(?:d\d{1,2})?) *(manat|azn|qepik)")
COUNTRY = re.compile(r"\b(turkiye|gurcustan|almaniya|italiya|rusiya|iran|fransa|ispaniya|yaponiya|kanada|dubay|almanya)")
GOAL = r"en cox (?:internet|gb|net|trafik)|maksimum internet|en boyuk|ne ala biler|en ucuz|en serfeli|(?:manat|azn) ?dan ucuz"
RELATIVE = r"ondan ucuz|daha ucuz|ucuzunu|boyuyunu|daha boyuk|bir az boyuk|bir az kicik"
ORDINAL = r"birinci|ikinci|sonuncu|o birisi|evvelkini|eyni paketden"


def preferences(t, state):
    country = COUNTRY.search(t)
    if country:
        state["country"] = country[1]
    if "tarif" in t and re.search("deyisme|deyisdirm|saxla|qalsin", t):
        state["preserve_tariff"] = True
    wallet = wallet_rule(t)
    if wallet is True and state.get("wallet") is False and not re.search(
            r"indi|icaze verirem|bu defe|fikrimi deyis|istifade et$|istifade edin$",t):
        wallet = False
    if wallet is not None:
        state["wallet"] = wallet
    split = LIMIT.search(t)
    if split and not re.search("qalib|var|movcud",t[split.end():]):
        limit = amount(split[1]+" "+split[2])
        if re.search("maksimum|en cox|limit|indi|bu defe",t):
            state["wallet_limit"] = limit
        else:
            state["wallet_limit"] = min(state.get("wallet_limit",limit),limit)
    return wallet, split


def budget(t):
    t = LIMIT.sub(" ",t)
    cap = amount(t)
    if cap is not None and re.search(r"(?:manat|azn|qepik) ?dan (?:ucuz|asagi|az)\b(?! olmasin)",t):
        return max(0,cap-1)
    return cap


def bounds(t, kind):
    unit = r"(?:gb|mb|qb|giq)" if kind=="mb" else r"(?:gun|hefte|ay)"
    low = high = None
    for m in re.finditer(r"\b(\d{1,5}(?:d\d{1,2})?) *("+unit+r")", t):
        n = num(m[1]) * {"mb":1,"gun":1,"hefte":7,"ay":28}.get(m[2],1000)//100
        pre, post = t[:m.start()], t[m.end():]
        if re.search(r"(?:en azi?|minimum|azindan) $",pre) or re.match(r" ?dan az olmasin",post):
            low = n
        elif re.search(r"(?:en coxu?|maksimum|maks) $",pre) or re.match(r" ?(?:dan (?:cox|artiq) olmasin|a qeder)",post):
            high = n
        elif re.match(r" ?dan (?:cox|artiq|boyuk)",post):
            low = n+1
        elif re.match(r" ?dan (?:az|kicik)",post):
            high = n-1
    return low,high


def resolve(t, state):
    prev = state.get("selected")
    choices = state.get("choices",[])
    if "evvelkini" in t:
        return state.get("previous_product") or prev
    if "eyni paketden" in t:
        return prev
    if choices and "o birisi" in t:
        options = [i for i in choices if i!=prev]
        return options[0] if len(options)==1 else None
    if choices and re.search("birinci|ikinci|sonuncu",t):
        index = 1 if "ikinci" in t else -1 if "sonuncu" in t else 0
        return choices[index] if index<len(choices) else None


def matches(p,state):
    for field in ("mb","days"):
        value = getattr(p,field)
        if state.get(field) is not None and value!=state[field]:
            return False
        if not state.get("min_"+field,0)<=value<=state.get("max_"+field,value):
            return False
    return True


def select(t,a,state):
    """Return one grounded recommendation. A compromise never opens a quote."""
    products = [CATALOG[k] for k in ALLOWED]
    prev = CATALOG.get(state.get("selected"))
    if re.search(RELATIVE,t):
        if not prev:
            return Answer("Hansı paketlə müqayisə edim?",[],"clarify")
        if re.search("ucuz|kicik",t):
            products = [p for p in products if p.price<prev.price]
            order = lambda p:-p.price
        else:
            products = [p for p in products if p.mb>prev.mb]
            order = lambda p:p.mb
    elif "serfeli" in t:
        order = lambda p:(Fraction(p.price,p.mb),-p.mb)
    elif "ucuz" in t or not re.search(GOAL,t):
        order = lambda p:p.price
    else:
        order = lambda p:-p.mb
    suitable = sorted((p for p in products if matches(p,state)),key=order)
    eligible = [p for p in suitable if not eligibility(a,p,state)]
    if eligible:
        return eligible[0]
    if suitable:
        reason = eligibility(a,suitable[0],state)
    else:
        reason = Answer("İstədiyiniz həcm, qiymət və müddətə uyğun aktivləşdirilə bilən paket yoxdur.",
                        ["HP-02"],"clarify")
    alternatives = [p for p in products if not eligibility(a,p,state)]
    if alternatives and not re.search(RELATIVE,t):
        def distance(p):
            def gap(k):
                n = getattr(p,k)
                return max(0,state.get("min_"+k,n)-n,n-state.get("max_"+k,n),abs(n-state.get(k,n)))
            return (gap("days")>0, gap("mb"), gap("days"), p.price)
        p = min(alternatives,key=distance)
        reason.reply += f" Həcm və ya müddəti dəyişsəniz, bu seçim var. {p.summary} Uyğundur?"
        reason.sources.append(p.id)
    return reason
