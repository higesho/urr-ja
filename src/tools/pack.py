# DLL に埋め込む資源を zlib で固めて build/<out>/res_*.bin に書く
# 字形（build/font8.bin・font12.bin）と訳の表（build/urrjp.dat）はこのリポジトリに含まれません
import sys, os, zlib
here = os.path.dirname(os.path.abspath(__file__))
root = os.path.dirname(here)
out = sys.argv[1]
if not os.path.isabs(out):
    out = os.path.join(root, out)
os.makedirs(out, exist_ok=True)

def rd(p):
    return open(p, 'rb').read() if os.path.exists(p) else b''

# 実行するコードは 照合の核 + チュートリアルの表 + 本体
release = os.path.basename(os.path.normpath(out)) != 'test'

def strip_test(b):
    # 配布版: #TEST{ ... #TEST} の行を除き、#REL で始まる行を生かす
    out, skip = [], 0
    for ln in b.decode('utf-8').split('\n'):
        t = ln.strip()
        if t == '#TEST{':
            skip += 1
            continue
        if t == '#TEST}':
            skip -= 1
            continue
        if skip:
            continue
        if ln.startswith('#REL '):
            ln = ln[5:]
        out.append(ln)
    assert skip == 0
    return '\n'.join(out).encode('utf-8')

code = (rd(os.path.join(root, 'trcore.py')) + b'\n' + rd(os.path.join(root, 'tutgrid.py'))
        + b'\n' + rd(os.path.join(root, 'urrjp.py')))
if release:
    code = strip_test(code)
    for w in (b'_poll_cmd', b'URRJP_TEST', b'URRJP_NOTR', b'cmd.txt', b'drawn.txt', b'eval.txt', b'_testdir'):
        assert w not in code, w
    compile(code, 'urrjp.py', 'exec')
items = [
    ('res_code.bin', code),
    ('res_font8.bin', rd(os.path.join(root, '..', 'build', 'font8.bin'))),
    ('res_font12.bin', rd(os.path.join(root, '..', 'build', 'font12.bin'))),
    ('res_tr.bin', rd(os.path.join(root, '..', 'build', 'urrjp.dat'))),
]
for name, data in items:
    open(os.path.join(out, name), 'wb').write(zlib.compress(data, 9))
    print(name, len(data))
