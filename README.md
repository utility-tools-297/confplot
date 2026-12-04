# confplot

**毎回 Python コードを書かず、YAML（設定）を書くだけ**で、場面に応じた体裁（スライド向け／論文向け 等）の
適切なグラフを出せる、**設定駆動のグラフ生成ライブラリ**。描画は matplotlib に任せ、confplot は
「**体裁（スタイル）の宣言**」と「**サイズ/文字/凡例/折り返しの自動仕上げ**」を担う。構想は CONCEPT.md、
実行は SETUP.md。

## 使い方（現状の最小機能）

```
uv sync
uv run python -m confplot render examples/weather.yaml -o examples/weather.png
```

`examples/weather.yaml`（設定）＋`examples/weather.parquet`（データ・単位メタ付き）から、月別の気温(折れ線)
＋降水量(棒・第二軸)を、**単位付き軸ラベル・外側凡例・presentation体裁**で描く（`examples/weather.png`）。

## 現状の対応 / 今後

- **対応済**：**レイアウト**(figure=ノード木 rows/cols/plot・size比で並べる)＋ layers（重ね）＋ y2（第二軸）＋
  体裁モード(academic=serif/四辺枠/破線グリッド/muted配色・`color: mono`で白黒 ／ presentation=sans/太字/枠省略)＋
  Parquet列メタの単位/long_nameを軸ラベルへ自動反映 ＋ 凡例(best/outside_right)＋
  **チャート**(line/bar/scatter/barh/area/step/errorbar/box/heatmap)＋
  **収めるエンジン**(タイトル/軸ラベル/**x・y軸の文章目盛ラベル**を軸幅に合わせ折返し=日本語budoux/英数単語境界、
  収まらねば警告＋フォント縮小)＋
  **凡例の意味領域回避**(`legend.position: auto`＝棒は上端・折れ線/散布は線点を"意味あり"とし重なり最小の位置へ／
  `outside_right`・`outside_bottom` で外部固定／避けきれねば警告)。
  例：`compare_*.yaml`（presentation/academic 対比）、`survey.yaml`・`barh.yaml`（長文カテゴリの目盛折返し）、
  `avoid_*.yaml`（凡例回避）、`layout.yaml`（2枚並べ）。
- **今後**：値ラベル/注釈への回避適用の拡張、fixed/fillサイズ、コールバック層(`draw:`)、スキーマ検証 等。
  詳細は CONCEPT.md「未確定」。

## フォルダ・ファイル構成

```
confplot/
├── README.md / SETUP.md / CONCEPT.md   # 概要 / 手順 / 構想
├── src/confplot/
│   ├── cli.py / __main__.py    # CLI (render)
│   ├── config? (今後)          # スキーマ検証は今後
│   ├── data.py                 # Parquet→pandas＋列メタ(単位/long_name)
│   ├── style.py                # 体裁モードの rcParams プリセット＋上書き
│   ├── registry.py             # チャートのプラグインレジストリ
│   ├── charts/                 # 組み込みチャート(line/bar/scatter)
│   └── render.py               # 設定→matplotlib図→画像
├── examples/                   # weather.yaml / weather.parquet / weather.png
├── tests/ docs/ config/ data/ output/ …（python-dev 標準）
```
