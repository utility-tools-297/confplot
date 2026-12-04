"""チャートのプラグインレジストリ。

各チャートは `draw(ax, df, *, x, y, label, color, **opts)` を実装し `@register(名)` で登録する。
オーバーレイ(重ね)は同じ ax に複数プラグインを呼ぶだけ。新チャートは1ファイル足して登録するだけ。
"""

from collections.abc import Callable

# チャート描画関数の型（ax に描くだけ・戻り値なし）
ChartFn = Callable[..., None]

_REGISTRY: dict[str, ChartFn] = {}


def register(name: str) -> Callable[[ChartFn], ChartFn]:
    """チャート描画関数を type 名で登録するデコレータ。"""

    def deco(fn: ChartFn) -> ChartFn:
        _REGISTRY[name] = fn
        return fn

    return deco


def get(name: str) -> ChartFn:
    """type 名から描画関数を取得する。"""

    if name not in _REGISTRY:
        raise KeyError(f"未登録のチャート種別です: {name!r}（登録済: {sorted(_REGISTRY)}）")
    return _REGISTRY[name]


def available() -> list[str]:
    """登録済みチャート種別の一覧。"""

    return sorted(_REGISTRY)


def _ensure_builtin_loaded() -> None:
    """組み込みチャートを import して登録させる(副作用)。"""

    from confplot import charts  # noqa: F401
