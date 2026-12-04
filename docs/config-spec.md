# confplot 設定仕様書（config-spec）

YAML 1 ファイルでグラフを記述する。全キーを用途・必須/任意・型・既定・意味で示す。実例は `config-example.yaml`。
寸法値は `120mm` / `10cm` / `5in` / `200pt` / `300px` / 数値(=pt) が使える。

## トップレベル

| キー | 必須 | 型 | 既定 | 意味 |
|---|---|---|---|---|
| `figure` | **必須** | node | – | 描く図の本体（ノード木。下記） |
| `output` | 任意 | object | – | 出力サイズ・解像度 |
| `mode` | 任意 | string | `presentation` | 体裁モード（`presentation` / `academic`） |
| `style` | 任意 | object | – | フォント・色・凡例などの上書き |
| `data` | 任意 | object | – | データソースの定義（名前→ファイル） |

## output

| キー | 型 | 既定 | 意味 |
|---|---|---|---|
| `width` | dim | `160mm` | 図の幅 |
| `height` | dim | `100mm` | 図の高さ |
| `dpi` | number | `200` | 解像度（px/inch） |

## mode（体裁モード）

- `presentation`：サンセリフ・太字タイトル・上/右枠なし・グリッドなし・太線。スライド向け。
- `academic`：セリフ・四辺枠・内向き目盛＋補助目盛・破線グリッド・落ち着いた配色（`style.color: mono` で白黒＋誤差棒キャップ）。論文/報告向け。
- フォント既定は用途別（`presentation`=Noto Sans JP→Meiryo、`academic`=Noto Serif JP→游明朝）。方針は `docs/font-policy.md`。

## style（上書き）

| キー | 型 | 意味 |
|---|---|---|
| `font.family` | string | フォント名を最優先で上書き（既定はモードの方針フォント） |
| `font.base_size` | number | 基本文字サイズ(pt) |
| `font.title_size` | number | タイトル |
| `font.label_size` | number | 軸ラベル |
| `font.tick_size` | number | 目盛ラベル |
| `font.legend_size` | number | 凡例 |
| `color` | string | `mono` で白黒（グレースケール配色） |
| `grid` | bool | グリッドの ON/OFF（モード既定を上書き） |
| `legend` | object | 凡例（下記「legend」） |

## data（データソース）

`{ 名前: { parquet: パス } }`。`csv` も可。パスは設定ファイルからの相対。列メタ（単位 `unit`・`long_name`）付き Parquet 推奨（軸ラベルへ自動反映）。

```yaml
data:
  weather: {parquet: weather.parquet}
```

レイヤーの `data:` にはこの名前、または直接ファイルパスを書く。

## figure（ノード木）

図は **ノードの木**。各ノードは次のどれか 1 つを持つ：

| キー | 型 | 意味 |
|---|---|---|
| `plot` | object | 葉＝1 つのグラフ（下記「plot」） |
| `rows` | list[node] | 子ノードを縦に並べる |
| `cols` | list[node] | 子ノードを横に並べる |

`rows`/`cols` の各子は `size`（比・既定 1）・`gap`（間隔）を持てる。

```yaml
figure:
  cols:
    - {size: 2, plot: {...}}
    - {size: 1, plot: {...}}
```

## plot（1 つのグラフ）

| キー | 型 | 意味 |
|---|---|---|
| `layers` | **必須** list | 重ねるレイヤー（下記「layer」）。上から順に重畳 |
| `title` | string | タイトル（長いと自動折返し） |
| `x` / `y` / `y2` | object | 軸設定：`label`(明示ラベル) / `scale`(`log`等) / `lim`([min,max]) |
| `legend` | object | 凡例（下記） |
| `annotations` | list | 注釈（下記） |

軸ラベルは `label` > 列の `long_name` > 列名 の優先。単位があれば `[単位]` を自動付与。

## layer（レイヤー＝1 チャート）

共通キー：

| キー | 必須 | 意味 |
|---|---|---|
| `type` | **必須** | チャート種別（下表） |
| `data` | **必須** | データ参照（`data:` の名前 or ファイルパス） |
| `x` | **必須** | 横軸の列名 |
| `y` | **必須** | 縦軸の列名 |
| `color` | 任意 | 色（`#RRGGBB` 等） |
| `label` | 任意 | 凡例の系列名 |
| `axis` | 任意 | `y2` で第二軸（右軸）に描く |

チャート種別と固有キー：

| type | 説明 | 固有キー |
|---|---|---|
| `line` | 折れ線 | – |
| `bar` | 縦棒（x=カテゴリ, y=値） | – |
| `scatter` | 散布 | – |
| `barh` | 横棒（x=値, y=カテゴリ） | `height` |
| `area` | 塗り面 | `alpha` |
| `step` | 階段 | `where`(pre/mid/post) |
| `errorbar` | 誤差棒 | `error`(誤差の列名), `fmt`, `capsize` |
| `box` | 箱ひげ（x=群, y=値） | – |
| `heatmap` | ヒートマップ（x=列, y=行, **value**=セル値） | `value`(**必須**), `cmap` |
| `pie` | 円/ドーナツ（x=カテゴリ, y=値） | `hole`(中央の空き・既定0.5), `autopct`, `startangle` |

## 描画順（重なり）

見やすさのため、種別ごとに前後（z順）を自動で決める。手前ほど上に描く：

面(area) / ヒートマップ　＜　棒(bar/barh)　＜　箱ひげ(box)　＜　折れ線(line/step)　＜　散布(scatter)　＜　誤差棒(errorbar)　＜　注釈・値ラベル　＜　**凡例（最前面）**

- **棒/面は背面、線/点は前面**（棒が線や凡例を隠さない）。
- **二軸(y2)** では、棒/面のある軸を背面・線/点のある軸を前面にし、**凡例は前面の軸**に置く（後から作る第二軸が前面を覆う問題を回避）。
- レイヤーごとに `zorder` を書けば個別に上書きできる。

## legend（凡例）

`style.legend`（全体）と `plot.legend`（そのグラフ）で指定。plot が優先。

| キー | 型 | 既定 | 意味 |
|---|---|---|---|
| `show` | bool | true | `false` で非表示 |
| `type` | string | `box` | `box`=凡例の矩形 / `direct`=枠なしで各系列を線・楔の近くへ直接ラベル |
| `position` | string | `auto` | 矩形の位置。`auto`(意味領域を避けて自動)/`outside_right`/`outside_bottom`/`best`/matplotlibのloc(例 `upper left`) |

## annotations（注釈）

`plot.annotations` にリストで。各注釈：

| キー | 必須 | 意味 |
|---|---|---|
| `text` | **必須** | 本文 |
| `xy` | **必須** | 指す点 `[x, y]`（データ座標） |
| `arrow` | 任意 | true で矢印付き（離した位置から点へ） |
| `color` / `size` | 任意 | 色・文字サイズ |
| `offset` | 任意 | 点とテキストの隙間(pt)。既定=矢印あり27/なし6 |

テキストは線・点・他ラベルを避けて自動配置される。

## 検証

描画前にスキーマ検証が走り、誤りは場所と直し方付きでまとめて表示される（未知のチャート種別、未定義データ参照、必須キー欠落、不正な mode/legend 等。近いキーの候補も提示）。
