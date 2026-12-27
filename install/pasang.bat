@echo off
rem Klik dua kali file ini untuk memasang atjournal di Claude Desktop.
rem Argumen tambahan diteruskan ke install-windows.ps1, misalnya: pasang.bat -Email nama@contoh.com
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0install-windows.ps1" %*
echo.
pause
