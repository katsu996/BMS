@echo off
setlocal
pushd "%~dp0" || exit /b 1
set "script=%~dp0public_songdata.py"
if not exist "%script%" (
    set "script=%~dp0..\tools\table-filter\public_songdata.py"
    if not exist "songdata.db" cd ..
)
where py >nul 2>&1
if errorlevel 1 (
    python -I "%script%" %*
) else (
    py -3 -I "%script%" %*
)
set "status=%ERRORLEVEL%"
popd
if not "%status%"=="0" echo Update failed. Check the messages above.
if "%~1"=="" pause
exit /b %status%
