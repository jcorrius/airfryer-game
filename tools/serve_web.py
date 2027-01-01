#!/usr/bin/env python3
"""Zero-dependency local HTTP preview server for AIRFRYER dist/web/ (127.0.0.1 only)."""

import argparse
import functools
import http.server
import mimetypes
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WEB_DIR = os.path.join(ROOT, "dist", "web")

mimetypes.add_type("application/wasm", ".wasm")
mimetypes.add_type("video/ogg", ".ogv")
mimetypes.add_type("application/octet-stream", ".ags")
mimetypes.add_type("application/javascript", ".js")


class NoCacheHandler(http.server.SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()


def check_web_dir(web_dir):
    req = ["index.html", "my_game_files.js", "ags.js", "ags.wasm", "AIRFRYER.ags"]
    missing = [f for f in req if not os.path.isfile(os.path.join(web_dir, f))]
    if missing:
        print(f"[serve_web FAIL] Missing in {web_dir}: {', '.join(missing)}", file=sys.stderr)
        print("Run `python3 tools/package_web.py` first.", file=sys.stderr)
        sys.exit(1)
    print(f"[serve_web OK] {web_dir} is ready to serve locally.")


def main():
    parser = argparse.ArgumentParser(description="Serve dist/web/ locally for browser playtesting.")
    parser.add_argument("--port", type=int, default=8080, help="Local TCP port (default: 8080).")
    parser.add_argument("--check", action="store_true", help="Validate dist/web/ without starting the server.")
    args = parser.parse_args()

    check_web_dir(WEB_DIR)
    if args.check:
        return

    handler = functools.partial(NoCacheHandler, directory=WEB_DIR)
    server = http.server.ThreadingHTTPServer(("127.0.0.1", args.port), handler)
    url = f"http://127.0.0.1:{args.port}/"
    print(f"Serving AIRFRYER locally at {url} (Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping local preview server.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
