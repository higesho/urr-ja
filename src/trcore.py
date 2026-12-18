# 訳の照合の核（ゲーム内と手元の検査で共用。Python 3.7 で動くこと）
#  exact: {英文: 訳}
#  tmpl:  [(英語の型, 訳の型)]  英語の型の穴は \x01、訳の型の穴は {1} {2} ...（順番を入れ替えてよい）
import re

SLOT = '\x01'
_word = re.compile(r"[A-Za-z][A-Za-z'`-]{2,}")
_sent = re.compile(r'(?<=[.!?])\s+(?=[A-Z"`(\[<>])')
_capname = re.compile(r"^[A-Z][a-z'\-]+( [A-Z][a-z'\-]+){1,3}$")
_asciire = re.compile('[A-Za-z]')
_listre = re.compile(r'^([a-zA-Z0-9]{1,2}[)\]:.] +(?:[^A-Za-z0-9\s] +)?|[-*+>] +)(.*[A-Za-z].*)$', re.S)
_wrapre = re.compile(r'^(-=+\s*|=+\s*|\*\s*|\[\s*|\(\s*|<\s*|"|`)(.*?)(\s*=+-|\s*=+|\s*\*|\s*\]|\s*\)|\s*>|"|`)$', re.S)

def match_parts(parts, s):
    """型の文字片を左から順に探す（後戻りしない）。穴の中身の一覧か None"""
    first, last = parts[0], parts[-1]
    if not s.startswith(first):
        return None
    if len(s) < len(first) + len(last) or not s.endswith(last):
        return None
    pos = len(first)
    end = len(s) - len(last)
    groups = []
    for p in parts[1:-1]:
        if not p:
            groups.append(None)
            continue
        j = s.find(p, pos, end)
        if j < 0:
            return None
        groups.append(s[pos:j])
        pos = j + len(p)
    groups.append(s[pos:end])
    # 空の文字片で区切られた穴（連続する穴）は norm で無くしてあるはず
    return [g if g is not None else '' for g in groups]

class Translator:
    def __init__(self, exact, tmpl, names=None):
        self.exact = exact
        self.lower = {}
        for k, v in exact.items():
            self.lower.setdefault(k.lower(), v)
        self.names = names or {}
        self.cache = {}
        self.tm = []
        self.index = {}
        self.nolit = []
        for t in tmpl:
            en, ja = t[0], t[1]
            parts = en.split(SLOT)
            if len(parts) < 2:
                continue
            lits = ''.join(parts)
            if len(re.sub(r'[^A-Za-z]', '', lits)) < 3:
                continue
            cre = parts
            score = len(lits) + (100000 if len(t) > 2 and t[2] else 0)
            i = len(self.tm)
            self.tm.append((cre, ja, score, len(parts) - 1))
            # 索引: 型の中でいちばん長い語
            words = _word.findall(lits)
            if words:
                key = max(words, key=len).lower()
                self.index.setdefault(key, []).append(i)
            else:
                self.nolit.append(i)

    def set_variants(self, pairs):
        """本体が文を出す前に語を言い換える（discussing → conversing about など）。元の語へ戻すための表"""
        back = {}
        for key, vals in pairs.items():
            for v in vals:
                if v.lower() != key.lower():
                    back.setdefault(v.lower(), key.lower())
        self.vback = back
        if back:
            alts = sorted(back, key=len, reverse=True)
            self.vre = re.compile(r'\b(' + '|'.join(re.escape(a) for a in alts) + r')\b', re.I)
        else:
            self.vre = None

    def unvary(self, s):
        vre = getattr(self, 'vre', None)
        if vre is None:
            return s
        def rep(m):
            k = self.vback[m.group(1).lower()]
            return k[0].upper() + k[1:] if m.group(1)[0].isupper() else k
        return vre.sub(rep, s)

    def lookup(self, s):
        v = self.exact.get(s)
        if v is not None:
            return v
        return self.lower.get(s.lower())

    def tr(self, s, depth=0):
        """訳せなければ None"""
        if not s:
            return s
        c = self.cache.get(s)
        if c is not None or s in self.cache:
            return c
        r = self._tr(s, depth)
        if depth == 0 or r is not None:
            self.cache[s] = r
        return r

    def _tr(self, s, depth):
        # 前後の空白は残す
        m = re.match(r'^(\s*)(.*?)(\s*)$', s, re.S)
        lead, core, trail = m.group(1), m.group(2), m.group(3)
        if not core:
            return s
        if not re.search('[A-Za-z]', core):
            return s
        v = self.lookup(core)
        if v is not None:
            return lead + v + trail
        # 言い換えた語を元に戻して引く
        if depth < 2:
            c2 = self.unvary(core)
            if c2 != core:
                v = self.tr(c2, depth + 1)
                if v is not None:
                    return lead + v + trail
        # 文がいくつもあるときは、まず文ごとに訳す（全部訳せたときだけ）
        if depth < 4:
            sents = _sent.split(core)
            if len(sents) > 1:
                out = []
                for t in sents:
                    r = self.tr(t, depth + 1)
                    if r is None:
                        out = None
                        break
                    out.append(r)
                if out is not None:
                    return lead + ''.join(out) + trail
        # 一覧の頭（- a) など）の後ろがそのまま表にあれば、型より先にそれを使う
        m = _listre.match(core)
        if m:
            v = self.lookup(m.group(2))
            if v is not None:
                return lead + m.group(1) + v + trail
        v = self._tmpl(core, depth)
        if v is not None:
            return lead + v + trail
        # 大文字で始まる語を 2〜4 個並べた名前（Ornate Shirt など、形容詞＋名詞）: 語ごとに訳して続ける
        if depth < 3 and _capname.match(core):
            ws = core.split(' ')
            if 2 <= len(ws) <= 4:
                out = []
                for i, w in enumerate(ws):
                    t = self.lookup(w)
                    if t is None or not t or t == w or _asciire.search(t):
                        if i == 0 and len(ws) >= 2 and (t is None or t == w):
                            t = w          # 頭の語が訳せない固有名なら英字のまま（Uwromman Empire → Uwromman帝国）
                        else:
                            out = None
                            break
                    out.append(t)
                # 3 語以上は、前の語が修飾の形（華美な・木の など）のときだけ（Territory Bioregion Height のような並びは続けない）
                if out and len(ws) >= 3:
                    for i in range(len(out) - 2):
                        if not (out[i] == ws[i] and i == 0) and out[i][-1:] not in 'なのいたるしき':
                            out = None
                            break
                if out and out[-1] != ws[-1]:
                    return lead + ''.join(out) + trail
        # 飾りの囲み（-= X =-、[X]、*X* など）と、末尾のコロン・疑問符、一覧の頭（a) - 1.）
        if depth < 3:
            m = _listre.match(core)
            if m:
                v = self.tr(m.group(2), depth + 1)
                if v is not None:
                    return lead + m.group(1) + v + trail
            m = _wrapre.match(core)
            if m and m.group(2):
                v = self.tr(m.group(2), depth + 1)
                if v is not None:
                    return lead + m.group(1) + v + m.group(3) + trail
            m = re.match(r'^(.*?[A-Za-z].*?)\s*([:?])$', core, re.S)
            if m:
                v = self.tr(m.group(1), depth + 1)
                if v is not None:
                    return lead + v + ('：' if m.group(2) == ':' else '？') + trail
            # 地名・建物名（Ice Fields of Adevojesa）: 前を訳し、後ろの固有名はそのまま
            m = re.match(r"^(.*[A-Za-z].*) of ([A-Z][A-Za-z'`\-]+)$", core)
            if m and self.lookup(m.group(2)) is None:
                v = self.tr(m.group(1), depth + 1)
                if v is not None and not _asciire.search(v):
                    return lead + m.group(2) + 'の' + v + trail
            # 一覧で切り詰められた人名（Esafojesa, Daugh...）: 名前だけ残す
            m = re.match(r"^([A-Z][A-Za-z'\-]+), (?:S|So|Son|Son o|Son of.*|D|Da|Dau|Daug|Daugh|Daught|Daughte|Daughter|Daughter o|Daughter of.*)\.\.\.$", core)
            if m:
                return lead + m.group(1) + '…' + trail
        return None

    def _tmpl(self, core, depth):
        if depth > 4:
            return None
        cands = set()
        for w in _word.findall(core):
            lst = self.index.get(w.lower())
            if lst:
                cands.update(lst)
        best = None
        for i in sorted(cands, key=lambda i: -self.tm[i][2]):
            cre, ja, score, n = self.tm[i]
            if best is not None and score < best[0]:
                break
            groups = match_parts(cre, core)
            if groups is None:
                continue
            vals = []
            ok = True
            for k, g in enumerate(groups):
                if '{%d}' % (k + 1) not in ja:
                    vals.append('')        # 訳で使わない穴（his/her など）は訳さなくてよい
                    continue
                tv = self.slot(g, depth + 1)
                if tv is None:
                    ok = False
                    break
                vals.append(tv)
            if not ok:
                continue
            out = ja
            for k in range(len(vals), 0, -1):
                out = out.replace('{%d}' % k, vals[k - 1])
            best = (score, out)
            break
        return best[1] if best else None

    def slot(self, g, depth):
        """穴の中身: 訳があれば訳、無ければ固有名などとしてそのまま（英字の単語が多ければ失敗）"""
        if not g or not re.search('[A-Za-z]', g):
            return g
        # 序数（30th）は数だけにする。訳の型の側で「日」「番目」などを付ける
        m = re.fullmatch(r'\s*(\d[\d,]*)(st|nd|rd|th)\s*', g)
        if m:
            return m.group(1)
        v = self.tr(g, depth)
        if v is not None:
            return v
        n = self.names.get(g)
        if n is not None:
            return n
        # 大文字で始まる語だけなら固有名とみなす
        words = re.findall(r"[A-Za-z][A-Za-z'`-]*", g)
        if all(w[0].isupper() for w in words) and len(words) <= 4:
            return g
        return None
