# KC-S603 の熱圧入ナット対応版

[改訂G5の印刷セット](../../models/KC-S603-G5/) は M3 並目、外径5 mm、全長5 mm、Centauri Carbon 2 の0.4 mmノズル用です。旧版の [改訂G](../../models/KC-S603-G/) は外径4.8 mm以下を想定しています。設計・検査コードのうち共通の部分をこのディレクトリに置いています。

## 配布データを調べる

このディレクトリから実行します。下の検査には Python の標準ライブラリだけを使います。

```sh
python3 test_distribution.py
(cd ../../models/KC-S603-G5 && sha256sum --check SHA256SUMS.txt)
```

両ZIPのチェックサム、3MFの印刷対象・設定、2本のG-codeと検査記録の対応、各STEPの先頭と末尾を照合します。G-codeはファイルとして扱います。プリンターへの送信や印刷操作は行いません。

## G5 の形状を再生成する

Linux、Python 3.12、DejaVu Sans を使用しました。CadQuery の依存関係を揃えるため、別の仮想環境を使います。旧版のモジュールを手動で PYTHONPATH に混在させる必要はありません。配布済みの改訂Fアーカイブの検査後、組立座標のSTEPと造形向きのSTLを読み出します。

```sh
python3 -m pip install -r requirements.txt
work="$(pwd)/../../output/g5-build"
python3 ecc2.py "$work" prepare
python3 ecc2.py "$work" trials
python3 ecc2.py "$work" parts
python3 ecc2.py "$work" check
python3 ecc2.py "$work" assembly
python3 ecc2.py "$work" motion
python3 ecc2.py "$work" phone
python3 cam.py "$work" L
python3 viewer.py "$work" --ecc2
python3 test_viewer.py "$work/ECC2" "$work/screens" /usr/bin/chromium
```

- `prepare` は新しい出力先で実行します。共通部品、長いナット用のL系ブランクと爪、独立スライス用のグループを用意します。
- `trials` は5A・5Bと R／F／PL の冷間確認用治具を作ります。実際の製品で4.6 mmの下穴が適合するかは未確認です。
- `parts` と `check` は4.4～4.7 mmの4径と試験片の断面、ナット座、ねじ先の余裕、圧入工具の通りを検査します。AはFrameの10か所、BはCowl右の1か所です。
- `assembly` は収納・開放・厚縁用の3姿勢を作ります。`motion` は標準4.6で工具とねじの進入、動作途中の標本姿勢、閉じ合わせを調べます。`phone` と `cam.py` は仮端末とボタン、爪の軌跡を扱います。誤差を含む実際の把持力や寿命は対象外です。

## 白い本体とねじの色を比較する

`assembly` の出力から、白いPETGと黒ねじの組み合わせを左、銀色のねじを使った場合を右に描きます。Open Image Denoise が利用できる Blender 4.3 を使います。六角穴、丸い頭部と縁の面取りは描画専用です。

```sh
blender -b --python-exit-code 1 -P white_fasteners.py -- "$work/ECC2/Assembly" "$work/White.png"
```

配布画像は Python 3.11 の仮想環境で `bpy==4.3.0` と `numpy==1.26.4` を使って生成しました。こちらの環境では次のコマンドで描画できます。

```sh
python white_fasteners.py -- "$work/ECC2/Assembly" "$work/White.png"
```

## スライスして調べる

[ELEGOO Slicer 1.5.3.5](https://github.com/elegooofficial/ElegooSlicer/releases/tag/v1.5.3.5) のLinux版を使用しました。下の `slicer` は実行ファイル、`profiles` はその配布物の中で machine・filament・process を含む Elegoo フォルダーです。GUIの自動整列は使いません。ヘッドレスで描画する場合、今回のプレビューはVTK 9.5.2のEGL版をCADの仮想環境と分けて生成しました。VTKのバージョンを変更する場合も、CAD用の依存関係を保ってください。

```sh
slicer=/path/to/ElegooSlicer
profiles=/path/to/resources/profiles/Elegoo
stage="$work/ready"
e5="$work/ECC2"
python3 native_set.py "$work" "$slicer" "$profiles" "$stage"
python3 toolpaths.py "$e5" "$e5/Native"
python3 spans.py "$e5" "$e5/Native"
python3 pilot_paths.py "$e5" "$e5/Native"
python3 bridge_angles.py "$work" "$slicer" "$profiles"
python3 support_ecc2.py "$work" "$work/diag" prusa-slicer
```

`native_set.py` は23件の3MFを生成します。標準・試験の2件はプレビューを入れた後に新しいプロセスで再読込し、スライスします。別径15件と交換用6件はプロジェクトで配布します。印刷姿勢を保ったままZ軸の周りだけで回した造形用STLを入力にし、`verify_project.py` で3MF内の面、変換行列、数量、設定を読み直します。

`toolpaths.py` ではメーカーのパージ動作と終了処理をモデルの領域集計から除外し、ノズルの標準Yオフセット1.5 mm、線幅、外ブリム、造形台の除外領域を考慮します。`spans.py` では前層の断面と外部ブリッジの線分を比較します。下カバーはプレート上で90°回してからブリッジ角を25°に指定します。`pilot_paths.py` は全体のZの刻みと部品別の層高を区別して、ねじ穴付近の線幅を調べます。

PrusaSlicer 2.9.2 を使う `support_ecc2.py` は、ブリッジを除く自動サポートの独立検査です。この出力は実機用ZIPには含みません。

## たわみ比較と配布

Gmsh 4.15.2 を PATH に置き、直線辺の二次四面体を使います。各片側モデルで、両側に均等な力と片側だけに力を加えた場合を比較します。等方・線形弾性モデルです。詳細と制約は [設計資料の説明](CAD-G5.txt) を参照してください。

```sh
mkdir -p "$work/flex"
src="$(pwd)"
(cd "$work/flex" && python3 "$src/flex/prep.py" "$work" L46 L47 L46wide)
(cd "$work/flex" && bash "$src/flex/reuse.sh" L46 L46_coarse L47 L46wide)
```

`pack_ecc2.py` は照合済みファイルを再梱包します。図版や説明書は配布済みのG5用です。形状・設定を変えた場合は試験記録と照らして別途改訂してください。以下は同じ形状を再現する場合の手順です。

```sh
cp ../../models/KC-S603-G5/Guide.pdf ../../models/KC-S603-G5/Plate.png "$e5/"
python3 pack_ecc2.py print "$work" "$e5/Native" "$stage"
python3 pack_ecc2.py cad "$work" "$work/flex" "$stage"
python3 pack_ecc2.py hash "$work" "$e5/Native" "$stage"
python3 test_distribution.py "$stage"
```

## 旧版G

外径4.8 mm以下の汎用版には `build.py OUTPUT --thin` を使います。SとLの部品群、3.6・3.8・4.0・4.2の穴と試験片、印刷用グループ4種類を作ります。`screw_gauge.py`、`options.py`、`replacement.py` はそれぞれ確認治具、交換用、旧版から流用する場合のグループを作ります。旧版の配布コードは `release.py` と `select_files.py` です。G5の下穴や軸受けに旧版Gの試験結果を適用しないでください。
