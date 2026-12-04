# Evidencia — PRB-117 (Django cloud: `STATIC_ROOT`, `collectstatic`, CSRF/proxy y `Dockerfile`)

- **Fecha:** `2026-12-02`
- **Responsable:** Jerardo Cutipa (Backoffice Django Lead)
- **Rama:** `feature/PRB-116-117-receptor-escpos-y-cloud-static` (base `origin/develop = cfabff2`)

---

## 1. Estado de cumplimiento (honesto)

| Alcance | Estado | Detalle |
|---|---|---|
| Código en repositorio Django (`STATIC_ROOT`, CSRF dual, proxy condicional, `/staticfiles/` en `.gitignore`, `Dockerfile`, `.dockerignore`) | **CUMPLE** | Verificado localmente con `flake8`, `manage.py check`, `collectstatic --noinput` (`148` archivos, `panel.css` + `15/15` fotos PNG) y `pytest` (`93 passed` en SQLite y PostgreSQL 17). |
| Verificación HTTPS en cloud (`curl -I https://<DOMINIO>/static/...` vía Caddy `handle_path /static/*`) | **PENDIENTE EN CLOUD** | Bloqueado externamente por despliegue de VPS/Caddy de Max (`PRB-115`). Se mantiene `PRB-117` abierto hasta validar `200 OK` en la URL pública. |

---

## 2. Cambios implementados

- `config/settings.py`:
  - `STATIC_ROOT = BASE_DIR / "staticfiles"` (manteniendo `STATIC_URL = "static/"`).
  - Lectura combinada y deduplicada de `CSRF_TRUSTED_ORIGINS` (Docker Compose) y `DJANGO_CSRF_TRUSTED_ORIGINS` (`.env`).
  - Activación condicional de `SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")` y `USE_X_FORWARDED_HOST = True` solo cuando existen orígenes `https://` o `DJANGO_TRUST_X_FORWARDED_PROTO=1`.
- `.gitignore`: exclusión explícita de `/staticfiles/`.
- `.env.example`: documentación de `CSRF_TRUSTED_ORIGINS` / `DJANGO_CSRF_TRUSTED_ORIGINS` y variables `PRINTER_*`.
- `Dockerfile` y `.dockerignore` en la raíz del repo listos para `docker-compose.yml` (`waitress-serve --host=0.0.0.0 --port=8000 config.wsgi:application`).
- `catalogo/tests.py` (`ConfiguracionTests`): pruebas unitarias de ambos nombres CSRF, `USE_X_FORWARDED_HOST`, `STATIC_ROOT`, `Dockerfile` y `.gitignore`.

---

## 3. Índice de evidencias crudas (validación local)

| Archivo | Contenido verificado | Resultado |
|---|---|---|
| `01-flake8.txt` | Linter completo `flake8` sobre todo el repositorio | `EXIT=0` |
| `02-django-check.txt` | `manage.py check` en SQLite (`0 issues`) | `EXIT=0` |
| `02-django-check-postgres.txt` | `manage.py check` en PostgreSQL 17 (`0 issues`) | `EXIT=0` |
| `03-collectstatic.txt` | `manage.py collectstatic --noinput --clear` (`148 static files copied`) | `EXIT=0` |
| `04-verificacion-staticfiles.txt` | Existencia de `panel.css`, `15/15` PNG en `staticfiles/catalogo/img/platos/` y `git check-ignore -v staticfiles` | `CUMPLE` |
| `05-csrf-proxy-settings-check.txt` | Carga real de `config.settings` con `CSRF_TRUSTED_ORIGINS` + `DJANGO_CSRF_TRUSTED_ORIGINS` verificando `SECURE_PROXY_SSL_HEADER` y `USE_X_FORWARDED_HOST=true` | `EXIT=0` |
| `06-verificacion-http-estaticos-local.txt` | Simulación local de `file_server` sobre `staticfiles/` (`HEAD` → `200 OK` en `panel.css`, `ceviche_clasico.png` y `arroz_mariscos.png`) | `EXIT=0` |
| `07-github-branch-protection-prb112.json` | Respuesta HTTP 200 de GitHub API activando `Pytest — PostgreSQL 17 (H8)` como *required status check* en `develop` y `main` (`PRB-112`) | `CUMPLE` |
