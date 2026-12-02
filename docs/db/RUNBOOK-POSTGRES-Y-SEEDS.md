# Runbook de Base de Datos PostgreSQL, Seeds, PINs y Worker (`PRB-46` / `D04` / `D7` / `D8`)

Este runbook documenta el orden obligatorio de inicialización de PostgreSQL compartido entre **Django 5.2 (`restaurante-admin-django`)** y **Spring Boot (`restaurante-backend-java`)**, así como el sembrado seguro de PINs BCrypt y la operación del worker térmico.

---

## 1. Orden Obligatorio de Inicialización (`ddl-auto=validate` — Regla `D7`)

El backend Java arranca con `spring.jpa.hibernate.ddl-auto=validate` y todos los modelos compartidos en Django tienen `managed = False` (véase [`DDL-OWNERSHIP.md`](DDL-OWNERSHIP.md)). Por ello, **antes de iniciar Spring Boot** sobre una base PostgreSQL nueva (por ejemplo `casablanca_e2e` o `casablanca`), deben aplicarse en estricto orden:

1. **Esquema base compartido:** `db/schema.sql` (`rol`, `usuario`, `mesa`, `categoria`, `producto`, `pedido`, `detalle_pedido`, `sesion_caja`, `pago`, `evento_pedido`, `impresion_cola`, `token_revocado`).
2. **Migración de turnos y terminales (`PRB-84`):** `db/migrations/V5__turnos_terminales.sql` (`turno`, `terminal`, `sesion_mozo` + seeds `TERM-01`, `TERM-02`, turnos `Mañana` y `Tarde`).
3. **Datos iniciales del dominio:**
   - **Entorno E2E / QA aislado:** `db/seed.sql` (4 roles, 5 usuarios de prueba con contraseña `password123`, 4 categorías, 5 platos y 13 mesas `LIBRE`).
   - **Entorno Operativo / Pre-producción:** `python manage.py seed_produccion` (carta completa, 13 mesas, turnos y terminales idempotentes).
4. **Tablas internas del backoffice Django (`auth_user`, `django_session`):** `python manage.py migrate`.

### Ejemplo reproducible desde PowerShell (sin `psql` externo requerido, vía Python del `venv`)

```powershell
Set-Location C:\Users\LOQ\Documents\restaurante-admin-django
$env:DJANGO_SECRET_KEY = "<CLAVE_SECRETA_REAL>"
$env:DJANGO_ALLOWED_HOSTS = "localhost,127.0.0.1,casa-blanca.local,192.168.1.10"
$env:DB_NAME = "casablanca_e2e"
$env:DB_USER = "postgres"
$env:DB_PASSWORD = "<CLAVE_LOCAL_POSTGRES>"
$env:DB_HOST = "localhost"
$env:DB_PORT = "5432"

.\venv\Scripts\python.exe -c @"
import pathlib, psycopg2, os
conn = psycopg2.connect(
    dbname=os.environ['DB_NAME'],
    user=os.environ['DB_USER'],
    password=os.environ['DB_PASSWORD'],
    host=os.environ['DB_HOST'],
    port=os.environ['DB_PORT'],
)
conn.autocommit = True
cur = conn.cursor()
for rel in ['db/schema.sql', 'db/migrations/V5__turnos_terminales.sql', 'db/seed.sql']:
    cur.execute(pathlib.Path(rel).read_text(encoding='utf-8'))
conn.close()
"@

.\venv\Scripts\python.exe manage.py migrate
.\venv\Scripts\python.exe manage.py check
```

---

## 2. Sembrado de PINs Operativos BCrypt (`D04` / `D8` / `PRB-96`)

> **Nota explícita (`D04`):** `db/seed.sql` **NO incluye valores en `usuario.pin_hash`** (`NULL` por defecto). Esto es intencional por higiene de seguridad (`PRB-96`), evitando versionar PINs operativos predecibles en scripts SQL.

Para habilitar el login por PIN (`POST /api/v1/auth/pin`, `PRB-81` y `PRB-101`) en pruebas E2E o al dar de alta personal, los PINs de 4 dígitos deben sembrarse con **BCrypt cost 10** desde el módulo `/personal/` del panel o mediante `manage.py shell` usando `Usuario.set_pin_bcrypt`:

```powershell
# Sembrar PINs de prueba local (solo entorno aislado casablanca_e2e)
$env:PIN_MOZO_TEST = "<PIN_4_DIGITOS_MOZO>"
$env:PIN_ADMIN_TEST = "<PIN_4_DIGITOS_ADMIN>"

.\venv\Scripts\python.exe manage.py shell -c @"
import os
from catalogo.models import Usuario

for uname, env_key in [('mozo_01', 'PIN_MOZO_TEST'), ('admin_test', 'PIN_ADMIN_TEST')]:
    u = Usuario.objects.get(username=uname)
    u.set_pin_bcrypt(os.environ[env_key])
    u.save(update_fields=['pin_hash'])
    print(f'{u.username}: tiene_pin={u.tiene_pin}')
"@
```

---

## 3. Proxy Reverso HTTPS / Caddy (`D06` / `PRB-98`)

Cuando el panel administrativo y el KDS se publican detrás de Caddy (`https://casa-blanca.local`, `https://192.168.1.10`), definir en `.env`:

```ini
DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1,casa-blanca.local,192.168.1.10
DJANGO_CSRF_TRUSTED_ORIGINS=https://casa-blanca.local,https://192.168.1.10,https://localhost
```

Con `DJANGO_CSRF_TRUSTED_ORIGINS` activo con orígenes `https://`, `config/settings.py` habilita automáticamente `SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")`.

---

## 4. Worker de Impresión Térmica 80 mm y Healthcheck (`D01` / `D09`)

```powershell
# Una pasada FIFO (útil para diagnósticos y pruebas deterministas)
.\venv\Scripts\python.exe manage.py despachar_impresion --once --modo DUMMY

# Ejecución continua con rotación UTF-8 (5 MB x 5) y heartbeat atómico
.\venv\Scripts\python.exe manage.py despachar_impresion --loop --intervalo 2 --modo DUMMY `
    --log-file logs\impresion\worker.log `
    --health-file logs\impresion\health.json

# Verificación de salud (retorna EXIT=0 si status="ok" y edad <= 30s)
.\venv\Scripts\python.exe manage.py despachar_impresion --healthcheck `
    --health-file logs\impresion\health.json `
    --max-age-seconds 30

# Instalación como Tarea Programada AtStartup + Monitor cada 5 min (ejecutar como Administrador)
powershell -ExecutionPolicy Bypass -File .\scripts\impresion\instalar_servicio_windows.ps1
```
