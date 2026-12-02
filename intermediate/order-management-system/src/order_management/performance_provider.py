"""Dedicated HTTP loopback provider with controlled latency for measurements."""

import json
from collections.abc import Iterator
from contextlib import contextmanager, suppress
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from time import sleep

from pydantic import HttpUrl


@contextmanager
def local_provider(latency: float = 0.02) -> Iterator[HttpUrl]:
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, format: str, *args: object) -> None:
            pass

        def do_GET(self) -> None:
            product = self.path.rsplit("/", 1)[-1]
            sleep(latency)
            body = json.dumps(
                {
                    "product_id": product,
                    "product_name": "Benchmark product",
                    "available_quantity": 100,
                    "reserved_quantity": 10,
                    "warehouse": "BENCH",
                    "updated_at": "2026-01-15T12:00:00Z",
                }
            ).encode()
            with suppress(BrokenPipeError, ConnectionResetError):
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

    class Server(ThreadingHTTPServer):
        daemon_threads = False

    with Server(("127.0.0.1", 0), Handler) as server:
        thread = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.05})
        thread.start()
        try:
            yield HttpUrl(f"http://127.0.0.1:{server.server_port}")
        finally:
            server.shutdown()
            thread.join()
