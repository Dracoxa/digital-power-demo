# Digital Power Demo

这是一个面向数字电源单机方案设计的演示原型，目标是把以下链路放到同一个可运行工作台中：

1. 自然语言任务需求解析
2. 历史拓扑库检索与匹配
3. 无命中时的规则生成 / GNN 原型候选生成
4. Top3 拓扑推荐与解释
5. MATLAB 脚本生成与 Simulink `.slx` 导出
6. 报告、日志与交付包输出

## 目录结构

```text
digital_power_demo/
├── app.py
├── README.md
├── data/
│   ├── component_library.json
│   └── topology_library.json
├── outputs/
│   ├── build_simulink_model.m
│   ├── parsed_requirement.json
│   ├── run_log.json
│   ├── selected_topology.json
│   ├── summary_report.md
│   └── top3_topologies.json
└── src/
    ├── parse_requirement.py
    ├── simulink_export.py
    ├── topology_generate.py
    ├── topology_rank.py
    └── topology_search.py
```

## 运行方式

在 `digital_power_demo` 目录下执行：

```bash
streamlit run app.py
```

默认会启动一个更完整的演示台界面，支持：

- 预置场景切换
- 需求约束微调
- 历史检索评分展示
- 生成候选有效性校验
- Top3 方案图结构展示
- Simulink 导出结果查看
- 自动生成汇总报告和 ZIP 打包

## 输出说明

每次运行后，`outputs/` 目录会更新以下核心文件：

- `parsed_requirement.json`：结构化需求
- `top3_topologies.json`：Top3 推荐结果
- `selected_topology.json`：选中的 Top1 方案
- `build_simulink_model.m`：MATLAB 自动建模脚本
- `summary_report.md`：自动生成的汇总报告
- `demo_bundle.zip`：便于交付的打包文件

如果本机存在 MATLAB 可执行文件，还会尝试直接生成对应的 `.slx` 工程文件。
