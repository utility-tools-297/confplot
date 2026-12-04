"""追加チャート（barh / area / step / errorbar / box / heatmap）。

エンコーディング規約：`x` は常に横軸、`y` は常に縦軸に対応させる。
- barh（横棒）：`y`=カテゴリ（縦軸）、`x`=値（横軸）。
- box（箱ひげ）：`x`=群（横軸カテゴリ）、`y`=値。群ごとに y を集計。
- heatmap：`x`=列、`y`=行、`value`=セル値（opts）。
"""

from typing import Any

import pandas as pd
from matplotlib.axes import Axes

from confplot.registry import register


@register("barh")
def barh(
    ax: Axes,
    df: pd.DataFrame,
    *,
    x: str,
    y: str,
    label: str | None = None,
    color: str | None = None,
    **opts: Any,
) -> None:
    """横棒。y=カテゴリ(縦軸)、x=値(横軸)。"""

    ax.barh(
        df[y],
        df[x],
        label=label,
        color=color,
        height=opts.get("height", 0.8),
        hatch=opts.get("hatch"),
        alpha=opts.get("alpha"),
        zorder=opts.get("zorder", 1),  # 棒は背面
    )


@register("area")
def area(
    ax: Axes,
    df: pd.DataFrame,
    *,
    x: str,
    y: str,
    label: str | None = None,
    color: str | None = None,
    **opts: Any,
) -> None:
    """塗り(面)グラフ。"""

    z = opts.get("zorder", 0.8)  # 面は背面（棒よりさらに下）
    ax.fill_between(df[x], df[y], color=color, alpha=opts.get("alpha", 0.35), label=label, zorder=z)
    ax.plot(df[x], df[y], color=color, linewidth=opts.get("linewidth"), zorder=z + 0.1)


@register("step")
def step(
    ax: Axes,
    df: pd.DataFrame,
    *,
    x: str,
    y: str,
    label: str | None = None,
    color: str | None = None,
    **opts: Any,
) -> None:
    """階段状の折れ線。"""

    ax.step(
        df[x],
        df[y],
        where=opts.get("where", "mid"),
        label=label,
        color=color,
        zorder=opts.get("zorder", 3),  # 線は前面
    )


@register("errorbar")
def errorbar(
    ax: Axes,
    df: pd.DataFrame,
    *,
    x: str,
    y: str,
    label: str | None = None,
    color: str | None = None,
    **opts: Any,
) -> None:
    """誤差棒付きの点/線。opts: error(=yerrの列名), fmt, capsize。"""

    yerr = df[opts["error"]] if opts.get("error") else None
    ax.errorbar(
        df[x],
        df[y],
        yerr=yerr,
        fmt=opts.get("fmt", "o"),
        capsize=opts.get("capsize", 3),
        color=color,
        label=label,
        elinewidth=opts.get("elinewidth"),
        zorder=opts.get("zorder", 4),  # 誤差棒付きの点は前面
    )


@register("box")
def box(
    ax: Axes,
    df: pd.DataFrame,
    *,
    x: str,
    y: str,
    label: str | None = None,
    color: str | None = None,
    **opts: Any,
) -> None:
    """箱ひげ図。x=群(横軸カテゴリ)ごとに y の分布を描く。"""

    groups = list(dict.fromkeys(df[x]))
    data = [df.loc[df[x] == g, y].to_numpy() for g in groups]
    bp = ax.boxplot(
        data,
        tick_labels=[str(g) for g in groups],
        patch_artist=bool(color),
        zorder=opts.get("zorder", 2),  # 棒より前・線より後ろ
    )
    if color:
        for patch in bp["boxes"]:
            patch.set_facecolor(color)


@register("pie")
def pie(
    ax: Axes,
    df: pd.DataFrame,
    *,
    x: str,
    y: str,
    label: str | None = None,
    color: str | None = None,
    **opts: Any,
) -> None:
    """円(ドーナツ)グラフ。x=カテゴリ、y=値。中央は既定で空ける(hole)。割合(%)は autopct。

    凡例は他チャート同様 `legend.type: box(既定)/direct` で選べる（楔にラベルを持たせておき、
    box は凡例矩形、direct は楔の脇に系列名を直接描く=後段 _place_labels が担当）。
    """

    hole = opts.get("hole", 0.5)  # 中央の空き半径(0=通常の円、0.5=ドーナツ)
    wedgeprops = {"width": 1 - hole} if hole else None
    pctdist = opts.get("pctdistance", (1 + hole) / 2 if hole else 0.7)
    wedges, *_ = ax.pie(
        df[y],
        autopct=opts.get("autopct", "%1.0f%%"),
        startangle=opts.get("startangle", 90),
        counterclock=opts.get("counterclock", False),
        colors=opts.get("colors"),
        pctdistance=pctdist,
        wedgeprops=wedgeprops,
    )
    for w, cat in zip(wedges, df[x]):
        w.set_label(str(cat))  # 凡例(box)用のラベル。direct 時は楔脇に描く
    ax.set_aspect("equal")  # 正円にする
    ax.set_axis_off()  # 軸目盛・枠を消す（タイトルは残る）


@register("heatmap")
def heatmap(
    ax: Axes,
    df: pd.DataFrame,
    *,
    x: str,
    y: str,
    label: str | None = None,
    color: str | None = None,
    **opts: Any,
) -> None:
    """ヒートマップ。x=列・y=行・value=セル値。long データを pivot して 2D 化する。"""

    value = opts.get("value") or opts.get("z")
    pivot = df.pivot(index=y, columns=x, values=value)
    im = ax.imshow(
        pivot.to_numpy(), aspect="auto", cmap=opts.get("cmap", "viridis"), origin="upper"
    )
    ax.set_xticks(range(len(pivot.columns)))
    ax.set_xticklabels([str(c) for c in pivot.columns])
    ax.set_yticks(range(len(pivot.index)))
    ax.set_yticklabels([str(i) for i in pivot.index])
    ax.figure.colorbar(im, ax=ax, label=opts.get("cbar_label", ""))
