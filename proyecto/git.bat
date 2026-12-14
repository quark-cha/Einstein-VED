@echo off
setlocal
chcp 65001 >nul 2>&1
set PYTHONUTF8=1
set PYTHONIOENCODING=utf-8
cd /d "%~dp0.." || exit /b 1
if exist "C:\Python313\python.exe" goto python_fijo
where py >nul 2>&1
if not errorlevel 1 goto python_py
python -B "%~dp0gestor_git.py" %*
goto terminar
:python_fijo
"C:\Python313\python.exe" -B "%~dp0gestor_git.py" %*
goto terminar
:python_py
py -3 -B "%~dp0gestor_git.py" %*
:terminar
set "CODIGO=%errorlevel%"
exit /b %CODIGO%
