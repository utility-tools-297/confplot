"""描画元データの読み込み（Parquet → pandas ＋ 列メタの単位）。

内部モデルは pandas(long/tidy)。Parquet の列メタデータ(`unit` 等)を取り出し、軸ラベルに使う。
CSV も読めるが単位は持てない(空)。
"""

from pathlib import Path
from typing import Any

import pandas as pd
import pyarrow.parquet as pq

# (DataFrame, 列名→単位, 列名→long_name)
type Loaded = tuple[pd.DataFrame, dict[str, str], dict[str, str]]


def _meta(field: Any) -> tuple[str, str]:
    md = field.metadata or {}
    unit = md.get(b"unit", b"").decode("utf-8") if md else ""
    long = md.get(b"long_name", b"").decode("utf-8") if md else ""
    return unit, long


def load_parquet(path: str | Path) -> Loaded:
    """Parquet を読み、DataFrame・列→単位・列→long_name を返す。"""

    schema = pq.read_schema(str(path))
    units: dict[str, str] = {}
    longs: dict[str, str] = {}
    for field in schema:
        units[field.name], longs[field.name] = _meta(field)
    return pd.read_parquet(path), units, longs


def load_any(path: str | Path) -> Loaded:
    """拡張子で Parquet / CSV を判別して読み込む。"""

    p = Path(path)
    if p.suffix.lower() == ".parquet":
        return load_parquet(p)
    return pd.read_csv(p), {}, {}


def resolve_sources(data_cfg: dict[str, Any] | None, base_dir: Path) -> dict[str, Loaded]:
    """`data:` ブロック({name: {parquet: path}})を {name: (df, units)} に解決する。"""

    sources: dict[str, Loaded] = {}
    for name, spec in (data_cfg or {}).items():
        raw = spec.get("parquet") or spec.get("csv") or spec.get("path")
        path = Path(raw)
        if not path.is_absolute():
            path = base_dir / path
        sources[name] = load_any(path)
    return sources


def get_data(ref: str, sources: dict[str, Loaded], base_dir: Path) -> Loaded:
    """レイヤの `data` 参照を解決する。名前なら `sources` から、そうでなければパスとして読む。"""

    if ref in sources:
        return sources[ref]
    path = Path(ref)
    if not path.is_absolute():
        path = base_dir / path
    return load_any(path)
