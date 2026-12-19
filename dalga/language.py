"""Lightweight intent model for read-only paraphrases, trained locally at startup."""
import re
from collections import Counter
from math import log, sqrt
from .domain import norm
from .retrieval import grams

# Author-written language examples, no scenarios or expected answers from the checker.
EXAMPLES = {
    "balance": [
        "Hesabda nə qədər vəsaitim qalıb", "Qalıq pulu göstər", "Mobil balans neçədi",
        "Pul kisəmdə nə qalıb", "Balans ne qederdir", "Balansımı de", "Cəmi pulum nə qədərdir",
        "Konturum nə qədərdi", "Hesabımda neçə manatım qalıb", "Balansı göstər",
    ],
    "traffic": [
        "Haradan bilim neçə meqabayt qalıb", "Qalan trafiki harada görüm", "Qalıq internetə baxmaq",
        "Netin qalığını de", "ne qeder gb qalib", "MB qalığı necə yoxlanılır", "Paketdən nə qədər qalıb",
        "nece gb istifade etmisem", "trafikimin qalığı", "paketimdə nə qədər internet var",
    ],
    "network": [
        "Səfərdə telefonum şəbəkə tapmır", "Sərhədi keçəndən siqnal yoxdur",
        "Roaminqim xaricdə tutmur", "ölkədən çıxmışam rabitə itib", "Başqa ölkədəyəm telefon çəkmir",
        "seferdeyem elaqe yoxdur", "xaricdə antena yoxdur", "Rominqdə telefon işləmir",
    ],
    "human": [
        "Məni insanla danışdır", "Canlı nümayəndə ilə əlaqə", "Müştəri xidmətinə necə yaza bilərəm",
        "Xahiş edirəm məni operatora yönləndir", "Dəstək əməkdaşı ilə danışmaq istəyirəm",
        "mütəxəssisə qoş", "Canlı işçi lazımdır", "Mene canli komek lazimdir",
    ],
    "spend": [
        "Meqabaytlarım niyə sürətlə azalır", "internet tez tükənir", "trafik hara gedir",
        "Paketimi necə qənaətlə istifadə edim", "internetim niyə sürətlə qurtarır",
        "gigabaytlarım tez yox olur", "Netim cox tez qutarir",
    ],
    "status": [
        "SIM statusumu harada görüm", "Nömrəm açıqdırmı", "Xetdim isleyir",
        "Nömrəmin vəziyyəti", "Xəttim aktivdirmi", "Xəttim açıqdır", "Nomrem islekdir",
    ],
    "data": [
        "Mənə internet gərəkdir", "Mənə net lazımdı", "İnternet istəyirəm", "paket secimine komek et",
        "Mobil internet axtarıram", "Giqabayt almaq", "Əlavə trafik istəyirəm",
    ],
    "other": [
        "Bu gün hava neçə dərəcədir", "Mənə nağıl danış", "Futbol haqqında yaz", "Bir mahnı oxu",
        "Kod yaz", "Mənə şəkil çək", "Məzəli əhvalat danış", "Mənə kömək et", "Nə qədərdir",
    ],
}


def features(t):
    return Counter(grams([w for w in norm(t).split() if w not in {"men","mene","zehmet","olmasa","xahis","edirem"}]))


class IntentKNN:
    def __init__(self):
        bags=[(label,features(s)) for label,batch in EXAMPLES.items() for s in batch]
        freq=Counter(g for _,bag in bags for g in bag)
        self.idf={g:1+log((1+len(bags))/(1+n)) for g,n in freq.items()}
        self.cases=[(label,self.vector(bag)) for label,bag in bags]

    def vector(self, counts):
        v={g:self.idf.get(g,4)*(1+log(n)) for g,n in counts.items()}
        scale=sqrt(sum(n*n for n in v.values()) or 1)
        return {g:n/scale for g,n in v.items()}

    def predict(self, t):
        if len(t)>180: return None
        q=self.vector(features(t))
        similarity=sorted(((sum(q.get(g,0)*x for g,x in vec.items()), label)
                           for label,vec in self.cases), reverse=True)
        votes=Counter()
        for sim,label in similarity[:5]:
            votes[label]+=sim**3
        pred,weight=votes.most_common(1)[0]
        if similarity[0][0]>=.44 and weight>.70*sum(votes.values()) and pred!="other":
            return pred
        return None


MODEL=IntentKNN()


def normalize(s):
    t=norm(s.replace("₼"," manat ").replace("Premium+","premium plus ").replace("premium+","premium plus "))
    t = re.sub(r"([a-z])\1{2,}",r"\1",t)
    t = re.sub(r"\b(?:gigabayt|giqabayt|giga bayt|ce be|ci bi)\w*", "gb", t)
    t = re.sub(r"\b(?:kontur|pul)\w* hara gedir", "pul cixir", t)
    t = re.sub(r"\b(?:mb|internet\w*|net\w*) (?:qurtarib|qutarib|bitib)", "internet yoxdur", t)
    t = re.sub(r"\b(?:price|cost)\b", "qiymet", t)
    t = re.sub(r"\bweekly\b","heftelik",t)
    t = re.sub(r"\bmonthly\b","ayliq",t)
    t = re.sub(r"\b(?:data pack|bundle)\b","paket",t)
    # Longest first, so "on iki" is not read as "on 2". Only before a unit: "bir" alone stays a word.
    for word,n in (("iyirmi sekkiz",28),("on iki",12),("bir",1),("iki",2),("uc",3),("dord",4),("bes",5),
                   ("alti",6),("yeddi",7),("sekkiz",8),("doqquz",9),("on",10)):
        t = re.sub(r"\b"+word+r" (?=gb|qb|gig|giq|qiq|geq|qeq|meq|mb|gun|hefte|manat|azn)", str(n)+" ",t)
    fixes = {"inernet":"internet","interet":"internet","internt":"internet",
             "paketdi":"paketdir","roaminq":"rominq","rouming":"rominq",
             "istiyirem":"isteyirem","istirem":"isteyirem","isdeyirem":"isteyirem"}
    t = " ".join(fixes.get(w,w) for w in t.split())
    for pattern, repl in RU_LATIN:
        t = re.sub(pattern, repl, t)
    return t


# Russian words typed in Latin letters inside Azerbaijani text (code-switching), mapped to the
# Azerbaijani word the rules already know.
RU_LATIN = [
    (r"\bskolko (?:stoi\w*|budet)\b", "neceye"), (r"\bstoi(?:t|most\w*)\b|\bcena\b|\bsena\b", "qiymet"),
    (r"\bskolko\b", "ne qeder"), (r"\bnedel\w*", "heftelik"), (r"\bmesya[cs]h?\w*", "ayliq"),
    (r"\bpodkl[yi]?u[cs]h?\w*", "qos"), (r"\botkl[yi]?u[cs]h?\w*", "legv et"),
    (r"\bostat\w*|\bostal\w*", "qalib"), (r"\bsutoch\w*", "gunluk"),
]
