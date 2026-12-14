@echo off
setlocal
cd /d "%~dp0\.."
set "CF=deploy\bin\cloudflared.exe"
if not exist "%CF%" (
    echo cloudflared nao encontrado.
    echo Rode primeiro: powershell -ExecutionPolicy Bypass -File deploy\install_cloudflared.ps1
    pause
    exit /b 1
)
echo.
echo Tunel HTTPS publico para http://127.0.0.1:8000
echo Copie a URL https://....trycloudflare.com exibida abaixo e abra no celular.
echo Mantenha esta janela aberta enquanto estiver usando o app em campo.
echo.
"%CF%" tunnel --url http://127.0.0.1:8000
endlocal
