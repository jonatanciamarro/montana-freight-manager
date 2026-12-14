@echo off
setlocal
cd /d "%~dp0"
title Montana Freight Manager

set "PY=.venv\Scripts\python.exe"
if not exist "%PY%" (
    echo [ERRO] Ambiente .venv nao encontrado neste projeto.
    echo Crie com: uv venv --python 3.11.9 ^&^& uv pip install -e ".[dev,test,onnx]"
    pause
    exit /b 1
)

rem Servidor ja rodando na porta 8000?
powershell -NoProfile -Command "try { $c=New-Object Net.Sockets.TcpClient; $c.Connect('127.0.0.1',8000); $c.Close(); exit 0 } catch { exit 1 }"
if errorlevel 1 (
    echo Aplicando backup e migracoes do banco...
    "%PY%" -m app.backup
    "%PY%" -m alembic upgrade head
    if errorlevel 1 (
        echo [ERRO] Falha ao aplicar migracoes.
        pause
        exit /b 1
    )

    echo Iniciando servidor em http://127.0.0.1:8000 ...
    start "Montana Freight Manager - Servidor" /min "%PY%" -m uvicorn app.main:app --host 127.0.0.1 --port 8000
) else (
    echo Servidor ja esta rodando na porta 8000.
)

echo Aguardando o servidor responder...
powershell -NoProfile -Command "$d=(Get-Date).AddSeconds(30); while((Get-Date) -lt $d) { try { $c=New-Object Net.Sockets.TcpClient; $c.Connect('127.0.0.1',8000); $c.Close(); exit 0 } catch { Start-Sleep -Milliseconds 500 } }; exit 1"
if errorlevel 1 (
    echo [ERRO] O servidor nao respondeu em 30 segundos.
    pause
    exit /b 1
)

if not defined MFM_NO_BROWSER start "" "http://127.0.0.1:8000"
echo Pronto: Montana Freight Manager em http://127.0.0.1:8000
endlocal
