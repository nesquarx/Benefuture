#!/usr/bin/env python3
"""Launch the local interactive Life Image playground HTTP server.

Usage (from lifeImage/):
  python3 tools/playground.py [--host 127.0.0.1] [--port 8765] [--no-browser]
"""
import argparse
from http.server import ThreadingHTTPServer
import sys
import threading
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from lifeimage.render import playground as pg  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--no-browser", action="store_true")
    a = ap.parse_args(argv)

    print("Loading Life Image basemap and entity catalog...", flush=True)
    state = pg.PlaygroundState(ROOT)
    # Warm default PMTiles archive before accepting connections
    state.pmtiles_bytes(state.catalog()["default_layout"])
    server = ThreadingHTTPServer((a.host, a.port), pg.make_handler(state))
    url = f"http://{a.host}:{server.server_address[1]}/"
    print(f"Life Image playground listening on {url}", flush=True)
    if not a.no_browser:
        threading.Timer(0.4, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down playground.", flush=True)
    finally:
        server.shutdown()
        server.server_close()


if __name__ == "__main__":
    main()
