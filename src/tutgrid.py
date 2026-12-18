# チュートリアルの枠（tgrid）の読み書き。tutorial 関数の定数の表を差し替える
# 試験・配布の両方と、抽出の道具（tools/tutorials.py）から使う
import dis as _dis

TUT_BORDER = set('$123456[+_<>')   # 7 と 8 は本文の中で > と < を描く

def tut_grids(co):
    """tutorial の code から、tgrid に入る文字列の定数の番号の並びを全部返す"""
    out = []
    run = []
    for ins in _dis.get_instructions(co):
        if ins.opname == 'EXTENDED_ARG':
            continue
        if ins.opname == 'LOAD_CONST' and isinstance(ins.argval, str):
            run.append(ins.arg)
            continue
        if ins.opname == 'BUILD_LIST' and ins.arg and len(run) >= ins.arg:
            idx = run[-ins.arg:]
            out.append(idx)
        run = []
    # tgrid に入れるものだけ（行の長さがそろった 5 行以上の表）
    res = []
    for idx in out:
        rows = [co.co_consts[i] for i in idx]
        if len(rows) >= 5 and len(set(len(r) for r in rows)) == 1 and any('2' in r for r in rows):
            res.append(idx)
    return res

def _isborder(ch):
    return ch in TUT_BORDER

def tut_text(rows):
    """表から本文の段落・本文の欄（左右）・本文の行を取り出す。扱えない形なら None"""
    n = len(rows)
    lr = [r for r in range(n) if any(ch.isalpha() for ch in rows[r])]
    if len(lr) < 3:
        return None
    trows = []
    L = R = None
    for r in range(lr[0] + 1, lr[-1]):
        s = rows[r]
        # 本文: 英字を含む区間
        idx = [i for i, ch in enumerate(s) if ch.isalpha()]
        if not idx:
            continue
        a, b = idx[0], idx[-1]
        # 前後の記号（引用符・句読点）も含める
        while a > 0 and s[a - 1] not in ' ' and not _isborder(s[a - 1]):
            a -= 1
        while b + 1 < len(s) and s[b + 1] not in ' ' and not _isborder(s[b + 1]):
            b += 1
        trows.append(r)
        L = a if L is None else min(L, a)
        R = b if R is None else max(R, b)
    if not trows:
        return None
    # 本文の欄の右端: 本文の行で、次の枠の字の手前まで広げる
    right = len(rows[0])
    for r in trows:
        s = rows[r]
        j = R + 1
        while j < len(s) and not _isborder(s[j]):
            j += 1
        right = min(right, j)
    # 枠の字との間に空白を 1 つ残す
    R2 = right - 2
    if R2 < R:
        R2 = R
    for r in trows:
        if any(_isborder(ch) for ch in rows[r][L:R2 + 1]):
            return None
    para = ' '.join(rows[r][L:R2 + 1].strip() for r in trows)
    para = ' '.join(para.split()).replace('7', '>').replace('8', '<')
    # 使える行: 最初の本文の行から最後の本文の行まで、欄が空白か本文だけの行
    span = [r for r in range(trows[0], trows[-1] + 1)
            if not any(_isborder(ch) for ch in rows[r][L:R2 + 1])]
    return para, L, R2, trows, span

def _fix_ja(s):
    # 枠の記号と同じ字は全角にし、> と < は 7 と 8 で書く
    out = []
    for c in s:
        if c == '>':
            out.append('7')
        elif c == '<':
            out.append('8')
        elif c.isdigit() or c in '$[+_':
            out.append(chr(ord(c) + 0xFEE0))
        else:
            out.append(c)
    return ''.join(out)

def _fill(seg, word, ja):
    """seg の中の word を ja に置き換え、余りを枠の横線で埋める（長さは変えない）"""
    i = seg.find(word)
    if i < 0:
        return seg
    # 語の後ろが「空白＋横線」なら、その空白も横線にする
    if seg[i + len(word):i + len(word) + 2] == ' 2':
        word += ' '
    pad = len(word) - len(ja)
    if pad < 0:
        return seg
    if pad >= 2:
        rep = ja + ' ' + '2' * (pad - 1)
    else:
        rep = ja + ' ' * pad
    return seg[:i] + rep + seg[i + len(word):]

TUT_WORDS = [
    (' Tutorial ', ' チュートリアル '),
    ('cancel tutorials', '説明をやめる'),
    ('continue', '続ける'),
]

def tut_layout(rows, ja, wrap):
    """訳 ja を本文の欄に詰め直した新しい表を返す。入らなければ None"""
    t = tut_text(rows)
    if t is None:
        return None
    para, L, R, trows, span = t
    W = R - L + 1
    # 行頭禁則でぶら下がった字は、枠の手前の空白の欄（R+1）に入れてよい
    lines = wrap(_fix_ja(ja), W)
    if any(len(x) > W + 1 for x in lines):
        return None
    # 空いた行（span）は他の表と同じ定数のことがあるので、本文の行だけを使う
    if len(lines) > len(trows):
        return None
    new = list(rows)
    for k, r in enumerate(trows):
        x = lines[k] if k < len(lines) else ''
        s = new[r]
        new[r] = s[:L] + x + ' ' * (W + 1 - len(x)) + s[R + 2:]
    lr = [r for r in range(len(rows)) if any(ch.isalpha() for ch in rows[r])]
    for r in (lr[0], lr[-1]):
        s = new[r]
        for w, j in TUT_WORDS:
            if w == ' Tutorial ' and w in s:
                # 前後の空白を残し、余りは右の横線にする
                i = s.find(w)
                rep = j + '2' * (len(w) - len(j))
                s = s[:i] + rep + s[i + len(w):]
            else:
                s = _fill(s, w, j)
        new[r] = s
    return new
