@echo off
setlocal
set PDMS=%~1
if "%PDMS%"=="" set PDMS=D:\AVEVA\Plant\PDMS12.1.SP4
set CSC=C:\Windows\Microsoft.NET\Framework\v3.5\csc.exe
if not exist "%CSC%" (
  echo csc.exe v3.5 not found at %CSC%
  exit /b 1
)
if not exist "%PDMS%\Aveva.ApplicationFramework.dll" (
  echo PDMS DLLs not found under %PDMS%
  exit /b 1
)
"%CSC%" /nologo /target:library /platform:x86 /optimize+ /codepage:65001 /out:"%~dp0PDMSMCPAddin.dll" ^
 /reference:"%PDMS%\Aveva.ApplicationFramework.dll" ^
 /reference:"%PDMS%\Aveva.Pdms.Utilities.dll" ^
 /reference:"%PDMS%\Aveva.Pdms.Shared.dll" ^
 /reference:"%PDMS%\Aveva.Pdms.Database.dll" ^
 /reference:System.Windows.Forms.dll ^
 "%~dp0PDMSMCPAddin.cs"
if errorlevel 1 exit /b 1
echo BUILD OK: %~dp0PDMSMCPAddin.dll
