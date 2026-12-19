import io, time, json
from pathlib import Path
from runtime_qwen import infer
from extract_geometry import models, extract, Image, ImageOps, np, cv2
from rim import geometry
from calibrate import apply, dens
from ensemble import names, external


class Pipeline:
    def __init__(self):
        self.net = models()
        self.fit = next(
            f
            for f in json.load(open("fits.json"))["overhead"]
            if f["method"] == "Mass control"
        )

    def run(self, path):
        t = time.perf_counter()
        im = ImageOps.exif_transpose(Image.open(path)).convert("RGB")
        obs = extract(im, *self.net)
        r = geometry(cv2.cvtColor(np.array(im), cv2.COLOR_RGB2BGR), obs, "overhead")
        p, g = np.array(obs["full"])
        base = apply(g * (p >= 0.85), r, self.fit)
        v = base.copy()
        core = time.perf_counter() - t
        review = []
        unknown = []
        error = False
        route = bool(p.max() < 0.95)
        if route:
            try:
                buf = io.BytesIO()
                im.save(buf, "PNG")
                buf.seek(0)
                review = infer(buf, dish=not v.any())
                z, unknown = external(review)
                if not v.any():
                    v = z
                else:
                    matched = (v > 0) & (z > 0)
                    v[matched] = (v[matched] + z[matched]) / 2
            except Exception:
                error = True
        return dict(
            core=core,
            total=time.perf_counter() - t,
            route=route,
            error=error,
            review=review,
            unknown=unknown,
            top=float(p.max()),
            base=base.tolist(),
            final=v.tolist(),
            prob=p.tolist(),
            rim=bool(r["usable"]),
        )
