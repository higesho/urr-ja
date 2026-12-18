@echo off
rem 引数なし: 配布版を ..\build\version.dll に作る
rem build.bat test: 試験版（/DURRJP_TEST）を ..\build\test\version.dll に作る（配布しない）
call "C:\Program Files\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvars64.bat" >nul 2>nul
cd /d "%~dp0"
set O=..\build\release
set OUT=..\build\version.dll
set DEF=
if "%1"=="test" (
  set O=..\build\test
  set OUT=..\build\test\version.dll
  set DEF=/DURRJP_TEST
)
if not exist %O% mkdir %O%
python -I tools\pack.py %O% || exit /b 1
rc /nologo %DEF% /fo %O%\urrjp.res urrjp.rc || exit /b 1
set MH=minhook\src\hook.c minhook\src\buffer.c minhook\src\trampoline.c minhook\src\hde\hde64.c
cl /nologo /utf-8 /O2 /MT /W3 /LD /D_CRT_SECURE_NO_WARNINGS /Iminhook\include %DEF% /Fo%O%\ proxy.c urrjp.c %MH% %O%\urrjp.res /Fe%OUT% /link /DEF:version.def kernel32.lib user32.lib || exit /b 1
