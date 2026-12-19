from playwright.sync_api import sync_playwright
from pathlib import Path
import subprocess, sys, time, urllib.request, shutil

server = subprocess.Popen([sys.executable, "mobile_server.py"])
try:
    url = "http://127.0.0.1:8787/"
    for _ in range(90):
        try:
            urllib.request.urlopen(url)
            break
        except OSError:
            time.sleep(1)
    with sync_playwright() as pw:
        b = pw.chromium.launch(
            executable_path=shutil.which("chrome-headless-shell")
            or shutil.which("chromium"),
            args=["--no-sandbox"],
        )
        p = b.new_page(
            viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True
        )
        errors = []
        p.on("pageerror", lambda e: errors.append(str(e)))
        p.goto(url)
        p.evaluate("navigator.serviceWorker.ready.then(()=>true)")
        f = "images/" + Path("test.txt").read_text().split()[0] + ".png"

        def choose(btn):
            with p.expect_file_chooser() as fc:
                p.click(btn)
            fc.value.set_files(f)
            p.wait_for_selector("#preview")

        choose("#pick")
        assert not p.is_visible("#tools")
        p.check("#crop")
        assert not p.is_visible("#tools")
        assert p.get_attribute("#camera", "capture") == "environment"
        choose("#take")
        p.wait_for_selector("#tools")
        rect = p.locator("#photo").bounding_box()
        before = p.inner_text("#dims")
        p.mouse.move(rect["x"] + 10, rect["y"] + 10)
        p.mouse.down()
        p.mouse.move(
            rect["x"] + rect["width"] * 0.8, rect["y"] + rect["height"] * 0.8, steps=5
        )
        p.mouse.up()
        assert p.inner_text("#dims") != before
        p.click("#reset")
        p.select_option("#size", "384")
        assert "384" in p.inner_text("#dims")
        p.click("#analyse")
        p.wait_for_function(
            'document.querySelector("#timing").textContent.length>0', timeout=120000
        )
        print(p.inner_text("#timing"), p.inner_text("#total"), p.inner_text("#note"))
        p.locator("article input").nth(1).fill("100")
        p.locator("details summary").first.click()
        p.locator("article input").nth(2).fill("120")
        p.locator("article input").nth(3).fill("120")
        assert p.locator("article output").first.inner_text() == "120 kcal"
        p.click("#add")
        assert p.locator("article").last.locator("details input").count() == 18
        p.locator("article button").last.click()
        assert p.evaluate("document.documentElement.scrollWidth<=innerWidth")
        p.context.set_offline(True)
        p.reload()
        p.wait_for_selector("#take")
        assert not errors, errors
        print("mobile checks passed")
        b.close()
finally:
    server.terminate()
    server.wait()
