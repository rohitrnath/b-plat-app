"""Online setup. Download only public assets. Preserve benchmark membership."""

from download import Path, requests, photo, concurrent
from indian import fetch
from side import getview
import sys, hashlib

p = Path("nutriingredientnet_v2.pt")
if not p.exists():
    r = requests.get(
        "https://huggingface.co/arunapb/nutriingredientnet-v2/resolve/main/nutriingredientnet_v2.pt",
        timeout=180,
    )
    r.raise_for_status()
    assert (
        hashlib.sha256(r.content).hexdigest()
        == "3bc8b5c1077497ccd59b677063966dedfc972e6511b9a848ab6f6bef7038d90a"
    )
    p.write_bytes(r.content)
if "--photos" in sys.argv:
    for folder in ["images", "indian", "side"]:
        Path(folder).mkdir(exist_ok=True)
    with concurrent.futures.ThreadPoolExecutor(6) as pool:
        for s, fn in [
            ("test", photo),
            ("train", photo),
            ("indian", fetch),
            ("side", getview),
        ]:
            ids = Path(s + ".txt").read_text().split()
            bad = [i for i, ok in zip(ids, pool.map(fn, ids)) if not ok]
            if bad:
                raise RuntimeError("Could not fetch " + str(bad))
