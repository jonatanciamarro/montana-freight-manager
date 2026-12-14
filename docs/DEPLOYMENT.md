# DEPLOYMENT.md

Como rodar e publicar o Montana Freight Manager.

## 1. Rodar localmente (PC)

```powershell
start.bat
```

O script:
1. Faz backup do banco SQLite (se houver).
2. Aplica as migrações (`alembic upgrade head`).
3. Sobe o servidor em `http://127.0.0.1:8000` (se ainda não estiver rodando).
4. Abre a interface no navegador.

Requisitos já presentes nesta máquina: Python 3.11.9 (`.venv`), Node.js 24 e GitHub CLI.

## 2. Publicar com HTTPS para usar no celular

O acesso em campo usa um **túnel Cloudflare** (HTTPS sem custo, dados permanecem no PC).

1. Com o servidor rodando (`start.bat`), instale o `cloudflared` uma única vez:
   ```powershell
   powershell -ExecutionPolicy Bypass -File deploy\install_cloudflared.ps1
   ```
2. Abra o túnel:
   ```powershell
   deploy\start_tunnel.bat
   ```
3. Copie a URL `https://....trycloudflare.com` exibida na janela e abra no celular.
4. No celular, use “Adicionar à tela inicial” para instalar a PWA.
5. Mantenha a janela do túnel aberta enquanto estiver usando. A URL muda a cada reinício.

> O PC precisa permanecer ligado e conectado. Para URL fixa e disponibilidade 24/7 seria necessário um túnel nomeado (conta Cloudflare + domínio) ou uma VPS.

## 3. Segurança

- Troque a senha padrão antes de expor o túnel:
  ```env
  MFM_ADMIN_PASSWORD=uma-senha-longa-e-unica
  ```
- Com HTTPS, habilite o cookie seguro no `.env`:
  ```env
  MFM_COOKIE_SECURE=1
  ```
- Abra o túnel somente quando estiver usando e feche ao terminar.
- Nunca comite o `.env` (já está no `.gitignore`).

## 4. Backup e recuperação

- Backup automático: 1×/dia no startup e antes de cada migração (`app/backup.py`), em `data/backups/`, retenção de 30 arquivos (`MFM_BACKUP_KEEP`).
- Manual:
  ```powershell
  .venv\Scripts\python.exe -m app.backup
  ```
- Restauração:
  1. Pare o servidor (feche a janela) e o túnel.
  2. Copie o arquivo desejado de `data/backups/` sobre `data/mfm.sqlite3`.
  3. Rode `start.bat` novamente.

## 5. Migrar para nuvem (futuro)

O domínio é portável: SQLAlchemy + Alembic permitem trocar `MFM_DATABASE_URL` para PostgreSQL (Supabase) e rodar o FastAPI em Render/Railway/VPS sem reescrever regras de negócio.

## 6. Diagnóstico

- `GET /health` → status, versão e saúde do banco.
- Logs JSON por requisição no console do servidor (`request_id`, método, rota, status, duração).
