import os, argparse, ssl, threading, mimetypes
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from route import *
from auto import analyse
from PIL import UnidentifiedImageError

lock = threading.Lock()
files = {("/" + p.name): p for p in Path("mobile").iterdir() if p.is_file()}
files["/"] = files["/index.html"]


from nutrition import *


def details(out):
    items = enrich(out)
    return dict(
        recognition={
            k: out.get(k)
            for k in (
                "dish",
                "dish_source",
                "centres",
                "count",
                "piece",
                "unit_g",
                "crop",
                "auto",
            )
        },
        items=items,
        totals=totals(items),
        seconds=out["total"],
        reviewed=out["route"],
        failed=out["error"],
        unknown=out["unknown"],
        rim=out["rim"],
        review=out["review"],
    )


pair = None


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        if not getattr(self, "path", "").startswith("/join/"):
            super().log_message(*args)

    def send(self, body, status=200, mime="application/json"):
        if not isinstance(body, bytes):
            body = json.dumps(body, allow_nan=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if pair and pair.handle(self):
            return
        url = self.path.split("?")[0]
        if url == "/foods":
            return self.send(
                {
                    **{n: profile(n, True) for n in names},
                    **{n: profile(n) for n in lookup},
                }
            )
        if url not in files:
            return self.send({}, 404)
        f = files[url]
        self.send(
            f.read_bytes(),
            mime=(
                "application/manifest+json"
                if f.suffix == ".webmanifest"
                else (
                    "application/javascript"
                    if f.suffix == ".js"
                    else mimetypes.guess_type(f.name)[0]
                )
            ),
        )

    def do_POST(self):
        if pair and pair.handle(self):
            return
        if self.path != "/analyse":
            return self.send({}, 404)
        if self.headers.get("X-Meal") != "1":
            return self.send({}, 403)
        try:
            n = int(self.headers.get("Content-Length", "0"))
            if not 0 < n <= 12000000:
                return self.send({"error": "Resize below 12 MB."}, 413)
            buf = io.BytesIO(self.rfile.read(n))
            im = Image.open(buf, formats=["JPEG", "PNG", "WEBP"])
            if im.width * im.height > 26000000 or min(im.size) < 32:
                raise ValueError()
            im.verify()
            buf.seek(0)
        except (OSError, ValueError, SyntaxError, Image.DecompressionBombError):
            return self.send(
                {"error": "Choose a valid image, 32 px minimum and 26 MP maximum."}, 400
            )
        try:
            with lock:
                result = details(
                    analyse(net, buf, self.headers.get("X-Auto-Crop") == "1")
                )
        except Exception:
            return self.send({"error": "Analysis failed. Try a smaller image."}, 500)
        self.send(result)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8787)
    ap.add_argument("--cert")
    ap.add_argument("--key")
    args = ap.parse_args()
    if bool(args.cert) != bool(args.key):
        ap.error("Provide both certificate and key")
    net = Pipeline()
    server = ThreadingHTTPServer((args.host, args.port), Handler)
    if args.cert:
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.load_cert_chain(args.cert, args.key)
        server.socket = ctx.wrap_socket(server.socket, server_side=True)
    print("Ready", server.server_address, flush=True)
    if os.getenv("PLATE_PAIR") == "1":
        from pairing import Pairing

        pair = Pairing(args.port, bool(args.cert))
        pair.show()
    server.serve_forever()
