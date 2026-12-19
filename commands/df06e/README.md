# KC-S603 改訂E の生成と検査

DuraForce EX を頭から入れる腰袋ホルダーです。底受けのラックは左右の二段歯車を駆動し、同じラック上端の横ピンが2本の爪を開閉します。前から見て右が +X、腰袋側が +Y、上が +Z です。座標は mm です。

## 再生成

Python 3.12 と DejaVu Sans を使用しました。専用の仮想環境でこのディレクトリから実行します。スクリプトが同名の出力ファイルを更新するので、新しい出力先を指定してください。

```sh
python3 -m pip install -r requirements.txt
python3 build.py /tmp/kc-s603-e-build
```

単品と組立 STEP、STL、標準プレートの 3MF、プリント試験片、部分設定 INI、形状検査 CSV を生成します。組立 STEP は主ばね Soft を取り付けた状態です。造形には自由状態で保存した単品 STL とプレートを使用します。

## 主な処理

| ファイル | 役割 |
| --- | --- |
| kc_s603.py | 組付け位置、寸法、枠、厚み違いと本体の生成 |
| keeper.py | 上部の爪、円弧カム、軸受、中央ラックのピン |
| print_frame.py ・ truss.py | 交換クリップ、ねじ座、補強した上部トラス |
| duraforce_mk6r.py ・ df06r_spring.py ・ kc_s603_side.py | ラック、歯車、ばね、ボタン、可動腕 |
| plates.py ・ slicer_presets.py | モデル専用 3MF と PrusaSlicer 用の部分設定 |
| test_bridge.py ・ test_phone.py | 本体から採取した造形試験片とダミー |
| check_kc.py ・ check_kc_assembly.py | メッシュ、歯のかみ合い、組付け経路、代表姿勢での干渉検査 |
| check_keeper.py | 長さ別の爪と端末の通過、遊びの影響、上方向の抜け止め |
| check_kc_fit.py ・ check_kc_keys.py | ガイド間隔、仮の端末と側面キーの逃げ |
| check_mount_mk6r.py ・ check_fasteners.py | ねじの座面、軸、工具の通路、樹脂への掛かり |
| envelope.py | 組立 STEP を開き直して外寸とソリッド数を照合 |

## 追加の照合

- `python3 check_upgrade.py Eの出力先 Dの出力先` で旧型の一体クリップ付きフレームに交換部品を合わせられます。旧型は兄弟ディレクトリ `df06d` の `kc_s603.py` で生成できます。
- `python3 path_checks.py Eの出力先 Gコードのフォルダ` は同じ名前の4枚の 3MF から書き出した G-code の押出量、サポート、代表断面を調べます。PrusaSlicer 2.9.2 の標準タグ、フィラメント径 1.75、絶対 E、220 mm 角の台の中央 110,110、配置維持が前提です。プリンターに命令は送信しません。
- `python3 force_margin.py Eの出力先` は再計算済みの Springs.csv、ArmTest.csv、Slice.csv を必要とします。腕の力、端末の質量、ばねのへたり、摩擦を仮定した感度計算です。

解析用モデルと結果、図面、説明書、動画、ビューアーは配布版に収めました。形状を変更したときは解析やスライスもやり直してください。積層された実物の保持力・耐久性は未確認です。
