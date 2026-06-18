#!/usr/bin/env python3
"""Optional local preview server for the GitHub Pages-ready static site."""
from __future__ import annotations

import http.server
import os
import socketserver

HOST = os.environ.get("HOST", "127.0.0.1")
PORT = int(os.environ.get("PORT", "8000"))


class ReusableTCPServer(socketserver.TCPServer):
    allow_reuse_address = True


def main() -> None:
    handler = http.server.SimpleHTTPRequestHandler
    with ReusableTCPServer((HOST, PORT), handler) as server:
        print(f"Serving Precision Drive at http://{HOST}:{PORT}/index.html")
        server.serve_forever()


if __name__ == "__main__":
    main()
