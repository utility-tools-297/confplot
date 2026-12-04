# フォント方針（プレゼン／論文の共通ポリシー）

プレゼンスライド・プレゼン用グラフ、および論文・調査報告資料・論文用グラフで使うフォントの標準方針。
confplot の体裁モード（`presentation` / `academic`）の既定フォントはこれに従う。スライド生成側も同じ方針を参照する。

## 方針

各用途で **第一優先＝ライセンスフリーの Noto**、無ければ **第二優先＝Windows 標準フォント**（和文・欧文で別指定）。

| 用途 | 種別 | 第一優先（ライセンスフリー） | 第二優先（Windows） |
|---|---|---|---|
| プレゼン（スライド・グラフ）＝`presentation` | 和文 | Noto Sans JP | メイリオ (Meiryo) |
| | 欧文 | Noto Sans JP | Arial |
| 論文・調査報告（資料・グラフ）＝`academic` | 和文 | Noto Serif JP | 游明朝 (Yu Mincho) |
| | 欧文 | Noto Serif JP | Times New Roman |

- 第一優先は **和文・欧文とも Noto**（Noto Sans/Serif JP は欧文グリフも持つ）。導入されていればこれ一本で統一する。
- Noto が無い環境では、**欧文＝Arial／Times New Roman、和文＝メイリオ／游明朝** に自動フォールバックする。

## matplotlib での実現（confplot グラフ）

**重要な制約**：matplotlib は「欧文は Arial・和文は Meiryo」のような**スクリプト別のフォント分けができない**。
`font.family` リストの**先頭フォントに無いグリフは、リストの次の実フォントへは（実質）フォールバックせず豆腐(□)になる**
（Arial 優先だと和文が豆腐。検証済み）。したがって **matplotlib の実効プライマリは必ず「和文も持つフォント」にする**。
欧文＝Arial／Times・和文＝Meiryo／游明朝 の**分離はスライス側（pptx/LibreOffice はランごとに欧文/和文フォントを指定可）で行う**。

confplot の既定（rcParams）:

| モード | rcParams | 値 |
|---|---|---|
| presentation | `font.family` / `font.sans-serif` | `sans-serif` / `["Noto Sans JP", "Meiryo"]` |
| academic | `font.family` / `font.serif` | `serif` / `["Noto Serif JP", "Yu Mincho"]` |

- Noto（和欧とも収録）が実用ウェイトで入っていれば Noto を使う＝第一優先。**Noto のラテンは Noto Sans/Serif という本格ラテン書体**なので和文・欧文とも自然。
- 無ければ Meiryo／游明朝が和文・欧文とも担当（matplotlib では欧文もこの和文フォントで出る。Meiryo/游明朝のラテンは和文添え字形で専用欧文書体ほど洗練されない）。
- DejaVu は候補に入れない（matplotlib 内部の最終フォールバックは別途あるので、どれも無ければそれが働く）。

### 可変フォント(VF)の注意（自動プルーニング）
**Noto Sans/Serif JP が「可変フォント1ファイル(VF)」だけ**の環境では、matplotlib がウェイトを解決できず weight 100/200（極細）に
しかならない。confplot は `style._usable_fonts` で**通常ウェイト(≧300)を持たないフォントを候補から自動的に外す**ので、その場合 Noto は
使われず Meiryo／游明朝にフォールバックする（極細化・豆腐を回避）。

### 静的 Noto の導入（matplotlib グラフで Noto を効かせる）
VF ではなく**静的ウェイト(Regular/Bold の OTF)**を入れると Noto が使える。管理者不要のユーザー導入手順：

1. 4 本を取得（Noto CJK の JP サブセット OTF）：
   `https://raw.githubusercontent.com/notofonts/noto-cjk/main/Sans/SubsetOTF/JP/NotoSansJP-Regular.otf`（同 `-Bold.otf`）、
   `.../Serif/SubsetOTF/JP/NotoSerifJP-Regular.otf`（同 `-Bold.otf`）。
2. `%LOCALAPPDATA%\Microsoft\Windows\Fonts` にコピー。
3. `HKCU\Software\Microsoft\Windows NT\CurrentVersion\Fonts` に値追加：
   例 `"Noto Sans JP Regular (OpenType)" = <上記フルパス>`（4 本ぶん）。
4. matplotlib のフォントキャッシュを再構築：`python -c "from matplotlib import font_manager as fm; fm._load_fontmanager(try_read_cache=False)"`。

導入後は `Noto Sans JP` の weight に 400/700 が現れ、confplot は自動で Noto を第一優先で使う。アンインストールは 3 のレジストリ値と
2 のファイルを消すだけ。

個別上書き：YAML で `style.font.family: <フォント名>` を指定すると、そのフォントを最優先にできる。

## スライド生成側

スライド（pptx/画像）でも同じ方針を既定にする：本文・見出しはプレゼン系（Noto Sans JP → メイリオ）、
論文調のテンプレートを作る場合は academic 系（Noto Serif JP → 游明朝）。実装時はこの表を参照する。
