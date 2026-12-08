@echo off
REM ==========================================================================
REM  Builds dist\IntELiMonPlotExport.exe - one file, runs without Python.
REM  Run this once on a Windows PC that HAS Python 3.11-3.13 installed.
REM ==========================================================================
setlocal
cd /d "%~dp0"

REM --- pick a Python: prefer the python.org launcher, else python on PATH ---
set "PY="
py -3.12 -c "import sys" >nul 2>nul && set "PY=py -3.12"
if not defined PY py -3.13 -c "import sys" >nul 2>nul && set "PY=py -3.13"
if not defined PY py -3.11 -c "import sys" >nul 2>nul && set "PY=py -3.11"
if not defined PY python -c "import sys" >nul 2>nul && set "PY=python"
if not defined PY (
  echo Python 3.11-3.13 not found. Install it from https://www.python.org/downloads/windows/
  goto :fail
)
echo Using: %PY%

REM --- isolated build environment (keeps Anaconda etc. out of the exe) ---
if not exist .venv\Scripts\python.exe (
  %PY% -m venv .venv || goto :fail
)
set "VPY=.venv\Scripts\python.exe"
"%VPY%" -m pip install --upgrade pip || goto :fail
"%VPY%" -m pip install -r requirements.txt || goto :fail

REM --- datum grids (already included; re-download only if missing) ---
if not exist proj_grids\us_noaa_conus.tif (
  "%VPY%" fetch_grids.py || goto :fail
)

REM --- build ---
"%VPY%" -m PyInstaller --noconfirm --clean --onefile --windowed ^
  --name IntELiMonPlotExport ^
  --icon assets\intelimon.ico ^
  --version-file version_info.txt ^
  --collect-all pyogrio --collect-all pyproj --collect-all shapely ^
  --add-data "proj_grids;proj_grids" ^
  --add-data "assets;assets" ^
  --exclude-module matplotlib --exclude-module IPython --exclude-module pytest ^
  intelimon_plot_export.py || goto :fail

echo.
echo ==========================================================
echo  Built: %CD%\dist\IntELiMonPlotExport.exe
echo  Copy that one file to any Windows 10/11 PC and run it.
echo ==========================================================
start "" explorer "%CD%\dist"
pause
exit /b 0

:fail
echo.
echo BUILD FAILED - see the messages above.
pause
exit /b 1
