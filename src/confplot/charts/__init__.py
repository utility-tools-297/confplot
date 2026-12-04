"""組み込みチャート群。import で各チャートがレジストリに自己登録される。"""

from confplot.charts import (
    basic,  # noqa: F401  (副作用: register)
    more,  # noqa: F401  (副作用: register)
)
