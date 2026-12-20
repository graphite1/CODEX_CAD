"""Build the self-contained G viewer. Use the released F rig and 13 alignment
steps for the unchanged mechanism. Replace the hardware, shells and pawls and
add the three heat-set steps. No scripts, fonts or models fetched on opening.
"""

import base64
import json
import sys
from pathlib import Path

import numpy as np
import trimesh

OLD = Path(__file__).resolve().parents[2] / "models" / "KC-S603-F" / "Viewer.html"


def encode(mesh):
    pos = mesh.triangles.reshape(-1, 3)
    normal = np.repeat(mesh.face_normals, 3, axis=0)
    result = np.rint(np.hstack([pos * 160, normal * 32000]))
    assert np.abs(result).max() <= 32767
    return base64.b64encode(result.astype("<i2").tobytes()).decode()


def template(key, s):
    n = s.index("const " + key + "=") + len(key) + 7
    data, end = json.JSONDecoder().raw_decode(s, n)
    return data, s[:n] + "%" + key + "%" + s[end:]


def generate(root, ecc2=False):
    old = OLD.read_text()
    parts, s = template("parts", old)
    stages, s = template("steps", s)
    for k in ("Frame-13", "SlicePhone13", "Phone13"):
        del parts[k]
    assert len(stages) == 13
    for group in ("S",) if ecc2 else ("S", "L"):
        key = "" if group == "S" else "_L"
        folder = (root / "ECC2" / "Assembly") if ecc2 else (root / "Assemblies" / group)

        def mesh(name, folder=folder):
            return trimesh.load_mesh(folder / (name + ".stl"))

        def together(seq):
            return encode(trimesh.util.concatenate([mesh(x) for x in seq]))

        for k, v in {
            "Frame": "Frame",
            "Cover": "Cowl",
            "KeeperL": "KeeperL",
            "KeeperR": "KeeperR",
            "Axle": "M3_P1",
            "Clip3": "Clip",
            "Clip45": "Free_Clip45",
        }.items():
            parts[k + key] = encode(mesh(v))
        if group == "S":
            parts["Hatch"] = encode(mesh("Hatch"))
            parts["Bolts"] = together(["M3_F" + str(i) for i in range(1, 9)])
            for j, k in enumerate(("BottomBolts", "TopBolts")):
                parts[k] = together(["M3_F" + str(i + j * 4) for i in range(1, 5)])
        parts["ClipBolts" + key] = together(["M3_R1", "M3_R2"])
        for k, p, n in (("NutF", "F", 8), ("NutR", "R", 2), ("NutP", "P", 1)):
            parts[k + key] = together(["Core_" + p + str(i) for i in range(1, n + 1)])
        print(group, "geometry loaded", flush=True)
    for st in stages:
        if "Frame" in st["parts"]:
            st["parts"] += ["NutF", "NutR"]
        if "Cover" in st["parts"]:
            st["parts"].append("NutP")
    stages[7]["desc"] = (
        "M3×30 ボタンを正面から見た左から通し、右側に圧入したナットへ指でねじ込みます。爪が軽く動く位置で止め、ラックを支えたまま緑の治具を2個抜きます。"
    )
    stages[9]["desc"] = (
        "上段2本と歯車軸2本に90°皿 M3×16 を使います。対角順に軽く締め、爪と歯車が動くことを確かめます。ナットが動いたら中止します。"
    )
    stages[10]["desc"] = (
        "クリップの根元を段に合わせ、背面からボタン M3×8 を2本締めます。ボタンを押し、底受けを手で全開まで動かします。"
    )
    stages[12]["desc"] = (
        "全開を保ち、主ばねの上端を受けに合わせ、下カバーを支えて残りの皿 M3×16 を4本、対角順に締めます。ナットの浮き、割れ、ねじ先を調べ、ダミーで動作を試します。"
    )
    before = []
    for title, desc, base, nut, a, b, z, zoom, focus in [
        (
            "本体の正面に8個",
            "A試験片で選んだ本体を単体で固定します。正面の8穴へ上から熱圧入。上面を0.1～0.2 mm沈め、まっすぐ冷まします。",
            "Frame",
            "NutF",
            -0.29,
            0.13,
            62,
            130,
            0,
        ),
        (
            "腰袋側に2個",
            "本体を裏返します。上の段の左右に1個ずつ圧入します。クリップ側はねじを通すだけです。",
            "Frame",
            "NutR",
            2.79,
            0.19,
            113,
            190,
            11,
        ),
        (
            "右の軸受けに1個",
            "B試験片で選んだ上カバーの右側だけに外側から圧入します。貫通穴です。内側の爪の通り道に出ないようにします。",
            "Cover",
            "NutP",
            -1.31,
            0.23,
            125,
            260,
            -27,
        ),
    ]:
        before.append(
            {
                "title": title,
                "desc": desc,
                "parts": [base, nut],
                "active": [nut],
                "a": a,
                "b": b,
                "z": z,
                "zoom": zoom,
                "t": 0,
                "focus": focus,
                "insert": nut,
            }
        )
    before[1]["parts"].append("NutF")
    s = s.replace("DF–06F", "DF–06G").replace("KC-S603 F", "KC-S603 G")

    def change(old, new):
        nonlocal s
        assert s.count(old) == 1, old
        s = s.replace(old, new)

    change(
        "<small>KC-S603 G</small></header>",
        """<select id=fit aria-label="ナットの長さ"><option value=S>S　3～4 mm</option><option value=L>L　4超～6 mm</option></select></header>""",
    )
    a = s.index("<select id=thk")
    s = s[:a] + s[s.index("</select>", a) + 9 :]
    change("高さ 162 mm・両端 80 mm・くびれ 76 mm", "162 × 80 × 14 mm　｜　S40 / L40 の例")
    change("動きは模式表示。カメラやひもは省略。", "金色のナットは略形。動きは模式表示。")
    change("'arm','thk'", "'arm','fit'")
    change("k=='Phone'?'Phone'+el('thk').value:", "k=='Phone'?'Phone14':")
    change("if(!stage&&k.startsWith('Frame')&&el('thk').value=='13')code=k+'-13';", "")
    change("stage.parts:['Frame',", "stage.parts:['Frame','NutF','NutR',...(cut?[]:['NutP']),")
    change(
        "if(stage)code=k;",
        """if(stage)code=k=='Clip3'?el('variant').value:k;
 if(el('fit').value=='L' && parts[code+'_L'])code+='_L';""",
    )
    change(
        "gl.uniform1f(u('focus'),claw?-20:0);", "gl.uniform1f(u('focus'),stage?(stage.focus||0):claw?-20:0);"
    )
    change(
        "let dy=k=='ClipBolts'?",
        """let shift=el('fit').value=='S'?.75:2.75, brass=k.startsWith('Nut');
 let pull=stage&&stage.insert==k?(100-Number(el('advance').value))*.16:0;
 let dy=k=='NutP'?-100:k=='NutF'?63:k=='NutR'?102:k=='ClipBolts'?""",
    )
    change("u('delta'),k=='Follower'?", "u('delta'),k=='NutP'?pull+25*sep:k=='Follower'?")
    change(
        ",dy*sep,(ph||lift", ",dy*sep+(ph||k=='Collar'?shift:0)+(k=='NutF'?-pull:k=='NutR'?pull:0),(ph||lift"
    )
    change("gl.uniform3fv(u('color'),stage?", "gl.uniform3fv(u('color'),brass?[1.,.66,.15]:stage?")
    change(
        "if(stage)el('hint').textContent='組立例　 /　ドラッグで回転　 /　緑は位置合わせ治具';",
        """if(stage)el('hint').textContent=stage.insert?'金色がナット　 /　ドラッグで回転':'組立例　 /　緑は位置合わせ治具　 /　金色は熱圧入ナット';""",
    )
    change(
        "<p id=method",
        '<label id=pressline>圧入前 <input id=advance type=range min=0 max=100 value=0 aria-label="圧入の進み"> 着座</label><p id=method',
    )
    change(
        "el('method').textContent=stage.desc;",
        """el('method').textContent=stage.desc;
 el('pressline').hidden=!stage.insert;el('advance').value=28;""",
    )
    change("el('steps').onclick", """el('advance').oninput=draw;el('steps').onclick""")
    change(
        "</style>",
        """#advance{width:clamp(105px,27vw,210px);accent-color:#b45616}
    #pressline{color:#944519;font-size:14px;font-weight:600}
    #fit{font-size:14px;font-weight:bold;color:#075953}
    @media(max-width:540px){header span{display:none}#assembly{gap:5px}#advance{width:124px}}
    </style>""",
    )
    assert "thk" not in s and "KC-S603 F" not in s
    if ecc2:
        root = root / "ECC2"
        s = s.replace("DF–06G", "DF–06G5").replace("KC-S603 G", "KC-S603 G5")
        change("S40 / L40 の例", "M3 外径5×長さ5 mm")
        change(
            '<select id=fit aria-label="ナットの長さ"><option value=S>S　3～4 mm</option><option value=L>L　4超～6 mm</option></select>',
            '<small>M3　5 × 5</small><select id=fit hidden style="display:none"><option value=L selected>5 × 5</option></select>',
        )
        change("el('fit').value=='S'?.75:2.75", "2.75")
        change("if(el('fit').value=='L' && parts[code+'_L'])code+='_L';", "")
        for st in before:
            st["desc"] = st["desc"].replace("A試験片", "5A試験片").replace("B試験片", "5B試験片")
    change("%parts%", json.dumps(parts, separators=(",", ":")))
    change("%steps%", json.dumps(before + stages, ensure_ascii=False, separators=(",", ":")))
    (root / "Viewer.html").write_text(s.replace("\n \n", "\n\n"))


if __name__ == "__main__":
    generate(Path(sys.argv[1]), "--ecc2" in sys.argv)
