# BDF から字形の表を作る: 出力は zlib 前の生データ
#  形式: b'URJF' + 個数(u32) + [符号位置(u32), 幅(u8), 高さ(u8), 行の並び(1 行 ceil(幅/8) バイト)]...
import sys, struct

def read_bdf(path):
    glyphs = {}
    cur = None
    with open(path, 'r', encoding='latin-1') as f:
        lines = f.read().splitlines()
    i = 0
    enc_is_jis = None
    fbb = (8, 8, 0, 0)
    while i < len(lines):
        ln = lines[i]
        if ln.startswith('FONTBOUNDINGBOX'):
            fbb = tuple(map(int, ln.split()[1:5]))
        if ln.startswith('CHARSET_REGISTRY'):
            enc_is_jis = 'JISX0208' in ln.upper()
        if ln.startswith('STARTCHAR'):
            cur = {}
        elif ln.startswith('ENCODING') and cur is not None:
            cur['enc'] = int(ln.split()[1])
        elif ln.startswith('BBX') and cur is not None:
            w, h, x, y = map(int, ln.split()[1:5])
            cur['bbx'] = (w, h, x, y)
        elif ln == 'BITMAP' and cur is not None:
            rows = []
            i += 1
            while lines[i] != 'ENDCHAR':
                rows.append(int(lines[i], 16)); i += 1
            cur['rows'] = rows
            cur['rowbytes'] = (cur['bbx'][0] + 7) // 8
            glyphs[cur['enc']] = cur
            cur = None
        i += 1
    return glyphs, enc_is_jis, fbb

def jis_to_unicode(code):
    b = bytes([(code >> 8) | 0x80, (code & 0xff) | 0x80])
    try:
        return b.decode('euc_jp')
    except UnicodeDecodeError:
        return None

def main(bdf, out, cell):
    glyphs, is_jis, fbb = read_bdf(bdf)
    FW, FH, FX, FY = fbb
    items = []
    for enc, g in glyphs.items():
        if is_jis:
            ch = jis_to_unicode(enc)
        else:
            ch = chr(enc) if enc > 0 else None
        if not ch or len(ch) != 1 or ord(ch) < 0x100:
            continue
        w, h, x, y = g['bbx']
        # 字体の外枠を基準に cell x cell へ置く
        rb = g['rowbytes']
        top = (FH + FY) - (h + y)
        left = x - FX
        grid = [0] * cell
        for r, v in enumerate(g['rows']):
            rr = top + r
            if not 0 <= rr < cell:
                continue
            for c in range(w):
                cc = left + c
                if 0 <= cc < cell and v & (1 << (rb * 8 - 1 - c)):
                    grid[rr] |= 1 << (cell - 1 - cc)
        items.append((ord(ch), grid))
    items.sort()
    rbo = (cell + 7) // 8
    buf = bytearray(b'URJF' + struct.pack('<IBB', len(items), cell, cell))
    for cp, grid in items:
        buf += struct.pack('<I', cp)
        for bits in grid:
            buf += (bits << (rbo * 8 - cell)).to_bytes(rbo, 'big')  # 行は左寄せ
    open(out, 'wb').write(buf)
    print(out, len(items), 'glyphs', len(buf), 'bytes')

if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2], int(sys.argv[3]))
