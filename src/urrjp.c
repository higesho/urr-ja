/* Ultima Ratio Regum 日本語化: version.dll の代理
   python37.dll の PyEval_EvalCode を横取りし、本体スクリプトの実行直前に
   DLL に埋め込んだ Python（urrjp.py）を流し込む。 */
#include <windows.h>
#include <stdio.h>
#include <string.h>
#include "MinHook.h"

void proxy_init(void);

static HMODULE g_self;
typedef void *PyObj;
typedef PyObj (*EvalCode_t)(PyObj, PyObj, PyObj);
static EvalCode_t o_EvalCode;
static PyObj (*p_GetAttrString)(PyObj, const char *);
static const char *(*p_AsUTF8)(PyObj);
static void (*p_DecRef)(PyObj);
static void (*p_ErrClear)(void);
static PyObj (*p_RunString)(const char *, int, PyObj, PyObj, void *);
static PyObj (*p_DictNew)(void);
static int (*p_DictSet)(PyObj, const char *, PyObj);
static PyObj (*p_Builtins)(void);
static int g_done;

/* Python から ctypes で呼ぶ: 埋め込み資源の先頭と大きさ */
__declspec(dllexport) unsigned int URRJP_GetRes(int id, const void **out)
{
    HRSRC r = FindResourceW(g_self, MAKEINTRESOURCEW(id), (LPCWSTR)RT_RCDATA);
    if (!r) { *out = NULL; return 0; }
    HGLOBAL h = LoadResource(g_self, r);
    *out = LockResource(h);
    return SizeofResource(g_self, r);
}

__declspec(dllexport) int URRJP_IsTest(void)
{
#ifdef URRJP_TEST
    return 1;
#else
    return 0;
#endif
}

static const char BOOT[] =
        "def _urrjp_boot():\n"
        " import sys, types, ctypes, zlib, os\n"
        " dll = ctypes.CDLL(@DLL@)\n"
        " dll.URRJP_GetRes.restype = ctypes.c_uint\n"
        " dll.URRJP_GetRes.argtypes = [ctypes.c_int, ctypes.POINTER(ctypes.c_void_p)]\n"
        " def res(i):\n"
        "  p = ctypes.c_void_p()\n"
        "  n = dll.URRJP_GetRes(i, ctypes.byref(p))\n"
        "  return zlib.decompress(ctypes.string_at(p.value, n)) if n else None\n"
        " src = None\n"
#ifdef URRJP_TEST
        " dev = os.environ.get('URRJP_DEV') if dll.URRJP_IsTest() else None\n"
        " if dev:\n"
        "  src = open(os.path.join(dev, 'urrjp.py'), 'rb').read()\n"
#else
        " dev = None\n"
#endif
        " if src is None:\n"
        "  src = res(1)\n"
        " m = types.ModuleType('urrjp')\n"
        " m.__dict__['_res'] = res\n"
        " m.__dict__['_test'] = bool(dll.URRJP_IsTest())\n"
        " m.__dict__['_dev'] = dev\n"
        " m.__dict__['_dllpath'] = @DLL@\n"
        " sys.modules['urrjp'] = m\n"
        " exec(compile(src, 'urrjp.py', 'exec'), m.__dict__)\n"
        " m.install()\n"
        "try:\n"
        " _urrjp_boot()\n"
        "except Exception:\n"
        " import traceback, os\n"
        " try:\n"
        "  open(os.path.join(os.environ.get('TEMP','.'),'urrjp_error.txt'),'w').write(traceback.format_exc())\n"
        " except Exception: pass\n"
        "del _urrjp_boot\n";

/* @DLL@ をこの DLL のパス（UTF-8 の文字列リテラル）に置き換えて流す */
static void run_boot(void)
{
    wchar_t wpath[MAX_PATH];
    char path[MAX_PATH * 4], q[MAX_PATH * 4 + 16], buf[8192];
    GetModuleFileNameW(g_self, wpath, MAX_PATH);
    WideCharToMultiByte(CP_UTF8, 0, wpath, -1, path, sizeof path, NULL, NULL);
    snprintf(q, sizeof q, "r'''%s'''", path);
    const char *t = BOOT;
    char *o = buf;
    size_t ql = strlen(q);
    while (*t && (size_t)(o - buf) + ql + 2 < sizeof buf) {
        if (strncmp(t, "@DLL@", 5) == 0) { memcpy(o, q, ql); o += ql; t += 5; continue; }
        *o++ = *t++;
    }
    *o = 0;
    /* 本体実行前の __main__ にはまだ __builtins__ が無いので、専用の辞書で流す */
    PyObj d = p_DictNew();
    if (!d) { p_ErrClear(); return; }
    p_DictSet(d, "__builtins__", p_Builtins());
    PyObj r = p_RunString(buf, 257 /* Py_file_input */, d, d, NULL);
#ifdef URRJP_TEST
    {
        if (!r) { void (*pr)(void) = (void *)GetProcAddress(GetModuleHandleW(L"python37.dll"), "PyErr_Print"); pr(); }
    }
#endif
    if (r) p_DecRef(r); else p_ErrClear();
    p_DecRef(d);
}

static int is_main_script(const char *fn)
{
    char exe[MAX_PATH], *b, *dot;
    GetModuleFileNameA(NULL, exe, MAX_PATH);
    b = strrchr(exe, '\\'); b = b ? b + 1 : exe;
    dot = strrchr(b, '.'); if (dot) *dot = 0;
    const char *f = strrchr(fn, '\\'); f = f ? f + 1 : fn;
    const char *g = strrchr(f, '/'); if (g) f = g + 1;
    size_t n = strlen(b);
    return _strnicmp(f, b, n) == 0 && _stricmp(f + n, ".py") == 0;
}

static PyObj h_EvalCode(PyObj co, PyObj g, PyObj l)
{
    if (!g_done) {
        PyObj fn = p_GetAttrString(co, "co_filename");
        if (fn) {
            const char *s = p_AsUTF8(fn);
            /* 本体のスクリプトは exe と同じ名前（URR0104d.py）。初期化や PyInstaller の前処理は除く */
            if (s && is_main_script(s)) {
                g_done = 1;
                run_boot();
            }
            p_DecRef(fn);
        } else {
            p_ErrClear();
        }
    }
    return o_EvalCode(co, g, l);
}

static void setup(void)
{
    HMODULE py = GetModuleHandleW(L"python37.dll");
    if (!py) return;
    void *target = (void *)GetProcAddress(py, "PyEval_EvalCode");
    p_GetAttrString = (void *)GetProcAddress(py, "PyObject_GetAttrString");
    p_AsUTF8 = (void *)GetProcAddress(py, "PyUnicode_AsUTF8");
    p_DecRef = (void *)GetProcAddress(py, "Py_DecRef");
    p_ErrClear = (void *)GetProcAddress(py, "PyErr_Clear");
    p_RunString = (void *)GetProcAddress(py, "PyRun_StringFlags");
    p_DictNew = (void *)GetProcAddress(py, "PyDict_New");
    p_DictSet = (void *)GetProcAddress(py, "PyDict_SetItemString");
    p_Builtins = (void *)GetProcAddress(py, "PyEval_GetBuiltins");
    if (!target || !p_GetAttrString || !p_AsUTF8 || !p_DecRef || !p_ErrClear || !p_RunString || !p_DictNew || !p_DictSet || !p_Builtins) return;
    if (MH_Initialize() != MH_OK) return;
    if (MH_CreateHook(target, (void *)h_EvalCode, (void **)&o_EvalCode) != MH_OK) return;
    MH_EnableHook(target);
}

BOOL WINAPI DllMain(HINSTANCE h, DWORD reason, LPVOID r)
{
    if (reason == DLL_PROCESS_ATTACH) {
        g_self = h;
        DisableThreadLibraryCalls(h);
        proxy_init();
        setup();
    }
    return TRUE;
}
