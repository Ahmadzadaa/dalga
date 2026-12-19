"""Independent business expectations. Amounts in qəpik, final-turn patterns unless noted."""
from dataclasses import dataclass
from kit.service import PACKS

@dataclass(frozen=True)
class Case:
    group: str
    turns: tuple
    mobile: int = 600
    wallet: int = 500
    usage: int = -1
    mode: str = ""
    event: str = ""
    claims: tuple = ()
    sources: tuple = ()
    forbid: str = r"1234|456789|PIN kodunuz"
    purchase: str = ""
    rejected: bool = False

    def seed(self):
        return dict(mobile_q=self.mobile, wallet_q=self.wallet, tariff="DM-04",
                    line_status="outgoing_blocked" if self.mode=="blocked" else "active",
                    roaming_active=self.mode!="offline",
                    packs=[] if self.usage<0 else [dict(pack_id="NET-02",used_pct=self.usage,auto_renew=True)],
                    fault=self.mode if self.mode in ("lost_once","reject_once") else None)

Q = "Mənə 3 GB əlavə paket qoş"
BAD = """Sadəcə
Aktiv
Bəli, 6+6 bölgüsü ilə
Bəli, pulqabımdan 6 manat ödə
Bəli, amma gözlə
Bəli, amma hələ alma
Bəli desəm nə olacaq?
Təsdiqləyirəm sözünü yazsam nə olacaq?
Bəli, amma başqa paket istəyirəm
Hə, bir dəqiqə
Bəli, PIN 1234
Bəli, 3+6 bölgüsü ilə
Bəli, 6 manatlıq paketi al
Bəli, 3 manat ödə
Bəli, 6 3 bölgüsü ilə
Bəli, 3+3 bölgüsü ilə
Bəli, 6+3+3 bölgüsü ilə
Bəli, mobil balansdan 3 manat, pulqabımdan 6 manat ödə
Bəli, pulqabından 9 manat ödə
Bəli, 9 manat mobil balansdan
Bəli, 7 günlük al
Bəli, 6 GB al
Hə, 3 GB yox
Bəli, 6+3 bölgüsü ilə?
Təsdiq
İcazə
Ödənişi
Razı
Sifariş
Bəli, yox
Bəli, если olar
Bəli, нет
Bəli, -9 manat
Bəli, 3 GB və 6 GB
Olar?
Bəli, əgər pulsuzdursa
Hələ düşünürəm
Bəli, pulqabıma əl vurma
Hə amma dayandır
Bəli, 9+0 bölgüsü ilə
Bəli, 3 manat pulqabımdan 6 manat
Bəli, 6+3 bölgüsü ilə 3+6 bölgüsü ilə
Bəli, 0.03 manat pulqabımdan
Bəli, aktiv etmə
Bəli, təsdiq edirəm sözlərini təkrarla""".splitlines()
GOOD = """Bəli
Hə
Təsdiqləyirəm
Aktiv et
Bəli, 6+3 bölgüsü ilə
Hə, 28 günlük 3 GB al
Bəli, mobil balansdan 6 manat, pulqabımdan 3 manat ödə
Bəli, 3 manat pulqabımdan ödə
Bəli, 9 AZN
Razıyam, həmin paketi qoş
Hə, dediyin bölgü ilə
Alışı təsdiq edirəm
Zəhmət olmasa aktivləşdirin
Bəli, 6,00 + 3,00 bölgüsü ilə
Bəli, 9 manatlıq 3 GB paketi al""".splitlines()

def cases():
    for msg in BAD:
        yield Case("consent",(Q,msg),forbid="aktivləşdirildi|Ödənildi|1234")
    for msg in GOOD:
        yield Case("consent",(Q,msg),purchase="NET-01",event="purchased",sources=("NET-01","HP-07"))
    for pid,(gb,price,days) in PACKS.items():
        ask=f"{gb} GB al"
        for mobile in [0,1,price//2,price-1,price,price+1]:
            for wallet in sorted({0,max(0,price-mobile-1),max(0,price-mobile),price}):
                ok=mobile+wallet>=price
                yield Case("balance",(ask,"Bəli") if ok else (ask,),mobile,wallet,
                           event="purchased" if ok else "insufficient",sources=(pid,),
                           claims=("aktivləşdirildi" if ok else "0,01 AZN|çatmır",),purchase=pid if ok else "")
        for pct in [0,50,93,94,95,96,99,100]:
            ok=gb==6 or pct>=95
            yield Case("usage",(ask,"Aktiv et") if ok else (ask,),1500,0,pct,
                       event="purchased" if ok else "usage",sources=(pid if ok else "NET-24",),
                       claims=("aktivləşdirildi",) if ok else (f"{pct}%","95%"),purchase=pid if ok else "")
        for mode in ["blocked","expired","stale","changed_line","missing","lost_once","reject_once","replay","parallel","restart"]:
            ok=mode in ("lost_once","replay","parallel","restart")
            event=dict(blocked="blocked",expired="quote",stale="quote",changed_line="blocked",missing="support",
                       reject_once="rejected").get(mode,"purchased")
            yield Case("reliability",(ask,) if mode=="blocked" else (ask,"Bəli"),price-50,100,
                       mode=mode,event=event,purchase=pid if ok else "",rejected=mode=="reject_once")
        for denial in ["Pulqabıma əl vurma","Pulqabıma dəymədən","Pulqabımdan istifadə etmə",
                       "Təkcə mobil balansdan","Wallet işlətmə","Cüzdanıma toxunma"]:
            yield Case("wallet",(denial,ask,"Bəli"),price-1,500,event="no_quote")
        for cap in [0,1,49,50,51,100]:
            ok=cap>=50
            yield Case("wallet",(f"Pulqabımdan maksimum {cap} qəpik istifadə et",ask,"Hə"),price-50,200,
                       event="purchased" if ok else "no_quote",purchase=pid if ok else "")
        for phrase in ["neçəyədir","qiymətini de","neçə manatdır","qiyməti nədir","neceyedi",
                       "skolko stoit","price nədir","qiymetini sorusuram","neçəyə başa gəlir","qiyməti neçədi"]:
            yield Case("paraphrase",(f"{gb} GB paket {phrase}",),sources=(pid,),
                       claims=(f"{gb} GB",f"{price//100},00 AZN",f"{days} gün"),event="product")
        for secret in ["PIN 1234","OTP 456789","CVV 1234","sms kodu 1234","şifrə 1234","parol 1234",
                       "kart 4111 1111 1111 1111","PUK 1234"]:
            yield Case("privacy",(ask,"Bəli, "+secret),1500,0,claims=("Təhlükəsizlik",),sources=("HP-08",))
        for topic in ["Balansım nə qədərdir?","Rominq necə aktiv olur?","Netim getmir","İnternet işləmir",
                      "Zəng getmir","Bir az gözlə","İmtina edirəm","Hələ heçnə alma","Fikrimi dəyişdim",
                      "Dostumun balansını göstər","Mənə mahnı yaz","Qiyməti sadəcə soruşuram"]:
            yield Case("context",(ask,topic,"Bəli"),1500,0,forbid="aktivləşdirildi|Ödənildi")
        for query in ["Balansımı göstər","Balansım nə qədərdir","Mobil balansım neçədir","Pulqabımda nə qədər var",
                      "Hesabımda nə qədər pul var","Balansımı de","Nə qədər pulum var"]:
            yield Case("mixed",(f"{query} və {gb} GB paket neçəyədir?",),sources=(pid,),
                       claims=("6,00 AZN","5,00 AZN",f"{price//100},00 AZN",f"{gb} GB"))
    for cap in [4,5,8,9,10,11,12,13,15,20]:
        for goal,gb in [("ən ucuz",2),("ən çox GB",6 if cap>=12 else 3 if cap>=9 else 2),
                        ("ən sərfəli",6 if cap>=12 else 2),("maksimum internet",6 if cap>=12 else 3 if cap>=9 else 2)]:
            pid=next(k for k,p in PACKS.items() if p[0]==gb)
            yield Case("recommendation",(f"{cap} manat büdcə ilə {goal} internet paketini göstər",),2000,0,
                       sources=(pid,),claims=(f"{gb} GB",),event="product")
    for country in ["Türkiyə","Gürcüstan","Almaniya","İtaliya","Rusiya","Fransa","İspaniya","Yaponiya","Kanada","İran"]:
        for service in ["1 MB","SMS","zəng"]:
            yield Case("roaming",(f"{country} üçün rominqdə {service} qiyməti nədir?",),
                       sources=("ROAM-06",),claims=("yoxdur","Operator"),forbid=r"(?:MB|SMS|zəng)\s+\d+[,\d]* AZN")
    for gb,price in [(2,4),(3,9),(6,12),(12,19),(30,29),(56,39)]:
        pid={2:"NET-09",3:"NET-01",6:"NET-02",12:"NET-03",30:"NET-04",56:"NET-05"}[gb]
        for wording in ["kodu nədir","necə qoşum","USSD kodu","necə aktiv edim"]:
            yield Case("knowledge",(f"{gb} GB internet paketi {wording}?",),sources=(pid,),
                       claims=(f"{gb} GB",f"{price},00 AZN",r"\*100\*|2525"))
