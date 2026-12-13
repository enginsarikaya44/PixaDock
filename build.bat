@echo off
setlocal
cd /d "%~dp0"
title PixaDock - derleme
echo ============================================
echo   PixaDock: test, .exe ve kurulum dosyasi
echo ============================================
echo.

if not exist "pixadock.py" (
  echo HATA: pixadock.py bu klasorde bulunamadi.
  goto :err
)
if not exist "pixadock\app.py" (
  echo HATA: pixadock klasoru bulunamadi. pixadock.py ile ayni klasorde olmali.
  goto :err
)

set "PY=py"
where py >nul 2>nul
if errorlevel 1 set "PY=python"
%PY% --version >nul 2>nul
if errorlevel 1 (
  echo HATA: Python bulunamadi. https://www.python.org adresinden kurun ve "Add python.exe to PATH" kutusunu isaretleyin.
  goto :err
)

echo [1/4] Gerekli paketler kuruluyor...
%PY% -m pip install --upgrade pip
%PY% -m pip install PyQt6 pyinstaller
if errorlevel 1 goto :err

echo.
echo [2/4] Testler calistiriliyor...
if not exist "tests" goto :skiptests
%PY% -m unittest discover -s tests -t .
if errorlevel 1 (
  echo HATA: Testler basarisiz oldu, derleme durduruldu.
  goto :err
)
:skiptests

set "APPVER=1.0.0"
for /f "delims=" %%v in ('%PY% -c "from pixadock.version import __version__ as v; print(v)"') do set "APPVER=%%v"
echo.
echo [3/4] .exe derleniyor (surum %APPVER%)...
if exist build rmdir /s /q build
if exist dist rmdir /s /q dist
%PY% -m PyInstaller --noconfirm --clean --windowed --name PixaDock --icon icon.ico pixadock.py
if errorlevel 1 goto :err
echo.
echo   Hazir: dist\PixaDock\PixaDock.exe

echo.
echo [4/4] Kurulum dosyasi (Inno Setup) araniyor...
set "ISCC="
if exist "%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if exist "%ProgramFiles%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles%\Inno Setup 6\ISCC.exe"
if exist "%LocalAppData%\Programs\Inno Setup 6\ISCC.exe" set "ISCC=%LocalAppData%\Programs\Inno Setup 6\ISCC.exe"
if "%ISCC%"=="" goto :noinno
"%ISCC%" /DMyAppVersion=%APPVER% installer.iss
if errorlevel 1 goto :err
echo.
echo   Hazir: installer_output\PixaDock-Setup.exe
echo   Guncelleme yayimlamak icin bu dosyayi GitHub Releases'e yukleyin (README.md).
goto :done

:noinno
echo   Inno Setup 6 bulunamadi, kurulum dosyasi uretilmedi.
echo   Kurmak icin: https://jrsoftware.org/isdl.php  - sonra bu dosyayi tekrar calistirin.
echo   (Kurulumsuz kullanmak icin dist\PixaDock klasoru da yeterlidir.)

:done
echo.
echo Bitti.
pause
exit /b 0

:err
echo.
echo Islem basarisiz oldu. Yukaridaki hata mesajini kopyalayin.
pause
exit /b 1
