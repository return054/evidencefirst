# Tests

核心测试不依赖 pytest，使用 Python 标准库 unittest：

```powershell
python -m unittest discover -s tests -v
```

测试覆盖：CSV 读取、画像、清洗不修改原输入、数值统计、分组汇总、增量差异、主键重复拒绝、SQLite UPSERT 幂等和更新。
