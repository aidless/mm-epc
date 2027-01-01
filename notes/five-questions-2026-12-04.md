# 五问：mm-epc（2026-12-04，full 级）

题面：`.agent-memory/prompts/five-questions.md`（唯一载体）。本轮**只审不改**：不动源码/数据/配置，不 commit/push。
底物：`git -C mm-epc rev-parse HEAD` → `8de2bf843b1f49fc0db1033d370bd66eba2b58fe`；`git log -1 --oneline` → `8de2bf8 ci: 让 PR 检查真正跑测试（compileall 阻断 + pytest 阻断 + PYTHONPATH），并加零依赖仓库卫生测试`。
机器层基线（升级前）：`.agent-memory/five-questions/mm-epc.md`（auto 级，信号分 17.4）。本轮把它的每一项都重测了一遍。

**采样口径（大仓库不逐文件精读）**：Python 全量静态扫描（64 个文件、10702 行）；执行面只跑仓库自带的三条验收路径（`make eval` / `eval/run_cases.py` / `pytest`）+ 顶层 `compute_*.py` 与 `statistical_bootstrap.py`；`experiments/*.json` 只做结构抽样（4 个 checkpoint 文件的 `results` 行）。`ai_trend_research/`（约 13k 行 + 35MB JSON 数据）只扫不跑。22G 可用盘，本轮探针产物 < 1MB 且已清理。

verifier（本轮实跑，命令原文 + 关键输出原文）：
- `python3 ../scripts/resource-guard.py --check` → 无输出、`EXIT=0`；`python3 ../scripts/resource-guard.py --once --json` → `"level": "ok"`、`"mem_avail_pct": 15.5`、`"cpu_temp": 84.375`、`"disks": [{"mount": "/", "used_pct": 95.67, "avail_gb": 20.28}]`（命令输出）。与机器层基线的 `EXIT=1` 不同，本轮护栏判绿，重活仍一律 `nice -n 10`。
- `cd mm-epc && nice -n 10 timeout 115 make eval` → `19/20 cases passed`、`[FAIL] mmepc-016 encoding: 未抛异常，result=None`、`MAKE_EVAL_REAL_EXIT=2`（命令输出；`real` 指直接取 make 的返回码，不是管道尾命令的）。
- `cd mm-epc && /usr/bin/time -f 'MAKE_EVAL wall=%e user=%U sys=%S maxrss=%M' nice -n 10 make eval` → `MAKE_EVAL wall=0.70 user=0.44 sys=0.22 maxrss=114220`（命令输出）。
- `cd mm-epc && nice -n 10 timeout 120 python3 -m compileall -q .` → 无输出、`COMPILE_EXIT=0`（命令输出）。
- `cd mm-epc && nice -n 10 timeout 120 python3 -m pytest -q` → `4 passed in 0.25s`、`PYTEST_EXIT=0`（命令输出）。
- `cd mm-epc && nice -n 10 timeout 120 python3 eval/run_cases.py --selftest` → `SELFTEST_EXIT=0`，输出含 `mmepc-001 metrics-fn` 与 `mmepc-016 encoding` 两条 FAIL（命令输出）——说明题库的反证机制本身有效。
- `cd mm-epc && python3 -m pytest --version` → `pytest 7.4.4`；`python3 -V` 见 `requirements.txt` 未锁版本（文件内容）。
- `cd mm-epc && find . -name '*.py' -not -path './.git/*' -not -path '*/__pycache__/*' -print0 | xargs -0 wc -l | tail -1` → `10702 total`；`find . -name '*.py' ... | wc -l` → `64`（命令输出）。
- `cd mm-epc && du -sh --exclude=.git .` → `70M`；`df -h .` → `613G 586G 21G 97% /`（命令输出）。
- 外部改动（非本轮所为，只记录不还原）：`git status --porcelain` → 6 个 `M src/` 文件；逐文件 sha12/mtime 见下节「外部改动登记」。

---

## 外部改动登记（只记录，不还原）

`git status --porcelain` 的 6 条 ` M` 全部是外部改动，mtime 全为 2026-11-14（早于本轮，来源 `stat -c '%y'`）：

| 文件 | sha12 | mtime |
|---|---|---|
| `src/coding/swe_agent_loop.py` | `24b01b23d7f1` | 2026-11-14 00:54:53 |
| `src/memory/m_evolution.py` | `012fee355be5` | 2026-11-14 00:54:53 |
| `src/multi_agent/crew_manager.py` | `fa2dff9efdf9` | 2026-11-14 00:54:53 |
| `src/quantum/q_cognition.py` | `0b3a4c6a8a75` | 2026-11-14 00:55:21 |
| `src/selfplay/adversarial_learner.py` | `9b2edb0ded9b` | 2026-11-14 00:54:53 |
| `src/spacetime/st_engine.py` | `0c78df282c2a` | 2026-11-14 00:54:53 |

diff 内容（`git diff -- <file>` 输出）：前 5 个是加 `import numpy as np` 等未使用 import（`src/coding/swe_agent_loop.py` +3 行）；`src/quantum/q_cognition.py` 的改动最大（+7/-3），在模块级补了 `dev = qml.device("default.qubit", wires=4)` 并注释说明「原代码只在 `__init__` 里建 `self.dev`，类体上的 `@qml.qnode(dev)` 在 import 时求值 → NameError」。这条注释描述的缺陷在 HEAD 里真实存在，最小复现见 §3.5。

**探针误覆盖说明**：`compute_bounded_metrics.py:111` 无条件 `open("experiments/bounded_metrics.json","w")`，I 轮跑基线时重写了这个 tracked 文件。处置：`sha256sum experiments/bounded_metrics.json | cut -c1-12` → `82f7386974e8`，`git show HEAD:experiments/bounded_metrics.json | sha256sum` → `82f7386974e8`，两者相同、`git status --porcelain` 无该文件条目 → 字节未变，不需要 HEAD blob 恢复。`git checkout --` 被 CC Safety Net 拦截（`git.checkout-double-dash`），未强绕。

---

## 1. 把这段代码的性能提升 100 倍（题面 `.agent-memory/prompts/five-questions.md:29`）

**裁决：不采纳（本轮只审不改，实测提升 0 倍；100 倍目标在该底物量纲下不可达，理由给物理下界）。** 证据：`git status --porcelain` 本轮前后一致（只有那 6 个外部 ` M`），无任何代码/配置改动。

- 真实基线（全条目命令与输出在 verifier 里）：整条验收链 `make eval` 墙钟 `MAKE_EVAL wall=0.70`；拆开是内存可执行的三段——`compileall -q .` `wall=0.09`、JSON 证据门 `wall=0.41`、`eval/run_cases.py` `wall=0.09`（三个 `/usr/bin/time -f '... wall=%e'` 输出）；另有 `pytest -q` `4 passed in 0.25s`（命令输出）。
- 100 倍下界：`0.70 s / 100 = 7 ms`（由 `MAKE_EVAL wall=0.70` 与题面目标 `100` 推得，题面 `.agent-memory/prompts/five-questions.md:29`）。而空解释器启动实测 `python3 -c pass` 三次均 `wall=0.04`（`/usr/bin/time -f '%e'` 输出）。**7 ms 低于 40 ms 的进程启动成本**，所以「整链 100 倍」在本机不可能，不是优化努力不够。
- 唯一有真实收益的一段：JSON 证据门。`rglob` 38 个 `.json`、合计 35,516,984 字节，其中 `ai_trend_research/data/collected_papers.json` 17,339,274 B 与 `collection_progress.json` 17,732,167 B 两个文件占 98.8%（本轮 `pathlib + read_bytes` 统计脚本输出）；跳过这两个文件后同一段 `wall=0.023`（命令输出），而整段是 `wall=0.41`。即**这一段约 14 倍**（`0.41/0.023`，两段同形脚本对比），整链 `0.70 s → 约 0.31 s`（算术：`0.70 - 0.41 + 0.023`）。这段收益不是「100 倍」，是「把一段 0.4 s 的 I/O 去掉」。
- 瓶颈依据（不是猜测）：`eval/run_cases.py` 的 `cProfile -s cumulative` → `run_cases.py:109(main)` `cumtime 0.078`，`run_cases.py:85(run_case)` 20 次调用 `cumtime 0.057`，其余为 `importlib` 装载（`cProfile` 输出）——题库 20 条题本身就只花 57 ms，没有可挖的热点。
- 结论口径：本轮**未实施**任何优化，实测倍数 **0**（判据：`git status` 无变更）。上条「14 倍」是**可复算的目标值、不是已达成值**，标记为未测量收益。

## 2. 删掉一半代码，同时保留所有功能（题面 `.agent-memory/prompts/five-questions.md:33`）

**裁决：不采纳（可证安全删除量 493 行 = 4.6%，不是 50%；且测试面撑不起「功能没少」的证明）。**（来源: 本轮 AST 死符号脚本输出 `DEAD_TOP_DEFS 7 LINES 493` + 全仓 `10702 total`）

- 规模：全仓 Python `10702 total`（`find ... | xargs -0 wc -l` 输出）；分层（逐目录 `find <dir> -name '*.py' | xargs wc -l` 输出）：根目录 `5793`、`src` `1889`、`ai_trend_research` `2235`、`paper` `253`、`eval` `160`、`research` `115`、`scripts` `74`、`tests` `70`、`planning` `59`、`utils` `54`。
- 死符号扫描（本轮临时 AST 脚本，非项目文件；`def`/`class` 名在全仓文本中只出现 1 次即「零引用」）：`DEAD_TOP_DEFS 7 LINES 493`，明细 `planning/world_model.py:39 PlannerGuard(22L)`、`research/auto_scientist.py:6 AutoScientist(111L)`、`src/planning/dream_mode.py:32 DreamTrainer(27L)`、`src/memory/m_evolution.py:21 MemoryEvolver(138L)`、`src/swarm/hive_mind.py:33 HiveMindOrchestrator(25L)`、`src/spacetime/st_engine.py:10 SWTTransformer(31L)`、`src/multi_agent/crew_manager.py:64 CrewManager(139L)`（脚本输出）。`493/10702 = 4.6%`。
- 功能保全判据：`pytest -q` → `4 passed in 0.25s`（命令输出）。但这个「绿」只覆盖 70 行卫生测试（`tests/test_repo_hygiene.py` 的 4 个 `test_*`，`find tests -name '*.py' | xargs wc -l` → `70`），**不覆盖任何业务逻辑**；`eval/run_cases.py` 覆盖 20 条数值题但当前自身是红的（§3.1）。所以「删 493 行后功能没少」这件事本轮**测不了**，只测到「删了也没有测试会红」——那是测试的缺口，不是删除的安全证明。
- 死代码里最大的一块是 `src/`：`grep -rn "from src\.|import src\." --include=*.py . | grep -v './src/' | wc -l` → `0`，即**全仓没有任何入口 import `src` 包**；`src/main.py` 本身是一个把源码当字符串写出来的生成器（`head -20 src/main.py` 输出 `code = '''`）。`src` 1889 行实际是未接线的第二套架构。这不是「删掉一半」的合法来源（题面禁止缩功能凑数），但它是第 4 条最贵决定的证据。
- 重复代码：四支 `compute_*.py` 的 `difflib.SequenceMatcher` 两两相似度 `0.1968 / 0.2711 / 0.0318 / 0.3748 / 0.0352 / 0.0718`（本轮 `python3 - <<'PY'` 脚本输出），合计 398 行（`wc -l` 输出：113+61+86+138）。相似度最高的 `compute_all_bounded.py` vs `compute_normalized_metrics.py` 也只有 `0.3748`，抽公共层能省的实测上界远低于 50%。

## 3. 找出所有潜在的边界条件和逻辑漏洞（题面 `.agent-memory/prompts/five-questions.md:37`）

**裁决：采纳（枚举六类，确认 5 条可复现真漏洞 + 2 条静态观察；本轮不修，列待办）。**「所有」不可证，故只报可复现项与「已查无命中」的判据（来源: §3.1–§3.5 每条的 `path:line` + 复现命令输出，见各小节）。

### 3.1 验收题库在 HEAD 上是红的（19/20、EXIT=2），且 README 把它写成合格前提 — 真漏洞
<!-- 来源: nice -n 10 timeout 115 make eval → 19/20 cases passed + MAKE_EVAL_REAL_EXIT=2；README.md:245-246 写 20/20 -->

`README.md:245-246` 写「本仓判为合格的条件是 `python3 eval/run_cases.py` 通过率必须为 100%（20/20），且 `make eval` 退出码必须为 0」。实测 `make eval` → `19/20 cases passed`、`MAKE_EVAL_REAL_EXIT=2`（命令输出）。

根因：`eval/cases.jsonl:16`（`mmepc-016`）的题面是「用 utf-8 读 `experiments/mm_epc_phase3_bootstrap.json`（GBK 落盘）会抛哪种异常？」，期望 `UnicodeDecodeError`；但 HEAD 的 `8de2bf8` 恰好把这个文件从 GBK 落盘改成 UTF-8：`git show HEAD -- experiments/mm_epc_phase3_bootstrap.json` 的 diff 里 `-"direction": "V��T"` → `+"direction": "V→T"`（命令输出）。现在 `raw.decode('utf-8')` 成功，`utf8_decode_ok True`（命令输出），`mode: "raises"` 便必然 FAIL。

复现：
```bash
cd mm-epc && python3 -c "import pathlib;pathlib.Path('experiments/mm_epc_phase3_bootstrap.json').read_bytes().decode('utf-8');print('ok')"
cd mm-epc && nice -n 10 timeout 120 make eval; echo "EXIT=$?"
```
输出：`ok` / `19/20 cases passed ... [FAIL] mmepc-016 encoding: 未抛异常，result=None` / `EXIT=2`。

同族：`eval/cases.jsonl:17`（`mmepc-017`）题面还写「按 GBK 读」并查 `ci_95[0]`，它**通过**只是因为 `read_text(encoding='gbk')` 对 UTF-8 字节不抛错、乱码不影响数字字段：`json.loads(raw.decode('gbk'))['statistical_analysis']['asymmetry']['ci_95']` → `[0.0067, 0.0221]`，而 `raw.decode('utf-8')` 下 `raw_results[0]['direction']` → `V→T`、GBK 解码下同字段为 `'V\u922b\u6275'`（命令输出）。即 017 是**空过的题**：它不再验证任何编码事实。两条一起说明「题库没有跟随 HEAD 的 fixture 变更同步」。

修法（本轮不做）：`mmepc-016` 改成断言 UTF-8 可读（`mode: expr`，`result = True`），并另加一条用真·GBK 夹具的新 case；`mmepc-017` 去掉 `encoding='gbk'`。验证：`make eval` 回到 `20/20` 且退出码 `0`，同时 `--selftest` 仍 `SELFTEST_EXIT=0`。

### 3.2 度量函数在支撑集不同时 KeyError，且单侧差异被静默判成 0 — 真漏洞

`compute_bounded_metrics.py:8-22`：
```python
def jsd(p, q):
    m = {k: (p[k] + q[k]) / 2 for k in p}          # 只遍历 p 的键
def hellinger(p, q):
    bc = sum(math.sqrt(p[k] * q[k]) for k in p)    # 只遍历 p 的键
def tv(p, q):
    return 0.5 * sum(abs(p[k] - q[k]) for k in p)  # 只遍历 p 的键
```
复现（本轮把三个函数从源码 AST 取出、注入 `math` 后直调，非项目文件）：
```bash
cd mm-epc && python3 - <<'PY'
import ast,math,pathlib
t=ast.parse(pathlib.Path('compute_bounded_metrics.py').read_text())
ns={'math':math}
for n in t.body:
    if isinstance(n,ast.FunctionDef): exec(compile(ast.Module([n],[]),'<f>','exec'),ns)
p={'a':0.5}; q={'a':0.5,'b':0.5}
print('tv(p,q) =', ns['tv'](p,q), ' (correct 0.25)')
for f in ('jsd','hellinger','tv'):
    try: print(f,'(q,p) =', ns[f](q,p))
    except Exception as e: print(f,'(q,p) EXC', type(e).__name__, e)
PY
```
输出：
```
tv(p,q) = 0.0   (correct 0.25)
jsd (q,p) EXC KeyError 'b'
hellinger (q,p) = 1.4142141234842198
tv (q,p) EXC KeyError 'b'
```
三个后果都可复算：（a）`tv` 只遍历 `p` 的键，`b` 在 `p` 里权重为 0、在 `q` 里 0.5，真实 TV 应为 `0.25`，返回 `0.0`——**静默给出错误答案而不是报错**；（b）`p` 缺键、`q` 多键时 `jsd`/`tv` 抛 `KeyError`；（c）参数顺序一换结果从 `0.0` 变异常，说明函数不对称。`hellinger` 在支撑集不重叠时返回 `1.414`，超出它自己 docstring 声明的 `[0,1]` 上界（`compute_bounded_metrics.py:15-16`），即 `max(0, 1 - bc)` 的下界钳位存在、上界钳位缺失。

当前真实数据没触发它：对 4 个 checkpoint 的 `results` 逐行取 `w_T/w_V/w_TV/w_VT` 的四组键集，`multi_seed_ds_checkpoint.json: rows=30 usable=30 support_mismatch=0`、`mm_epc_qwen_partial.json: rows=5 usable=5 support_mismatch=0`、`multi_seed_checkpoint.json: rows=30 usable=30 support_mismatch=0`（本轮脚本输出）。所以这是**潜在**漏洞，触发条件是「策略集合在不同阶段发生增删」——而那正是 `src/memory/m_evolution.py:128-142` 的 `_add_field/_remove_field/_change_index` 在做的事。不修理由：当前无触发路径；修法成本低（改 `for k in set(p)|set(q)`），列入待办优先级中。

### 3.3 训练循环 `except Exception: pass` 吞掉全部失败，返回初始权重 — 真漏洞（复现）

`mm_epc_contagion.py:98-110`：`try: o = ds(...) ... except Exception as e: pass`，循环体里失败既不打日志也不计数，`train_phase` 直接 `return w`。

复现（把源码里的 `train_phase` 取出，注入一个恒抛 `RuntimeError` 的 `ds`）：
```bash
cd mm-epc && python3 - <<'PY'
import ast,pathlib,time,json,random
from copy import deepcopy
t=ast.parse(pathlib.Path('mm_epc_contagion.py').read_text(errors='replace'))
f=[n for n in t.body if isinstance(n,ast.FunctionDef) and n.name=='train_phase'][0]
def ds(*a,**k): raise RuntimeError('HTTP 429 from upstream')
ns={'ds':ds,'gpt4o_eval':lambda *a:'A','deepcopy':deepcopy,'time':time,'json':json,'random':random,
    'STRATEGIES':{'step_by_step':'x','direct':'y','debate':'z'}}
exec(compile(ast.Module([f],[]),'mm_epc_contagion.py','exec'),ns)
w0={'step_by_step':0.4,'direct':0.3,'debate':0.3}
print(ns['train_phase']('pure_text',[{'mod':'text','q':'q1'}],dict(w0),4)==w0)
PY
```
输出：`RETURNED {'step_by_step': 0.4, 'direct': 0.3, 'debate': 0.3} | UNCHANGED_FROM_INIT True | NO_EXCEPTION RAISED, NO LOG LINE`。

后果：API 全挂（限流/欠费/网络）时实验照常「跑完」，产出的 `w_T/w_V/...` 等于初始均匀分布，下游 `contagion()` 拿到的 γ 是一个看似正常的小数字而非失败信号——**这会把「没跑成」记成「传染很弱」**。全仓同类 `except:` 共 14 处（`grep -rn 'except:' --include=*.py . | grep -v '.git/' | wc -l` → `14`，样例 `mm_epc_ablation_no_s0.py:45`、`mm_epc_real_image.py:45`、`mm_epc_ablation_symmetric.py:44`，均为 `except: pass`）。

修法：`except Exception as e:` 里 `print(f"[fail] round {i}: {e}")` + 失败计数，`if fails == rounds: raise`。验证：上面同一条复现必须抛异常，且正常路径（stub 返回固定 `"A"`）仍返回非初始权重。

### 3.4 16 个脚本硬绑作者 Windows 机器路径 — 真漏洞（复现 3 例 exit 1）
<!-- 来源: grep -rln 'C:\Users\|/mnt/c/Users\|C:/Users' --include=*.py . | grep -v '.git/' → 16 文件；statistical_bootstrap.py/postprocess_phase3.py/check_status.py 各 exit 1 -->

`grep -rln 'C:\Users\|/mnt/c/Users\|C:/Users' --include=*.py . | grep -v '.git/'` → 16 个文件、`wc -l` 合计 `3281` 行（命令输出）；其中 `statistical_bootstrap.py:17,20,146,147,178`、`postprocess_phase3.py:6,7,8,9,90`、`verify_data.py:65`、`check_status.py:3,4` 是绝对路径常量。

复现：
```bash
cd mm-epc && nice -n 10 timeout 60 python3 statistical_bootstrap.py; echo "ST_EXIT=$?"
cd mm-epc && nice -n 10 timeout 60 python3 postprocess_phase3.py; echo "PP_EXIT=$?"
cd mm-epc && nice -n 10 timeout 60 python3 check_status.py; echo "CS_EXIT=$?"
```
输出：`FileNotFoundError: [Errno 2] ... 'C:\Users\Administrator\Desktop\aettl-research\experiments\mm_epc_contagion.json'` / `ST_EXIT=1`；`FileNotFoundError ... mm_epc_phase3_final.json` / `PP_EXIT=1`；`FileNotFoundError: [Errno 2] No such file or directory: 'cmd'` / `CS_EXIT=1`（命令输出）。

影响面是可算的：这 16 个文件里 `mm_epc_phase1.py` / `mm_epc_phase3_significance.py` / `mm_epc_contagion.py` 是真正产生论文数据的实验入口——**在非作者机器上它们一个都跑不起来**，而仓里落盘的 `experiments/*.json` 就是它们当初在 Windows 上跑出来的。不修理由：修它要动实验脚本的路径参数化，属「重跑才能验证」的改动，超出本轮只审不改；列入待办最高优先级。

### 3.5 `src/quantum/q_cognition.py` 在 HEAD 上 import 即 NameError — 真漏洞（HEAD 侧，外部 diff 已修）

`git show HEAD:src/quantum/q_cognition.py` 里 `self.dev = qml.device(...)` 在 `__init__`（`:25`），但 `@qml.qnode(dev)` 在**类体**（`:31`），类体在 import 时执行、此时 `dev` 未定义。

复现（不需要 pennylane，用最小桩复刻同一作用域结构）：
```bash
cd /tmp && cat > qc_probe.py <<'PY'
class Qml:
    qnode = staticmethod(lambda d: (lambda f: f))
qml = Qml()
class QCognitionLayer:
    def __init__(self, n_qubits=4):
        dev = object()
    @qml.qnode(dev)
    def quantum_decision_circuit(self, x): return x
PY
python3 qc_probe.py; echo "PROBE_EXIT=$?"
```
输出：`File "qc_probe.py", line 11, in QCognitionLayer ... @qml.qnode(dev) ... NameError: name 'dev' is not defined`、`PROBE_EXIT=1`（探针文件已删）。

另注：`python3 -c "import src.quantum.q_cognition"` 在本机先撞 `ModuleNotFoundError: No module named 'pennylane'`（命令输出），而 `requirements.txt` 里 `grep -c 'torch\|pennylane\|qiskit'` → `0`：这四个 `src/` 模块的重依赖根本没声明。本条与 §2 「`src/` 零入口引用」共同解释为什么这 bug 一直没被发现。

### 已查无命中 / 不构成漏洞的类（给判据）

- **并发**：全仓 `threading/asyncio/Lock/multiprocessing` 命中 5 处（`grep -rn ... | wc -l` → `5`），集中在 `src/metareality/mre.py:13`（`self.lock = threading.Lock()`）与 `src/environments/bench_env.py:89`（`asyncio.run`），两者都在 §2 的零入口 `src/` 子树里，无跨进程共享状态。实验脚本全部单线程顺序调用。结论：本轮未发现并发数据竞争路径；判据是「命中 5 处 + 全部位于零入口子树」。
- **资源上限**：`timeout=` 命中 49 处（`grep -rn "timeout=" --include=*.py . | wc -l` → `49`），包括 `mm_epc_contagion.py:51` 的 `urlopen(r, timeout=20)`。`compute_*.py` 单次实测最慢 `statistical_bootstrap.py wall=0.60`（`/usr/bin/time` 输出），无内存上限保护但峰值 `maxrss=40156 KB`（同输出）。无触发。
- **时序**：除 §3.3 的吞异常外，`time.sleep(0.5)`（`mm_epc_contagion.py:107`）是固定节流，不构成竞态。
- **权限**：`grep -rn "chmod\|sudo \|rm -rf" --include=*.py . | grep -v '.git/' | wc -l` → `0`。评测/计算脚本只读本地 JSON、写 `experiments/`。无提权路径。
- **输入域（数值）**：`grep -rn ZeroDivision` → `0`（命令输出），但除零风险由 `max(0.001, norm)`（`mm_epc_contagion.py:117`）与 `sum(w)/n`（`compute_bounded_metrics.py:58-61`，前有 `if n == 0: return`）兜住。
- **静态观察（未复现，不计入真漏洞）**：`mm_epc_contagion.py:118-120` 用 `zip(list(w_pure.values()), list(w_contaminated.values()))` 按**位置**对齐，若两份字典键序不同则权重错配。本轮复现脚本因该函数依赖同模块 `l2_norm`（AST 单函数取出后 `NameError`）而未跑通（`NameError: name 'l2_norm' is not defined`，命令输出），故标「未复现」。判据：现有数据两字典由同一 `STRATEGIES` 构造，键序相同 → 当前无触发。
- **静态观察**：`src/environments/bench_env.py:21` 的 `items=[]` 是**任务描述字符串里的文本**（`"task": "Fix this bug: def add_item(item, items=[]): ..."`），不是真默认参数。机器层基线把它列为「可变默认参数 1 处」是误报；本轮 AST 全仓扫真默认参数 → 无命中（脚本输出 `MUTABLE_DEFAULT` 零行）。这是对基线的一处更正。

## 4. 假设你有无限时间，重新审视整个技术方案（题面 `.agent-memory/prompts/five-questions.md:41`）

**裁决：采纳 2 条「真该改」的方向，不采纳整体重写。** 最贵的决定不是算法，是**运行环境的耦合方式**（判据: `grep -rln 'C:\Users\|/mnt/c/Users\|C:/Users' --include=*.py . | grep -v '.git/'` → 16 文件 3281 行，且 `from src.`/`import src.` 命中 0）。

- **当前方案里最贵的决定**：把「实验入口」写成 16 个硬编码作者 Windows 桌面路径的一次性脚本（3281 行，§3.4），同时另起一套 `src/` 模块化架构（1889 行）却从未接线（§2：全仓 `from src.`/`import src.` 命中 `0`）。代价有两重，都可复算：（a）在作者机器之外**零可复现性**——三个入口脚本实测 `exit 1`（§3.4）；（b）两套架构并行维护，`src/` 里的 bug（§3.5 的 import 即 NameError）因为无人 import 而长期存活。这是「先有数据、后有架构」顺序造成的，不是某个函数写错。
- **如果今天重做**：单一入口 `mm_epc_cli.py`，数据/输出目录一律相对仓库根或 `--data-dir` 参数（默认 `experiments/`），`src/` 要么被 CLI 真正 import、要么整体移出仓库；度量层（§3.2）单独成一个有单测的模块 `metrics.py`，键集契约显式（`assert set(p)==set(q)` 或统一并集）。这不是改研究结论，只改可执行路径。
- **迁移成本与回滚点**：影响面 `10702` 行 Python 中约 `3281` 行进路径参数化 + `1889` 行接线或移出（`wc -l` 输出）；工作树当前除 6 个外部 ` M` 外干净，回滚点 = 单个 commit `git revert`，底物 HEAD `8de2bf843b1f49fc0db1033d370bd66eba2b58fe`（`git rev-parse HEAD` 输出）。人力和墙钟**未测量**，不写估算数字。
- **真该改 vs 只是更优雅**：真该改 = §3.1（验收门红着）/§3.4（不可复现）/§3.5（import 即挂）；只是更优雅 = 把 `phoenix_v2/v3/v4` 合并成一个（彼此 API 不同，合并收益未测量，且它们同为历史实验脚本）。
- **与第 1/2 条交叉**：路径参数化与 `src` 接线**不会**让第 1 条的结论失效（`make eval` 的 0.70 s 里没有一项来自这 3281 行；耗时都在 compileall/JSON/题库三段，见 §1）；也**不会**让第 2 条的「删一半不成立」失效——它反而会让 `src` 的 1889 行**有资格**被一次性移出，但那是「移出未接线架构」而不是题面要求的「删一半保留全部功能」，两者不能混算。

## 5. 以顶级工程师的标准，把这个项目重新打磨一遍（题面 `.agent-memory/prompts/five-questions.md:45`）

**裁决：采纳（列 4 项有判据的差距；本轮只审不改，全部进待办）。** 只列拿得出「现状证据 → 改法 → 验证」的项（判据表见下，每行的「现状证据」栏都是命令输出）。

| # | 现状证据 | 差距 | 改法 | 验证方式 |
|---|---|---|---|---|
| 5.1 | `make eval` → `19/20 cases passed`、`EXIT=2`（命令输出）；`README.md:245` 却把 20/20 写成合格线 | 验收门在自己仓库的 HEAD 上是红的，且文档与实测矛盾 | 修 `eval/cases.jsonl:16-17` 两条过期 case（§3.1） | `make eval` 回到 `20/20` 且 `EXIT=0`，`--selftest` 仍返回 0 |
| 5.2 | `grep -rn "run_cases\|make eval" .github/workflows/ \| wc -l` → `0`（命令输出）；`ls .github/workflows/` → `ci.yml packaging.yml pr-checks.yml publish.yml sast.yml` | README 的合格线**没有任何 CI 在跑**：`pr-checks.yml` 只跑 `compileall` + `pytest --maxfail=1`，而 `pytest` 只收集到 4 条卫生测试 | 在 `pr-checks.yml` 加一步 `python3 eval/run_cases.py`（修好 5.1 之后） | 造一条红 case（例如把某条 `expected` 改错）后该 workflow 必须失败 |
| 5.3 | `pytest -q` → `4 passed in 0.25s`，全部来自 `tests/test_repo_hygiene.py`（70 行）；`compute_*.py` 四支 398 行无任何单测（`eval/cases.jsonl` 只测 `jsd` 一个函数，`grep -n 'compute_bounded_metrics\|jsd' eval/cases.jsonl \| wc -l` → `4`） | 度量层零单测，§3.2 的三个缺陷因此无人发现 | 给 `hellinger`/`tv` 各补 2 条断言（含支撑集不一致的负例） | 新测试在修前红、修后绿；`pytest -q` 从 4 条增至 ≥6 条仍全过 |
| 5.4 | `grep -c 'torch\|pennylane\|qiskit' requirements.txt` → `0`，而 `grep -rln 'import pennylane\|import torch' src/` 命中 3 个文件（命令输出） | 重依赖未声明；`src/` 零入口（§2） | 若保留 `src`：把重依赖拆成 `requirements-src.txt` 并在 README 明说不进 CI；若不保留：整体移出 | 干净虚拟环境 `pip install -r requirements.txt && python3 eval/run_cases.py` 仍 `20/20`（证明重依赖确实与验收无关） |

不属于本轮：`requirements.txt` 写 `pytest>=7.4.0`，本机 `pytest 7.4.4` 满足，不存在机器层基线担心的版本冲突（`python3 -m pytest --version` 输出）——该基线项本轮核对为「无问题」，记录在此避免下次重查。

---

## 待办 / 未做

- **待办（按优先顺序，均未动手）**：
  1. §3.1：修 `eval/cases.jsonl:16-17` 两条过期 case，让 `make eval` 回绿（这是唯一一条**当前就红**的门）。
  2. 5.2：把 `eval/run_cases.py` 接进 `pr-checks.yml`，否则修好也会再漂。
  3. §3.3：`mm_epc_contagion.py:109` 的静默吞异常改成计数+日志+全失败抛错（会改变实验失败时的产出语义，需人确认）。
  4. §3.4：16 个脚本 3281 行的路径参数化（工作量大，需重跑验证，属单独任务；来源: `grep -rln 'C:\Users\...' --include=*.py . | grep -v '.git/'` 16 文件 + `wc -l` 3281 行）。
  5. §3.2 + 5.3：`compute_bounded_metrics.py:8-22` 键集并集化 + 补负例单测。
  6. §3.5：`src/` 的去留（接线或移出）——需人决策，不能由审计顺手定。
- **未做 / 做不到**：
  - 第 1 条的「100 倍」：实测目标 `7 ms` 低于解释器启动 `0.04`（§1 两个 time 输出），**物理不可达**；可复算的真实优化上界是把 JSON 段 `0.41 → 0.023`（14 倍于该段、整链 0.70→约 0.31），**本轮未实施**，倍数记为 0。
  - 第 2 条的「删一半」：可证死代码 `493` 行 = `4.6%`（AST 脚本输出），且测试面只有 70 行卫生测试，**「删了功能没少」无法证明**，故不采纳。
  - 第 3 条的「所有」：六类已枚举（输入域/并发/失败注入/资源上限/时序/权限），5 条真漏洞 + 2 条已查无命中判据 + 2 条静态观察（其中 1 条因依赖 `l2_norm` 未跑通，标「未复现」）。
  - 第 4 条的人力/墙钟成本：**未测量**（本轮只审不改，无迁移实施记录可计时，`git status --porcelain` 无新增变更）。
  - `experiments/*.json` 的数值正确性未复核（不在本轮范围：那是论文数据审计，需要作者机器上的原始 log；本轮只确认了 JSON 可解析 `38/38`，见 §1 的 JSON 段）。
- **没做**：不改源码/数据/配置、不提交、不 push（`git status --porcelain` 除 6 个外部 ` M` 外无条目）。探针未留在项目内（临时脚本写在 `/tmp`，已删）。
- **一句话总结**：先修 `eval/cases.jsonl:16-17` 那两条过期 case —— 仓库唯一的合格线现在是红的（`make eval` `EXIT=2`、`19/20`），而文档和 CI 都以为它是绿的。
