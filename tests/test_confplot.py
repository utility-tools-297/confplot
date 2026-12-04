"""confplot の基本動作テスト（単位読取・寸法変換・描画パイプライン）。"""

from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from confplot.data import load_parquet
from confplot.fit import _has_cjk, _tokens
from confplot.render import _to_inches, render


def _make_parquet(path: Path) -> None:
    t = pa.table({"x": [1, 2, 3], "y": [1.0, 4.0, 9.0]})
    fields = [
        t.schema.field("x"),
        t.schema.field("y").with_metadata({b"unit": b"m", b"long_name": b"length"}),
    ]
    pq.write_table(t.cast(pa.schema(fields)), str(path))


def test_to_inches() -> None:
    assert abs(_to_inches("25.4mm", 100) - 1.0) < 1e-9
    assert abs(_to_inches("72pt", 100) - 1.0) < 1e-9
    assert abs(_to_inches("100px", 100) - 1.0) < 1e-9
    assert abs(_to_inches("2in", 100) - 2.0) < 1e-9


def test_load_parquet_reads_units(tmp_path: Path) -> None:
    p = tmp_path / "d.parquet"
    _make_parquet(p)
    df, units, longs = load_parquet(p)
    assert list(df.columns) == ["x", "y"]
    assert units["y"] == "m"
    assert longs["y"] == "length"


def test_render_creates_png(tmp_path: Path) -> None:
    _make_parquet(tmp_path / "d.parquet")
    config = {
        "output": {"width": "80mm", "height": "60mm", "dpi": 100},
        "mode": "academic",
        "data": {"d": {"parquet": "d.parquet"}},
        "figure": {
            "plot": {
                "title": "t",
                "layers": [{"type": "line", "data": "d", "x": "x", "y": "y", "label": "L"}],
            }
        },
    }
    out = tmp_path / "out.png"
    render(config, tmp_path, str(out))
    assert out.exists() and out.stat().st_size > 0


def test_render_cols_layout(tmp_path: Path) -> None:
    _make_parquet(tmp_path / "d.parquet")
    layer = {"type": "line", "data": "d", "x": "x", "y": "y"}
    config = {
        "output": {"width": "120mm", "height": "60mm", "dpi": 100},
        "data": {"d": {"parquet": "d.parquet"}},
        "figure": {
            "cols": [
                {"size": 1, "plot": {"title": "A", "layers": [layer]}},
                {"size": 2, "plot": {"title": "B", "layers": [layer]}},
            ]
        },
    }
    out = tmp_path / "cols.png"
    render(config, tmp_path, str(out))
    assert out.exists() and out.stat().st_size > 0


def test_render_text_category_bar(tmp_path: Path) -> None:
    # 長文カテゴリの棒グラフ（x=文字列）が目盛折返しを通って描ける。
    cats = ["とても満足している回答者", "やや不満", "非常に不満で改善希望"]
    pq.write_table(pa.table({"c": cats, "v": [3, 2, 1]}), str(tmp_path / "s.parquet"))
    layer = {"type": "bar", "data": "s", "x": "c", "y": "v"}
    config = {
        "output": {"width": "100mm", "height": "70mm", "dpi": 100},
        "data": {"s": {"parquet": "s.parquet"}},
        "figure": {"plot": {"title": "t", "layers": [layer]}},
    }
    out = tmp_path / "bar.png"
    render(config, tmp_path, str(out))
    assert out.exists() and out.stat().st_size > 0


def _render_layer(tmp_path: Path, table: pa.Table, layer: dict[str, object]) -> Path:
    pq.write_table(table, str(tmp_path / "d.parquet"))
    config = {
        "output": {"width": "100mm", "height": "70mm", "dpi": 100},
        "data": {"d": {"parquet": "d.parquet"}},
        "figure": {"plot": {"title": "t", "layers": [{**layer, "data": "d"}]}},
    }
    out = tmp_path / "o.png"
    render(config, tmp_path, str(out))
    return out


def test_render_barh_wraps_yticks(tmp_path: Path) -> None:
    # 横棒: y=長文カテゴリ が y軸目盛折返しを通って描ける。
    t = pa.table({"c": ["とても満足している回答者", "不満"], "v": [5, 2]})
    out = _render_layer(tmp_path, t, {"type": "barh", "x": "v", "y": "c"})
    assert out.exists() and out.stat().st_size > 0


def test_render_box(tmp_path: Path) -> None:
    t = pa.table({"g": ["A", "A", "A", "B", "B", "B"], "v": [1.0, 2.0, 3.0, 2.0, 4.0, 6.0]})
    out = _render_layer(tmp_path, t, {"type": "box", "x": "g", "y": "v"})
    assert out.exists() and out.stat().st_size > 0


def test_render_heatmap(tmp_path: Path) -> None:
    t = pa.table(
        {"col": ["A", "B", "A", "B"], "row": ["P", "P", "Q", "Q"], "z": [1.0, 2.0, 3.0, 4.0]}
    )
    layer = {"type": "heatmap", "x": "col", "y": "row", "value": "z"}
    out = _render_layer(tmp_path, t, layer)
    assert out.exists() and out.stat().st_size > 0


def test_render_pie(tmp_path: Path) -> None:
    t = pa.table({"c": ["A", "B", "C"], "v": [50.0, 30.0, 20.0]})
    out = _render_layer(tmp_path, t, {"type": "pie", "x": "c", "y": "v"})
    assert out.exists() and out.stat().st_size > 0


def test_best_position_avoids_meaningful() -> None:
    # 意味領域が右上のみ → 細かいグリッドから重なり0の位置を選ぶ。
    from matplotlib.transforms import Bbox

    from confplot.avoid import _best_position, _overlap_area

    ax_bb = Bbox.from_bounds(0, 0, 100, 100)
    meaningful = [Bbox.from_bounds(50, 50, 50, 50)]  # 右上4分の1
    bx, by, overlap = _best_position(ax_bb, 30, 20, meaningful)
    assert overlap == 0.0
    assert _overlap_area(Bbox.from_bounds(bx, by, 30, 20), meaningful[0]) == 0.0


def test_render_annotations(tmp_path: Path) -> None:
    # 注釈（矢印あり/なし）付きで描ける。
    pq.write_table(
        pa.table({"x": [0.0, 1.0, 2.0], "y": [1.0, 3.0, 2.0]}), str(tmp_path / "d.parquet")
    )
    config = {
        "output": {"width": "100mm", "height": "70mm", "dpi": 100},
        "data": {"d": {"parquet": "d.parquet"}},
        "figure": {
            "plot": {
                "annotations": [{"text": "ピーク", "xy": [1, 3], "arrow": True}],
                "layers": [{"type": "line", "data": "d", "x": "x", "y": "y"}],
            }
        },
    }
    out = tmp_path / "ann.png"
    render(config, tmp_path, str(out))
    assert out.exists() and out.stat().st_size > 0


def test_render_direct_labels(tmp_path: Path) -> None:
    # legend.position: direct（凡例を直接ラベル）で描ける。
    t = pa.table({"x": [0.0, 1.0, 2.0], "a": [1.0, 2.0, 3.0], "b": [3.0, 2.0, 1.0]})
    pq.write_table(t, str(tmp_path / "d.parquet"))
    config = {
        "output": {"width": "110mm", "height": "80mm", "dpi": 100},
        "style": {"legend": {"position": "direct"}},
        "data": {"d": {"parquet": "d.parquet"}},
        "figure": {
            "plot": {
                "layers": [
                    {"type": "line", "data": "d", "x": "x", "y": "a", "label": "A"},
                    {"type": "line", "data": "d", "x": "x", "y": "b", "label": "B"},
                ]
            }
        },
    }
    out = tmp_path / "dl.png"
    render(config, tmp_path, str(out))
    assert out.exists() and out.stat().st_size > 0


def test_render_legend_auto(tmp_path: Path) -> None:
    # position 既定(auto)の内側凡例が配置されて描ける。
    t = pa.table({"x": [0.0, 1.0, 2.0], "a": [1.0, 2.0, 3.0], "b": [3.0, 2.0, 1.0]})
    pq.write_table(t, str(tmp_path / "d.parquet"))
    config = {
        "output": {"width": "110mm", "height": "80mm", "dpi": 100},
        "data": {"d": {"parquet": "d.parquet"}},
        "figure": {
            "plot": {
                "layers": [
                    {"type": "line", "data": "d", "x": "x", "y": "a", "label": "A"},
                    {"type": "line", "data": "d", "x": "x", "y": "b", "label": "B"},
                ]
            }
        },
    }
    out = tmp_path / "leg.png"
    render(config, tmp_path, str(out))
    assert out.exists() and out.stat().st_size > 0


def _valid_config() -> dict[str, object]:
    layer = {"type": "line", "data": "d", "x": "x", "y": "y"}
    return {
        "output": {"width": "80mm", "height": "60mm"},
        "data": {"d": {"parquet": "d.parquet"}},
        "figure": {"plot": {"layers": [layer]}},
    }


def test_validate_ok(tmp_path: Path) -> None:
    from confplot.config import validate

    validate(_valid_config(), tmp_path)  # 例外が出なければOK


def test_validate_unknown_chart(tmp_path: Path) -> None:
    from confplot.config import ConfigError, validate

    cfg = _valid_config()
    cfg["figure"]["plot"]["layers"][0]["type"] = "bart"  # 誤り（bar のつもり）
    with pytest.raises(ConfigError) as ei:
        validate(cfg, tmp_path)
    assert "bart" in str(ei.value) and "bar" in str(ei.value)  # 候補提示


def test_validate_missing_figure(tmp_path: Path) -> None:
    from confplot.config import ConfigError, validate

    with pytest.raises(ConfigError, match="figure"):
        validate({"data": {"d": {"parquet": "d.parquet"}}}, tmp_path)


def test_validate_bad_data_ref(tmp_path: Path) -> None:
    from confplot.config import ConfigError, validate

    cfg = _valid_config()
    cfg["figure"]["plot"]["layers"][0]["data"] = "nope"  # 未定義
    with pytest.raises(ConfigError, match="未定義|存在しない"):
        validate(cfg, tmp_path)


def test_validate_missing_type_and_encoding(tmp_path: Path) -> None:
    from confplot.config import ConfigError, validate

    cfg = _valid_config()
    cfg["figure"]["plot"]["layers"][0] = {"data": "d", "x": "x"}  # type と y 欠落
    with pytest.raises(ConfigError) as ei:
        validate(cfg, tmp_path)
    assert "type" in str(ei.value) and ".y" in str(ei.value)


def test_fit_tokenization() -> None:
    assert _has_cjk("気温") is True
    assert _has_cjk("temp") is False
    # 英数は単語＋末尾スペースで分割
    assert _tokens("abc def") == ["abc ", "def"]
    # 日本語は budoux で複数セグメントに分かれる
    assert len(_tokens("これは日本語の文章です")) >= 2
