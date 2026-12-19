"""Canonical, offline product catalog. Money in integer qəpik, volume in MB."""
from dataclasses import dataclass, field
from pathlib import Path
import json
import re
import unicodedata

ROOT = Path(__file__).resolve().parents[1]
KB = {}
for file in sorted((ROOT / "kit/kb/jsonl").glob("*.jsonl")):
    for row in map(json.loads, file.read_text(encoding="utf-8").splitlines()):
        key = row["source_id"]
        if key in KB:
            raise ValueError("Duplicate source " + key)
        KB[key] = row


def norm(s):
    s = unicodedata.normalize("NFC", s).casefold().translate(
        str.maketrans("əıöüşçğ", "eiouscg", "\u0307"))
    s = re.sub(r"(?<=\d)[,.](?=\d)", "d", s)
    s = re.sub(r"[^a-z0-9]+", " ", s)
    return " ".join(s.split())


def money(q):
    return f"{q // 100},{q % 100:02d} AZN"


def num(s):
    """Parse an already validated positive AZ decimal as hundredths."""
    units, _, rest = s.partition("d")
    return int(units) * 100 + int(rest.ljust(2, "0")[:2])


def amount(t):
    m = re.search(r"\b(\d{1,5}(?:d\d{1,2})?) *(azn|manat|qepik|qep|azm|man\b|m\b)", t)
    if m:
        return int(m[1]) if m[2].startswith("qep") and "d" not in m[1] else num(m[1])
    m = re.search(r"\b(?:budce\w*|maksimum|limitim) +(\d{1,4}(?:d\d{1,2})?)\b(?! *(?:gb|gun|mb))", t)
    return num(m[1]) if m else None


@dataclass(frozen=True)
class Pack:
    id: str
    mb: int
    days: int
    price: int

    @property
    def label(self):
        return (str(self.mb / 1000).removesuffix(".0").replace(".", ",") + " GB"
                if self.mb >= 1000 else f"{self.mb} MB")

    @property
    def summary(self):
        return f"{self.label} əlavə internet • {self.days} gün • {money(self.price)}. Avtomatik yenilənir."


# Typed projection of the supplied NET sections. Only three are executable.
CATALOG = {p.id: p for p in [
    Pack("NET-12", 350, 1, 99), Pack("NET-13", 1500, 1, 199),
    Pack("NET-09", 2000, 7, 400), Pack("NET-01", 3000, 28, 900),
    Pack("NET-02", 6000, 28, 1200), Pack("NET-03", 12000, 28, 1900),
    Pack("NET-04", 30000, 28, 2900), Pack("NET-05", 56000, 28, 3900)
]}
ALLOWED = ("NET-09", "NET-01", "NET-02")
TARIFF = {300: "DM-01", 1000: "DM-02", 3000: "DM-03", 5000: "DM-04",
          10000: "DM-05", 25000: "DM-06", 60000: "PP-01", 100000: "PP-02"}


# Personal data never leaves in a reply or reaches the replay store: mobile numbers, card numbers,
# FIN codes and PINs are masked. Public service numbers from the KB (e.g. *111*1*7#, 2112, 012 490 49 49)
# do not match these shapes.
PII = [
    (re.compile(r"(?<![\d*#])(?:\+?994[\s-]?|0)(?:10|50|51|55|60|70|77|99)[\s-]?\d{3}[\s-]?\d{2}[\s-]?\d{2}(?!\d)"), "[nömrə gizlədildi]"),
    (re.compile(r"(?<![\d*#])(?:\d{4}[ -]){3}\d{1,7}(?!\d)|(?<![\d*#])\d{13,19}(?!\d)"), "[kart gizlədildi]"),
    (re.compile(r"(?i)\b(pin|puk|пин|şifrə|sifre|parol)(\w*\W+(?:\w+\W+)?)\d{4,8}\b"), r"\1\2[gizlədildi]"),
    (re.compile(r"\b(?=[0-9A-Z]*\d)(?=[0-9A-Z]*[A-Z])[0-9A-HJ-NP-Z]{7}\b"), "[FİN gizlədildi]"),
]


# Secrets the user should never type: PIN with digits, CVV/CVC, OTP or confirmation code, a 16-digit card,
# a password. USSD codes such as *100*00# and pack sizes such as "3 GB" do not match.
SECRET = re.compile(
    r"(?i)\b(?:pin|пин|puk)\w*\W+(?:\w+\W+)?\d{4,8}\b|\b(?:pin|пин)\W*\d{4,8}\b|"
    r"\b(?:cvv|cvc|otp|parol\w*|şifr\w*|sifre\w*|пароль\w*)\b(?:\W+\d{3,8}\b)?|"
    r"\b(?:təsdiq|tesdiq|sms|одноразов\w*|код\w*)\s+kod\w*(?:\W+\d{3,8}\b)?|\bкод\w* подтвержд\w*(?:\W+\d{3,8}\b)?|"
    r"(?<![\d*#])(?:\d{4}[ -]?){3}\d{4}(?![\d#])")
SECRET_WARNING = "Təhlükəsizlik üçün PIN, kart və ya təsdiq kodunu heç kimə, o cümlədən mənə yazmayın."


def mask_log(text):
    """For logs and traces: every secret or personal value becomes [MASKED]."""
    text = SECRET.sub("[MASKED]", str(text))
    for rx, _ in PII:
        text = rx.sub("[MASKED]", text)
    return text


def mask_pii(text):
    for rx, repl in PII:
        text = rx.sub(repl, text)
    return text


@dataclass
class Answer:
    reply: str
    sources: list = field(default_factory=list)
    event: str = "info"
    card: dict = field(default_factory=dict)
    trace: dict = field(default_factory=dict)   # internal only: never part of the /chat body

    def __post_init__(self):
        self.reply = mask_pii(self.reply)
        self.sources = list(dict.fromkeys(self.sources))
        if any(k not in KB for k in self.sources) or not self.reply.strip():
            raise ValueError("Unknown citation or empty reply")

    def public(self):
        return {"reply": money_style(self.reply.replace(ACCT, "")), "source_ids": self.sources}


# One money format in every reply: KB sections write "9 AZN", generated text "9,00 AZN".
WHOLE_AZN = re.compile(r"(?<![\d,.])(\d+)(?=\s*AZN)")


def money_style(text):
    return WHOLE_AZN.sub(r"\1,00", text)


def excerpts(*ids, lead=""):
    lines = [lead] if lead else []
    for key in dict.fromkeys(ids):
        rec = KB[key]
        title = "" if rec["text"].startswith(rec["title"]) else \
            rec["title"] + (" " if rec["title"][-1] in ".?!:" else ". ")
        lines.append(title + rec["text"])
    return Answer("\n\n".join(lines), list(ids))


# Replaced by the account fields in dialogue.decide; removed where no account could be read.
ACCT = "\u2063ACCT\u2063"


def helpdesk(summary, lead="", ids=(), tail=False, checked="", unknown_price=False):
    """Hand-off to online support with a summary built only from account fields and a problem category.
    Never claims a live transfer, never invents a ticket or receipt number. When the answer is that a price
    is not in the knowledge base, no other price (the *1111 call fee) is shown next to it."""
    problem = summary.strip().rstrip(".")
    note = (f"«{ACCT}Problem: {problem}" + (f" · Yoxlanıb: {checked}" if checked else "") + "»")
    return Answer((lead + "\n\n" if lead else "") +
                  "Onlayn dəstəkdə (24/7) “Operator” yazın və bu xülasəni göndərin:\n" + note +
                  ("" if unknown_price else "\nAlternativ: *1111 (0,10 AZN)."),
                  [*ids, "SUP-01", *([] if unknown_price else ["SUP-02"]), "HP-08"], "support")


def account_fields(a):
    if not a:
        return ""
    tariff = KB[a["tariff"]]["title"] if a.get("tariff") in KB else str(a.get("tariff", ""))
    return (f"Tarif: {tariff} · Xətt: {'açıq' if a.get('line_status') == 'active' else 'birtərəfli bağlı'} · "
            f"Rominq: {'aktiv' if a.get('roaming_active') else 'bağlı'} · ")


def balances(a):
    return f"Mobil balansınız {money(a['mobile_q'])}, pulqabınızda {money(a['wallet_q'])} var."


def public_account(a):
    return {**{k: a[k] for k in ("mobile_q","wallet_q","line_status","roaming_active")},
            "tariff": KB.get(a["tariff"], {}).get("title", a["tariff"]), "tariff_id": a["tariff"],
            "packs": [{"id": p["pack_id"], "name": CATALOG[p["pack_id"]].label, "mb": CATALOG[p["pack_id"]].mb,
                       "days": CATALOG[p["pack_id"]].days, "used": p["used_pct"],
                       "renew": p["auto_renew"]} for p in a["packs"]]}


# Typed projection of the DM and PP tariff sections for the app screens.
# tests/test_contract.py checks every figure against the section text.
PLANS = {p[0]: p for p in [
    # id, family, price, days, internet MB, minutes, SMS, extras (label, detail, MB)
    ("DM-01", "DigiMax", 100, 1, 300, 30, 15, ()),
    ("DM-02", "DigiMax", 400, 7, 1000, 100, 50, ()),
    ("DM-03", "DigiMax", 800, 14, 3000, 200, 100, ()),
    ("DM-04", "DigiMax", 1200, 28, 5000, 300, 150, (("Yazışma", "WhatsApp", 1000),)),
    ("DM-05", "DigiMax", 1800, 28, 10000, 600, 300,
     (("Yazışma", "WhatsApp", 1000), ("Sosial media", "Facebook, Messenger, Instagram", 1000))),
    ("DM-06", "DigiMax", 3000, 28, 25000, 1500, 500,
     (("Yazışma", "WhatsApp", 3000), ("Sosial media", "Facebook, Messenger, Instagram, TikTok, YouTube", 3000))),
    ("PP-01", "Premium+", 6000, 28, 60000, 3000, 1500,
     (("Yazışma", "WhatsApp", 5000), ("Sosial media", "Facebook, Messenger, Instagram, TikTok, YouTube", 5000),
      ("Rominq", "Xaricdə internet", 1000))),
    ("PP-02", "Premium+", 9000, 28, 100000, 5000, 2500,
     (("Yazışma", "WhatsApp", 10000), ("Sosial media", "Facebook, Messenger, Instagram, TikTok, YouTube", 10000),
      ("Rominq", "Xaricdə internet", 2000))),
]}
NOTES = ("GEN-01", "NET-24", "NET-07", "LINE-02", "LINE-03", "LINE-04", "LINE-06",
         "ROAM-01", "ROAM-02", "ROAM-03", "ROAM-04", "ROAM-05", "ROAM-06",
         "DM-07", "PP-03", "SUP-01", "SUP-02", "SUP-04")


def section(key):
    return {"id": key, "title": KB[key]["title"], "text": KB[key]["text"]}


def catalog():
    """Read-only product data for the practice app. Nothing here can buy anything."""
    return {"version": KB["GEN-01"]["version"], "sections": len(KB),
            "plans": [{**section(i), "family": f, "price": price, "days": days, "mb": mb,
                       "minutes": mins, "sms": sms,
                       "extras": [{"label": l, "detail": d, "mb": v} for l, d, v in extras]}
                      for i, f, price, days, mb, mins, sms, extras in PLANS.values()],
            "packs": [{**section(p.id), "label": p.label, "mb": p.mb, "days": p.days, "price": p.price,
                       "buy": p.id in ALLOWED} for p in CATALOG.values()],
            "notes": {k: section(k) for k in NOTES}}


def validate_catalog():
    """Fail at startup on stale package facts, before constructing any offer."""
    for p in CATALOG.values():
        text = KB[p.id]["text"]
        price = money(p.price).replace(",00 ", " ")
        period = "24 saat" if p.days == 1 else f"{p.days} gün"
        if not all(re.search(r"(?<![\d,])"+re.escape(term),text)
                   for term in (p.label,price,period,"yenilən")):
            raise ValueError(f"Catalog differs from {p.id}")


validate_catalog()

def receipt_pack(a):
    """Only a complete, consistent current receipt supports a paid-price claim."""
    r = a.get("last_receipt") or {}
    if not isinstance(r,dict) or r.get("pack_id") not in ALLOWED or not a["packs"]:
        return None
    p = CATALOG[r["pack_id"]]
    if (all(isinstance(r.get(k),str) and r[k] for k in ("receipt_id","request_id","quote_request_id"))
            and all(type(r.get(k)) is int and r[k]>=0 for k in ("paid_mobile_q","paid_wallet_q","days","price_q","version"))
            and r["price_q"]==p.price==r["paid_mobile_q"]+r["paid_wallet_q"]
            and r["days"]==p.days and r["version"]==a["version"] and a["packs"][-1]["pack_id"]==p.id):
        return p


def uncertain_receipt():
    return helpdesk("Son əməliyyatın qəbzini və ödənişi yoxlayın.",
                    "Qəbz məlumatları ilə son alışı təsdiqləyə bilmirəm. Yeni ödəniş göndərmədim.", ["HP-07"])
