@echo off
rem setup.bat [core^|porting^|creation^|models^|all]
rem Makes a Python environment (.venv) in this folder and installs one tier of requirements\ into it, then runs the doctor.
rem   core      numpy, Pillow: enough for most of create\ and the checks
rem   porting   core + scipy: the port pipeline (tools\, scripts\). The default.
rem   creation  the creation toolkit (create\, tools\weapons\, the projects' Python build tools); same packages as porting
rem   models    GMod player models and hats (create\playermodels\, create\hats\)
rem   all       everything above, the optional porting extras (mutagen, lameenc, lz4) and the test list
rem Safe to run again: it reuses .venv and only installs what is missing. Nothing outside this folder is changed.
rem Afterwards use the environment's Python: .venv\Scripts\python.exe, or run .venv\Scripts\activate first.
setlocal
cd /d "%~dp0"

set "TIER=%~1"
if "%TIER%"=="" set "TIER=porting"
set "LISTS="
if /i "%TIER%"=="core" set "LISTS=core.txt"
if /i "%TIER%"=="porting" set "LISTS=porting.txt"
if /i "%TIER%"=="creation" set "LISTS=creation.txt"
if /i "%TIER%"=="models" set "LISTS=models.txt"
if /i "%TIER%"=="all" set "LISTS=core.txt porting.txt porting-optional.txt creation.txt models.txt dev.txt"
if "%LISTS%"=="" goto badtier

set "PY="
where py >nul 2>nul && set "PY=py -3"
if not defined PY where python >nul 2>nul && set "PY=python"
if not defined PY goto nopython

if exist ".venv\Scripts\python.exe" goto havevenv
echo Making .venv with %PY% ...
%PY% -m venv .venv
if errorlevel 1 goto venvfail
:havevenv
set "VPY=.venv\Scripts\python.exe"

for %%L in (%LISTS%) do (
    echo.
    echo Installing requirements\%%L ...
    "%VPY%" -m pip install --disable-pip-version-check -r "requirements\%%L" -c requirements\constraints.txt
    if errorlevel 1 goto pipfail
)

echo.
echo Done: tier %TIER% is installed in .venv.
echo Next: "%VPY%" cs2mapping.py init     (where CS2 and the work folders are; writes cs2mapping.toml)
echo  then "%VPY%" cs2mapping.py doctor   (what is still missing, with download links)
echo.
"%VPY%" cs2mapping.py doctor
exit /b 0

:badtier
echo Unknown tier "%TIER%". Use one of: core, porting, creation, models, all.
exit /b 2
:nopython
echo Python was not found. Install Python 3.13 from https://www.python.org/downloads/windows/
echo (tick "Add python.exe to PATH" in the installer), then run setup.bat again.
exit /b 2
:venvfail
echo Could not make .venv. Check that Python 3.9 or newer is installed, then run setup.bat again.
exit /b 1
:pipfail
echo pip could not install requirements. Check the internet connection and the message above, then run setup.bat again.
exit /b 1
