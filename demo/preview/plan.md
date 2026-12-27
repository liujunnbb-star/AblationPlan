# Experiment plan

- Runs: 18
- Claims: 2 (2 valid)
- Estimated cost: 36 GPU-hours
- Budget limit: 30 GPU-hours

## Claims

| ID | Statement | Treatment | Baseline | Scope |
|---|---|---|---|---|
| C1 | 方法 B 在 hard 数据集上优于基线 | {"method": "method_b"} | {"method": "baseline"} | {"dataset": "hard"} |
| C2 | 去掉模块 A 后性能下降 | {"method": "ablation_a"} | {"method": "method_b"} | {"dataset": "hard"} |

## Runs

| run_id | method | dataset | seed | cost | status |
|---|---|---|---|---|---|
| R0001 | baseline | easy | 1 | 2.0 | planned |
| R0002 | baseline | easy | 2 | 2.0 | planned |
| R0003 | baseline | easy | 3 | 2.0 | planned |
| R0004 | baseline | hard | 1 | 2.0 | planned |
| R0005 | baseline | hard | 2 | 2.0 | planned |
| R0006 | baseline | hard | 3 | 2.0 | planned |
| R0007 | method_b | easy | 1 | 2.0 | planned |
| R0008 | method_b | easy | 2 | 2.0 | planned |
| R0009 | method_b | easy | 3 | 2.0 | planned |
| R0010 | method_b | hard | 1 | 2.0 | planned |
| R0011 | method_b | hard | 2 | 2.0 | planned |
| R0012 | method_b | hard | 3 | 2.0 | planned |
| R0013 | ablation_a | easy | 1 | 2.0 | planned |
| R0014 | ablation_a | easy | 2 | 2.0 | planned |
| R0015 | ablation_a | easy | 3 | 2.0 | planned |
| R0016 | ablation_a | hard | 1 | 2.0 | planned |
| R0017 | ablation_a | hard | 2 | 2.0 | planned |
| R0018 | ablation_a | hard | 3 | 2.0 | planned |
