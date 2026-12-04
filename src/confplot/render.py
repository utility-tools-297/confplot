"""設定(dict)から matplotlib 図を組み立てて画像に保存する。

対応：レイアウト（figure=ノード木 rows/cols/plot・size比）＋ layers（重ね）＋ y2（第二軸）
＋ モード/style ＋ 単位付き軸ラベル ＋ 凡例 ＋ 収めるエンジン(fit：折返し→警告付き縮小)。
高度な収め(領域内テキストの対描画物回避)・fixed/fillサイズ・コールバック層は今後。
"""

import math
from pathlib import Path
from typing import Any, cast

from matplotlib.patches import Wedge

from confplot import registry
from confplot.avoid import meaningful_boxes, place_inside_legends, place_texts
from confplot.config import validate
from confplot.data import get_data, resolve_sources
from confplot.fit import fit_figure
from confplot.style import build_rc

_RESERVED = {"type", "data", "x", "y", "label", "color", "axis"}


def _to_inches(value: Any, dpi: int) -> float:
    """`120mm`/`200pt`/`300px`/`5in`/`10cm`/数値(pt) を inch に変換。"""

    if isinstance(value, int | float):
        return float(value) / 72.0
    s = str(value).strip()
    conv: dict[str, float] = {"mm": 1 / 25.4, "cm": 1 / 2.54, "in": 1.0, "pt": 1 / 72.0}
    for suf, factor in conv.items():
        if s.endswith(suf):
            return float(s[: -len(suf)]) * factor
    if s.endswith("px"):
        return float(s[:-2]) / dpi
    return float(s) / 72.0


def _axis_label(cfg: Any, col: str | None, unit: str, long: str) -> str:
    label = cfg.get("label") if isinstance(cfg, dict) else None
    if label is None:
        label = long or col or ""  # 明示ラベル > long_name > 列名
    if unit:
        label = f"{label} [{unit}]"
    return label


def _apply_scale_lim(ax: Any, cfg: Any, which: str) -> None:
    if not isinstance(cfg, dict):
        return
    if cfg.get("scale"):
        (ax.set_xscale if which == "x" else ax.set_yscale)(cfg["scale"])
    if cfg.get("lim"):
        (ax.set_xlim if which == "x" else ax.set_ylim)(cfg["lim"])


def _render_plot(
    fig: Any,
    ax: Any,
    plot: dict[str, Any],
    sources: dict[str, Any],
    base_dir: Path,
    style: dict[str, Any],
) -> Any:
    """1つの plot を ax に描く。第二軸 ax2 を(あれば)返す。"""

    ax2: Any = None
    empty: tuple[str | None, str, str] = (None, "", "")
    caps: dict[str, tuple[str | None, str, str]] = {"x": empty, "y": empty, "y2": empty}

    for layer in plot.get("layers", []):
        df, units, longs = get_data(layer["data"], sources, base_dir)
        target = ax
        slot = "y"
        if layer.get("axis") == "y2":
            ax2 = ax2 or ax.twinx()
            target = ax2
            slot = "y2"
        opts = {k: v for k, v in layer.items() if k not in _RESERVED}
        registry.get(layer["type"])(
            target,
            df,
            x=layer.get("x"),
            y=layer.get("y"),
            label=layer.get("label"),
            color=layer.get("color"),
            **opts,
        )
        lx = layer.get("x")
        if caps["x"][0] is None and lx:
            caps["x"] = (lx, units.get(lx, ""), longs.get(lx, ""))
        ly = layer.get("y")
        if caps[slot][0] is None and ly:
            caps[slot] = (ly, units.get(ly, ""), longs.get(ly, ""))

    ax.set_xlabel(_axis_label(plot.get("x"), *caps["x"]))
    ax.set_ylabel(_axis_label(plot.get("y"), *caps["y"]))
    if ax2 is not None:
        ax2.set_ylabel(_axis_label(plot.get("y2"), *caps["y2"]))
    _apply_scale_lim(ax, plot.get("x"), "x")
    _apply_scale_lim(ax, plot.get("y"), "y")
    if plot.get("title"):
        ax.set_title(plot["title"])

    front = _order_twin_axes(ax, ax2)  # 棒/面を背面・線/点を前面に。凡例は前面軸へ
    _legend(front, ax, ax2, style, plot)
    if plot.get("annotations"):
        ax._confplot_texts = _make_annotations(ax, plot["annotations"])  # 後段で回避配置
    return ax2


def _fg_weight(ax: Any) -> float:
    """軸の前景度＝データ描画物の最大 zorder（線/点=大・棒=小）。二軸の重なり順に使う。"""

    zs = [a.get_zorder() for a in (*ax.lines, *ax.collections, *ax.patches)]
    for cont in ax.containers:
        zs += [p.get_zorder() for p in cont.patches]
    return max(zs) if zs else 0.0


def _order_twin_axes(ax: Any, ax2: Any) -> Any:
    """二軸(twinx)の重なり順を整える。棒/面のある軸を背面・線/点のある軸を前面にし、前面軸を返す。

    後から作った ax2 は既定で ax の上に描かれるため、そのままだと棒が線・凡例を隠す。前面にする軸の
    背景(patch)を透明化して背面軸を見せる。凡例はこの前面軸に置く（最前面に出すため）。
    """

    if ax2 is None:
        return ax
    front, back = (ax2, ax) if _fg_weight(ax2) > _fg_weight(ax) else (ax, ax2)
    front.set_zorder(back.get_zorder() + 1)
    front.patch.set_visible(False)
    return front


def _legend(host: Any, ax: Any, ax2: Any, style: dict[str, Any], plot: dict[str, Any]) -> None:
    handles, labels = ax.get_legend_handles_labels()
    if ax2 is not None:
        h2, l2 = ax2.get_legend_handles_labels()
        handles += h2
        labels += l2
    if not handles:
        return
    legcfg = {**(style.get("legend") or {}), **(plot.get("legend") or {})}
    if legcfg.get("show") is False:
        return
    pos = legcfg.get("position", "auto")
    # 凡例の描き方 type= box(既定＝凡例の矩形) / direct(枠なしで各系列を線の近くへ直接ラベル)
    if legcfg.get("type", "box") == "direct" or pos == "direct":
        ax._confplot_direct = True
        return
    if pos in ("outside_right", "outside"):
        # 軸の外(右上)に置く。constrained_layout が領域を確保する。
        host.figure.legend(handles, labels, loc="outside right upper")
        return
    if pos == "outside_bottom":
        host.figure.legend(handles, labels, loc="outside lower center", ncols=len(labels))
        return
    # 内側の凡例は前面軸(host)に作り、最前面(zorder大)に。棒/線に隠れないようにする。
    if pos == "auto":
        leg = host.legend(handles, labels, loc="upper right")
        leg._confplot_avoid = True  # 後段(place_inside_legends)で意味領域を避ける位置へ
    else:
        leg = host.legend(handles, labels, loc="best" if pos == "best" else pos)
    leg.get_frame().set_alpha(0.9)  # 下部の棒に重なっても読めるよう半不透明
    leg.set_zorder(1000)


def _make_annotations(ax: Any, specs: list[dict[str, Any]]) -> list[Any]:
    """`annotations:` の各指定から Annotation を作って返す（配置は後段で回避調整）。

    指定キー：text（本文）・xy（指す点[x,y]・データ座標）・arrow（矢印で紐付け）・color・size。
    """

    texts: list[Any] = []
    for a in specs:
        kw: dict[str, Any] = {}
        if a.get("color"):
            kw["color"] = a["color"]
        if a.get("size"):
            kw["fontsize"] = a["size"]
        xy = tuple(a["xy"])
        arrow = bool(a.get("arrow"))
        if arrow:  # テキストを離して矢印で指す（離した後も矢印が追従）
            kw["arrowprops"] = {"arrowstyle": "->", "color": a.get("color", "0.3")}
            t = ax.annotate(a["text"], xy=xy, xytext=xy, **kw)
        else:
            t = ax.annotate(a["text"], xy=xy, **kw)
        # 点とテキストの隙間(pt)。矢印付きは既定を大きめにして矢印を見せる。
        t._confplot_offset = float(a.get("offset", 27.0 if arrow else 6.0))
        t.set_zorder(20)  # 描画物の前面へ
        texts.append(t)
    return texts


def _make_direct_labels(ax: Any) -> list[Any]:
    """直接ラベル用の Text 群。折れ線＝末尾に系列名、円グラフ＝各楔の外周に系列名（同色）。"""

    texts: list[Any] = []
    for line in ax.lines:  # 折れ線：右端をアンカーに
        label = line.get_label()
        data = line.get_xydata()
        if not label or label.startswith("_") or len(data) == 0:
            continue
        x, y = data[-1]
        t = ax.annotate(label, xy=(x, y), color=line.get_color(), fontweight="bold")
        t._confplot_offset = 6.0
        texts.append(t)
    for w in ax.patches:  # 円グラフ：楔の中央角の外周を起点に、引き出し線で結んでラベル
        if not isinstance(w, Wedge):
            continue
        label = str(w.get_label())
        if not label or label.startswith("_"):
            continue
        ang = (w.theta1 + w.theta2) / 2  # 楔の中央角(度)
        mid = math.radians(ang)
        lx, ly = w.center[0] + w.r * math.cos(mid), w.center[1] + w.r * math.sin(mid)
        color = w.get_facecolor()
        # 引き出し線＝楔の角度方向に一度出して折れ曲がる(エルボー)。小さい楔でも対応が分かる。
        arrow = {
            "arrowstyle": "-",
            "color": color,
            "shrinkA": 0,
            "shrinkB": 4,
            "connectionstyle": f"angle,angleA=0,angleB={ang:.1f}",
        }
        t = ax.annotate(
            label, xy=(lx, ly), xytext=(lx, ly), color=color, fontweight="bold", arrowprops=arrow
        )
        t._confplot_offset = 26.0  # リングの外へやや長めに出す
        texts.append(t)
    return texts


def _place_labels(fig: Any, leaves: list[tuple[Any, Any]]) -> None:
    """注釈（annotations）と直接ラベル（legend.position: direct）を回避配置する。"""

    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    for ax, ax2 in leaves:
        texts = list(getattr(ax, "_confplot_texts", []))
        if getattr(ax, "_confplot_direct", False):
            texts += _make_direct_labels(ax)
            if ax2 is not None:
                texts += _make_direct_labels(ax2)
        if not texts:
            continue
        obstacles = meaningful_boxes(ax, renderer)
        if ax2 is not None:
            obstacles += meaningful_boxes(ax2, renderer)
        fig.canvas.draw()  # 追加したテキストのサイズ確定
        place_texts(ax, texts, obstacles, renderer)
    fig.canvas.draw()


def _ratios(children: list[dict[str, Any]]) -> list[float]:
    return [float(c.get("size", 1)) for c in children]


def _build_node(
    fig: Any,
    spec: Any,
    node: dict[str, Any],
    sources: dict[str, Any],
    base_dir: Path,
    style: dict[str, Any],
    leaves: list[tuple[Any, Any]],
) -> None:
    """ノード木を再帰的に構築する（葉=plot は ax を作って描画・収集）。"""

    if "plot" in node:
        ax = fig.add_subplot(spec)
        ax2 = _render_plot(fig, ax, node["plot"], sources, base_dir, style)
        leaves.append((ax, ax2))
        return

    if "rows" in node or "cols" in node:
        is_rows = "rows" in node
        children = cast("list[dict[str, Any]]", node.get("rows") or node.get("cols") or [])
        gap = node.get("gap")
        n = len(children)
        if is_rows:
            sub = spec.subgridspec(n, 1, height_ratios=_ratios(children), hspace=gap)
            cells = [sub[i, 0] for i in range(n)]
        else:
            sub = spec.subgridspec(1, n, width_ratios=_ratios(children), wspace=gap)
            cells = [sub[0, i] for i in range(n)]
        for cell, child in zip(cells, children):
            _build_node(fig, cell, child, sources, base_dir, style, leaves)
        return

    raise ValueError(f"figure ノードに plot / rows / cols がありません: {sorted(node)}")


def render(config: dict[str, Any], base_dir: Path, out_path: str) -> str:
    """設定 dict から図を作って `out_path` に保存し、パスを返す。"""

    registry._ensure_builtin_loaded()
    validate(config, base_dir)  # 描画前にスキーマ検証（誤りは ConfigError でまとめて報告）
    style = config.get("style", {}) or {}
    rc = build_rc(config.get("mode", "presentation"), style)
    sources = resolve_sources(config.get("data"), base_dir)

    out = config.get("output", {}) or {}
    dpi = int(out.get("dpi", 200))
    w = _to_inches(out.get("width", "160mm"), dpi)
    h = _to_inches(out.get("height", "100mm"), dpi)

    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    with plt.rc_context(rc):  # type: ignore[arg-type]
        fig = plt.figure(figsize=(w, h), dpi=dpi, layout="constrained")
        root = fig.add_gridspec(1, 1)[0, 0]
        leaves: list[tuple[Any, Any]] = []
        _build_node(fig, root, config["figure"], sources, base_dir, style, leaves)
        fit_figure(fig, leaves)  # 折返し→警告付き縮小で指定サイズに収める
        place_inside_legends(fig, leaves)  # 内側凡例を意味領域を避ける位置へ
        _place_labels(fig, leaves)  # 注釈・直接ラベルを描画物/他ラベルを避けて配置
        fig.savefig(out_path, dpi=dpi)
        plt.close(fig)
    return out_path
