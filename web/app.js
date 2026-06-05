const pipelineSteps = [
  "需求解析",
  "历史检索",
  "分流判断",
  "候选生成",
  "Top3 推荐",
  "Simulink 导出",
];

const scenarios = [
  {
    id: "isolated-2kw",
    title: "隔离 2kW 48V 方案",
    summary: "围绕历史库优先和隔离型主功率链路，展示成熟拓扑复用到导出的完整闭环。",
    description:
      "这版场景强调历史拓扑库命中后的优先复用，再将 Top1 映射成可导出的 Simulink 工程，适合汇报“先复用、再生成”的主线逻辑。",
    route: "library_match",
    routeLabel: "历史库复用",
    matched: true,
    threshold: 0.78,
    requirement: {
      inputVoltage: 400,
      outputVoltage: 48,
      power: 2000,
      efficiencyMin: 0.92,
      topologyType: "isolated_dc_dc",
      reliability: "high",
      simulation: "steady_state, transient",
    },
    historyRanking: [
      { name: "LLC Resonant Converter", score: 0.942, note: "高效率隔离型，适合 48V 母线输出" },
      { name: "Dual Active Bridge", score: 0.919, note: "双向母线潜力强，动态响应优秀" },
      { name: "Phase-Shift Full Bridge", score: 0.903, note: "高功率成熟方案，工程经验丰富" },
    ],
    top3: [
      {
        rank: "Top1",
        name: "LLC Resonant Converter",
        source: "library",
        score: 0.942,
        type: "isolated_dc_dc",
        reason: "历史成熟度高，谐振腔与整流链路适合当前功率密度目标。",
        metrics: { reliability: 0.96, efficiency: 0.97, reuse: 0.91, complexity: 0.42 },
        topology: {
          lanes: ["control", "upper", "main", "sense", "feedback"],
          nodes: [
            { id: "n0", name: "Source", type: "Source", lane: "main", column: 0 },
            { id: "n1", name: "InputBridge", type: "FullBridge", lane: "upper", column: 1 },
            { id: "n2", name: "LLC Resonant Tank", type: "ResonantInductor", lane: "main", column: 2 },
            { id: "n3", name: "HF Transformer", type: "Transformer", lane: "main", column: 3 },
            { id: "n4", name: "Sync Rectifier", type: "SynchronousRectifier", lane: "main", column: 4 },
            { id: "n5", name: "Output Filter", type: "OutputCapacitor", lane: "main", column: 5 },
            { id: "n6", name: "Load", type: "Load", lane: "main", column: 6 },
            { id: "n7", name: "LLC Controller", type: "Controller", lane: "control", column: 1 },
            { id: "n8", name: "PhaseShift PWM", type: "PhaseShiftPWM", lane: "control", column: 2 },
            { id: "n9", name: "VoltageSense", type: "VoltageSense", lane: "sense", column: 5 },
            { id: "n10", name: "CurrentSense", type: "CurrentSense", lane: "sense", column: 4 },
            { id: "n11", name: "Feedback", type: "Feedback", lane: "feedback", column: 2 },
          ],
          edges: [
            { from: "n0", to: "n1" },
            { from: "n1", to: "n2" },
            { from: "n2", to: "n3" },
            { from: "n3", to: "n4" },
            { from: "n4", to: "n5" },
            { from: "n5", to: "n6" },
            { from: "n7", to: "n8" },
            { from: "n8", to: "n1" },
            { from: "n9", to: "n11" },
            { from: "n10", to: "n11" },
            { from: "n11", to: "n7" },
          ],
        },
      },
      {
        rank: "Top2",
        name: "Dual Active Bridge",
        source: "library",
        score: 0.919,
        type: "isolated_dc_dc",
        reason: "桥臂对称，利于双向能量流和后续扩展控制接口。",
        metrics: { reliability: 0.93, efficiency: 0.94, reuse: 0.88, complexity: 0.53 },
        topology: {
          lanes: ["control", "upper", "main", "sense", "feedback"],
          nodes: [
            { id: "n0", name: "Source", type: "Source", lane: "main", column: 0 },
            { id: "n1", name: "Primary Bridge", type: "PrimaryBridge", lane: "upper", column: 1 },
            { id: "n2", name: "Transformer", type: "Transformer", lane: "main", column: 2 },
            { id: "n3", name: "Secondary Bridge", type: "SecondaryBridge", lane: "upper", column: 3 },
            { id: "n4", name: "BiDir Filter", type: "BidirectionalFilter", lane: "main", column: 4 },
            { id: "n5", name: "Load", type: "Load", lane: "main", column: 5 },
            { id: "n6", name: "DAB Controller", type: "Controller", lane: "control", column: 1 },
            { id: "n7", name: "Phase Control", type: "PhaseShiftPWM", lane: "control", column: 2 },
            { id: "n8", name: "BusSense", type: "VoltageSense", lane: "sense", column: 4 },
            { id: "n9", name: "Feedback", type: "Feedback", lane: "feedback", column: 2 },
          ],
          edges: [
            { from: "n0", to: "n1" },
            { from: "n1", to: "n2" },
            { from: "n2", to: "n3" },
            { from: "n3", to: "n4" },
            { from: "n4", to: "n5" },
            { from: "n6", to: "n7" },
            { from: "n7", to: "n1" },
            { from: "n7", to: "n3" },
            { from: "n8", to: "n9" },
            { from: "n9", to: "n6" },
          ],
        },
      },
      {
        rank: "Top3",
        name: "Phase-Shift Full Bridge",
        source: "library",
        score: 0.903,
        type: "isolated_dc_dc",
        reason: "高功率经验丰富，控制回路成熟，适合稳态与瞬态联合仿真。",
        metrics: { reliability: 0.94, efficiency: 0.9, reuse: 0.86, complexity: 0.51 },
        topology: {
          lanes: ["control", "upper", "main", "sense", "feedback"],
          nodes: [
            { id: "n0", name: "Source", type: "Source", lane: "main", column: 0 },
            { id: "n1", name: "Phase Bridge", type: "FullBridge", lane: "upper", column: 1 },
            { id: "n2", name: "Transformer", type: "Transformer", lane: "main", column: 2 },
            { id: "n3", name: "Rectifier", type: "Rectifier", lane: "main", column: 3 },
            { id: "n4", name: "Output Inductor", type: "OutputInductor", lane: "main", column: 4 },
            { id: "n5", name: "Output Capacitor", type: "OutputCapacitor", lane: "main", column: 5 },
            { id: "n6", name: "Load", type: "Load", lane: "main", column: 6 },
            { id: "n7", name: "PSFB Controller", type: "Controller", lane: "control", column: 1 },
            { id: "n8", name: "PWM Driver", type: "PhaseShiftPWM", lane: "control", column: 2 },
            { id: "n9", name: "VoltageSense", type: "VoltageSense", lane: "sense", column: 5 },
            { id: "n10", name: "Feedback", type: "Feedback", lane: "feedback", column: 2 },
          ],
          edges: [
            { from: "n0", to: "n1" },
            { from: "n1", to: "n2" },
            { from: "n2", to: "n3" },
            { from: "n3", to: "n4" },
            { from: "n4", to: "n5" },
            { from: "n5", to: "n6" },
            { from: "n7", to: "n8" },
            { from: "n8", to: "n1" },
            { from: "n9", to: "n10" },
            { from: "n10", to: "n7" },
          ],
        },
      },
    ],
    artifacts: [
      {
        title: "Simulink 工程",
        note: "已导出隔离型主方案，适合进一步演示控制和功率级分层。",
        path: "/Users/chacex/Documents/matlab/digital_power_demo/outputs/digital_power_unit_003_48v_2kw.slx",
        badge: "success",
      },
      {
        title: "MATLAB 建模脚本",
        note: "保留自动装配脚本，便于同事复现导出逻辑。",
        path: "/Users/chacex/Documents/matlab/digital_power_demo/outputs/build_simulink_model.m",
        badge: "script",
      },
      {
        title: "Top3 结果",
        note: "包含排名、推荐分和节点边结构信息。",
        path: "/Users/chacex/Documents/matlab/digital_power_demo/outputs/top3_topologies.json",
        badge: "json",
      },
      {
        title: "汇总报告",
        note: "适合做口头同步时的材料索引。",
        path: "/Users/chacex/Documents/matlab/digital_power_demo/outputs/summary_report.md",
        badge: "report",
      },
    ],
    report:
      "这条路线强调“先检索、后生成”的工程边界。当前场景已命中历史成熟拓扑，Top1 采用 LLC Resonant Converter，并已经完成导出链路验证。网页版本更适合讲清楚为什么选它、为什么不是另外两个，以及最终交付是什么。",
  },
  {
    id: "buck-300w",
    title: "非隔离 300W 快速验证",
    summary: "围绕规则生成与 GNN 原型替代链路，展示 Top3 的结构差异和导出结果。",
    description:
      "这版场景重点不是历史复用，而是无命中时如何落到规则生成 / GNN 原型链路，并给出结构明显不同的 Top3 候选。",
    route: "rule_generation",
    routeLabel: "规则生成 / GNN 原型",
    matched: false,
    threshold: 0.78,
    requirement: {
      inputVoltage: 28,
      outputVoltage: 5,
      power: 300,
      efficiencyMin: 0.92,
      topologyType: "non_isolated_dc_dc",
      reliability: "medium",
      simulation: "steady_state, transient",
    },
    historyRanking: [
      { name: "Historic Buck Prototype", score: 0.702, note: "相近但未达到复用阈值" },
      { name: "Historic Forward Variant", score: 0.644, note: "拓扑类型与功率目标偏离" },
      { name: "Historic Boost Branch", score: 0.611, note: "输出方向不匹配，作为候选参考" },
    ],
    top3: [
      {
        rank: "Top1",
        name: "Generated Synchronous Buck Converter",
        source: "generated",
        score: 0.851,
        type: "non_isolated_dc_dc",
        reason: "非隔离降压主线，输入侧与输出侧测量清晰分离。",
        metrics: { reliability: 0.94, efficiency: 0.93, reuse: 0.66, complexity: 0.36 },
        topology: {
          lanes: ["control", "upper", "main", "sense", "feedback"],
          nodes: [
            { id: "n0", name: "Source", type: "Source", lane: "main", column: 0 },
            { id: "n1", name: "EMI Filter", type: "EMIFilter", lane: "main", column: 1 },
            { id: "n2", name: "BusSense", type: "VoltageSense", lane: "sense", column: 1 },
            { id: "n3", name: "Controller", type: "Controller", lane: "control", column: 2 },
            { id: "n4", name: "Buck PWM", type: "PWM", lane: "control", column: 3 },
            { id: "n5", name: "Gate Driver", type: "GateDriver", lane: "control", column: 4 },
            { id: "n6", name: "Buck Switch", type: "BuckStage", lane: "main", column: 4 },
            { id: "n7", name: "Output Inductor", type: "OutputInductor", lane: "main", column: 5 },
            { id: "n8", name: "Output Capacitor", type: "OutputCapacitor", lane: "upper", column: 6 },
            { id: "n9", name: "CurrentSense", type: "CurrentSense", lane: "sense", column: 5 },
            { id: "n10", name: "VoltageSense", type: "VoltageSense", lane: "sense", column: 6 },
            { id: "n11", name: "Feedback", type: "Feedback", lane: "feedback", column: 3 },
            { id: "n12", name: "Load", type: "Load", lane: "main", column: 7 },
          ],
          edges: [
            { from: "n0", to: "n1" },
            { from: "n1", to: "n6" },
            { from: "n1", to: "n2" },
            { from: "n3", to: "n4" },
            { from: "n4", to: "n5" },
            { from: "n5", to: "n6" },
            { from: "n6", to: "n7" },
            { from: "n7", to: "n8" },
            { from: "n8", to: "n12" },
            { from: "n7", to: "n9" },
            { from: "n8", to: "n10" },
            { from: "n9", to: "n11" },
            { from: "n10", to: "n11" },
            { from: "n2", to: "n3" },
            { from: "n11", to: "n3" },
          ],
        },
      },
      {
        rank: "Top2",
        name: "Generated Interleaved Buck Converter",
        source: "generated",
        score: 0.827,
        type: "non_isolated_dc_dc",
        reason: "双相降压结构，适合演示分支节点、汇合节点和均流测量。",
        metrics: { reliability: 0.92, efficiency: 0.95, reuse: 0.61, complexity: 0.47 },
        topology: {
          lanes: ["control", "upper", "main", "lower", "sense", "feedback"],
          nodes: [
            { id: "n0", name: "Source", type: "Source", lane: "main", column: 0 },
            { id: "n1", name: "EMI Filter", type: "EMIFilter", lane: "main", column: 1 },
            { id: "n2", name: "Controller", type: "Controller", lane: "control", column: 2 },
            { id: "n3", name: "Interleave PWM", type: "InterleavedPWM", lane: "control", column: 3 },
            { id: "n4", name: "Phase A Driver", type: "GateDriver", lane: "upper", column: 4 },
            { id: "n5", name: "Phase A Leg", type: "PhaseLeg", lane: "upper", column: 5 },
            { id: "n6", name: "Phase A Inductor", type: "OutputInductor", lane: "upper", column: 6 },
            { id: "n7", name: "Phase B Driver", type: "GateDriver", lane: "lower", column: 4 },
            { id: "n8", name: "Phase B Leg", type: "PhaseLeg", lane: "lower", column: 5 },
            { id: "n9", name: "Phase B Inductor", type: "OutputInductor", lane: "lower", column: 6 },
            { id: "n10", name: "Output Combiner", type: "OutputCombiner", lane: "main", column: 7 },
            { id: "n11", name: "Output Capacitor", type: "OutputCapacitor", lane: "main", column: 8 },
            { id: "n12", name: "Load", type: "Load", lane: "main", column: 9 },
            { id: "n13", name: "CurrentSense A", type: "CurrentSense", lane: "sense", column: 6 },
            { id: "n14", name: "CurrentSense B", type: "CurrentSense", lane: "sense", column: 7 },
            { id: "n15", name: "Feedback", type: "Feedback", lane: "feedback", column: 3 },
          ],
          edges: [
            { from: "n0", to: "n1" },
            { from: "n1", to: "n5" },
            { from: "n1", to: "n8" },
            { from: "n2", to: "n3" },
            { from: "n3", to: "n4" },
            { from: "n3", to: "n7" },
            { from: "n4", to: "n5" },
            { from: "n7", to: "n8" },
            { from: "n5", to: "n6" },
            { from: "n8", to: "n9" },
            { from: "n6", to: "n10" },
            { from: "n9", to: "n10" },
            { from: "n10", to: "n11" },
            { from: "n11", to: "n12" },
            { from: "n6", to: "n13" },
            { from: "n9", to: "n14" },
            { from: "n13", to: "n15" },
            { from: "n14", to: "n15" },
            { from: "n15", to: "n2" },
          ],
        },
      },
      {
        rank: "Top3",
        name: "Generated Boost Converter",
        source: "generated",
        score: 0.809,
        type: "non_isolated_dc_dc",
        reason: "主回路方向明确，适合对比 Buck 的能量传递和控制位置差异。",
        metrics: { reliability: 0.88, efficiency: 0.89, reuse: 0.59, complexity: 0.34 },
        topology: {
          lanes: ["control", "upper", "main", "sense", "feedback"],
          nodes: [
            { id: "n0", name: "Source", type: "Source", lane: "main", column: 0 },
            { id: "n1", name: "EMI Filter", type: "EMIFilter", lane: "main", column: 1 },
            { id: "n2", name: "Controller", type: "Controller", lane: "control", column: 2 },
            { id: "n3", name: "Boost PWM", type: "PWM", lane: "control", column: 3 },
            { id: "n4", name: "Gate Driver", type: "GateDriver", lane: "control", column: 4 },
            { id: "n5", name: "Boost Inductor", type: "BoostInductor", lane: "main", column: 2 },
            { id: "n6", name: "Boost Switch", type: "BoostStage", lane: "upper", column: 4 },
            { id: "n7", name: "Boost Diode", type: "BoostDiode", lane: "main", column: 5 },
            { id: "n8", name: "Output Capacitor", type: "OutputCapacitor", lane: "main", column: 6 },
            { id: "n9", name: "Load", type: "Load", lane: "main", column: 7 },
            { id: "n10", name: "VoltageSense", type: "VoltageSense", lane: "sense", column: 6 },
            { id: "n11", name: "CurrentSense", type: "CurrentSense", lane: "sense", column: 5 },
            { id: "n12", name: "Feedback", type: "Feedback", lane: "feedback", column: 3 },
          ],
          edges: [
            { from: "n0", to: "n1" },
            { from: "n1", to: "n5" },
            { from: "n5", to: "n6" },
            { from: "n5", to: "n7" },
            { from: "n2", to: "n3" },
            { from: "n3", to: "n4" },
            { from: "n4", to: "n6" },
            { from: "n7", to: "n8" },
            { from: "n8", to: "n9" },
            { from: "n7", to: "n11" },
            { from: "n8", to: "n10" },
            { from: "n11", to: "n12" },
            { from: "n10", to: "n12" },
            { from: "n12", to: "n2" },
          ],
        },
      },
    ],
    artifacts: [
      {
        title: "Simulink 工程",
        note: "最新 Buck 方案已成功导出，适合快速演示闭环是否跑通。",
        path: "/Users/chacex/Documents/matlab/digital_power_demo/outputs/digital_power_unit_buck_5v_1kw.slx",
        badge: "success",
      },
      {
        title: "运行日志",
        note: "包含 route、Top3 分数和 MATLAB 返回状态。",
        path: "/Users/chacex/Documents/matlab/digital_power_demo/outputs/run_log.json",
        badge: "json",
      },
      {
        title: "Top3 结果",
        note: "可以直接向同事说明三种候选的结构差异。",
        path: "/Users/chacex/Documents/matlab/digital_power_demo/outputs/top3_topologies.json",
        badge: "json",
      },
      {
        title: "汇总报告",
        note: "适合在同步时快速念口径，不用再现场拼话术。",
        path: "/Users/chacex/Documents/matlab/digital_power_demo/outputs/summary_report.md",
        badge: "report",
      },
    ],
    report:
      "这条路线最适合解释“为什么 Top3 不能长得一样”。当前网页把 Buck、Interleaved Buck、Boost 放在同一层对比，并把分支节点、汇合节点和控制链条都可视化出来，能明显看出它们不是同骨架换名字。",
  },
];

const laneColors = {
  control: "#60a5fa",
  upper: "#fbbf24",
  main: "#2dd4bf",
  lower: "#fb7185",
  sense: "#86efac",
  feedback: "#c084fc",
};

const typeShapes = {
  Source: "rect",
  Controller: "rect",
  PWM: "rect",
  InterleavedPWM: "rect",
  PhaseShiftPWM: "rect",
  GateDriver: "rect",
  OutputInductor: "pill",
  BoostInductor: "pill",
  ResonantInductor: "pill",
  OutputCapacitor: "pill",
  BidirectionalFilter: "pill",
  Transformer: "hex",
  FullBridge: "diamond",
  PrimaryBridge: "diamond",
  SecondaryBridge: "diamond",
  BuckStage: "diamond",
  BoostStage: "diamond",
  PhaseLeg: "diamond",
  Rectifier: "diamond",
  SynchronousRectifier: "diamond",
  OutputCombiner: "hex",
  Feedback: "rect",
  Load: "rect",
  VoltageSense: "tag",
  CurrentSense: "tag",
  EMIFilter: "pill",
  BoostDiode: "diamond",
};

const state = { scenarioIndex: 0 };

function metricPercent(value, invert = false) {
  const normalized = invert ? 1 - value : value;
  return `${Math.max(0, Math.min(100, Math.round(normalized * 100)))}%`;
}

function makePill(label, tone = "info") {
  return `<span class="pill ${tone}">${label}</span>`;
}

function laneY(lane) {
  const order = ["control", "upper", "main", "lower", "sense", "feedback"];
  const index = order.indexOf(lane);
  return 46 + Math.max(index, 0) * 44;
}

function columnX(column, maxColumn) {
  return 74 + (column / Math.max(maxColumn, 1)) * 530;
}

function shapeMarkup(node, x, y, color) {
  const shape = typeShapes[node.type] || "rect";
  if (shape === "diamond") {
    return `<polygon points="${x},${y - 18} ${x + 26},${y} ${x},${y + 18} ${x - 26},${y}" fill="rgba(255,255,255,0.04)" stroke="${color}" stroke-width="1.4"></polygon>`;
  }
  if (shape === "hex") {
    return `<polygon points="${x - 28},${y} ${x - 16},${y - 18} ${x + 16},${y - 18} ${x + 28},${y} ${x + 16},${y + 18} ${x - 16},${y + 18}" fill="rgba(255,255,255,0.04)" stroke="${color}" stroke-width="1.4"></polygon>`;
  }
  if (shape === "pill") {
    return `<rect x="${x - 30}" y="${y - 16}" width="60" height="32" rx="16" fill="rgba(255,255,255,0.04)" stroke="${color}" stroke-width="1.4"></rect>`;
  }
  if (shape === "tag") {
    return `<path d="M ${x - 28} ${y - 16} L ${x + 16} ${y - 16} L ${x + 28} ${y} L ${x + 16} ${y + 16} L ${x - 28} ${y + 16} Z" fill="rgba(255,255,255,0.04)" stroke="${color}" stroke-width="1.4"></path>`;
  }
  return `<rect x="${x - 34}" y="${y - 18}" width="68" height="36" rx="12" fill="rgba(255,255,255,0.04)" stroke="${color}" stroke-width="1.4"></rect>`;
}

function renderTopologySvg(topology, large = false) {
  const width = 700;
  const height = large ? 320 : 260;
  const maxColumn = Math.max(...topology.nodes.map((node) => node.column));
  const nodeMap = new Map();
  topology.nodes.forEach((node) => {
    nodeMap.set(node.id, {
      ...node,
      x: columnX(node.column, maxColumn),
      y: laneY(node.lane),
    });
  });

  const laneLabels = [...new Set(topology.nodes.map((node) => node.lane))].map((lane) => {
    return `<text x="18" y="${laneY(lane) + 4}" class="lane-label">${lane}</text>`;
  });

  const laneLines = [...new Set(topology.nodes.map((node) => node.lane))].map((lane) => {
    const y = laneY(lane);
    return `<line x1="64" y1="${y}" x2="${width - 18}" y2="${y}" stroke="rgba(255,255,255,0.07)" stroke-dasharray="5 7"></line>`;
  });

  const edges = topology.edges.map((edge) => {
    const source = nodeMap.get(edge.from);
    const target = nodeMap.get(edge.to);
    const sameLane = source.lane === target.lane;
    const ctrlEdge = source.lane === "control" || target.lane === "control" || source.lane === "feedback" || target.lane === "feedback";
    const senseEdge = source.lane === "sense" || target.lane === "sense";
    const stroke = senseEdge ? "#86efac" : ctrlEdge ? "#9ec8ff" : "#f7b955";
    const dash = senseEdge ? 'stroke-dasharray="4 5"' : "";
    const midX = sameLane ? (source.x + target.x) / 2 : source.x + (target.x - source.x) * 0.45;
    const d = `M ${source.x + 24} ${source.y} C ${midX} ${source.y}, ${midX} ${target.y}, ${target.x - 24} ${target.y}`;
    return `<path d="${d}" fill="none" stroke="${stroke}" stroke-width="${ctrlEdge ? 2 : 1.6}" ${dash}></path>`;
  });

  const nodes = topology.nodes.map((node) => {
    const computed = nodeMap.get(node.id);
    const color = laneColors[node.lane] || "#d1d5db";
    return `
      <g>
        ${shapeMarkup(node, computed.x, computed.y, color)}
        <text x="${computed.x}" y="${computed.y - 2}" class="node-label" text-anchor="middle">${node.name}</text>
        <text x="${computed.x}" y="${computed.y + 12}" class="node-type" text-anchor="middle">${node.type}</text>
      </g>
    `;
  });

  return `
    <svg viewBox="0 0 ${width} ${height}" role="img" aria-label="${topology.name || 'topology'}">
      ${laneLines.join("")}
      ${laneLabels.join("")}
      ${edges.join("")}
      ${nodes.join("")}
    </svg>
  `;
}

function renderScenarioList() {
  const list = document.getElementById("scenarioList");
  list.innerHTML = scenarios
    .map(
      (scenario, index) => `
        <button class="scenario-button ${index === state.scenarioIndex ? "active" : ""}" type="button" data-index="${index}">
          <strong>${scenario.title}</strong>
          <span>${scenario.summary}</span>
        </button>
      `,
    )
    .join("");

  list.querySelectorAll(".scenario-button").forEach((button) => {
    button.addEventListener("click", () => {
      state.scenarioIndex = Number(button.dataset.index);
      render();
    });
  });
}

function renderHero(scenario) {
  document.getElementById("heroTitle").textContent = scenario.title;
  document.getElementById("heroDescription").textContent = scenario.description;
  document.getElementById("heroMetrics").innerHTML = [
    ["执行路线", scenario.routeLabel],
    ["Top1 推荐分", scenario.top3[0].score.toFixed(3)],
    ["候选拓扑数", String(scenario.top3.length)],
    ["导出状态", "success"],
  ]
    .map(
      ([label, value]) => `
        <div class="hero-metric">
          <span>${label}</span>
          <strong>${value}</strong>
        </div>
      `,
    )
    .join("");
}

function renderConstraints(scenario) {
  const req = scenario.requirement;
  document.getElementById("routeBadge").className = `route-badge ${scenario.matched ? "good" : "warn"}`;
  document.getElementById("routeBadge").textContent = scenario.routeLabel;
  document.getElementById("constraintGrid").innerHTML = [
    ["输入电压", `${req.inputVoltage} V`],
    ["输出电压", `${req.outputVoltage} V`],
    ["额定功率", `${req.power} W`],
    ["效率下限", `${Math.round(req.efficiencyMin * 100)}%`],
    ["拓扑类型", req.topologyType],
    ["可靠性", req.reliability],
    ["仿真要求", req.simulation],
    ["命中阈值", String(scenario.threshold)],
  ]
    .map(
      ([label, value]) => `
        <div class="constraint-card">
          <div class="constraint-label">${label}</div>
          <div class="constraint-value">${value}</div>
        </div>
      `,
    )
    .join("");

  document.getElementById("pipelineRibbon").innerHTML = pipelineSteps
    .map((step, index) => {
      const notes = [
        `${req.inputVoltage}V -> ${req.outputVoltage}V`,
        `${scenario.historyRanking.length} 条样本参与评分`,
        scenario.matched ? "命中成熟拓扑" : "切换生成链路",
        `${scenario.top3.length} 个候选进入对比`,
        scenario.top3[0].name,
        "生成 .slx 与脚本",
      ];
      return `
        <div class="ribbon-step active">
          <strong>Step ${index + 1} · ${step}</strong>
          <span>${notes[index]}</span>
        </div>
      `;
    })
    .join("");
}

function renderHistory(scenario) {
  document.getElementById("historyRanking").innerHTML = scenario.historyRanking
    .map(
      (item) => `
        <div class="history-item">
          <div>
            <strong>${item.name}</strong>
            <small>${item.note}</small>
          </div>
          <div class="score-chip">${item.score.toFixed(3)}</div>
        </div>
      `,
    )
    .join("");
}

function renderTop1(scenario) {
  const top1 = scenario.top3[0];
  document.getElementById("top1Summary").innerHTML = `
    <div class="summary-card">
      <span>来源</span>
      <strong>${top1.source}</strong>
    </div>
    <div class="summary-card">
      <span>结构类型</span>
      <strong>${top1.type}</strong>
    </div>
    <div class="summary-card">
      <span>主说明</span>
      <strong>${top1.reason}</strong>
    </div>
  `;
  document.getElementById("top1Topology").innerHTML = renderTopologySvg(top1.topology, true);
  document.getElementById("top1Metrics").innerHTML = [
    ["可靠性", top1.metrics.reliability, false],
    ["效率", top1.metrics.efficiency, false],
    ["复用度", top1.metrics.reuse, false],
    ["复杂度", top1.metrics.complexity, true],
  ]
    .map(
      ([label, value, invert]) => `
        <div class="metric-bar-row">
          <strong>${label}</strong>
          <div class="metric-track"><div class="metric-fill" style="width:${metricPercent(value, invert)}"></div></div>
          <span>${Number(value).toFixed(2)}</span>
        </div>
      `,
    )
    .join("");
}

function renderTopologies(scenario) {
  document.getElementById("topologyCards").innerHTML = scenario.top3
    .map((item) => {
      const laneSet = [...new Set(item.topology.nodes.map((node) => node.lane))];
      return `
        <article class="topology-card">
          <div class="topology-card-header">
            <div>
              <div>${makePill(item.rank, "info")} ${makePill(item.source, item.source === "library" ? "good" : "warn")}</div>
              <h4>${item.name}</h4>
            </div>
            <div class="score-chip">${item.score.toFixed(3)}</div>
          </div>
          <div class="topology-meta">
            ${item.reason}<br />
            节点 ${item.topology.nodes.length} · 连线 ${item.topology.edges.length} · 分层 ${laneSet.join(", ")}
          </div>
          <div class="topology-stage">${renderTopologySvg(item.topology)}</div>
        </article>
      `;
    })
    .join("");
}

function renderArtifacts(scenario) {
  document.getElementById("artifactGrid").innerHTML = scenario.artifacts
    .map((artifact) => {
      const tone = artifact.badge === "success" ? "good" : artifact.badge === "report" ? "warn" : "info";
      return `
        <div class="artifact-card">
          ${makePill(artifact.badge, tone)}
          <strong>${artifact.title}</strong>
          <p>${artifact.note}</p>
          <code class="artifact-path">${artifact.path}</code>
        </div>
      `;
    })
    .join("");
}

function renderReport(scenario) {
  document.getElementById("reportBlock").textContent = scenario.report;
}

function attachScrollActions() {
  document.getElementById("focusTop1Button").onclick = () => {
    document.getElementById("top1Panel").scrollIntoView({ behavior: "smooth", block: "start" });
  };
  document.getElementById("focusExportButton").onclick = () => {
    document.getElementById("exportPanel").scrollIntoView({ behavior: "smooth", block: "start" });
  };
}

function render() {
  const scenario = scenarios[state.scenarioIndex];
  renderScenarioList();
  renderHero(scenario);
  renderConstraints(scenario);
  renderHistory(scenario);
  renderTop1(scenario);
  renderTopologies(scenario);
  renderArtifacts(scenario);
  renderReport(scenario);
  attachScrollActions();
}

render();
