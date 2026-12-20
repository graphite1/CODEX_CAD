# CODEX_CAD

FreeCADを開いたまま、CodexからMCP経由でモデルを対話的に編集するための
ローカルブリッジです。

現在の検証対象はFreeCAD 1.1.3／Windowsです。FreeCAD本体へアドオンを
インストールせず、Pythonコンソールでローカルブリッジを起動します。

## CAD制作物

- **[KC-S603 腰袋ホルダー 改訂G5](models/KC-S603-G5/)** に、Centauri Carbon 2・0.4 mm用の印刷セットをまとめました。外径5 mm・全長5 mmのM3熱圧入ナット用です。先に試験片で下穴を選び、本番の16点を1枚で印刷します。
- [KC-S603 腰袋ホルダー 改訂F](models/KC-S603-F/) に、全16点のサポートなし印刷データ、歯車の位置合わせ治具、3D組立手順、動作動画と検証結果をまとめています。
- [DuraForce 用ホルダーの試作一覧](models/) から旧版の設計と変更点を確認できます。

## できること

- FreeCADとの接続確認
- 安全な穴付きテスト形状の作成
- 穴径・長さ・幅・高さの変更
- 現在のモデル情報取得
- STL出力
- `commands/` 内に置いた確認済みPythonマクロの実行

## 必要なもの

- Windows
- FreeCAD 1.1.3
- Node.js 24以降
- Codex DesktopまたはCodex CLI
- Git

## 最短セットアップ

PowerShellで次を実行します。

```powershell
git clone https://github.com/graphite1/CODEX_CAD.git
cd CODEX_CAD
Set-ExecutionPolicy -Scope Process Bypass
.\setup.ps1
```

`setup.ps1` は次を行います。

1. Node.js、npm、Codex CLIの存在確認
2. `npm ci` によるMCP依存関係の導入
3. Codexへ `freecad` MCPサーバーを登録
4. FreeCAD Pythonコンソールへ貼る起動命令を表示

## FreeCAD側の起動

1. FreeCADを起動する。
2. `表示` → `パネル` → `Pythonコンソール` を開く。
3. `setup.ps1` が最後に表示した1行を貼り付けて実行する。
4. `FreeCAD Codex bridge ... running on 127.0.0.1:49321` と表示されれば起動完了。
5. Codexで新しいタスクを開き、`FreeCADとの接続を確認して` と指示する。

FreeCADを終了するとブリッジも停止します。次回のFreeCAD起動後は、Python
コンソールで同じ1行を再実行してください。依存関係とMCP登録の再実行は不要です。

## 動作確認の指示例

```text
FreeCADとの接続を確認して
安全なテスト形状を作って
穴を20mmにして
長さを5mm伸ばして
STLを出力して
```

## 手動確認

FreeCAD側ブリッジの接続確認:

```powershell
node .\src\cli.mjs '{"action":"ping"}'
```

MCPプロトコルを含む確認:

```powershell
npm run smoke:mcp
```

## 安全設計

- 待受先はPC内部の `127.0.0.1:49321` のみ。
- FreeCADの既存ユーザー設定やアドオン環境を変更しない。
- 任意マクロ実行は、このリポジトリの `commands/` 内にある `.py` のみに限定。
- 生成したFCStd／STLは `output/` に保存され、Gitには含まれない。
- MCP登録名は `freecad`。既存の同名登録がある場合、`setup.ps1` が置き換える。

検証内容と実装上の記録は [SETUP_LOG.md](SETUP_LOG.md) を参照してください。
