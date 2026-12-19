"""Azerbaijani written in Cyrillic (the 1958 alphabet, still common among older users).

Russian is left to foreign.py. An Azerbaijani message is turned into Latin script and then takes the
normal Azerbaijani path, so rules, consent and sources stay in one place.

Many people type on a Russian keyboard: а or э for ә, к or г for ҝ, х for һ, ч for ҹ, й for ј, о for ө,
у for ү. After folding (ə->e, ö->o, ü->u, ı->i, ç->c, ş->s, ğ->g) only three confusions are left:
a/e, k/g/q and x/h. A word is repaired to a known Azerbaijani word when one of those variants is known.
"""
import itertools
import re
from .domain import CATALOG, KB, norm

CYR = re.compile(r"[\u0400-\u04ff]")
AZ_ONLY = re.compile(r"[әғјҝөүһҹӘҒЈҜӨҮҺҸ]")
RU_ONLY = re.compile(r"[щъьёЩЪЬЁ]")

MAP = {"а": "a", "б": "b", "в": "v", "г": "q", "ғ": "ğ", "д": "d", "е": "e", "ә": "ə", "э": "ə", "ж": "j",
       "з": "z", "и": "i", "ы": "ı", "ј": "y", "й": "y", "к": "k", "ҝ": "g", "л": "l", "м": "m", "н": "n",
       "о": "o", "ө": "ö", "п": "p", "р": "r", "с": "s", "т": "t", "у": "u", "ү": "ü", "ф": "f", "х": "x",
       "һ": "h", "ч": "ç", "ҹ": "c", "ш": "ş", "я": "ya", "ю": "yu", "ё": "yo", "ц": "ts", "щ": "şç",
       "ь": "", "ъ": ""}

# Words that are Azerbaijani and not Russian, folded. Shared words (internet, paket, balans, ne, da, net)
# are left out of both lists: they decide nothing.
AZ_WORDS = set("""men menim mene meni sen senin sene siz sizin size nece neceye neceyedir neceyedi qeder
var yox varmi yoxdur yoxdu isteyirem isteyirik istiyirem isteyirdim ucun ve hem niye nedir nedi hansi harada haradan
gun gunluk heftelik ayliq beli xeyr hee yaxsi olsun alim almaq ala alin aktiv edin ele eleyin qos qosun qosmaq
lazimdir lazimdi isleyir islemir getmir gelmir bitib qalib qurtarib balansim paketim internetim nomrem xettim
tarifim salam sag ol tesekkur tesekkurler bilmirem bilerem olar mumkundur indi amma kimi necedir qiymeti qiymet
manat manatliq hansidir xahis edirem zehmet olmasa gore deyil olub nolub ne olub elave paketi paketler ayda
xaricdeyem rominq zeng mesaj qalan qalig istifade bitdi yenile dayandir legv sondur
al alin alim ver acin yoxla goster""".split())
RU_WORDS = set("""kak cto skolko mne menya na eto rabotaet hocu kupit podklyucit stoit ostalos pocemu gde kogda
mojno nujno est moy moya moi privet spasibo zdravstvuyte pojaluysta xorosho xoroso davay davayte nedelyu mesyats
nedelya den dney tolko seycas uje esli ili cerez vse vsyo bolse menshe pocem tsena nado ne nado
net nikak ocen spasibo pojalusta zakoncilsya zakoncilsa prodlenie otklyucite ne rabotaet""".split())
EXTRA = set("""salam sag ol beli xeyr hee yaxsi olsun neceye neceyedir neceyedi isteyirem istiyirem lazimdir
islemir isleyir getmir bilmirem bilerem nolub qurtarib nomrem xettim internetim paketim balansim tarifim
xaricdeyem tesekkurler mumkundur al et ver ac bu o neceedir necedi neceyedi aciqdir""".split())
# Azerbaijani endings (folded). Russian words seldom end like this; used only to tell the languages apart.
SUFFIX = re.compile(r"(?:dir|dur|dim|dum|mir|mur|yir|yur|irem|iram|urem|eyem|ayam|imiz|iniz|lar|ler|dan|den|"
                    r"maq|mek|miz|niz|sin|sun|ib|ub|im|um|am|em)$")


def _vocab():
    words = set(AZ_WORDS) | EXTRA
    for rec in KB.values():
        words.update(norm(rec.get("title", "") + " " + rec.get("text", "")).split())
    for p in CATALOG.values():
        words.update(norm(p.label).split())
    return {w for w in words if w.isalpha()}


VOCAB = _vocab()
SWAP = {"a": "ae", "e": "ea", "k": "kgq", "g": "gkq", "q": "qgk", "x": "xh", "h": "hx"}


def _latin(text):
    text = re.sub(r"дж", "ҹ", text)
    text = re.sub(r"ДЖ|Дж", "Ҹ", text)
    out = []
    for c in text:
        low = c.lower()
        if low in MAP:
            m = MAP[low]
            out.append(m.upper() if c.isupper() and len(m) == 1 else (m.capitalize() if c.isupper() else m))
        else:
            out.append(c)
    return "".join(out)


def _repair(word):
    """The known Azerbaijani word behind a keyboard substitution, folded; None if there is none."""
    w = norm(word)
    if not w.isalpha() or w in VOCAB:
        return w if w in VOCAB else None
    spots = [i for i, c in enumerate(w) if c in SWAP][:8]
    best = None
    for combo in itertools.islice(itertools.product(*(SWAP[w[i]] for i in spots)), 512):
        cand = list(w)
        for i, c in zip(spots, combo):
            cand[i] = c
        cand = "".join(cand)
        if cand in VOCAB:
            changes = sum(a != b for a, b in zip(cand, w))
            if best is None or changes < best[0]:
                best = (changes, cand)
    return best[1] if best else None


def to_azerbaijani(raw):
    """Latin Azerbaijani for a Cyrillic Azerbaijani message; None for Russian or non-Cyrillic text."""
    letters = [c for c in raw if c.isalpha()]
    if not letters or sum(bool(CYR.match(c)) for c in letters) < .3 * len(letters):
        return None
    latin = _latin(raw)
    words = re.findall(r"[^\W\d_]+", latin)
    folded = [norm(w) for w in words]
    az = sum(1 for w in folded if w in AZ_WORDS or (_repair(w) or "") in AZ_WORDS)
    az += sum(1 for w in folded if len(w) > 4 and w not in AZ_WORDS and w not in RU_WORDS and SUFFIX.search(w))
    ru = sum(1 for w in folded if w in RU_WORDS) + 2 * len(RU_ONLY.findall(raw))
    if not (AZ_ONLY.search(raw) or az > ru):
        return None

    def fix(m):
        w = m.group(0)
        if AZ_LETTERS.search(w):
            return w   # written with the proper letters: keep the user's spelling
        if norm(w) in ALIAS:
            return ALIAS[norm(w)]
        repaired = _repair(w)
        return repaired if repaired and repaired != norm(w) else w
    return re.sub(r"[^\W\d_]+", fix, latin)


AZ_LETTERS = re.compile(r"[əğıöüşçƏĞİÖÜŞÇ]")
# A dropped ј ("нечеедир" for "нечәјәдир") cannot be found by letter swaps.
ALIAS = {"neceedir": "neçəyədir", "neceedi": "neçəyədir", "neceeye": "neçəyə", "necee": "neçəyə"}
