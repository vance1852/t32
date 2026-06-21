# sponge-sim — 海绵公园雨洪模拟命令行工具

离线本地工具，用于评估不同海绵公园改造方案在降雨过程中的外排峰值、削峰率、设施满溢顺序等。

## 安装

```bash
pip install -e .
```

## 样例数据说明

| 目录 | 说明 |
|------|------|
| `data/baseline/` | 基线方案：地形、地表、设施、排水口、降雨 |
| `data/scheme_a/` | 方案A：雨水花园维护中，下凹绿地扩容 |
| `data/scheme_b/` | 方案B：蓄水池扩容，新增植草沟 |
| `data/broken/`   | 含故意错误的数据（网格断裂、容量缺失、非法地表类型、双排水口冲突） |

## 完整离线命令链

```bash
# 1. 校验基线数据
python -m sponge_sim.cli validate --baseline data/baseline

# 2. 校验含错误的数据（应输出可定位错误）
python -m sponge_sim.cli validate --baseline data/broken

# 3. 运行基线方案 — 3年一遇
python -m sponge_sim.cli run --baseline data/baseline --rainfall data/baseline/rainfall.json --event "3年一遇"

# 4. 运行方案A
python -m sponge_sim.cli run --baseline data/baseline --scheme data/scheme_a --rainfall data/baseline/rainfall.json --event "3年一遇" --name "方案A"

# 5. 批量比较基线、方案A、方案B
python -m sponge_sim.cli compare --baseline data/baseline --schemes data/scheme_a data/scheme_b --rainfall data/baseline/rainfall.json --event "3年一遇"

# 6. 导出基线逐时水量账本和 Markdown 报告
python -m sponge_sim.cli export --baseline data/baseline --rainfall data/baseline/rainfall.json --event "5年一遇" --output results/baseline

# 7. 导出方案B报告
python -m sponge_sim.cli export --baseline data/baseline --scheme data/scheme_b --rainfall data/baseline/rainfall.json --event "5年一遇" --name "方案B" --output results/scheme_b
```

## 测试

```bash
pip install pytest
pytest -v
```

## 模拟规则要点

- 每个时步：降雨 → 下渗 → 设施蓄存/溢流 → 漫流（沿高程差） → 排水口出流
- 设施标记"维护中"时：可接收径流但蓄水容量归零，下渗率降为草地，按普通低洼地处理
- 水量守恒：总降雨 = 总下渗 + 总外排 + 设施蓄存 + 地表残留
- 报告包含：守恒误差、最大积水格、外排峰值、峰现时间、削峰率、设施满溢顺序
