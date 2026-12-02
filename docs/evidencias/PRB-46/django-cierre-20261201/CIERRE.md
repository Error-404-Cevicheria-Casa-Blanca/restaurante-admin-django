# CIERRE PRB-46 (Bloque Django / Backoffice) — D1, H8 y Checklist D01–D12

- **Fecha de ejecución:** 2026-12-01 (America/Lima, UTC-05:00)
- **Responsable:** Jerardo Cutipa (Backoffice Django)
- **Repositorio:** `restaurante-admin-django`
- **Base en `develop`:** `1f136d0` (tras revisar, aprobar y hacer *Squash & merge* del **PR #18** de `D1` `77b286f`)
- **Rama de este cierre:** `feature/PRB-46-fix-h8-postgres-y-cierre`
- **Carpeta de evidencia cruda:** `docs/evidencias/PRB-46/django-cierre-20261201/`

---

## 1. Cierre de `D1` (P0 Worker en PostgreSQL) y `H8` (P2 Suite Django en PostgreSQL)

| ID | Hallazgo original (30/11) | Causa raíz y solución aplicada | Evidencia cruda (`EXIT=0`) | Estado |
| :--- | :--- | :--- | :--- | :---: |
| **`D1`** | `FOR UPDATE` sobre `LEFT OUTER JOIN` nulable (`Pedido.mesa` en Para Llevar) bloqueaba `despachar_trabajo` en PostgreSQL. | Revisado y fusionado en `develop` vía **PR #18** (`1f136d0` / `77b286f`) desacoplando `select_for_update().get(id=...)` del `select_related`, y complementado en `resolver_pedido_para_trabajo` con `select_related("mesa")`. | `171-impresion-clase-postgres.txt` (`12 passed`), `d07-03-parallevar-sin-mesa-impreso.txt` | **CUMPLE** |
| **`H8(a)`** | `6` fallos en `WorkerDespacharImpresionTests` sobre PostgreSQL (`psycopg2.InterfaceError: connection already closed`). | En `despachar_impresion.py`, `close_old_connections()` se ejecuta solo cuando `not connection.in_atomic_block` (en producción `--loop` corre fuera de transacción y sigue limpiando conexiones muertas; dentro de `TestCase` preserva la transacción). | `168-worker-clase-postgres.txt` (`8 passed`) | **CUMPLE** |
| **`H8(b)`** | `3` fallos en `CajaArqueoTests` sobre PostgreSQL (`SesionCaja.DoesNotExist`). | En `catalogo/views.py` (`_resolver_cajero_id`), se incluyó `intentos_fallidos = 0` en el `INSERT` de respaldo sobre `usuario` y se sembró en `CajaArqueoTests.setUp` el `Usuario` (`CAJERO`) asociado al `staff_user`. | `169-caja-clase-postgres.txt` (`4 passed`) | **CUMPLE** |
| **`H8(c)`** | `1` fallo en `KDSCocinaTests` sobre PostgreSQL (`AssertionError: None != 10`). | Se sembraron `Usuario` reales (`cocinero_pos` y `mozo_kds`) en `KDSCocinaTests.setUp`, validando la FK real contra la tabla `usuario` en PostgreSQL. | `170-kds-clase-postgres.txt` (`13 passed`) | **CUMPLE** |
| **`H8 (Suite + CI)`** | Suite completa tenía `10 failed, 77 passed` en PostgreSQL y CI solo ejecutaba SQLite. | Suite completa ahora pasa al **100% en PostgreSQL (`88 passed, 4 subtests passed, 0 failed`)** y en **SQLite (`88 passed, 4 subtests passed, 0 failed`)**. Se añadió el job `Pytest — PostgreSQL 17 (H8)` con contenedor `postgres:17` en `.github/workflows/ci.yml`. | `172-suite-postgres-completa-verde.txt`, `173-suite-sqlite-completa-verde.txt`, `01-flake8.txt`, `02-django-check-postgres.txt` | **CUMPLE** |

---

## 2. Matriz de Cierre `D01`–`D12` + Runbook (sobre `casablanca_e2e` + Java `4ca69c6`)

| Código | Criterio | Evidencia cruda en esta carpeta / repo | Estado |
| :--- | :--- | :--- | :---: |
| **`D01`** | Worker procesa `COMANDA` y `PRECUENTA` de `PENDIENTE` a `IMPRESO` en PostgreSQL real con `--once` y `--loop --modo DUMMY`. | `d01-01-worker-once-4-comandas.txt`, `d01-02-cola-4-comandas-impresas.txt`, `d01-03-worker-loop-precuenta.txt` | **CUMPLE** |
| **`D02`** | Encolado de las 4 estaciones (`BARRA_FRIA`, `COCINA_CALIENTE`, `BEBIDAS`, `POSTRES`) e idempotencia sin duplicados al reintentar. | `d02-01-cola-4-estaciones-pendiente.txt`, `d02-02-idempotencia-sin-duplicados.txt` | **CUMPLE** |
| **`D03`** | Monitor `/impresion/` y `/impresion/api/cola/` (acceso `staff`) con la cola real en PostgreSQL + capturas en Modo Claro y Oscuro. | `d03-01-panel-impresion-requests.txt`, `d03-02-panel-impresion-claro.png`, `d03-03-panel-impresion-oscuro.png` | **CUMPLE** |
| **`D04`** | `seed.sql` reproducible sobre `casablanca_e2e` (`schema.sql + V5__turnos_terminales.sql + seed.sql` antes de `ddl-auto=validate`) y documentación explícita de `pin_hash = NULL` + snippet `set_pin_bcrypt`. | `docs/db/RUNBOOK-POSTGRES-Y-SEEDS.md`, `d04-01-init-casablanca-e2e.txt`, `d04-02-seed-pins-shell.txt` | **CUMPLE** |
| **`D05`** | Trazabilidad en Jira (`PRB-58`, `PRB-107`, `PRB-108`, `PRB-112` en `Listo` con PDFs adjuntos). | Tablero Jira `project = PRB` + `docs/evidencias/PRB-58/` | **CUMPLE** |
| **`D06`** | Soporte de proxy reverso HTTPS / Caddy (`DJANGO_CSRF_TRUSTED_ORIGINS` y `SECURE_PROXY_SSL_HEADER`). | Implementado y cubierto por test unitario en `config/settings.py` y `catalogo/tests.py`; ejecución viva con Caddy `:443` **NO VERIFICADO** (sin demonio Caddy activo en este equipo). | **PARCIAL (código listo; TLS vivo NO VERIFICADO)** |
| **`D07`** | Repetición E2E de impresión post-merge de `D1` contra Backend Java real (`4ca69c6`, `ddl-auto=validate`) y PostgreSQL `casablanca_e2e` (Salón, Precuenta y Para Llevar sin mesa). | `d07-00-java-boot-resumen.txt`, `d07-01-java-health-ddl-validate.json`, `d07-02-login-term01.redacted.json`, `d01-03-worker-loop-precuenta.txt`, `d07-03-parallevar-sin-mesa-impreso.txt`, `d99-stop-procesos.txt` | **CUMPLE** |
| **`D08`** | Documentación técnica del panel, propiedad DDL y runbook PostgreSQL. | `docs/db/DDL-OWNERSHIP.md`, `docs/db/D8-PASSWORD-HASHING.md`, `docs/db/TURNOS-Y-TERMINALES.md`, `docs/db/RUNBOOK-POSTGRES-Y-SEEDS.md` | **CUMPLE** |
| **`D09`** | Servicio / Tarea Programada Windows del worker, logs rotativos (`5 MB x 5`) y `--healthcheck --max-age-seconds`. | `scripts/impresion/*.ps1`, `docs/evidencias/PRB-58/PRB-107-108-worker-y-servicio.md`, `d09-01-servicio-windows-y-healthcheck.txt` | **CUMPLE** |
| **`D10`** | Impresión física en papel térmico 80 mm (Epson TM-T20III / compatible ESC/POS, `PRB-110`). | — | **NO VERIFICADO** *(sin impresora física conectada; worker validado en `DUMMY`)* |
| **`D11` / `D12`** | Workflows CI GitHub Actions (`flake8`, `manage.py check`, `pytest` en SQLite **y** `postgres:17`) y protección de ramas (`develop`/`main`). | `.github/workflows/ci.yml` + `01-flake8.txt` + `172-suite-postgres-completa-verde.txt` + `173-suite-sqlite-completa-verde.txt` | **CUMPLE** |

---

## 3. NO VERIFICADO (Declaración Honesta)

1. **`D10` — Ticket físico en papel térmico 80 mm (`PRB-110`):** No se cuenta con impresora térmica física conectada en este entorno. La transición real `PENDIENTE → IMPRESO`, el formato de 48 columnas y el corte ESC/POS quedaron verificados sobre PostgreSQL real en modo `DUMMY`.
2. **`D06` — Navegación viva detrás de Caddy HTTPS (`https://casa-blanca.local`):** Caddy no está instalado en esta estación; quedó implementado y probado unitariamente el soporte `DJANGO_CSRF_TRUSTED_ORIGINS` + `SECURE_PROXY_SSL_HEADER` en `config/settings.py`.
