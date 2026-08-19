# FreeCAD–Codex 接続記録

## 目的

FreeCAD 1.1.3を開いたまま、Codexから寸法変更・形状更新・STL出力を行う。

## 方針

- FreeCAD本体と既存ユーザー設定にはアドオンをインストールしない。
- FreeCAD内のPythonコンソールから `freecad_bridge.py` を実行する。
- ブリッジはローカルPC内の `127.0.0.1:49321` だけで待ち受ける。
- CodexはローカルMCPサーバーを経由してブリッジへ命令する。
- 任意マクロの実行範囲は `commands/` 内の `.py` に限定する。
- 生成したFreeCADファイルとSTLは `output/` に保存する。

## 確認済み環境

- FreeCAD GUI: 1.1.3（起動確認済み）
- FreeCAD実行ファイル: `C:\Program Files\FreeCAD 1.1\bin\freecad.exe`
- FreeCADコンソール: `C:\Program Files\FreeCAD 1.1\bin\freecadcmd.exe`
- Node.js: v24.16.0
- npm: 11.13.0

## FreeCADでのブリッジ起動

1. FreeCADを起動する。
2. `表示` → `パネル` → `Pythonコンソール` を開く。
3. `setup.ps1` が表示した次の形式の1行を実行する。

```python
import runpy; _ = runpy.run_path(r"<clone path>\freecad_bridge.py")
```

FreeCADを終了するとブリッジも停止する。次回起動時は同じ1行を再実行する。

## 安全な接続テスト

初期形状は長さ50 mm、幅30 mm、高さ10 mm、穴径12 mmの直方体とする。

1. 接続確認: `freecad_ping`
2. テスト形状作成: `freecad_create_test_part`
3. 「穴を20 mmに」: `freecad_update_test_part` の `holeDiameter=20`
4. 「5 mm伸ばす」: `freecad_update_test_part` の `lengthDelta=5`
5. STL出力: `freecad_export_stl`

## 検証結果

- MCP登録: `freecad`、stdio、enabled
- MCP公開ツール: 6個
- `freecad_ping`: FreeCAD 1.1.3、文書 `CodexBridgeTest` を確認
- 最終テスト形状: 長さ55 mm、幅30 mm、高さ10 mm、穴径20 mm、1ソリッド
- FreeCADファイル: `output/CodexBridgeTest.FCStd`（9,446バイト）
- STLファイル: `output/CodexBridgeTest.stl`（8,884バイト）
- JavaScript／Python構文確認: 成功
- npm監査: 既知の脆弱性0件

Codexは新しいタスクを開いた時点で追加済みMCPを読み込む。このタスク内では、
タスク開始時に確定したツール一覧へ後から追加されない。

## 変更履歴

- 2026-08-19: 初期接続構成を作成。既存FreeCAD設定は未変更。
- 2026-08-19: FreeCAD 1.1.3で存在しない文書の取得が例外になる仕様へ対応。
- 2026-08-19: CodexへグローバルMCP名 `freecad` として登録。
- 2026-08-19: テスト形状を穴径20 mm・長さ55 mmへ更新し、FCStdとSTLを出力。
- 2026-08-19: GitHub再構築用のREADME、除外設定、`setup.ps1` を追加。
