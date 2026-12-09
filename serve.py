"""A plain static server for the page and the recorded data.

    python3 serve.py [--port 8100]

It serves the repository, so /web/ loads the page and /data/report.md is the
same file the auditor tab links to.
"""

from __future__ import annotations

import argparse
import functools
import http.server
import os
import socketserver

HERE = os.path.dirname(os.path.abspath(__file__))


class Handler(http.server.SimpleHTTPRequestHandler):
    extensions_map = {
        **http.server.SimpleHTTPRequestHandler.extensions_map,
        ".json": "application/json",
        ".md": "text/plain; charset=utf-8",
        ".js": "application/javascript",
        ".css": "text/css",
    }

    def log_message(self, fmt, *args):  # quiet
        pass


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8100)
    args = ap.parse_args()
    handler = functools.partial(Handler, directory=HERE)
    socketserver.TCPServer.allow_reuse_address = True
    with socketserver.ThreadingTCPServer(("127.0.0.1", args.port), handler) as httpd:
        print(f"Due Process on http://127.0.0.1:{args.port}/web/")
        httpd.serve_forever()


if __name__ == "__main__":
    main()
