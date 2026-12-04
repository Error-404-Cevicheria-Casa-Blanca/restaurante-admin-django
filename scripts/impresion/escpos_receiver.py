#!/usr/bin/env python3
"""Receptor virtual ESC/POS 80 mm (PRB-116).

Escucha en TCP 9100 (configurable), recibe los bytes crudos que envía el
worker de Django, guarda el binario, decodifica CP850 y publica un visor web
con el ticket renderizado. No requiere dependencias externas.

Uso local:
    python scripts/impresion/escpos_receiver.py --host 127.0.0.1 --port 9100 \
        --viewer-host 127.0.0.1 --viewer-port 9101 \
        --out docs/evidencias/PRB-116/tickets

Uso en Docker (interno):
    python /app/escpos_receiver.py --host 0.0.0.0 --port 9100 \
        --viewer-host 0.0.0.0 --viewer-port 9101 --out /data/tickets

Evidencia: cada trabajo deja ticket-<id>.bin, .txt y .html. El visor muestra
los últimos tickets con enlaces relativos (compatibles con Caddy handle_path)
y /health responde JSON para el healthcheck.
"""

from __future__ import annotations

import argparse
import html
import json
import re
import socketserver
import threading
import time
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

ANCHO = 48
MAX_TICKETS = 100
_TICKETS: list[dict] = []
_LOCK = threading.Lock()
_OUT = Path("tickets")
_LISTEN_PORT = 9100


def _strip_escpos(data: bytes) -> bytes:
    """Quita comandos ESC/POS usados por el proyecto y deja el texto."""
    data = re.sub(rb"\x1b@", b"", data)                  # ESC @ init
    data = re.sub(rb"\x1ba[\x00-\x02]", b"", data)       # ESC a n align
    data = re.sub(rb"\x1bE[\x00-\x01]", b"", data)       # ESC E n bold
    data = re.sub(rb"\x1d![\x00-\x11]", b"", data)       # GS ! n size
    data = re.sub(rb"\x1dV\x42\x00", b"", data)          # GS V B 0 cut
    data = data.replace(b"\x00", b"").replace(b"\x0c", b"\n")
    return data


def parse_escpos(data: bytes) -> str:
    """Decodifica el flujo ESC/POS a texto legible de 48 columnas."""
    text = _strip_escpos(data).decode("cp850", errors="replace")
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    return text


def _escape(text: str) -> str:
    return html.escape(text, quote=False)


def _receipt_html(text: str, ticket_id: str) -> str:
    """Ticket de 80 mm con tipografía monoespaciada y retorno relativo."""
    return f"""<!doctype html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Ticket virtual {_escape(ticket_id)}</title>
<style>
  :root {{ color-scheme: light; }}
  body {{ margin: 0; background: #1b1f24; font-family: ui-monospace, "Cascadia Mono",
          Consolas, "Courier New", monospace; color: #111; }}
  .wrap {{ min-height: 100vh; display: grid; place-items: start center; padding: 24px;
           gap: 12px; }}
  .nav {{ width: calc(48ch + 36px); max-width: 96vw; }}
  .nav a {{ color: #77c7ff; text-decoration: none; font-family: ui-sans-serif,
            system-ui, Segoe UI, sans-serif; font-size: 13px; }}
  .paper {{ width: fit-content; min-width: calc(48ch + 36px); max-width: 96vw;
            box-sizing: border-box; background: #fffdf7; padding: 18px 18px 26px;
            box-shadow: 0 18px 50px rgba(0,0,0,.45); position: relative; }}
  .paper::after {{ content: ""; display: block; margin-top: 14px; border-top: 2px dashed #bbb;
                   position: relative; }}
  .cut {{ margin-top: 6px; font-size: 10px; color: #777; text-align: center;
          letter-spacing: .2em; }}
  pre {{ margin: 0; font-size: 12.5px; line-height: 1.38; white-space: pre; overflow-x: auto; }}
  .badge {{ display: inline-block; background: #0b7a45; color: #fff; font-size: 11px;
            padding: 4px 8px; border-radius: 999px; margin-bottom: 12px; }}
</style>
</head>
<body>
<div class="wrap">
  <div class="nav"><a href="../">&larr; Volver al visor</a></div>
  <div class="paper">
    <span class="badge">RECIBIDO &middot; ESC/POS 80 mm &middot; {_escape(ticket_id)}</span>
    <pre>{_escape(text)}</pre>
    <div class="cut">&mdash; CORTE VIRTUAL &mdash;</div>
  </div>
</div>
</body>
</html>"""


def _index_html() -> str:
    with _LOCK:
        items = list(reversed(_TICKETS[-50:]))
    rows = []
    for t in items:
        rows.append(
            "<tr>"
            f"<td><a href='ticket/{_escape(t['id'])}'>{_escape(t['id'])}</a></td>"
            f"<td>{t['bytes_len']}</td>"
            f"<td><a href='ticket/{_escape(t['id'])}.bin'>.bin</a> &middot; "
            f"<a href='ticket/{_escape(t['id'])}.txt'>.txt</a></td>"
            "</tr>"
        )
    if not rows:
        rows.append("<tr><td colspan='3'>Todavía no llegó ningún ticket.</td></tr>")
    latest = items[0]["text"] if items else "(sin tickets todavía)"
    return f"""<!doctype html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="refresh" content="3">
<title>Receptor virtual ESC/POS</title>
<style>
  body {{ margin: 0; background: #101418; color: #e7edf3;
          font-family: ui-sans-serif, system-ui, Segoe UI, sans-serif; }}
  header {{ padding: 18px 22px; background: #151b22; border-bottom: 1px solid #2a333d; }}
  h1 {{ margin: 0; font-size: 18px; }}
  p {{ margin: 6px 0 0; color: #9fb0c0; font-size: 13px; }}
  main {{ display: grid; grid-template-columns: 1.1fr .9fr; gap: 18px; padding: 18px; }}
  @media (max-width: 900px) {{ main {{ grid-template-columns: 1fr; }} }}
  table {{ width: 100%; border-collapse: collapse; font-size: 13px; }}
  th, td {{ text-align: left; padding: 7px 8px; border-bottom: 1px solid #26303a; }}
  a {{ color: #77c7ff; }}
  .paper {{ background: #fffdf7; color: #111; width: fit-content; min-width: calc(48ch + 32px);
            max-width: 96vw; box-sizing: border-box; padding: 16px;
            box-shadow: 0 12px 35px rgba(0,0,0,.4); margin: 0 auto; }}
  pre {{ margin: 0; font-family: ui-monospace, "Cascadia Mono", Consolas, monospace;
         font-size: 12px; line-height: 1.38; white-space: pre; overflow-x: auto; }}
  .hint {{ color: #9fb0c0; font-size: 12px; margin-top: 8px; }}
</style>
</head>
<body>
<header>
  <h1>Receptor virtual ESC/POS &middot; puerto {_LISTEN_PORT}</h1>
  <p>Los bytes que envía Django se guardan y se renderizan como ticket de 80 mm.
     Esta página se refresca cada 3 s.</p>
</header>
<main>
  <section>
    <table>
      <thead><tr><th>Ticket</th><th>Bytes</th><th>Archivos</th></tr></thead>
      <tbody>{''.join(rows)}</tbody>
    </table>
    <p class="hint">También puedes abrir <a href="health"><code>health</code></a>
    para el healthcheck JSON.</p>
  </section>
  <section>
    <div class="paper"><pre>{_escape(latest)}</pre></div>
  </section>
</main>
</body>
</html>"""


def _cargar_tickets_existentes(out_dir: Path) -> int:
    """Recarga tickets ya guardados en disco para sobrevivir reinicios de contenedor."""
    if not out_dir.exists():
        return 0
    cargados: list[dict] = []
    for txt_path in sorted(out_dir.glob("ticket-*.txt"))[-MAX_TICKETS:]:
        ticket_id = txt_path.stem.removeprefix("ticket-")
        bin_path = out_dir / f"ticket-{ticket_id}.bin"
        if not bin_path.exists():
            continue
        try:
            text = txt_path.read_text(encoding="utf-8")
            stat = bin_path.stat()
        except OSError:
            continue
        cargados.append(
            {
                "id": ticket_id,
                "ts": stat.st_mtime,
                "bytes_len": stat.st_size,
                "text": text,
            }
        )
    with _LOCK:
        _TICKETS.clear()
        _TICKETS.extend(cargados[-MAX_TICKETS:])
        return len(_TICKETS)


class _TCPHandler(socketserver.BaseRequestHandler):
    def handle(self) -> None:
        chunks: list[bytes] = []
        self.request.settimeout(2.0)
        while True:
            try:
                chunk = self.request.recv(65536)
            except (TimeoutError, OSError):
                break
            if not chunk:
                break
            chunks.append(chunk)
        data = b"".join(chunks)
        if not data:
            return
        ticket_id = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
        text = parse_escpos(data)
        _OUT.mkdir(parents=True, exist_ok=True)
        (_OUT / f"ticket-{ticket_id}.bin").write_bytes(data)
        (_OUT / f"ticket-{ticket_id}.txt").write_text(text, encoding="utf-8")
        (_OUT / f"ticket-{ticket_id}.html").write_text(
            _receipt_html(text, ticket_id), encoding="utf-8"
        )
        with _LOCK:
            _TICKETS.append(
                {
                    "id": ticket_id,
                    "ts": time.time(),
                    "bytes_len": len(data),
                    "text": text,
                }
            )
            del _TICKETS[:-MAX_TICKETS]
        print(
            f"[{ticket_id}] recibidos {len(data)} bytes desde "
            f"{self.client_address[0]}:{self.client_address[1]}",
            flush=True,
        )


class _ViewerHandler(BaseHTTPRequestHandler):
    server_version = "ESC/POS-Virtual/1.0"

    def _send(self, code: int, body: bytes, content_type: str) -> None:
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:  # noqa: N802
        path = urlparse(self.path).path
        if path == "/health":
            with _LOCK:
                count = len(_TICKETS)
            body = json.dumps(
                {"status": "ok", "tickets": count, "port": _LISTEN_PORT},
                ensure_ascii=False,
            ).encode("utf-8")
            self._send(200, body, "application/json; charset=utf-8")
            return
        if path == "/":
            self._send(200, _index_html().encode("utf-8"), "text/html; charset=utf-8")
            return
        if path.startswith("/ticket/"):
            rest = path[len("/ticket/"):]
            ticket_id, _, ext = rest.partition(".")
            with _LOCK:
                item = next((t for t in _TICKETS if t["id"] == ticket_id), None)
            if item is None:
                self._send(404, b"Ticket no encontrado", "text/plain; charset=utf-8")
                return
            if ext == "bin":
                data = (_OUT / f"ticket-{ticket_id}.bin").read_bytes()
                self._send(200, data, "application/octet-stream")
            elif ext == "txt":
                data = (_OUT / f"ticket-{ticket_id}.txt").read_bytes()
                self._send(200, data, "text/plain; charset=utf-8")
            else:
                data = (_OUT / f"ticket-{ticket_id}.html").read_bytes()
                self._send(200, data, "text/html; charset=utf-8")
            return
        self._send(404, b"Ruta no encontrada", "text/plain; charset=utf-8")

    def log_message(self, fmt: str, *args) -> None:
        return


class _TCPServer(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


def main() -> None:
    global _OUT, _LISTEN_PORT
    parser = argparse.ArgumentParser(description="Receptor virtual ESC/POS 80 mm")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=9100)
    parser.add_argument("--viewer-host", default="127.0.0.1")
    parser.add_argument("--viewer-port", type=int, default=9101)
    parser.add_argument("--out", default="tickets")
    args = parser.parse_args()

    _OUT = Path(args.out)
    _LISTEN_PORT = args.port
    _OUT.mkdir(parents=True, exist_ok=True)
    previos = _cargar_tickets_existentes(_OUT)

    tcp = _TCPServer((args.host, args.port), _TCPHandler)
    viewer = ThreadingHTTPServer((args.viewer_host, args.viewer_port), _ViewerHandler)
    threading.Thread(target=tcp.serve_forever, daemon=True).start()
    print(
        f"ESC/POS virtual escuchando en {args.host}:{args.port} | "
        f"visor http://{args.viewer_host}:{args.viewer_port} | "
        f"salida {_OUT.resolve()} | tickets previos: {previos}",
        flush=True,
    )
    try:
        viewer.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        tcp.shutdown()
        tcp.server_close()
        viewer.server_close()


if __name__ == "__main__":
    main()
