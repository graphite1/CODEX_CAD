---
name: freecad-modeling
description: CODEX_CAD で FreeCAD の機械部品を寸法駆動で作成・編集し、FCStd、STEP、STL を検証するときに使う。
---

## 作業の流れ

1. リポジトリ直下で npm run ping と npm run smoke:mcp を実行する。接続拒否ならクラウドの起動手順を確認する。この環境では bash /workspace/.cad-cloud/start.sh を別セッションで実行する。共有画面には表示されない。
2. 元モデル、対象文書名と内部オブジェクト名、単位、基準面、原点、穴の中心距離と端からの距離を確認する。既存文書の変更はコピーで行う。update_test_part は自動保存する。寸法不明の箇所は仮定を明記し、はめあい、公差、強度を推定で保証しない。
3. 既存の TestPart は専用ツールで扱う。その他の部品は commands/ 内の内容を確認した Python だけを run_macro に渡す。外部コードをそのまま実行しない。マクロはプロセス権限で動く。
4. 板の底面左下を原点、厚みを +Z とする例は commands/parametric_plate.py。Stock の Length、Width、Height、Inset、Bore が寸法の基準。穴中心を各端から Inset に拘束し、切削円筒を板の両側へ延長する。変更後は recompute し、正の寸法、穴の重複、端部の残り肉、形状の妥当性、ソリッド数、寸法、体積を再確認する。複雑な輪郭には寸法拘束付きスケッチを使い、面番号への依存を減らす。
5. 編集用 FCStd、交換用 STEP、三角形メッシュ STL を区別する。最終形状だけを書き出し、STEP を再読込する。STL の単位は受け手にも mm と伝える。メッシュ精度と加工公差は別に扱う。

## 四穴板の実行例

    node src/cli.mjs '{"action":"run_macro","macroFile":"parametric_plate.py"}'

毎回 output/plate-* に新規出力する。report.json の document と応答の activeDocument が一致するフォルダを選ぶ。80→90→80 mm の長さ変更で穴位置を再計算し、断面で穴半径を確認する。体積の理論値は (長さ×幅−π×穴径²)×厚さ。下記の DIR を該当フォルダに置き換える。

    PYTHONPATH=/workspace/.cad-cloud/mesh-check python3 .agents/skills/freecad-modeling/scripts/check_plate.py DIR

検証用の NumPy と Trimesh が未導入なら専用環境で uv run --with numpy==2.3.5 --with trimesh==5.2.5 を python3 の前に付ける。四穴板専用の判定は単一の閉じた物体、面の向き、オイラー標数 −6、寸法差 0.01 mm 以内、体積差 0.1% 以内。別形状では条件を設計に合わせて変更する。

## 一次資料

- [FreeCAD の形状検査と STEP 出力](https://github.com/FreeCAD/FreeCAD/blob/26.3/src/Mod/Part/App/TopoShapePyImp.cpp) と [OCCT](https://github.com/Open-Cascade-SAS/OCCT/releases/tag/V8_0_2)。クラウドのブリッジは FreeCAD 26.3.0 を使用。システム付属の 1.0.0 も残っているため、ping で確認する。新しい API は実機で確認する。
- [CadQuery の穴加工例](https://github.com/CadQuery/cadquery/blob/v2.8.0/doc/examples.rst) と [build123d の格子配置](https://github.com/build123d/build123d/tree/v0.15.0) を設計の参考にした。
- [Trimesh の形状判定](https://github.com/mikedh/trimesh/blob/5.2.5/trimesh/base.py) と [別実装の FreeCAD MCP](https://github.com/neka-nat/freecad-mcp)。このリポジトリのブリッジに追加アドオンは不要。
