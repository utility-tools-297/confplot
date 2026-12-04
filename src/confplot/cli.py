"""CLI: 設定(YAML)からグラフ画像を生成する。

uv run python -m confplot render <config.yaml> -o <out.png>
"""

import argparse
import sys
from pathlib import Path
from typing import Any

import yaml

from confplot.config import ConfigError
from confplot.render import render


def main() -> None:
    """CLI エントリポイント。"""

    parser = argparse.ArgumentParser(prog="confplot", description="設定駆動のグラフ生成")
    sub = parser.add_subparsers(dest="cmd", required=True)

    r = sub.add_parser("render", help="設定YAMLから画像を生成")
    r.add_argument("config", help="設定 YAML のパス")
    r.add_argument("-o", "--out", required=True, help="出力画像パス(.png/.svg/.pdf)")

    args = parser.parse_args()
    if args.cmd == "render":
        cfg_path = Path(args.config).resolve()
        config: dict[str, Any] = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
        try:
            out = render(config, cfg_path.parent, args.out)
        except ConfigError as e:  # 設定ミスはトレースバック無しで分かりやすく表示
            print(f"設定エラー ({cfg_path.name}):\n{e}", file=sys.stderr)
            raise SystemExit(2) from None
        print(f"生成しました: {out}")


if __name__ == "__main__":
    main()
