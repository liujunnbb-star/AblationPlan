# AblationPlan · 消融实验计划与预算检查

论文里有 2 个主张、3 个方法、2 个数据集、3 个随机种子——到底要跑多少组实验？预算够不够？每个主张有没有对应的基线和消融？

AblationPlan 是一个智能体 Skill 加离线 Python 规划器：把因子、种子、主张和预算展开成全因子实验矩阵，检查每个主张的 treatment/baseline/scope 是否存在，估算成本并提示超预算，导出 `runs.csv`、`plan.md` 和 JSON/HTML 报告。

## 一分钟体验

在项目根目录用 Python 3.9 或更高版本执行，无需第三方依赖。

```sh
python skills/ablation-plan/scripts/ablation_plan.py scan demo/spec.json
python skills/ablation-plan/scripts/ablation_plan.py plan demo/spec.json --out demo/preview
```

合成示例含 2 个因子（3 个方法 × 2 个数据集）和 3 个种子，共 18 次运行，成本 36 GPU-hours，超出 30 的限制。检查结果为 **0 个 ERROR、1 个 WARN（OVER_BUDGET）**，退出码为 1。

## 输入与输出

输入：`factors`、`seeds`、可选 `claims`、可选 `budget`（见 [spec 说明](skills/ablation-plan/references/spec.md)）。
输出：`runs.csv`、`plan.md`、`report.json`、`report.html`。

检查项：未知因子/水平、treatment 与 baseline 相同、重复 claim id、缺少 claim 配置、非法 scope、超预算、没有 claims。

## 让智能体使用

把 `skills/ablation-plan` 复制到 `$CODEX_HOME/skills`、`~/.codex/skills` 或 `.claude/skills`。然后：

> 用 $ablation-plan 把这些主张、因子、种子和预算展开成实验矩阵，检查每个主张是否被覆盖，并告诉我是否超预算。

## 范围与限制

- 离线、只用 Python 标准库、不联网。
- 只做全因子设计；成本是线性估算；不做调度或自适应设计。
- 主张覆盖只是语法层面检查，科学上是否充分仍需你自己判断。
- 计划含项目元数据，私有材料请留在本地。

## 许可证

MIT。示例数据全部为合成数据，不包含任何私有信息。
