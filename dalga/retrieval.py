"""Sparse nearest-neighbour NLP over the supplied corpus. No remote inference."""
from collections import Counter, defaultdict
from math import log, sqrt
from .domain import KB, norm

STOP = set("ne nece nedir hansi men mene bu ucun bir ve ile var olar de mi mu e da ya niye edim zehmet olmasa".split())


def words(s):
    return [w for w in norm(s).split() if w not in STOP]


def grams(tokens):
    for w in tokens:
        w = "^" + w + "$"
        for n in (3, 4):
            for i in range(len(w)-n+1):
                yield w[i:i+n]


class Search:
    """BM25 over terms and cosine on TF-IDF character 3/4-grams."""
    def __init__(self):
        data = {k: words(r["title"] + " " + r["title"] + " " + r["text"])
                for k, r in KB.items() if r["scope"] != "policy"}
        self.size = len(data)
        self.avg = sum(map(len, data.values())) / self.size
        self.post = defaultdict(dict)
        self.gpost = defaultdict(dict)
        self.length = {k: len(v) for k, v in data.items()}
        for k, seq in data.items():
            for term, n in Counter(seq).items():
                self.post[term][k] = n
            for g, n in Counter(grams(seq)).items():
                self.gpost[g][k] = 1 + log(n)
        self.idf = {g: 1 + log((1+self.size)/(1+len(p))) for g, p in self.gpost.items()}
        sq = Counter()
        for g, p in self.gpost.items():
            for k, w in p.items():
                sq[k] += (w*self.idf[g])**2
        self.mag = {k: sqrt(v) for k,v in sq.items()}

    def rank(self, s, prefixes=()):
        q = words(s)[:70]
        scores = Counter()
        for w in set(q):
            p = self.post.get(w, {})
            idf = log((self.size + 1)/(len(p)+0.5))
            for k, n in p.items():
                scores[k] += idf * n * 2.3 / (n+1.3*(.25+.75*self.length[k]/self.avg))
        dot, length = Counter(), 0
        for g, n in Counter(grams(q)).items():
            if g not in self.idf:
                continue
            a = (1+log(n)) * self.idf[g]
            length += a*a
            for k,b in self.gpost[g].items():
                dot[k] += a*b*self.idf[g]
        denom = sqrt(length or 1)
        out = []
        for k in set(dot) | set(scores):
            if prefixes and not k.startswith(prefixes):
                continue
            cos = dot[k]/(denom*self.mag[k])
            out.append((round(cos + .32*scores[k]/(5+scores[k]),5), k))
        return sorted(out, reverse=True)


INDEX = Search()
