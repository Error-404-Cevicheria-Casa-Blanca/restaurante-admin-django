# Scripts de Impresión Térmica ESC/POS (`PRB-58`, `PRB-107`, `PRB-108`, `PRB-116`)

Esta carpeta contiene:

- **`escpos_receiver.py` (`PRB-116`):** receptor virtual TCP `:9100` + visor web `:9101` sin dependencias externas. Recibe los bytes crudos ESC/POS que despacha el worker en modo `NETWORK`, guarda `ticket-<id>.bin`, `.txt` (decodificado en `CP850` sin comandos de control) y `.html` (simulación visual de 80 mm), y expone `/health` en JSON.
- **`run_worker_impresion.ps1`**, **`healthcheck_worker_impresion.ps1`** e **`instalar_servicio_windows.ps1` (`PRB-108`):** ejecución y monitoreo del worker como servicio Windows para operación LAN en el restaurante post-exposición.

> **Alcance honesto (`PRB-110` vs `PRB-116`):** el receptor virtual verifica el flujo de red real (`NETWORK`), la cola transaccional (`PENDIENTE -> IMPRESO` y fallo controlado `PENDIENTE -> FALLIDO`) y los bytes ESC/POS de 80 mm. La impresión física en papel térmico y el corte físico (`PRB-110`) quedan declarados como **NO VERIFICADO** mientras no exista impresora física conectada.

---

## 1. Ejecución local de prueba (`PRB-116`)

### Consola 1 — Receptor virtual TCP 9100 + Visor web 9101

```powershell
.\.venv\Scripts\python.exe scripts/impresion/escpos_receiver.py `
  --host 127.0.0.1 --port 9100 `
  --viewer-host 127.0.0.1 --viewer-port 9101 `
  --out docs/evidencias/PRB-116/tickets
```

### Consola 2 — Worker de Django en modo `NETWORK`

```powershell
$env:PRINTER_MODE = "NETWORK"
$env:PRINTER_HOST = "127.0.0.1"
$env:PRINTER_PORT = "9100"
$env:PRINTER_TIMEOUT = "3"

.\.venv\Scripts\python.exe manage.py despachar_impresion `
  --loop --intervalo 2 --modo NETWORK --host 127.0.0.1 --port 9100 `
  --health-file logs/impresion/health.json
```

### Verificación rápida

- Visor web local: `http://127.0.0.1:9101/`
- Healthcheck del receptor: `http://127.0.0.1:9101/health`
- Prueba de fallo controlado: detener el receptor (`Ctrl+C`) y encolar un nuevo trabajo; debe quedar `PENDIENTE` (intentos 1 y 2) y luego `FALLIDO` (intento 3), nunca `IMPRESO`.

---

## 2. Despliegue en Docker / Cloud detrás de Caddy (`PRB-115` / `PRB-116`)

En el `docker-compose.yml` del VPS el receptor escucha solo en la red interna Docker (`0.0.0.0:9100` y `0.0.0.0:9101`, sin exponer `9100` a Internet):

```bash
python /app/escpos_receiver.py \
  --host 0.0.0.0 --port 9100 \
  --viewer-host 0.0.0.0 --viewer-port 9101 \
  --out /data/tickets
```

Caddy publica únicamente el visor web bajo una ruta con token y `handle_path`, por eso todos los enlaces HTML del visor (`ticket/...`, `health`, `../`) son relativos:

```caddyfile
redir /tickets-{$TICKETS_TOKEN} /tickets-{$TICKETS_TOKEN}/ 308
handle_path /tickets-{$TICKETS_TOKEN}/* {
    reverse_proxy receptor:9101
}
```
