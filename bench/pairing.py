"""Show a local QR page only on the host, with a fresh key on each run."""

import base64, html, io, ipaddress, os, secrets, socket, webbrowser
import psutil, qrcode

private = [
    ipaddress.ip_network(n) for n in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")
]


def addresses():
    stats = psutil.net_if_stats()
    entries = []
    for adapter, addrs in psutil.net_if_addrs().items():
        if adapter in stats and not stats[adapter].isup:
            continue
        for a in addrs:
            if a.family != socket.AF_INET or not a.netmask:
                continue
            ip = ipaddress.ip_address(a.address)
            if not any(ip in net for net in private):
                continue
            net = ipaddress.ip_network(f"{ip}/{a.netmask}", strict=False)
            entries.append((adapter, str(ip), net))
    return sorted(
        entries,
        key=lambda a: (
            "wi-fi" not in a[0].lower() and "wireless" not in a[0].lower(),
            a[0],
        ),
    )


class Pairing:
    def __init__(self, port, tls):
        try:
            self.entries = addresses()
        except OSError:
            self.entries = []
        self.port = port
        self.scheme = "https" if tls else "http"
        self.key = secrets.token_urlsafe(24)
        self.cookie = "PlateSession=" + self.key
        self.local = f"{self.scheme}://127.0.0.1:{port}"

    def link(self, ip):
        return f"{self.scheme}://{ip}:{self.port}/join/{self.key}"

    def show(self):
        url = self.local + "/connect"
        print("Open the QR screen on this PC:", url, flush=True)
        if not os.getenv("PLATE_NO_BROWSER"):
            webbrowser.open(url)

    def page(self):
        cards = ""
        for adapter, ip, _ in self.entries:
            url = self.link(ip)
            buf = io.BytesIO()
            qrcode.make(url, box_size=9, border=4).save(buf, format="PNG")
            cards += f'<section><strong>{html.escape(adapter)} · {ip}</strong><img src="data:image/png;base64,{base64.b64encode(buf.getvalue()).decode()}" alt="Scan for Plate"><a href="{url}">Open this network address</a></section>'
        if not cards:
            cards = "<p>No private IPv4 address found. Connect to Wi-Fi and restart Plate.</p>"
        return f"""<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Plate | Connect a phone</title>
<style>body{{background:#f5f4ed;color:#143e34;font:17px/1.5 system-ui;margin:40px auto;padding:16px;text-align:center;max-width:950px}}h1{{font:42px Georgia}}main{{display:flex;gap:16px;justify-content:center;flex-wrap:wrap}}section{{padding:22px;border-radius:20px;background:white;width:min(360px,85vw)}}img{{display:block;width:100%;height:auto;image-rendering:pixelated}}a{{color:#145345}}.btn{{display:inline-block;padding:12px 24px;background:#143e34;color:white;text-decoration:none;border-radius:12px;margin-top:24px}}</style>
<h1>Scan to open Plate</h1><p>Connect your phone to the same trusted Wi-Fi and scan the matching code with its camera.<br>Keep the console open. Each restart creates a new code.</p><main>{cards}</main>
<a class="btn" href="/" target="_blank">Open on this PC</a><p>{'HTTPS enabled' if self.scheme=='https' else 'Local HTTP · photos travel unencrypted on this network. Use trusted Wi-Fi only.'}</p>""".encode()

    def handle(self, h):
        peer = ipaddress.ip_address(h.client_address[0])
        local = peer.is_loopback
        if not local and not any(peer in entry[2] for entry in self.entries):
            h.send({}, 403)
            return True
        if h.path == "/connect":
            if local:
                h.send(self.page(), mime="text/html; charset=utf-8")
            else:
                h.send({}, 403)
            return True
        if h.command == "GET" and h.path == "/join/" + self.key:
            h.send_response(303)
            h.send_header(
                "Set-Cookie",
                self.cookie
                + "; Path=/; HttpOnly; SameSite=Lax"
                + ("; Secure" if self.scheme == "https" else ""),
            )
            h.send_header("Referrer-Policy", "no-referrer")
            h.send_header("Location", "/")
            h.send_header("Cache-Control", "no-store")
            h.end_headers()
            return True
        if not local and self.cookie not in [
            p.strip() for p in h.headers.get("Cookie", "").split(";")
        ]:
            h.send(
                b"Scan the current QR code on the PC to open Plate.", 403, "text/plain"
            )
            return True
        return False
