@echo off
rem Detached finisher: waits for the launcher exe to be replaceable, then reinstalls the editable package.
rem Launch detached (survives the CLI session that locked the exe):
rem   powershell -NoProfile -Command "Start-Process -FilePath 'cmd.exe' -ArgumentList '/c','<this bat absolute path>' -WindowStyle Hidden"
rem Verify: tail <LOG> -> "done exitcode=0"
set REPO=D:\Hermes\hermes-agent
set EXE=%REPO%\venv\Scripts\hermes.exe
set UV=D:\Hermes\bin\uv.exe
set LOG=%REPO%\update-finish.log

echo [%date% %time%] wait: exe still locked by running session >> "%LOG%"

:wait
powershell -NoProfile -Command "try { $f=[IO.File]::OpenWrite('%EXE%'); $f.Close() } catch { exit 1 }" >nul 2>&1
if errorlevel 1 (
    timeout /t 15 /nobreak >nul
    goto wait
)

rem give the OS a moment to fully release
timeout /t 5 /nobreak >nul
echo [%date% %time%] unlocked - installing deps >> "%LOG%"
cd /d "%REPO%"
"%UV%" pip install -e . >> "%LOG%" 2>&1
echo [%date% %time%] done exitcode=%errorlevel% >> "%LOG%"