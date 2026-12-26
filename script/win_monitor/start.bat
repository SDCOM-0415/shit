@echo off
setlocal
pushd "%~dp0" || exit /b 1
set "PYTHONUTF8=1"
set "OPEN=--open"
if /i "%~1"=="--no-open" set "OPEN="
py -3 -c "import sys; sys.exit(sys.version_info < (3,9))" >nul 2>&1
if not errorlevel 1 (
    py -3 monitor.py --local %OPEN%
    goto done
)
python -c "import sys; sys.exit(sys.version_info < (3,9))" >nul 2>&1
if errorlevel 1 (
    echo Python 3.9 or newer is required. Install Python and add it to PATH.
    goto failed
)
python monitor.py --local %OPEN%
:done
if errorlevel 1 goto failed
popd
exit /b 0
:failed
popd
pause
exit /b 1
