@echo off
rem Portable PDMS-MCP installer wrapper. Usage:
rem   install.bat --pdms-dir "D:\AVEVA\Plant\PDMS12.1.SP4" --project Sample --userpass SAMPLE/SAMPLE --mdb /SAMPLE
rem   install.bat --print-only
rem   install.bat --generic
setlocal
pushd "%~dp0"
where python >nul 2>nul
if errorlevel 1 (
  py -3 "%~dp0install.py" %*
) else (
  python "%~dp0install.py" %*
)
set RC=%ERRORLEVEL%
popd
exit /b %RC%
