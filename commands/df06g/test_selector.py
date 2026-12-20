"""Exercise the offline picker and verify the selected ZIP payload byte for byte."""

import sys
import zipfile
from pathlib import Path

from playwright.sync_api import sync_playwright


def run(root, work, chrome, draft):
    work.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=chrome, args=["--disable-gpu"], timeout=240000)
        t = b.new_page(viewport={"width": 1050, "height": 980}, accept_downloads=True)
        t.set_default_timeout(240000)
        errors = []
        t.on("pageerror", lambda e: errors.append(str(e)[:130]))
        t.on("request", lambda r: errors.append("request " + r.url[:80]))
        t.set_content((root / "Select.html").read_text(), wait_until="load")
        assert not errors, errors

        def layout():
            values = t.evaluate(
                "() => [innerWidth,document.body.scrollWidth,document.documentElement.scrollHeight]"
            )
            assert values[0] >= values[1], values
            print(values, flush=True)

        def fetch(button):
            with t.expect_download() as pending:
                t.click("#" + button)
            result = pending.value
            destination = work / result.suggested_filename
            result.save_as(destination)
            print(destination, flush=True)
            return destination

        def check_parts(path, tests):
            with zipfile.ZipFile(path) as z:
                assert z.testzip() is None
                assert len(z.namelist()) == len(set(z.namelist()))
                for file, stock in tests.items():
                    if not draft or stock != "Guide.pdf":
                        assert z.read(file) == (root / stock).read_bytes(), stock

        def strips(names):
            expected = {a + ".3mf": "Strips/" + a + ".3mf" for a in names}
            expected["README.txt"] = "Check.md"
            expected["Bench.pdf"] = "Bench.pdf"
            expected["Depth.3mf"] = "Tools/Depth.3mf"
            for key in ("02-Flat", "03-Drive", "04-Frame"):
                path = "Settings/" + key + ".ini"
                expected[path] = path
            check_parts(fetch("trial"), expected)

        layout()
        t.screenshot(path=work / "empty.png", full_page=True)
        assert t.is_disabled("#set")
        strips(["SA", "SB", "LA", "LB"])
        assert (
            t.evaluate("""() => {
          let count=0;
          for(const family of ['S','L'])for(const phone of ['13','14'])for(const change of [true,false])
           for(const a of ['36','38','40','42'])for(const b of ['36','38','40','42']){
             reset(family);$('phone').value=phone;$('upgrade').checked=change;
             $('A').value=a;$('B').value=b;update();
             if(!$('set').disabled || $('ok').disabled)return -1;
             const opt=selection(),p=opt.plates;
             if(!p.every(path=>payload[path]) || p.length!==4 || p[2].indexOf(family+b+'/')<0 ||
               p[3].indexOf(family+a+'/')<0 || p[3].includes('/Thin/')!=(phone=='13') ||
               p[0].includes('FromF')!=change)return -2;
             count++
           }reset('');return count
        }""")
            == 128
        )
        for group, a, bore, thick, swap in [("S", "40", "38", "14", False), ("L", "42", "36", "13", True)]:
            if swap:
                t.set_viewport_size({"width": 370, "height": 790})
            t.click("#" + group)
            assert t.is_disabled("#set")
            strips([group + "A", group + "B"])
            t.select_option("#A", a)
            t.select_option("#B", bore)
            t.select_option("#phone", thick)
            if swap:
                t.check("#upgrade")
            assert t.is_disabled("#set")
            t.check("#ok")
            assert t.is_enabled("#set")
            layout()
            t.screenshot(path=work / (group + ".png"), full_page=True)
            selected = fetch("set")
            prefix = "Plates/FromF/" if swap else "Plates/"
            folder = "Plates/Thin/" if thick == "13" else "Plates/"
            test = {
                "Plates/01-Solid.3mf": prefix + group + "/01-Solid.3mf",
                "Plates/02-Flat.3mf": prefix + "02-Flat.3mf",
                "Plates/03-Drive.3mf": prefix + group + "/" + group + bore + "/03-Drive.3mf",
                "Plates/04-Frame.3mf": folder + group + "/" + group + a + "/04-Frame.3mf",
                "Guide.pdf": "Guide.pdf",
                "TestPhone/Trial-" + thick + ".stl": "TestPhone/Trial-" + thick + ".stl",
                "Tools/Index.3mf": "Tools/Index.3mf",
                "Options/Clip45.3mf": "Options/Clip45/02-Flat.3mf",
            }
            for path in ("Tools/Depth.3mf", "Checks/Sockets.3mf", "Checks/Inserts.3mf"):
                test[path] = path
            for key in ("01-Solid", "02-Flat", "03-Drive", "04-Frame"):
                path = "Settings/" + key + ".ini"
                test[path] = path
            check_parts(selected, test)
            t.select_option("#B", "40")
            assert t.is_disabled("#set") and not t.is_checked("#ok")
        if not draft:
            assert fetch("guide").read_bytes() == (root / "Guide.pdf").read_bytes()
        assert not errors, errors
        b.close()


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3], "--draft" in sys.argv)
