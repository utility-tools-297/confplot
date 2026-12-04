"""設定(dict)のスキーマ検証。描画前に誤りを分かりやすいメッセージでまとめて弾く。

`validate(config, base_dir)` は問題があれば `ConfigError` を送出（全件と場所を本文に）。
描画(render)の入口で呼ぶ。深い KeyError より前に、原因と直し方が分かる形で止める。
"""

import difflib
import re
from pathlib import Path
from typing import Any

from confplot import registry

_TOP_KEYS = {"output", "mode", "style", "data", "figure"}
_MODES = {"presentation", "academic"}
_LEGEND_POS = {
    "auto",
    "best",
    "outside",
    "outside_right",
    "outside_bottom",
    "direct",
    "upper right",
    "upper left",
    "lower right",
    "lower left",
    "center",
    "center left",
    "center right",
    "upper center",
    "lower center",
}
_LEGEND_TYPE = {"box", "direct"}
_CHART_REQUIRED: dict[str, tuple[str, ...]] = {"heatmap": ("value",)}  # x/y に加えて必要なキー
_DIM_RE = re.compile(r"^\s*-?\d+(\.\d+)?\s*(mm|cm|in|pt|px)?\s*$")


class ConfigError(Exception):
    """設定の不備（複数の問題をまとめて報告する）。"""


def _closest(word: Any, candidates: set[str]) -> str | None:
    m = difflib.get_close_matches(str(word), sorted(candidates), n=1, cutoff=0.6)
    return m[0] if m else None


def _check_legend(leg: Any, path: str, errors: list[str]) -> None:
    if leg is None:
        return
    if not isinstance(leg, dict):
        errors.append(f"{path}: 辞書が必要")
        return
    pos = leg.get("position")
    if pos is not None and pos not in _LEGEND_POS:
        errors.append(
            f"{path}.position: '{pos}' は不正。{sorted(_LEGEND_POS)} か matplotlib の loc"
        )
    typ = leg.get("type")
    if typ is not None and typ not in _LEGEND_TYPE:
        errors.append(f"{path}.type: '{typ}' は不正。{sorted(_LEGEND_TYPE)} のいずれか")


def _check_data_ref(
    ref: Any, names: set[str], base_dir: Path, path: str, errors: list[str]
) -> None:
    if ref is None:
        errors.append(f"{path}: データ参照がありません（必須。data: の名前かファイルパス）")
        return
    if isinstance(ref, str) and ref not in names and not (base_dir / ref).exists():
        hint = f"定義済み: {sorted(names)}" if names else "data: で定義するかファイルパスを指定"
        errors.append(f"{path}: '{ref}' は未定義のデータ参照/存在しないパス。{hint}")


def _check_plot(plot: Any, path: str, names: set[str], base_dir: Path, errors: list[str]) -> None:
    if not isinstance(plot, dict):
        errors.append(f"{path}: plot は辞書が必要")
        return
    layers = plot.get("layers")
    if not isinstance(layers, list) or not layers:
        errors.append(f"{path}.layers: 非空のリストが必要")
    else:
        avail = set(registry.available())
        for i, layer in enumerate(layers):
            lp = f"{path}.layers[{i}]"
            if not isinstance(layer, dict):
                errors.append(f"{lp}: レイヤーは辞書が必要")
                continue
            t = layer.get("type")
            if not t:
                errors.append(f"{lp}.type: チャート種別がありません（必須）")
            elif t not in avail:
                sug = _closest(t, avail)
                hint = f"（'{sug}' の誤り?）" if sug else ""
                errors.append(f"{lp}.type: 未知のチャート '{t}'{hint}。利用可能: {sorted(avail)}")
            _check_data_ref(layer.get("data"), names, base_dir, f"{lp}.data", errors)
            for enc in ("x", "y"):
                if layer.get(enc) is None:
                    errors.append(f"{lp}.{enc}: エンコーディングがありません（必須）")
            if isinstance(t, str):
                for req in _CHART_REQUIRED.get(t, ()):
                    if layer.get(req) is None:
                        errors.append(f"{lp}.{req}: チャート '{t}' には必須")
    _check_legend(plot.get("legend"), f"{path}.legend", errors)
    anns = plot.get("annotations")
    if anns is not None and not isinstance(anns, list):
        errors.append(f"{path}.annotations: リストが必要")
    elif isinstance(anns, list):
        for i, a in enumerate(anns):
            if not isinstance(a, dict) or "text" not in a or "xy" not in a:
                errors.append(f"{path}.annotations[{i}]: text と xy が必要")


def _check_node(node: Any, path: str, names: set[str], base_dir: Path, errors: list[str]) -> None:
    if not isinstance(node, dict):
        errors.append(f"{path}: ノードは辞書（plot / rows / cols のいずれかを持つ）")
        return
    kinds = [k for k in ("plot", "rows", "cols") if k in node]
    if not kinds:
        errors.append(f"{path}: plot / rows / cols のいずれかが必要")
        return
    if len(kinds) > 1:
        errors.append(f"{path}: plot / rows / cols は同時に1つだけ（今: {kinds}）")
    if "plot" in node:
        _check_plot(node["plot"], f"{path}.plot", names, base_dir, errors)
    for kind in ("rows", "cols"):
        if kind not in node:
            continue
        children = node[kind]
        if not isinstance(children, list) or not children:
            errors.append(f"{path}.{kind}: 非空のリストが必要")
        else:
            for i, ch in enumerate(children):
                _check_node(ch, f"{path}.{kind}[{i}]", names, base_dir, errors)


def validate(config: Any, base_dir: Path) -> None:
    """設定を検証し、問題があれば全件を ConfigError で送出する。"""

    errors: list[str] = []
    if not isinstance(config, dict):
        raise ConfigError("設定のトップレベルは辞書(マッピング)である必要があります")

    for k in config:
        if k not in _TOP_KEYS:
            sug = _closest(k, _TOP_KEYS)
            hint = f"（'{sug}' の誤り?）" if sug else ""
            errors.append(f"未知のトップレベルキー '{k}'{hint}。使えるキー: {sorted(_TOP_KEYS)}")

    mode = config.get("mode")
    if mode is not None and mode not in _MODES:
        errors.append(f"mode: '{mode}' は不正。{sorted(_MODES)} のいずれか")

    out = config.get("output")
    if out is not None and not isinstance(out, dict):
        errors.append("output: 辞書が必要（width/height/dpi）")
    elif isinstance(out, dict):
        for dk in ("width", "height"):
            v = out.get(dk)
            if v is not None and not (isinstance(v, int | float) or _DIM_RE.match(str(v))):
                errors.append(
                    f"output.{dk}: '{v}' を寸法として解釈できません（例 120mm/200pt/5in）"
                )
        if "dpi" in out and not isinstance(out["dpi"], int | float):
            errors.append(f"output.dpi: 数値が必要（今: {out['dpi']!r}）")

    data = config.get("data")
    names: set[str] = set()
    if data is not None and not isinstance(data, dict):
        errors.append("data: {名前: {parquet: パス}} の辞書が必要")
    elif isinstance(data, dict):
        names = set(data)
        for name, src in data.items():
            if not isinstance(src, dict) or not (
                src.get("parquet") or src.get("csv") or src.get("path")
            ):
                errors.append(
                    f"data.{name}: parquet/csv/path のいずれかが必要（例 parquet: foo.parquet）"
                )

    style = config.get("style")
    if isinstance(style, dict):
        _check_legend(style.get("legend"), "style.legend", errors)

    if "figure" not in config:
        errors.append("figure がありません（必須。描く図の本体）")
    else:
        _check_node(config["figure"], "figure", names, base_dir, errors)

    if errors:
        raise ConfigError("設定に問題があります:\n" + "\n".join("  - " + e for e in errors))
