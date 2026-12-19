# KC-S603 腰袋ホルダー 改訂F

京セラ DuraForce EX の頭側を下にして収納します。底受けと一体のラックが左右の二段歯車を回し、可動腕を閉じます。同じラックに差す横ピンで2本の爪を回し、端末の上端に掛けます。右ボタンが戻るとラックが固定されます。

端末を支えてボタンを押すとロックが外れ、PETG製の主ばねがラックを押し上げます。押し上げ力は摩擦、樹脂のへたり、実機の重さで変わります。実機や印刷物での試験は済んでいません。

## 形状と組立検査を再生成する

Python 3.12 と DejaVu Sans を使用しました。専用の仮想環境でこのディレクトリから実行します。前から見て右が +X、腰袋側が +Y、上が +Z、単位は mm です。

```sh
python3 -m pip install -r requirements.txt
python3 build.py /tmp/kc-f
python3 layer_checks.py /tmp/kc-f
```

`build.py` は空の出力先を使い、STEP、造形向きの STL、3MF、部分設定 INI、試験片、形状検査結果を作ります。組立 STEP は主ばね Soft を組み込んだ状態です。造形には自由状態で出力した部品を使います。3MF は配置専用です。温度や速度は実機と材料に合わせます。

| 処理 | 内容 |
| --- | --- |
| kc_s603.py ・ duraforce_mk6r.py | 本体、ラック、R3.8 の底受け、差し込み式ばね受け、組立 |
| arm.py ・ kc_s603_side.py | 両腕のガイド、斜めの造形面、板ばね、押さえ |
| shell.py ・ relief.py | カバー、皿ねじの座、正面のV溝と面取り |
| keeper.py ・ df06r_spring.py | 爪、円弧カム、横ピン、樹脂ばね |
| print_frame.py ・ truss.py | 交換式クリップ、受け座、上部の前後連結 |
| plates.py ・ slicer_presets.py | 標準4枚、改訂Eからの交換用プレート、PrusaSlicer 用の部分設定 |
| test_bridge.py ・ test_phone.py | ラックと枠からの切り出し試験片と仮端末 |
| envelope.py ・ check_kc.py | 組立STEPの再読込、ソリッド数、閉じたメッシュ、歯のかみ合い、代表姿勢での干渉 |
| check_keeper.py ・ check_joints.py ・ check_kc_assembly.py | 爪、ピン、ばね受け、分割部の抜け止め、組付け時の通り道 |
| check_kc_fit.py ・ check_kc_keys.py | 案内溝、幅違いの仮端末、側面キーの逃げ |
| check_mount_mk6r.py ・ check_fasteners.py ・ check_rims.py | ねじ、工具、下穴の通り、座面の肉厚、歯車とカバーの隙間 |
| layer_checks.py | 印刷向きの STL の各層の島と張り出し。ブリッジを含む幾何検査 |
| alignment.py ・ index_print.py | 任意の位置合わせ治具2個、歯車の向き違い、着脱と造形の検査 |
| check_closure.py | 左右の治具と戻しばねの逃げ、主ばねを下カバーに載せて閉じる経路 |
| check_access.py | 治具を付けたままの爪の軸、上カバー、クリップ2種、下カバーの順にねじと工具の通り道を確認 |

`Tools/Access.csv` では軸径4.8 mm以下のドライバーを想定し、ねじ頭の外径のまま工具側へ60 mm伸ばした範囲と、頭から45 mm後方にある直径24 mmの柄を検査しています。樹脂にねじ込む部品だけは下穴の直径2.53 mmの検査棒を使います。人の手、ねじ山、締付トルクや樹脂の変形は含みません。

## 造形経路を検査する

PrusaSlicer 2.9.2 の CLI を使用します。入力は標準4枚、試し刷り3枚、Eからの差し替え専用1枚、単品36種です。標準4枚は自動サポート有効と無効の両条件で確認します。標準と試験片のプレート検査12回、単品検査36回、追加の組立治具の検査3回でサポートの押出があれば停止します。自動検査は密着型 Snug、XY間隔0.65、接触距離0.20、角度は自動、ブリッジをサポートしない設定です。

```sh
python3 slice_checks.py /tmp/kc-f /tmp/kc-f-slices --slicer prusa-slicer --threads 2
python3 path_checks.py /tmp/kc-f /tmp/kc-f-slices/off
python3 bridge_checks.py /tmp/kc-f /tmp/kc-f-slices/off
python3 index_print.py /tmp/kc-f /tmp/kc-f-tools --slicer prusa-slicer
python3 support_report.py /tmp/kc-f
```

検査専用の G-code は作業先だけに保存します。フィラメント径1.75、絶対E、220 mm角の台に中央110,110で配置を維持し、PrusaSlicerの標準タグを読みます。プリンターには送信しません。同じ検査を再開したときは設定・形状・オプションが同じファイルを再利用します。スライサーの本体を替えるときは新しい作業先を使ってください。

`Paths.csv` は指定断面の造形線の交差数を記録します。`Bridges.csv` は前層の開口長と、その上の層で溝を横断する線の方向を照合します。実際の接着、冷却、垂れ、反り、層間強度はこれらの検査では決まりません。

## 旧版との比較と解析

展開した改訂Eの全データに `STL`、`Slice.csv`、`PlateSlice.csv` がある場合は次の手順で比較します。

```sh
python3 check_upgrade.py /tmp/kc-f /tmp/KC-S603-E
python3 support_report.py /tmp/kc-f /tmp/KC-S603-E
```

`Upgrade.csv` に流用可能な単品のハッシュを、`Support.csv` に単品別と4枚合計の材料量を出力します。両腕とカバーはFの組み合わせで使用します。Tools の位置合わせ治具は組み立て後に取り外します。前面の固定ねじは90°皿 M3×16 に変更しています。

[配布データ](https://github.com/graphite1/CODEX_CAD/tree/main/models/KC-S603-F) の全データ版には解析入力、検証結果、図面、説明書、動画と3Dビューアーも含まれます。解析の再現方法は全データ版内の `Analysis/README.txt` に記載しています。`ArmTest.csv` が揃えば `python3 force_margin.py /tmp/kc-f` で、質量・摩擦・ばねのへたりを変えたときの解除力と押し上げ力の試算を更新できます。形状を変更した場合は解析も更新してください。
