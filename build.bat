@echo off
setlocal

where py >nul 2>nul
if %errorlevel% neq 0 (
  echo Python launcher ^(py^) not found. Install Python 3 first.
  pause
  exit /b 1
)

set "APP_NAME=SnapNoteCodeUtility"
set "VERSION=1.0.0"
set "PACKAGE_DIR=release\%APP_NAME%-%VERSION%"
set "ZIP_PATH=release\%APP_NAME%-%VERSION%.zip"

py -m pip install --upgrade pip
py -m pip install -r src\requirements.txt
py -m PyInstaller --noconfirm src\SnapNoteCodeUtility.spec

if exist "%PACKAGE_DIR%" rmdir /s /q "%PACKAGE_DIR%"
mkdir "%PACKAGE_DIR%"
copy /y "dist\%APP_NAME%.exe" "%PACKAGE_DIR%\%APP_NAME%.exe" >nul
copy /y "README.md" "%PACKAGE_DIR%\README.md" >nul

powershell -NoProfile -Command "if (Test-Path '%ZIP_PATH%') { Remove-Item '%ZIP_PATH%' -Force }; Compress-Archive -Path '%PACKAGE_DIR%\\*' -DestinationPath '%ZIP_PATH%'"

echo.
echo Build finished.
echo EXE path: dist\%APP_NAME%.exe
echo Release folder: %PACKAGE_DIR%
echo Release zip: %ZIP_PATH%
pause
