from download import *
import subprocess


def getview(i):
    dest = Path("side", i + ".jpg")
    try:
        if not dest.exists():
            r = requests.get(
                base + "imagery/side_angles/" + i + "/camera_A.h264",
                headers={"Range": "bytes=0-524287"},
                timeout=45,
            )
            r.raise_for_status()
            subprocess.run(
                [
                    "ffmpeg",
                    "-loglevel",
                    "error",
                    "-threads",
                    "1",
                    "-f",
                    "h264",
                    "-i",
                    "-",
                    "-vf",
                    r"select=eq(n\,5),scale=640:-1",
                    "-frames:v",
                    "1",
                    "-q:v",
                    "2",
                    "-threads",
                    "1",
                    str(dest),
                ],
                input=r.content,
                capture_output=True,
                timeout=12,
            )
        Image.open(dest).verify()
        return True
    except Exception:
        return False


if __name__ == "__main__":
    Path("side").mkdir(exist_ok=True)
    ids = Path("test.txt").read_text().split()[:48]
    with concurrent.futures.ThreadPoolExecutor(9) as pool:
        good = [i for i, ok in zip(ids, pool.map(getview, ids)) if ok]
    Path("side.txt").write_text("\n".join(good))
    print(len(good))
