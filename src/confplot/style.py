"""体裁モード(academic / presentation)の matplotlib rcParams プリセットと、上書きの適用。

モード既定 ＜ 設定の style 上書き のカスケードで最終 rcParams を作る。個別チャート単位の上書きは
将来対応（現状は図全体のモード＋style）。
"""

from typing import Any

from cycler import cycler

_BASE: dict[str, Any] = {
    "axes.unicode_minus": False,
    "figure.autolayout": False,
}

PRESETS: dict[str, dict[str, Any]] = {
    "presentation": {
        # フォント方針(プレゼン向け)：1st=Noto Sans JP(和欧とも)、2nd=Meiryo(和欧とも)。
        # matplotlibは欧文/和文を別フォントに分けられない(Arial優先だと和文が豆腐になる)ので、
        # 実効プライマリは必ず和文対応フォントにする。欧文Arial・和文Meiryoの分離はスライス側で。
        "font.family": "sans-serif",
        "font.sans-serif": ["Noto Sans JP", "Meiryo"],
        "font.size": 13,
        "axes.titlesize": 16,
        "axes.titleweight": "bold",
        "axes.labelsize": 13,
        "xtick.labelsize": 11,
        "ytick.labelsize": 11,
        "legend.fontsize": 11,
        "axes.grid": False,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "lines.linewidth": 2.4,
    },
    "academic": {
        # フォント方針(論文向け)：1st=Noto Serif JP(和欧とも)、2nd=游明朝(和欧とも)。
        # matplotlibは欧文/和文を分けられないため実効プライマリは和文対応フォント。
        # 欧文Times・和文游明朝の分離はスライス側で（matplotlibでは游明朝が欧文も担当）。
        "font.family": "serif",
        "font.serif": ["Noto Serif JP", "Yu Mincho"],
        "font.size": 10,
        "axes.titlesize": 11,
        "axes.titleweight": "normal",
        "axes.labelsize": 10,
        "xtick.labelsize": 9,
        "ytick.labelsize": 9,
        "legend.fontsize": 9,
        "axes.grid": True,
        "axes.axisbelow": True,  # グリッドをデータの背面へ
        "grid.alpha": 0.35,
        "grid.linewidth": 0.5,
        "grid.linestyle": "--",
        "lines.linewidth": 1.3,
        "lines.markersize": 4,
        "axes.spines.top": True,  # 四辺の枠を残す(論文向け)
        "axes.spines.right": True,
        "axes.edgecolor": "black",
        "axes.linewidth": 0.8,
        # 目盛は内向き・四辺・補助目盛あり(論文体裁)。目盛の太さ/長さも整える。
        "xtick.direction": "in",
        "ytick.direction": "in",
        "xtick.top": True,
        "ytick.right": True,
        "xtick.minor.visible": True,
        "ytick.minor.visible": True,
        "xtick.major.width": 0.8,
        "ytick.major.width": 0.8,
        "xtick.minor.width": 0.6,
        "ytick.minor.width": 0.6,
        "xtick.major.size": 4.0,
        "ytick.major.size": 4.0,
        "xtick.minor.size": 2.5,
        "ytick.minor.size": 2.5,
        "legend.frameon": True,
        "legend.edgecolor": "0.3",
        "legend.framealpha": 0.9,
        "legend.fancybox": False,  # 角丸にしない(論文向けは直角枠)
        "errorbar.capsize": 3,
        "figure.facecolor": "white",
        "savefig.facecolor": "white",
        # 落ち着いた(muted)配色。白黒が要るときは style.color: mono を指定。
        "axes.prop_cycle": cycler(color=["#4c72b0", "#c44e52", "#55a868", "#8172b3"]),
    },
}

# style.font のキー → rcParams キー
_FONT_MAP: dict[str, str | tuple[str, ...]] = {
    "base_size": "font.size",
    "title_size": "axes.titlesize",
    "label_size": "axes.labelsize",
    "tick_size": ("xtick.labelsize", "ytick.labelsize"),
    "legend_size": "legend.fontsize",
}


def _usable_fonts(names: list[str]) -> list[str]:
    """フォント候補から、matplotlib で通常ウェイトが使えないものを外す。

    Noto の可変フォント(VF)単体はこの環境の matplotlib だと weight 100/200 にしか解決できず極細に
    なるため、そういう「登録済みだが通常ウェイト(>=300)を持たない」フォントを候補から落とす。
    未導入の名前は残す（matplotlib が自動でスキップし次候補へ進むだけで害がない）。
    """

    from matplotlib import font_manager as fm

    installed: dict[str, set[Any]] = {}
    for f in fm.fontManager.ttflist:
        installed.setdefault(f.name, set()).add(f.weight)

    def _ok(w: Any) -> bool:
        try:
            return int(w) >= 300  # Regular(400)前後以上があれば実用
        except (TypeError, ValueError):
            return True  # 'normal'/'bold' 等の名前指定は実用扱い

    out = [n for n in names if (n not in installed) or any(_ok(w) for w in installed[n])]
    return out or names  # 全滅時は元のまま（DejaVu が最終フォールバック）


def build_rc(mode: str, style: dict[str, Any] | None) -> dict[str, Any]:
    """モード既定＋style上書きから最終 rcParams を作る。"""

    rc = dict(_BASE)
    rc.update(PRESETS.get(mode, PRESETS["presentation"]))
    for key in ("font.sans-serif", "font.serif"):  # 使えないウェイトのフォントを外す
        if key in rc:
            rc[key] = _usable_fonts(rc[key])
    style = style or {}

    font = style.get("font", {}) or {}
    for key, rckey in _FONT_MAP.items():
        val = font.get(key)
        if val is None or val == "auto":
            continue
        for rk in rckey if isinstance(rckey, tuple) else (rckey,):
            rc[rk] = val
    if font.get("family"):
        rc["font.family"] = font["family"]

    if "grid" in style:
        rc["axes.grid"] = bool(style["grid"])
    if style.get("color") == "mono":
        rc["axes.prop_cycle"] = cycler(color=["0.15", "0.45", "0.65", "0.8"])

    return rc
