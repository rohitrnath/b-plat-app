from pairing import *
import cv2, numpy as np, re
from unittest.mock import patch
from types import SimpleNamespace

with patch(
    "pairing.psutil.net_if_addrs",
    return_value={
        "Wi-Fi": [
            SimpleNamespace(
                address="192.168.1.72", family=socket.AF_INET, netmask="255.255.255.0"
            )
        ]
    },
), patch("pairing.psutil.net_if_stats", return_value={}):
    p = Pairing(8787, False)
    png = base64.b64decode(re.search(b'base64,([^"]+)', p.page()).group(1))
    decoded = cv2.QRCodeDetector().detectAndDecode(
        cv2.imdecode(np.frombuffer(png, np.uint8), 0)
    )[0]
    assert decoded == p.link("192.168.1.72")
    h = SimpleNamespace(
        client_address=("192.168.1.42", 123),
        path="/",
        command="GET",
        headers={},
        send=lambda *args: None,
    )
    assert p.handle(h)
    h.headers["Cookie"] = p.cookie
    assert not p.handle(h)
    h.path = "/connect"
    assert p.handle(h)
    print("QR decoded, local access check passed")
