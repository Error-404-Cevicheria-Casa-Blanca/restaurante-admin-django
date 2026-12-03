# Evidencia de Cierre — PRB-116 (Receptor virtual ESC/POS 9100 + integración `NETWORK`)

- **Fecha:** `2026-12-02`
- **Responsable:** Jerardo Cutipa (Backoffice Django Lead)
- **Rama:** `feature/PRB-116-117-receptor-escpos-y-cloud-static` (base `origin/develop = cfabff2`)
- **Alcance honesto:**
  - **PRB-116 (software/red/bytes ESC/POS):** **CUMPLE** — verificado con socket TCP real (`127.0.0.1:9100`), visor HTTP (`127.0.0.1:9101`), PostgreSQL (`casablanca_e2e`) y suite autocontenida en SQLite y PostgreSQL 17.
  - **PRB-110 (ticket físico en papel térmico y corte mecánico):** **NO VERIFICADO** por inexistencia de impresora física térmica; no se declara impreso en papel.

---

## 1. Cambios implementados

- `scripts/impresion/escpos_receiver.py`: receptor virtual TCP `:9100` + visor web `:9101` sin dependencias externas, limpio en `flake8`, con enlaces HTML relativos (`ticket/...`, `health`, `../`) compatibles con `Caddy handle_path /tickets-<token>/*`, ancho `48ch` exacto sin recorte y recarga de tickets persistidos en `--out` al iniciar.
- `scripts/impresion/README.md`: guía de ejecución local y despliegue en Docker detrás de Caddy.
- `catalogo/tests.py` (`ImpresionNetworkIntegrationTests`): 4 pruebas autocontenidas con socket TCP efímero (`127.0.0.1:0`) que cubren:
  1. `enviar_bytes_a_impresora(..., modo="NETWORK")` (`CMD_INIT`, texto CP850 y `CMD_FEED_CUT`).
  2. `despachar_trabajo(..., modo="NETWORK")` (`estado=IMPRESO`, `fecha_impresion`, `intentos=1`, bytes recibidos).
  3. Fallo controlado sin receptor activo (`PENDIENTE` en intentos 1–2 → `FALLIDO` en intento 3, nunca `IMPRESO`).
  4. Decodificación CP850 y enlaces relativos del script `escpos_receiver.py`.

---

## 2. Índice de evidencias crudas

| Archivo | Contenido verificado | Resultado |
|---|---|---|
| `01-pytest-sqlite-completa.txt` | Suite completa Django en SQLite (`93 passed, 4 subtests passed`) | `EXIT=0` |
| `02-pytest-postgres-completa.txt` | Suite completa Django en PostgreSQL 17 (`93 passed, 4 subtests passed`) | `EXIT=0` |
| `03-worker-network-ok.txt` | Worker `despachar_impresion --loop --modo NETWORK --host 127.0.0.1 --port 9100` (Pedido `#5`, trabajos `#10` COMANDA y `#11` PRECUENTA) | `IMPRESO` (`EXIT=0`) |
| `04-worker-healthcheck.txt` | `--healthcheck` + `health-prb116.json` (`ciclos=2`, `impresos_total=2`, `pendientes_en_cola=0`) | `HEALTHY` (`EXIT=0`) |
| `05-receptor-http-y-health.txt` | `GET /health` (`tickets: 0 -> 2`), validación hexadecimal `1b40` (`CMD_INIT`) y `1d564200` (`CMD_FEED_CUT`) y `GET /ticket/<id>.txt` (`HTTP 200`) | `CUMPLE` |
| `05b-receptor-stdout.txt` | Salida cruda del proceso receptor (`736` y `1527` bytes recibidos por TCP) | `CUMPLE` |
| `06-visor-web-receptor.png` | Captura real del visor web (`http://127.0.0.1:9101/`) mostrando tabla de tickets y previsualización 80 mm | `CUMPLE` |
| `07-ticket-precuenta-80mm.png` | Captura real de la pre-cuenta individual de 80 mm (`48` columnas completas sin recorte, `S/ 64.00`, `← Volver al visor`) | `CUMPLE` |
| `08-sql-cola-impreso.txt` | `SELECT ... FROM impresion_cola WHERE id IN (10, 11)` confirmando `estado=IMPRESO`, `intentos=1`, `error=NULL` y `fecha_impresion` | `CUMPLE` |
| `09-fallo-controlado-sin-receptor.txt` | Prueba con receptor detenido (trabajo `#12`): intentos 1–2 en `PENDIENTE`, intento 3 en `FALLIDO`, `fecha_impresion=NULL` (nunca `IMPRESO`) | `CUMPLE` |
| `tickets/ticket-*.{bin,txt,html}` | Artefactos crudos ESC/POS generados por `COMANDA` (`736 B`) y `PRECUENTA` (`1527 B`) | `CUMPLE` |
