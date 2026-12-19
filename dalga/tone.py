"""F4: a short empathic opener for angry messages. Deterministic: emoji, "!!!", shouting, a small word list."""
import re

EMOJI = re.compile("[\U0001F620\U0001F621\U0001F92C\U0001F624]")
BANG = re.compile(r"!{3,}")
# Polite-free words only; matched on lowercased text, Azerbaijani letters folded.
ANGRY = re.compile(r"\b(?:" + "|".join((
    # az
    r"bezdim", r"bezdirdiniz", r"rezalet\w*", r"bia?b[ıi]r\w*", r"heç nə bilmirsən", r"hec ne bilmirsen",
    r"axmaq\w*", r"gic\w*", r"lenet\w*", r"zehrimar", r"essek", r"qanmaz\w*", r"sarsaq\w*", r"alcaq\w*",
    r"cana yığ\w*", r"cana yig\w*", r"dəhşət\w*", r"dehset\w*", r"berbat",
    # ru (cyrillic and latin)
    r"дурак\w*", r"идиот\w*", r"тупо\w*", r"бесит", r"достали", r"кошмар", r"ужас\w*", r"блин", r"чёрт", r"черт",
    r"besit", r"dostali", r"blin", r"durak",
    # en
    r"stupid", r"idiot\w*", r"useless", r"damn", r"crap", r"wtf", r"ridiculous", r"terrible", r"pathetic",
)) + r")\b")
UNITS = {"GB", "MB", "QB", "AZN", "SMS", "VAS", "PIN", "PUK", "OTP", "CVV", "USSD", "LTE", "4G", "5G", "FIN"}

OPENER = {None: "Narahatlığınızı başa düşürəm, dərhal baxıram.",
          "ru": "Понимаю ваше недовольство, сразу проверяю.",
          "en": "I understand your frustration, I'm checking right away."}


def _fold(text):
    return text.lower().translate(str.maketrans("əıöüğşç", "eiougsc"))


def shouting(text):
    for sentence in re.split(r"[.!?\n]+", text):
        words = [w for w in re.findall(r"[^\W\d_]+", sentence) if w.upper() not in UNITS]
        letters = "".join(words)
        if len(words) >= 2 and len(letters) >= 8 and letters == letters.upper() and letters != letters.lower():
            return True
    return False


def angry(text):
    return bool(EMOJI.search(text) or BANG.search(text) or shouting(text)
                or ANGRY.search(text.lower()) or ANGRY.search(_fold(text)))


def opener(text, lang=None):
    return OPENER.get(lang, OPENER[None]) if angry(text) else ""
