"""Runs the Nebula server with uvicorn (gunicorn doesn't run on Windows).

python serve.py HOST PORT
"""

import mimetypes
import sys

import uvicorn

# On Windows these come from the registry, where other programs change them:
# a browser refuses to run a script served as text/plain
for extension, mime in {
    ".js": "text/javascript",
    ".mjs": "text/javascript",
    ".css": "text/css",
    ".html": "text/html",
    ".json": "application/json",
    ".svg": "image/svg+xml",
    ".wasm": "application/wasm",
    ".woff2": "font/woff2",
}.items():
    mimetypes.add_type(mime, extension)

if __name__ == "__main__":
    host, port = sys.argv[1:]
    uvicorn.run("server.server:app", host=host, port=int(port), log_level="warning")
