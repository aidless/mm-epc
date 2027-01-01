"""pytest 收集规则：仓库根下的 4 个 test_*.py 是手工冒烟/调试脚本，不是单元测试。

它们在 import 期就读 .env（其中一个写死了 Windows 路径）并发真实网络请求；
CI 无 key 时必然 SystemExit / FileNotFoundError，「测试红」与「代码坏」无法区分。
排除后 CI 的 pytest 只跑 tests/ 与卫生测试；冒烟脚本仍可手工 `python test_xxx.py`。

证据：notes/2026-12-04-CI静默通过硬化.md
"""

collect_ignore_glob = [
    "test_api.py",
    "test_api2d.py",
    "test_phase.py",
    "test_round.py",
]
