"""Open the offline WebGL content in a fresh browser with no external assets.
Usage: python test_viewer.py BUILD SCREENSHOTS /usr/bin/chromium
"""

import sys
from pathlib import Path

from playwright.sync_api import sync_playwright


def run(root, out, chrome):
    out.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(
            executable_path=chrome,
            args=["--enable-unsafe-swiftshader", "--use-angle=swiftshader"],
            timeout=200000,
        )
        t = browser.new_page(viewport={"width": 950, "height": 845})
        errors = []
        t.on("pageerror", lambda e: errors.append(str(e)[:200]))
        t.on("request", lambda r: errors.append("request " + r.url[:100]))
        t.set_default_timeout(180000)
        t.set_content((root / "Viewer.html").read_text(), wait_until="load")

        def check(name, shot=False):
            if shot:
                t.screenshot(path=out / (name + ".png"), full_page=True)
            assert not errors, errors
            w, h, scroll, cw, ch, error = t.evaluate(
                "()=>[innerWidth,innerHeight,document.body.scrollWidth,cv.width,cv.height,gl.getError()]"
            )
            assert w >= scroll and min(cw, ch) > 190 and not error, (name, w, h, scroll, cw, ch, error)
            print(name, w, h, cw, ch, flush=True)

        check("iso", True)
        assert t.locator("#pick option").count() == 16
        ecc2 = "G5" in t.title()
        for group in ("L",) if ecc2 else ("S", "L"):
            if group == "L":
                if not ecc2:
                    t.select_option("#fit", "L")
                t.select_option("#variant", "Clip45")
                t.select_option("#arm", "Soft")
                for name in ("keys", "bridge", "claw", "link", "iso", "cut", "rear"):
                    t.click("#" + name)
                    check(name)
                t.evaluate("()=>{el('stroke').value=20;el('split').value=82;draw()}")
                check("exploded", True)
                t.set_viewport_size({"width": 390, "height": 815})
                t.click("#iso")
                t.evaluate("()=>{el('split').value=0;draw()}")
                check("small", True)
            t.click("#steps")
            for i in range(16):
                t.select_option("#pick", str(i))
                t.evaluate("()=>{draw();if(gl.getError())throw Error('gl');}")
                check(group + str(i + 1), i in (0, 1, 2, 6, 10, 13, 15))
                assert t.is_visible("#advance") == (i < 3)
                if i < 3:
                    t.evaluate("()=>{el('advance').value=100;draw()}")
                    check(group + "-pressed" + str(i + 1), i == 2)
            t.click("#done")
        t.click("#play")
        t.wait_for_function("()=>!go")
        print(t.title(), t.locator("#val").inner_text(), errors, flush=True)
        assert not errors, errors
        browser.close()


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3])
