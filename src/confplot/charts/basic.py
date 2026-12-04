"""基本チャート（line / bar / scatter）。各々 ax に描くだけの薄いプラグイン。"""

from typing import Any

import pandas as pd
from matplotlib.axes import Axes

from confplot.registry import register


@register("line")
def line(
    ax: Axes,
    df: pd.DataFrame,
    *,
    x: str,
    y: str,
    label: str | None = None,
    color: str | None = None,
    **opts: Any,
) -> None:
    """折れ線。opts: marker, linestyle, linewidth。"""

    ax.plot(
        df[x],
        df[y],
        label=label,
        color=color,
        marker=opts.get("marker"),
        linestyle=opts.get("linestyle", "-"),
        linewidth=opts.get("linewidth"),
        zorder=opts.get("zorder", 3),  # 線は前面（棒より上）
    )


@register("bar")
def bar(
    ax: Axes,
    df: pd.DataFrame,
    *,
    x: str,
    y: str,
    label: str | None = None,
    color: str | None = None,
    **opts: Any,
) -> None:
    """棒グラフ。opts: width, hatch, alpha。"""

    ax.bar(
        df[x].astype(str) if opts.get("categorical") else df[x],
        df[y],
        label=label,
        color=color,
        width=opts.get("width", 0.8),
        hatch=opts.get("hatch"),
        alpha=opts.get("alpha"),
        zorder=opts.get("zorder", 1),  # 棒は背面（線・点・凡例より下）
    )


@register("scatter")
def scatter(
    ax: Axes,
    df: pd.DataFrame,
    *,
    x: str,
    y: str,
    label: str | None = None,
    color: str | None = None,
    **opts: Any,
) -> None:
    """散布図。opts: size(s), marker, alpha。"""

    ax.scatter(
        df[x],
        df[y],
        label=label,
        color=color,
        s=opts.get("size"),
        marker=opts.get("marker", "o"),
        alpha=opts.get("alpha"),
        zorder=opts.get("zorder", 3.5),  # 点は前面
    )
