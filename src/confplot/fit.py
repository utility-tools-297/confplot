"""指定サイズに文字を収める仕上げ（実測 → 折返し → 警告付きフォント縮小）。

素の matplotlib は長いタイトル/軸ラベルを折り返さずはみ出す。ここでは各テキストを「割り当て幅」
（タイトル/横軸ラベル=軸の幅、縦軸ラベル=軸の高さ）に合わせて折り返す。日本語は budoux で自然に、
英数は単語境界で。折り返しても1行が収まらなければ**警告を出しつつフォントを縮小**する。折返し後の
多行ぶんの余白は constrained_layout が確保する。

方針：文字サイズは指定を尊重（最大化しない）。「指定で収まるか検査し、ダメなら折返し→縮小」。
"""

import warnings
from typing import Any

import budoux

_JP = budoux.load_default_japanese_parser()
_MIN_FONT_PT = 5.0


def _has_cjk(s: str) -> bool:
    return any(("　" <= c <= "ヿ") or ("一" <= c <= "鿿") or ("＀" <= c <= "￯") for c in s)


def _is_text(s: str) -> bool:
    """文字(英字/仮名/漢字 等)を含む=文章ラベル。数値/記号のみは False(=数値目盛)。"""

    return any(c.isalpha() for c in s)


def _tokens(s: str) -> list[str]:
    """折返しの分割単位。日本語=budouxの分かち書き、英数=単語(末尾スペース保持)。"""

    if _has_cjk(s):
        return list(_JP.parse(s))
    parts = s.split(" ")
    return [p + (" " if i < len(parts) - 1 else "") for i, p in enumerate(parts)]


def _width_pt(renderer: Any, s: str, prop: Any, dpi: float) -> float:
    w, _h, _d = renderer.get_text_width_height_descent(s, prop, False)
    return float(w) / dpi * 72.0


def _wrap(s: str, max_pt: float, prop: Any, renderer: Any, dpi: float) -> tuple[str, bool]:
    """max_pt に収まるよう改行を入れる。戻り値=(折返し後, 1行でも溢れたか)。"""

    if not s or _width_pt(renderer, s, prop, dpi) <= max_pt:
        return s, False

    lines: list[str] = []
    cur = ""
    for tok in _tokens(s):
        trial = cur + tok
        if cur and _width_pt(renderer, trial, prop, dpi) > max_pt:
            lines.append(cur)
            cur = tok
        else:
            cur = trial
    if cur:
        lines.append(cur)

    overflow = any(_width_pt(renderer, ln, prop, dpi) > max_pt for ln in lines)
    return "\n".join(lines), overflow


def _fit_artist(artist: Any, max_pt: float, renderer: Any, dpi: float) -> None:
    """1つのテキスト(タイトル/軸ラベル)を割り当て幅に収める。"""

    text = artist.get_text()
    if not text or max_pt <= 0:
        return

    warned = False
    while True:
        prop = artist.get_fontproperties()
        wrapped, overflow = _wrap(text, max_pt, prop, renderer, dpi)
        if not overflow or prop.get_size() <= _MIN_FONT_PT:
            artist.set_text(wrapped)
            return
        if not warned:
            warnings.warn(f"confplot: 文字が幅に収まらずフォント縮小: {text[:24]!r}", stacklevel=2)
            warned = True
        artist.set_fontsize(prop.get_size() * 0.9)


def _fit_xticklabels(ax: Any, w_pt: float, renderer: Any, dpi: float) -> None:
    """x軸の"文章"目盛ラベル(棒のカテゴリ等)を、目盛1つ分の幅に折り返す。

    数値目盛は触らない(再描画で再生成され折返しが消えるため・そもそも短い)。文章ラベルは
    位置を固定して折り返し版に差し替えるので、再描画でも保持される。
    """

    labels = ax.get_xticklabels()
    texts = [t.get_text() for t in labels]
    if not texts or not any(_is_text(t) for t in texts):
        return

    avail = (w_pt / len(texts)) * 0.95  # 目盛1つ分の幅(隣と重ならないよう少し余裕)
    prop = labels[0].get_fontproperties()
    wrapped = [_wrap(t, avail, prop, renderer, dpi)[0] if _is_text(t) else t for t in texts]

    ax.set_xticks(ax.get_xticks())  # 位置を固定(FixedLocator化)してから
    ax.set_xticklabels(wrapped)  # 折返し版に差し替え(再描画でも保持)


def _fit_yticklabels(ax: Any, w_pt: float, renderer: Any, dpi: float) -> None:
    """y軸の"文章"目盛ラベル(横棒のカテゴリ等)を折り返す。

    横方向は目盛間隔で決まらないため、軸幅の一定割合を最大幅として折り返す（左余白は
    constrained_layout が多行ぶん確保する）。数値目盛は触らない。
    """

    labels = ax.get_yticklabels()
    texts = [t.get_text() for t in labels]
    if not texts or not any(_is_text(t) for t in texts):
        return

    avail = w_pt * 0.30  # y軸ラベルに割く最大横幅(軸幅の3割)
    prop = labels[0].get_fontproperties()
    wrapped = [_wrap(t, avail, prop, renderer, dpi)[0] if _is_text(t) else t for t in texts]

    ax.set_yticks(ax.get_yticks())
    ax.set_yticklabels(wrapped)


def fit_figure(fig: Any, leaves: list[tuple[Any, Any]]) -> None:
    """各 plot のタイトル・軸ラベルを、軸の実サイズに合わせて折返し/縮小する。

    Args:
        fig: 対象の Figure（constrained_layout 済みで一度 draw されていること）。
        leaves: (ax, ax2) のリスト。ax2 は第二軸(無ければ None)。
    """

    fig.canvas.draw()  # constrained_layout で軸位置を確定
    renderer = fig.canvas.get_renderer()
    dpi = fig.dpi

    for ax, ax2 in leaves:
        bbox = ax.get_window_extent(renderer)
        w_pt = bbox.width / dpi * 72.0
        h_pt = bbox.height / dpi * 72.0
        _fit_artist(ax.title, w_pt, renderer, dpi)
        _fit_artist(ax.xaxis.label, w_pt, renderer, dpi)
        _fit_artist(ax.yaxis.label, h_pt, renderer, dpi)
        _fit_xticklabels(ax, w_pt, renderer, dpi)
        _fit_yticklabels(ax, w_pt, renderer, dpi)
        if ax2 is not None:
            _fit_artist(ax2.yaxis.label, h_pt, renderer, dpi)

    fig.canvas.draw()  # 折返し後の多行ぶんを constrained_layout が再確保
