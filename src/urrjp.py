# Ultima Ratio Regum 日本語化: 本体の実行前に読み込まれる
# _res(i): DLL 埋め込み資源（zlib 展開済み）  _test: 試験版か  _dev: 試験版の読み込み元フォルダ
import sys, os, struct, time, re
if 'Translator' not in globals():
    # 試験版: 照合の核を読み込み元から読む（配布版は pack.py が前に付ける）
    exec(compile(open(os.path.join(_dev, 'trcore.py'), encoding='utf-8').read(), 'trcore.py', 'exec'), globals())
    exec(compile(open(os.path.join(_dev, 'tutgrid.py'), encoding='utf-8').read(), 'tutgrid.py', 'exec'), globals())

#TEST{
_logf = None
_seen = set()

def log(kind, s):
    global _logf
    if not _test:
        return
    key = (kind, s)
    if key in _seen:
        return
    _seen.add(key)
    try:
        if _logf is None:
            _logf = open(os.path.join(_testdir(), 'drawn.txt'), 'a', encoding='utf-8')
        _logf.write('%s\t%s\n' % (kind, s.replace('\n', '\\n')))
        _logf.flush()
    except Exception:
        pass

#TEST}
#REL def log(kind, s):
#REL     pass

def _load_data(i, name):
    if _dev:
        for d in (_dev, os.path.join(_dev, '..', 'build')):
            p = os.path.join(d, name)
            if os.path.exists(p):
                return open(p, 'rb').read()
    return _res(i)

#TEST{
# ---------------------------------------------------------------- 試験用の操作（試験版だけ）
# test/cmd.txt に書いた命令を画面の更新ごとに読む:
#   key NAME...   キーを順に入れる（enter esc up down left right tab space kp1..kp9 a-z 0-9 text:文字列）
#   shot NAME     test/capture/NAME.png にゲームの画面を保存
#   eval PY       __main__ の中で式を評価して test/eval.txt に書く
_keyq = []

def _testdir():
    return os.environ.get('URRJP_TESTDIR') or os.path.join(_dev or '.', '..', 'test')

def _mkkey(L, name):
    K = L.Key
    vk = {'enter': L.KEY_ENTER, 'esc': L.KEY_ESCAPE, 'up': L.KEY_UP, 'down': L.KEY_DOWN, 'left': L.KEY_LEFT,
          'right': L.KEY_RIGHT, 'tab': L.KEY_TAB, 'space': L.KEY_SPACE, 'back': L.KEY_BACKSPACE,
          'pgup': L.KEY_PAGEUP, 'pgdn': L.KEY_PAGEDOWN, 'kpenter': L.KEY_KPENTER}.get(name)
    if vk is not None:
        return K(vk=vk, c=32 if name == 'space' else 0, pressed=True)
    if name.startswith('kp') and name[2:].isdigit():
        return K(vk=getattr(L, 'KEY_KP' + name[2:]), c=0, pressed=True)
    if len(name) == 1:
        ch = name
        if ch.isdigit():
            return K(vk=getattr(L, 'KEY_' + ch), c=ord(ch), text=ch, pressed=True)
        return K(vk=L.KEY_CHAR, c=ord(ch), text=ch, pressed=True, shift=ch.isupper())
    raise ValueError(name)

def _poll_cmd(L):
    p = os.path.join(_testdir(), 'cmd.txt')
    if not os.path.exists(p):
        return
    try:
        lines = open(p, encoding='utf-8').read().splitlines()
        os.remove(p)
    except Exception:
        return
    for ln in lines:
        op, _, arg = ln.strip().partition(' ')
        try:
            if op == 'key':
                for n in arg.split():
                    if n.startswith('text:'):
                        _keyq.extend(_mkkey(L, c) if c != ' ' else _mkkey(L, 'space') for c in n[5:])
                    else:
                        _keyq.append(_mkkey(L, n))
            elif op == 'shot':
                d = os.path.join(_testdir(), 'capture')
                os.makedirs(d, exist_ok=True)
                import numpy as np, tcod.tileset, tcod.console
                w, h = L.console_get_width(0), L.console_get_height(0)
                tmp = tcod.console.Console(w, h, order='C')
                saved = None
                try:
                    saved = _scrape() if _T else None      # 待ちの間は英語に戻してあるので、訳を描いてから写す
                except Exception:
                    pass
                L.console_blit(0, 0, 0, w, h, tmp, 0, 0)
                if saved is not None:
                    saved[0][...] = saved[1]
                img = tcod.tileset.get_default().render(tmp)
                np.save(os.path.join(d, arg + '.npy'), img)
            elif op == 'evalj':
                r = eval(arg, globals())
                open(os.path.join(_testdir(), 'eval.txt'), 'w', encoding='utf-8').write(repr(r))
            elif op == 'eval':
                import __main__
                r = eval(arg, __main__.__dict__)
                open(os.path.join(_testdir(), 'eval.txt'), 'w', encoding='utf-8').write(repr(r))
        except Exception as e:
            log('error', 'cmd %r: %r' % (ln, e))

def _install_test(L):
    o_wait = L.console_wait_for_keypress
    o_check = L.console_check_for_keypress
    def console_wait_for_keypress(flush=False):
        while True:
            if _keyq:
                return _keyq.pop(0)
            k = o_check(L.KEY_PRESSED)
            if k.vk != L.KEY_NONE:
                return k
            _poll_cmd(L)
            time.sleep(0.02)
    def console_check_for_keypress(flags=None):
        if _keyq:
            return _keyq.pop(0)
        return o_check(flags) if flags is not None else o_check()
    L.console_wait_for_keypress = console_wait_for_keypress
    L.console_check_for_keypress = console_check_for_keypress

#TEST}
# ---------------------------------------------------------------- 字形
_fonts = {}

def _font(cell):
    if cell in _fonts:
        return _fonts[cell]
    raw = _load_data(2 if cell == 8 else 3, 'font%d.bin' % cell)
    n, cw, ch = struct.unpack_from('<IBB', raw, 4)
    rb = (cw + 7) // 8
    rec = 4 + rb * ch
    d = {}
    p = 10
    for _ in range(n):
        cp = struct.unpack_from('<I', raw, p)[0]
        d[cp] = raw[p + 4:p + rec]
        p += rec
    _fonts[cell] = (cw, ch, rb, d)
    return _fonts[cell]

_glyph_cache = {}

def add_glyphs():
    """今の既定タイルセットに日本語の字形を足す"""
    import numpy as np
    import tcod.tileset
    ts = tcod.tileset.get_default()
    th, tw = ts.tile_height, ts.tile_width
    src = 12 if min(th, tw) >= 12 else 8
    cw, chh, rb, d = _font(src)
    oy = max(0, (th - chh) // 2)
    ox = max(0, (tw - cw) // 2)
    t0 = time.time()
    for cp, rows in d.items():
        a = np.zeros((th, tw), dtype=np.uint8)
        for r in range(min(chh, th - oy)):
            v = int.from_bytes(rows[r * rb:(r + 1) * rb], 'big')
            for c in range(min(cw, tw - ox)):
                if v & (1 << (rb * 8 - 1 - c)):
                    a[oy + r, ox + c] = 255
        ts.set_tile(cp, a)
    log('info', 'glyphs %dx%d from %d: %d in %.2fs' % (tw, th, src, len(d), time.time() - t0))

# ---------------------------------------------------------------- 差し替え
def install():
    import libtcodpy as L
    import textwrap
#TEST{
    if _test and os.environ.get('URRJP_NOTR'):
        # 試験版で、訳さずに英語のまま動かす（見比べ用）
        o_flush0 = L.console_flush
        def console_flush0(*a, **k):
            r = o_flush0(*a, **k)
            _poll_cmd(L)
            return r
        L.console_flush = console_flush0
        _install_test(L)
        return
#TEST}

    o_set_font = L.console_set_custom_font
    def console_set_custom_font(*a, **k):
        r = o_set_font(*a, **k)
        try:
            add_glyphs()
        except Exception as e:
            log('error', 'add_glyphs %r' % e)
        return r
    L.console_set_custom_font = console_set_custom_font

    o_init_root = L.console_init_root
    def console_init_root(w, h, title='', *a, **k):
#TEST{
        if _test:
            title = (title or '') + ' [URRJP-TEST]'
#TEST}
        r = o_init_root(w, h, title, *a, **k)
        return r
    L.console_init_root = console_init_root

    load_tr()

    # ---- 一行の描画: 訳して描く。同じ行の「キー名だけ色を変えて上書き」は訳文の中の位置へ移す
    o_print_ex = L.console_print_ex
    LEFT, RIGHT, CENTER = L.LEFT, L.RIGHT, L.CENTER

    def startx(x, n, align):
        if align == CENTER:
            return x - n // 2
        if align == RIGHT:
            return x - n + 1
        return x

    def _alive(con, reg):
        # 訳文がまだ画面に残っているか（別の画面で描いた古い記録なら False）
        # キー名や矢印は後から色違いで上書きされるので、日本語の字で確かめる
        rsx, en, ja, jsx = reg
        cs = [(i, c) for i, c in enumerate(ja) if ord(c) >= 0x3000]
        if not cs:
            return True
        cs = cs[:4]
        hit = 0
        for i, c in cs:
            try:
                if L.console_get_char(con if con is not None else 0, jsx + i, y_of[0]) == ord(c):
                    hit += 1
            except Exception:
                return True
        return hit * 2 >= len(cs)
    y_of = [0]

    def console_print_ex(con, x, y, flag, align, fmt, *a):
        try:
            if isinstance(fmt, str) and not a and _ascii_text(fmt):
                key = (id(con) if con is not None else 0, y)
                n = len(fmt)
                sx = startx(x, n, align)
                # 上書きか
                for reg in _rows.get(key, ()):
                    rsx, en, ja, jsx = reg
                    off = sx - rsx
                    if 0 <= off and off + n <= len(en) and en[off:off + n] == fmt and len(fmt.strip()) < len(en.strip()):
                        y_of[0] = y
                        if not _alive(con, reg):
                            _rows[key] = [r for r in _rows[key] if r is not reg]
                            break
                        k = ja.find(fmt.strip())
                        if k < 0:
                            t = _T.tr(fmt.strip()) if _T else None
                            k = ja.find(t) if t else -1
                            if k >= 0:
                                return o_print_ex(con, jsx + k, y, flag, LEFT, t)
                            return None
                        lead = len(fmt) - len(fmt.lstrip())
                        return o_print_ex(con, jsx + k - lead, y, flag, LEFT, fmt)
                ja = tr(fmt, 'print')
                if ja is not None and ja != fmt:
                    jsx = startx(x, len(ja), align)
                    ft = fmt.strip().split(' ')[0]
                    if align != LEFT and ft and ja.lstrip().startswith(ft) and not ft.isalpha():
                        lead = len(fmt) - len(fmt.lstrip())
                        jl = ja.lstrip()
                        jsx = sx + lead
                        regs = [r for r in _rows.get(key, ()) if r[0] + len(r[1]) <= sx or r[0] >= sx + n]
                        regs.append((sx, fmt, ' ' * lead + jl, sx))
                        _rows[key] = regs
                        out = ' ' * lead + jl
                        if len(out) < n:
                            out += ' ' * (n - len(out))
                        return o_print_ex(con, sx, y, flag, LEFT, out)
                    regs = [r for r in _rows.get(key, ()) if r[0] + len(r[1]) <= sx or r[0] >= sx + n]
                    # 同じ行で、訳した語のすぐ後ろ（英語で 0〜1 字あけ）に続けて描く語（形容詞＋名詞など）: 訳の後ろへ詰める
                    if align == LEFT:
                        for r in regs:
                            if (r[1] != r[2] and r[0] + len(r[1]) <= sx <= r[0] + len(r[1]) + 1 and not _asc_end.search(r[2].rstrip())
                                    and r[2].rstrip()[-1:] in _MODEND
                                    and not r[1].rstrip().endswith((']', ')', ':', '.', ',')) and not fmt.lstrip().startswith(('[', '('))):
                                jsx = r[3] + len(r[2].rstrip())
                                x = jsx
                                break
                    regs.append((sx, fmt, ja, jsx))
                    _rows[key] = regs
                    # 英語より短いときは、英語の幅の残りを空白で消す（背景の塗りを保つため）
                    if len(ja) < n and align == LEFT:
                        ja = ja + ' ' * (n - len(ja))
                    elif len(ja) < n and align == CENTER and fmt.startswith(' ') and fmt.endswith(' '):
                        # 枠の線の上の見出し（前後に空白）: 詰め物をせず、下の線を見せる
                        jsx = startx(x, len(ja), CENTER)
                        _rows[key][-1] = (sx, fmt, ' ' * (jsx - sx) + ja, sx)
                        return o_print_ex(con, jsx, y, flag, LEFT, ja)
                    elif len(ja) < n and align == CENTER:
                        pad = n - len(ja)
                        ja = ' ' * (pad // 2) + ja + ' ' * (pad - pad // 2)
                        jsx = sx
                        _rows[key][-1] = (sx, fmt, ja, sx)
                        return o_print_ex(con, sx, y, flag, LEFT, ja)
                    return o_print_ex(con, x, y, flag, align, ja)
        except Exception as e:
            log('error', 'print_ex %r' % e)
        return o_print_ex(con, x, y, flag, align, fmt, *a)
    L.console_print_ex = console_print_ex

    # ---- 1 字の上書き（キー名の 1 字だけ色を変える など）: 英語の位置から訳文の中の同じ語の位置へ移す
    def _remap(con, x, y, c):
        key = (id(con) if con is not None else 0, y)
        regs = _rows.get(key)
        if not regs:
            return x
        ch = c if isinstance(c, str) else (chr(c) if isinstance(c, int) else None)
        if not ch or not (' ' < ch < '\x7f'):
            return x
        for reg in regs:
            rsx, en, ja, jsx = reg
            off = x - rsx
            if 0 <= off < len(en) and en[off] == ch and en != ja:
                y_of[0] = y
                if not _alive(con, reg):
                    _rows[key] = [r for r in regs if r is not reg]
                    return x
                # 英語のその字を含む語（空白で区切った一続き）を訳文の中で探す
                a = off
                while a > 0 and en[a - 1] != ' ':
                    a -= 1
                b = off
                while b < len(en) and en[b] != ' ':
                    b += 1
                tok = en[a:b]
                k = ja.find(tok)
                if k >= 0:
                    return jsx + k + (off - a)
                return None
        return x

    o_put_ex = L.console_put_char_ex
    def console_put_char_ex(con, x, y, c, *a, **k):
        try:
            nx = _remap(con, x, y, c)
            if nx is None:
                return None
            x = nx
        except Exception as e:
            log('error', 'put_ex %r' % e)
        return o_put_ex(con, x, y, c, *a, **k)
    L.console_put_char_ex = console_put_char_ex

    o_put = L.console_put_char
    def console_put_char(con, x, y, c, *a, **k):
        try:
            nx = _remap(con, x, y, c)
            if nx is None:
                return None
            x = nx
        except Exception as e:
            log('error', 'put %r' % e)
        return o_put(con, x, y, c, *a, **k)
    L.console_put_char = console_put_char

    o_clear = L.console_clear
    def console_clear(con):
        k = id(con) if con is not None else 0
        for key in [kk for kk in _rows if kk[0] == k]:
            del _rows[key]
        return o_clear(con)
    L.console_clear = console_clear

    # ---- 段落の折り返し: 訳してから日本語の決まりで折り返す
    o_wrap = textwrap.wrap
    def wrap(text, width=70, **k):
        try:
            if isinstance(text, str) and _ascii_text(text):
                ja = tr(text, 'wrap')
                if ja is not None and ja != text:
                    return jwrap(ja, width)
        except Exception as e:
            log('error', 'wrap %r' % e)
        return o_wrap(text, width, **k)
    textwrap.wrap = wrap

    # ---- 1 字ずつ描かれた英語: 画面を出す直前に読み取って訳を描き、出した後に戻す
    o_flush = L.console_flush
    def console_flush(*a, **k):
        saved = None
#TEST{
        if _test and _noscr[0]:
            r = o_flush(*a, **k)
            _poll_cmd(L)
            return r
#TEST}
        if not _tut_state[0]:
            try:
                if _patch_tut():
                    _tut_state[0] = 1
                    _patch_len()
            except Exception as e:
                _tut_state[0] = 1
                log('error', 'tut %r' % e)
        try:
            saved = _scrape()
        except Exception as e:
            log('error', 'scrape %r' % e)
        try:
            r = o_flush(*a, **k)
#TEST{
            if _test:
                _poll_cmd(L)       # 撮影は訳を描いた状態で
#TEST}
            return r
        finally:
            if saved is not None:
                try:
                    saved[0][...] = saved[1]
                except Exception:
                    pass
    L.console_flush = console_flush

#TEST{
    if _test:
        _install_test(L)
#TEST}
    log('info', 'installed')

# ---------------------------------------------------------------- 訳
_T = None
_TUT = {}
_noscr = [0]         # 試験用: 1 にすると画面の読み取りを止める
_tut_state = [0]     # 0: まだ  1: 済み

def _patch_tut():
    """本体の tutorial 関数の表（tgrid）を訳に差し替える"""
    import __main__, types
    f = __main__.__dict__.get('tutorial')
    if f is None or not hasattr(f, '__code__'):
        return False
    co = f.__code__
    consts = list(co.co_consts)
    done = {}
    n = 0
    for idx in tut_grids(co):
        rows = [co.co_consts[i] for i in idx]
        t = tut_text(rows)
        if t is None:
            continue
        ja = _TUT.get(t[0])
        if not ja:
            log('miss_tut', t[0])
            continue
        new = tut_layout(rows, ja, jwrap)
        if new is None:
            log('error', 'tut layout %s' % t[0][:50])
            continue
        for i, a, b in zip(idx, rows, new):
            if a == b:
                continue
            if i in done and done[i] != b:
                log('error', 'tut conflict %r' % a)
                continue
            done[i] = b
            consts[i] = b
        n += 1
    f.__code__ = types.CodeType(co.co_argcount, co.co_kwonlyargcount, co.co_nlocals, co.co_stacksize,
                                co.co_flags, co.co_code, tuple(consts), co.co_names, co.co_varnames,
                                co.co_filename, co.co_name, co.co_firstlineno, co.co_lnotab,
                                co.co_freevars, co.co_cellvars)
    log('info', 'tutorial %d' % n)
    return True

# 右寄せを「x - len(文)」で計算している関数: len を訳文の長さを返すものに差し替える
_LEN_FUNCS = ('creaturequery',)

def _urrjp_len(o):
    if isinstance(o, str) and _T is not None and o.strip():
        try:
            v = _T.tr(o)
            if v:
                return len(v)
        except Exception:
            pass
    return len(o)

def _patch_len():
    """x - len(文) の形の len だけを _urrjp_len に替える（表の行の長さなどほかの len は替えない）"""
    import __main__, types, dis
    __main__.__dict__['_urrjp_len'] = _urrjp_len
    for name in _LEN_FUNCS:
        f = __main__.__dict__.get(name)
        if f is None or not hasattr(f, '__code__'):
            continue
        co = f.__code__
        if 'len' not in co.co_names:
            continue
        names = list(co.co_names)
        if '_urrjp_len' not in names:
            names.append('_urrjp_len')
        ni = names.index('_urrjp_len')
        if ni > 255:
            log('error', 'len patch: too many names in %s' % name)
            continue
        ins = list(dis.get_instructions(co))
        code = bytearray(co.co_code)
        n = 0
        for k, a in enumerate(ins):
            if a.opname != 'LOAD_GLOBAL' or a.argval != 'len' or (k and ins[k - 1].opname == 'EXTENDED_ARG'):
                continue
            # 引数を積んでから CALL_FUNCTION 1、その直後が BINARY_SUBTRACT
            depth = 0
            for b in ins[k + 1:k + 12]:
                if b.opname == 'CALL_FUNCTION' and b.arg == 1 and depth == 1:
                    nb = ins[ins.index(b) + 1]
                    if nb.opname == 'BINARY_SUBTRACT':
                        code[a.offset + 1] = ni
                        n += 1
                    break
                if b.opname in ('LOAD_FAST', 'LOAD_CONST', 'LOAD_GLOBAL', 'LOAD_DEREF'):
                    depth += 1
                elif b.opname in ('BINARY_SUBSCR', 'LOAD_ATTR'):
                    depth += 0 if b.opname == 'LOAD_ATTR' else -1
                else:
                    break
        if n:
            f.__code__ = types.CodeType(co.co_argcount, co.co_kwonlyargcount, co.co_nlocals, co.co_stacksize,
                                        co.co_flags, bytes(code), co.co_consts, tuple(names), co.co_varnames,
                                        co.co_filename, co.co_name, co.co_firstlineno, co.co_lnotab,
                                        co.co_freevars, co.co_cellvars)
        log('info', 'len patch %s %d' % (name, n))

_rows = {}
_asc_end = re.compile('[A-Za-z0-9]$')
# 名詞を修飾する訳の末尾（華美な・木の・古い・砕かれた など）: この後ろに続く語だけ詰めて描く
_MODEND = set('なのいたるしき')

def _ascii_text(s):
    return any('A' <= c <= 'Z' or 'a' <= c <= 'z' for c in s) and all(ord(c) < 0x3000 for c in s)

def load_tr():
    global _T
    import json
    raw = _load_data(4, 'urrjp.dat')
    if not raw:
        log('error', 'no urrjp.dat')
        return
    d = json.loads(raw.decode('utf-8'))
    exact = d['exact']
    tmpl = [tuple(x) for x in d['tmpl']]
    # 利用者の直し: ゲームのフォルダの urrjp_fix.tsv（英文<TAB>訳）
    try:
        p = os.path.join(os.path.dirname(sys.executable), 'urrjp_fix.tsv')
        if os.path.exists(p):
            for ln in open(p, encoding='utf-8-sig'):
                ln = ln.rstrip('\r\n')
                if '\t' in ln and not ln.startswith('#'):
                    en, ja = ln.split('\t', 1)
                    if '{1}' in en:
                        tmpl.insert(0, (re.sub(r'\{\d+\}', '\x01', en), ja, 1))
                    else:
                        exact[en] = ja
    except Exception as e:
        log('error', 'fix %r' % e)
    _T = Translator(exact, tmpl)
    _T.set_variants(d.get('variants') or {})
    _TUT.update(d.get('tut') or {})
    log('info', 'tr exact %d tmpl %d' % (len(exact), len(tmpl)))

def tr(s, kind):
    if _T is None:
        return None
    r = _T.tr(s)
    if r is None:
        log('miss_' + kind, s)
    return r

# 行頭に来てはいけない字・行末に来てはいけない字
_NOHEAD = set('、。，．,.・ー〜！？!?）)」』】〕ぁぃぅぇぉっゃゅょゎァィゥェォッャュョヮヵヶ々ゝゞ：；:;')
_NOTAIL = set('（(「『【〔')

def jwrap(text, width):
    """日本語の折り返し。英数字の語は割らない。行頭・行末の禁則を守る"""
    out = []
    for para in text.split('\n'):
        toks = re.findall(r'[A-Za-z0-9][A-Za-z0-9\'`.,\-/%]*|\s+|.', para)
        line = ''
        for t in toks:
            if t.isspace():
                if line:
                    if len(line) + 1 > width:
                        out.append(line.rstrip()); line = ''
                    else:
                        line += ' '
                continue
            if len(line) + len(t) <= width:
                line += t
                continue
            # 入らない
            if len(t) == 1 and t in _NOHEAD and line:
                # 行頭禁則: 前の行にぶら下げる（1 字だけ幅を超えてよい）
                line += t
                out.append(line); line = ''
                continue
            if line:
                # 行末禁則: 行末の開き括弧は次の行へ送る
                carry = ''
                while line and line[-1] in _NOTAIL:
                    carry = line[-1] + carry
                    line = line[:-1]
                out.append(line.rstrip())
                line = carry
            while len(t) > width:
                out.append(t[:width]); t = t[width:]
            line += t
        if line.strip() or not out:
            out.append(line.rstrip())
    return [l for l in out if l != ''] or ['']

# 画面の読み取り
_TXT = re.compile(r"[A-Za-z0-9(\[`\"'][A-Za-z0-9,.'!?;:()\[\]`\"/&%+\-]*(?: [A-Za-z0-9,.'!?;:()\[\]`\"/&%+\-]+)*")
_rowcache = {}

def _scrape():
    import numpy as np
    import tcod.console
    root = tcod.console.Console._get_root()
    ch = root.ch
    h, w = ch.shape
    asc = np.where(ch < 128, ch, 1).astype(np.uint8)
    edits = []
    for y in range(h):
        row = asc[y].tobytes().decode('latin-1')
        if not any('a' <= c <= 'z' or 'A' <= c <= 'Z' for c in row):
            continue
        res = _rowcache.get(row)
        if res is None:
            res = []
            for m in _TXT.finditer(row):
                s = m.group(0)
                if not re.search('[A-Za-z]{3}', s):
                    continue
                ja = _T.tr(s) if _T else None
                if ja is None and _T:
                    # 選択肢を並べた行（Enabled Disabled Reset? など）: 語ごとに訳せればそれぞれの位置に描く
                    ws = list(re.finditer(r'\S+', s))
                    if 2 <= len(ws) <= 5:
                        sub = []
                        for wm in ws:
                            t = _T.tr(wm.group(0))
                            if t is None or len(t) > len(wm.group(0)):
                                sub = None
                                break
                            sub.append((m.start() + wm.start(), m.start() + wm.end(), t))
                        if sub:
                            res.extend(sub)
                            continue
                if ja is None:
                    if _test:
                        log('miss_scr', s)
                    continue
                if ja == s or len(ja) > len(s) + 2:
                    continue
                res.append((m.start(), m.end(), ja))
            if len(_rowcache) > 4000:
                _rowcache.clear()
            _rowcache[row] = res
        for st, en, ja in res:
            edits.append((y, st, en, ja))
    if not edits:
        return None
    saved = ch.copy()
    for y, st, en, ja in edits:
        n = en - st
        for i in range(n):
            if st + i < w:
                ch[y, st + i] = ord(ja[i]) if i < len(ja) else 32
        for i in range(n, len(ja)):
            if st + i < w and ch[y, st + i] == 32:
                ch[y, st + i] = ord(ja[i])
    return (ch, saved)
