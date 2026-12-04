"""領域内テキスト（凡例・値ラベル・注釈）を「意味のある領域」に重ねない位置へ置く（best-effort）。

方針：重なりを絶対ゼロにするのではなく、チャートの"意味のある部分"への重なりを避ける。
- 棒(縦)＝各棒の上端バンド（高さ比較に効く）。横棒＝各棒の右端。下部/根元は自由。
- 折れ線/散布＝線・点そのもの（どこも意味がある）。
凡例は軸矩形上に細かいグリッド候補を作り、意味領域との重なり面積が最小の位置へ置く。
値ラベル/注釈は各アンカー周りの候補から、意味領域＋他ラベル＋軸外への重なり最小の位置へ置く。
"""

import warnings
from typing import Any

import numpy as np
from matplotlib.collections import PathCollection
from matplotlib.container import BarContainer
from matplotlib.patches import Wedge
from matplotlib.text import Annotation
from matplotlib.transforms import Bbox

_OVERLAP_WARN_FRAC = 0.2  # 凡例面積のこれ以上を意味領域が覆うなら外部配置を促す
_GRID = 25  # 凡例候補グリッドの各軸分割数（25×25=625候補）
_BOX_CAP = 600  # 意味領域の箱数の上限（超えたら間引いて計算量を抑える）


def _overlap_area(a: Bbox, b: Bbox) -> float:
    """2つの矩形の重なり面積（display 座標）。"""

    dx = max(0.0, min(a.x1, b.x1) - max(a.x0, b.x0))
    dy = max(0.0, min(a.y1, b.y1) - max(a.y0, b.y0))
    return float(dx * dy)


def _sample(pts: Any, n: int = 300) -> Any:
    """点列が多すぎる場合に均等サンプリングして計算量を抑える。"""

    if len(pts) <= n:
        return pts
    idx = np.linspace(0, len(pts) - 1, n).astype(int)
    return pts[idx]


def meaningful_boxes(ax: Any, renderer: Any, *, include_bars: bool = True) -> list[Bbox]:
    """ax 上の描画物から「意味のある領域」を display 座標の矩形群として得る。

    include_bars=False のときは棒の上端バンドを含めない（値ラベルは棒の上に載るのが自然で、
    自分の棒を障害物にすると押し出されてしまうため）。
    """

    boxes: list[Bbox] = []

    if include_bars:
        for cont in ax.containers:  # 棒（縦/横）
            if not isinstance(cont, BarContainer):
                continue
            patches = cont.patches
            x0s = {round(p.get_x(), 3) for p in patches}
            y0s = {round(p.get_y(), 3) for p in patches}
            horizontal = len(x0s) <= 1 and len(y0s) > 1  # 左端を共有＝横棒
            for p in patches:
                bb = p.get_window_extent(renderer)
                if horizontal:
                    band = max(bb.width * 0.18, 6.0)
                    boxes.append(Bbox.from_extents(bb.x1 - band, bb.y0, bb.x1 + band, bb.y1))
                else:
                    band = max(bb.height * 0.18, 6.0)
                    boxes.append(Bbox.from_extents(bb.x0, bb.y1 - band, bb.x1, bb.y1 + band))

    for line in ax.lines:  # 折れ線/階段（線全体が意味あり）
        data = line.get_xydata()
        if len(data) == 0:
            continue
        pts = _sample(line.get_transform().transform(data))
        for px, py in pts:
            boxes.append(Bbox.from_extents(px - 3, py - 3, px + 3, py + 3))

    for col in ax.collections:  # 散布（各点が意味あり）
        if not isinstance(col, PathCollection):
            continue
        pts = _sample(col.get_offset_transform().transform(col.get_offsets()))
        for px, py in pts:
            boxes.append(Bbox.from_extents(px - 4, py - 4, px + 4, py + 4))

    for p in ax.patches:  # 円グラフの楔（円全体を避ける＝凡例は四隅の余白へ）
        if isinstance(p, Wedge):
            boxes.append(p.get_window_extent(renderer))

    return _sample(boxes, _BOX_CAP) if len(boxes) > _BOX_CAP else boxes


def _best_position(
    ax_bb: Bbox, lw: float, lh: float, boxes: list[Bbox]
) -> tuple[float, float, float]:
    """細かいグリッド候補の中から、意味領域との重なり面積が最小の左下座標を選ぶ。

    戻り値=(左下x, 左下y, 最小重なり面積)。同点は「空きが広い→上→右」を優先。
    """

    p = min(ax_bb.width, ax_bb.height) * 0.02
    x0, y0 = ax_bb.x0 + p, ax_bb.y0 + p
    xmax, ymax = max(x0, ax_bb.x1 - p - lw), max(y0, ax_bb.y1 - p - lh)
    xs = np.linspace(x0, xmax, _GRID) if xmax > x0 else np.array([x0])
    ys = np.linspace(y0, ymax, _GRID) if ymax > y0 else np.array([y0])
    gx, gy = np.meshgrid(xs, ys)
    bx, by = gx.ravel(), gy.ravel()  # 候補の左下

    if not boxes:  # 意味領域が無ければ右上（慣例）に置く
        i = int(np.lexsort((bx, by))[-1])
        return float(bx[i]), float(by[i]), 0.0

    m = np.array([[b.x0, b.y0, b.x1, b.y1] for b in boxes])  # (Nbox,4)
    dx = np.clip(np.minimum(bx[:, None] + lw, m[:, 2]) - np.maximum(bx[:, None], m[:, 0]), 0, None)
    dy = np.clip(np.minimum(by[:, None] + lh, m[:, 3]) - np.maximum(by[:, None], m[:, 1]), 0, None)
    overlap = (dx * dy).sum(axis=1)  # 候補ごとの重なり面積合計
    best = float(overlap.min())

    mcx, mcy = (m[:, 0] + m[:, 2]) / 2, (m[:, 1] + m[:, 3]) / 2  # 意味箱の中心
    ccx, ccy = bx + lw / 2, by + lh / 2  # 候補の中心
    clear = np.sqrt((ccx[:, None] - mcx) ** 2 + (ccy[:, None] - mcy) ** 2).min(axis=1)
    clear = np.where(overlap <= best + 1e-6, clear, -np.inf)  # 最小重なりの中だけで比較
    i = int(np.lexsort((bx, by, clear))[-1])  # 空き最大→上→右
    return float(bx[i]), float(by[i]), best


def place_inside_legends(fig: Any, leaves: list[tuple[Any, Any]]) -> None:
    """`position: auto` の内側凡例を、意味領域を避けるグリッド最適位置へ移す。"""

    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    for ax, ax2 in leaves:
        leg = ax.get_legend() or (ax2.get_legend() if ax2 is not None else None)
        if leg is None or not getattr(leg, "_confplot_avoid", False):
            continue
        boxes = meaningful_boxes(ax, renderer)
        if ax2 is not None:
            boxes += meaningful_boxes(ax2, renderer)
        leg_bb = leg.get_window_extent(renderer)
        ax_bb = ax.get_window_extent(renderer)
        bx, by, overlap = _best_position(ax_bb, leg_bb.width, leg_bb.height, boxes)
        fx, fy = ax.transAxes.inverted().transform((bx, by))
        leg.set_loc("lower left")
        leg.set_bbox_to_anchor((fx, fy), transform=ax.transAxes)
        area = leg_bb.width * leg_bb.height
        if area > 0 and overlap / area > _OVERLAP_WARN_FRAC:
            warnings.warn(
                "confplot: 凡例が意味のある領域を避けきれません。"
                "position: outside_right / outside_bottom を検討してください。",
                stacklevel=2,
            )
    fig.canvas.draw()


def _outside(rect: Bbox, ax_bb: Bbox) -> float:
    """rect のうち軸矩形の外にはみ出した面積。"""

    return rect.width * rect.height - _overlap_area(rect, ax_bb)


def _label_candidates(cx: float, cy: float, w: float, h: float, offset: float) -> list[Bbox]:
    """アンカー点(cx,cy)の周り8方向に、点との隙間 offset(pt) で置いたラベル矩形の候補。

    上方向・指定オフセットを先頭＝優先。ふさがっている場合に備え距離を数段用意する。
    """

    dirs = [(0, 1), (1, 1), (-1, 1), (1, 0), (-1, 0), (0, -1), (1, -1), (-1, -1)]
    out = []
    for scale in (1.0, 1.6, 0.55):
        gap = offset * scale
        for ox, oy in dirs:
            norm = (ox * ox + oy * oy) ** 0.5
            ux, uy = ox / norm, oy / norm
            reach = gap + (abs(ux) * w + abs(uy) * h) / 2  # 点から箱の中心までの距離
            ex, ey = cx + ux * reach, cy + uy * reach
            out.append(Bbox.from_bounds(ex - w / 2, ey - h / 2, w, h))
    return out


def place_texts(ax: Any, texts: list[Any], meaningful: list[Bbox], renderer: Any) -> None:
    """値ラベル/注釈(Text/Annotation)を、意味領域・他ラベル・軸外を避ける位置へ順に置く。"""

    if not texts:
        return
    ax_bb = ax.get_window_extent(renderer)
    placed: list[Bbox] = []
    for t in texts:
        # 注釈は指す点(xy)、それ以外はテキスト位置をアンカーに、その周りへ寄せる。
        anchor_data = t.xy if isinstance(t, Annotation) else t.get_position()
        anchor = ax.transData.transform(anchor_data)
        bb = t.get_window_extent(renderer)
        w, h = bb.width, bb.height
        offset = float(getattr(t, "_confplot_offset", 4.0))  # 点とテキストの隙間(pt)
        best_rect, best_score = None, float("inf")
        for idx, rect in enumerate(_label_candidates(anchor[0], anchor[1], w, h, offset)):
            score = (
                sum(_overlap_area(rect, m) for m in meaningful)
                + sum(_overlap_area(rect, p) for p in placed)
                + _outside(rect, ax_bb) * 3.0
                + idx * 0.01  # 同点は上方向・近距離を優先
            )
            if score < best_score:
                best_score, best_rect = score, rect
        assert best_rect is not None
        center = ax.transData.inverted().transform(
            ((best_rect.x0 + best_rect.x1) / 2, (best_rect.y0 + best_rect.y1) / 2)
        )
        t.set_position(center)
        t.set_ha("center")
        t.set_va("center")
        placed.append(best_rect)
