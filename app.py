from __future__ import annotations

import json
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.parse_requirement import apply_overrides, parse_requirement_text
from src.simulink_export import export_selected_topology
from src.topology_generate import generate_candidate_topologies
from src.topology_rank import recommend_topologies
from src.topology_search import load_topology_library, search_topologies


DATA_DIR = ROOT / "data"
OUTPUT_DIR = ROOT / "outputs"
LIBRARY_PATH = DATA_DIR / "topology_library.json"
COMPONENT_LIBRARY_PATH = DATA_DIR / "component_library.json"
DEFAULT_REQUIREMENT_TEXT = (
    "设计一个输入 400V、输出 48V、功率 2kW、隔离型、高可靠的数字电源单机拓扑。"
    "要求效率不低于 92%，具备稳态与瞬态仿真能力。"
)
MODEL_NAME_PREFIX = "digital_power_unit"
PIPELINE_STEPS = [
    "需求解析",
    "历史检索",
    "分流判断",
    "候选生成",
    "Top3 推荐",
    "Simulink 导出",
]
PRESET_SCENARIOS = {
    "隔离 2kW 48V 基准方案": {
        "text": DEFAULT_REQUIREMENT_TEXT,
        "topology_type": "isolated_dc_dc",
        "reliability": "high",
    },
    "高压大功率双向母线": {
        "text": (
            "设计一个输入 540V、输出 270V、功率 5kW、隔离型、高可靠数字电源单机拓扑，"
            "需要兼顾高效率、强动态响应和可扩展控制接口。"
        ),
        "topology_type": "isolated_dc_dc",
        "reliability": "high",
    },
    "非隔离服务器电源支路": {
        "text": (
            "设计一个输入 48V、输出 12V、功率 1.5kW、非隔离型数字电源单机拓扑，"
            "要求效率不低于 95%，适合稳态和瞬态联合仿真。"
        ),
        "topology_type": "non_isolated_dc_dc",
        "reliability": "high",
    },
    "轻量快速验证方案": {
        "text": (
            "设计一个输入 28V、输出 5V、功率 300W、非隔离数字电源单机拓扑，"
            "优先结构简单、低成本、便于快速验证。"
        ),
        "topology_type": "non_isolated_dc_dc",
        "reliability": "medium",
    },
}


def write_json(path: Path, payload: dict | list) -> None:
    path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def write_markdown(path: Path, text: str) -> None:
    path.write_text(text, encoding="utf-8")


def topology_to_graphviz(topology: dict) -> str:
    node_lookup = {node["id"]: node["name"] for node in topology["nodes"]}
    lane_groups: dict[str, list[dict]] = {}
    lane_color = {
        "control": "#e0f2fe",
        "upper": "#fef3c7",
        "main": "#f8fafc",
        "lower": "#fee2e2",
        "sense": "#dcfce7",
        "feedback": "#ede9fe",
    }
    node_style = {
        "Source": {"shape": "box", "color": "#0f766e"},
        "Controller": {"shape": "component", "color": "#2563eb"},
        "PWM": {"shape": "component", "color": "#2563eb"},
        "InterleavedPWM": {"shape": "component", "color": "#2563eb"},
        "PhaseShiftPWM": {"shape": "component", "color": "#2563eb"},
        "GateDriver": {"shape": "box3d", "color": "#1d4ed8"},
        "Transformer": {"shape": "hexagon", "color": "#15803d"},
        "FullBridge": {"shape": "diamond", "color": "#b45309"},
        "HalfBridge": {"shape": "diamond", "color": "#b45309"},
        "PrimaryBridge": {"shape": "diamond", "color": "#b45309"},
        "SecondaryBridge": {"shape": "diamond", "color": "#b45309"},
        "BuckStage": {"shape": "diamond", "color": "#b45309"},
        "BoostStage": {"shape": "diamond", "color": "#b45309"},
        "PhaseLeg": {"shape": "diamond", "color": "#b45309"},
        "Rectifier": {"shape": "trapezium", "color": "#b91c1c"},
        "SynchronousRectifier": {"shape": "trapezium", "color": "#b91c1c"},
        "OutputInductor": {"shape": "oval", "color": "#7c3aed"},
        "BoostInductor": {"shape": "oval", "color": "#7c3aed"},
        "ResonantInductor": {"shape": "oval", "color": "#7c3aed"},
        "OutputCapacitor": {"shape": "oval", "color": "#6b7280"},
        "DCLinkCap": {"shape": "oval", "color": "#6b7280"},
        "ResonantCapacitor": {"shape": "oval", "color": "#6b7280"},
        "VoltageSense": {"shape": "note", "color": "#047857"},
        "CurrentSense": {"shape": "note", "color": "#047857"},
        "Feedback": {"shape": "parallelogram", "color": "#7c3aed"},
        "Load": {"shape": "folder", "color": "#334155"},
    }
    for node in topology["nodes"]:
        lane_groups.setdefault(node.get("lane", "main"), []).append(node)
    lines = [
        "digraph Topology {",
        'rankdir="LR";',
        'graph [pad="0.3", nodesep="0.35", ranksep="0.6"];',
        'node [shape="box", style="rounded,filled", color="#2e5b7b", fontname="Helvetica"];',
        'edge [color="#456b86", penwidth=1.2];',
    ]
    for lane, nodes in lane_groups.items():
        lines.append(f'subgraph "cluster_{lane}" {{')
        lines.append('style="rounded,dashed";')
        lines.append('color="#cbd5e1";')
        lines.append(f'label="{lane}";')
        for node in nodes:
            fill = lane_color.get(lane, "#f8fbff")
            style = node_style.get(node["type"], {"shape": "box", "color": "#2e5b7b"})
            lines.append(
                f'"{node["name"]}" [label="{node["name"]}\\n({node["type"]})", fillcolor="{fill}", shape="{style["shape"]}", color="{style["color"]}"];'
            )
        lines.append("}")
    for edge in topology["edges"]:
        src_name = node_lookup[edge["from"]]
        dst_name = node_lookup[edge["to"]]
        src_node = next(node for node in topology["nodes"] if node["id"] == edge["from"])
        dst_node = next(node for node in topology["nodes"] if node["id"] == edge["to"])
        src_lane = src_node.get("lane", "main")
        dst_lane = dst_node.get("lane", "main")
        edge_attrs: list[str] = []
        if "sense" in {src_lane, dst_lane}:
            edge_attrs.append('style="dashed"')
            edge_attrs.append('color="#15803d"')
        elif "feedback" in {src_lane, dst_lane} or "control" in {src_lane, dst_lane}:
            edge_attrs.append('style="bold"')
            edge_attrs.append('color="#2563eb"')
        else:
            edge_attrs.append('color="#9a3412"')
        attr_text = " [" + ", ".join(edge_attrs) + "]" if edge_attrs else ""
        lines.append(f'"{src_name}" -> "{dst_name}"{attr_text};')
    lines.append("}")
    return "\n".join(lines)


def build_delivery_card(result: dict) -> str:
    status_text = "已生成 .slx 工程文件" if result.get("slx_exists") else "仅生成 MATLAB 建模脚本"
    return f"""
    <div class="delivery-card">
      <div class="delivery-header">
        <div class="delivery-icon">.slx</div>
        <div>
          <div class="delivery-title">Simulink 可执行工程文件</div>
          <div class="delivery-caption">{status_text}</div>
        </div>
      </div>
      <div class="delivery-body">
        <p><strong>交付内容：</strong>标准化工程文件（digital_power_unit*.slx）</p>
        <p><strong>模型结构：</strong>控制器 / 功率级 / 测量模块 / 反馈链路 / 负载</p>
        <p><strong>运行能力：</strong>支持稳态仿真、瞬态仿真、参数扫频验证</p>
        <p><strong>导出方式：</strong>MATLAB 脚本自动装配 + Simulink 工程保存</p>
      </div>
      <div class="delivery-tag">输出标准化数字电源单机工程文件</div>
    </div>
    """


def topology_signature(topology: dict) -> dict:
    lane_counts: dict[str, int] = {}
    type_counts: dict[str, int] = {}
    out_degree: dict[str, int] = {node["id"]: 0 for node in topology["nodes"]}
    in_degree: dict[str, int] = {node["id"]: 0 for node in topology["nodes"]}
    for node in topology["nodes"]:
        lane = node.get("lane", "main")
        lane_counts[lane] = lane_counts.get(lane, 0) + 1
        node_type = node["type"]
        type_counts[node_type] = type_counts.get(node_type, 0) + 1
    for edge in topology["edges"]:
        out_degree[edge["from"]] += 1
        in_degree[edge["to"]] += 1

    branching_nodes = [
        next(node["name"] for node in topology["nodes"] if node["id"] == node_id)
        for node_id, degree in out_degree.items()
        if degree > 1
    ]
    merge_nodes = [
        next(node["name"] for node in topology["nodes"] if node["id"] == node_id)
        for node_id, degree in in_degree.items()
        if degree > 1
    ]
    main_path_names = [
        node["name"]
        for node in sorted(
            [node for node in topology["nodes"] if node.get("lane", "main") == "main"],
            key=lambda item: int(item.get("column", 0)),
        )
    ]
    return {
        "lane_counts": lane_counts,
        "type_counts": type_counts,
        "branching_nodes": branching_nodes,
        "merge_nodes": merge_nodes,
        "main_path_names": main_path_names,
    }


def build_executive_summary(result: dict) -> str:
    route_map = {
        "library_match": "历史库复用",
        "rule_generation": "规则生成/GNN 原型链路",
    }
    selected = result["recommendation"]["selected_topology"]
    export_result = result["export_result"]
    return (
        f"系统已完成从需求到工程导出的闭环。当前采用“{route_map.get(result['recommendation']['route'], result['recommendation']['route'])}”"
        f"路线，最终选定 {selected['name']} 作为 Top1 方案，推荐分 {selected['score']:.3f}。"
        f"Simulink 导出状态为 {export_result['status']}，"
        f"{'已生成 .slx 文件。' if export_result['slx_exists'] else '当前保留 MATLAB 建模脚本。'}"
    )


def build_report_markdown(result: dict) -> str:
    requirement = result["requirement"]
    selected = result["recommendation"]["selected_topology"]
    export_result = result["export_result"]
    top3_lines = []
    for topology in result["recommendation"]["top3"]:
        top3_lines.append(
            f"- {topology['rank_label']} | {topology['name']} | score={topology['score']:.3f} | {topology['selection_reason']}"
        )
    report = f"""# 数字电源单机 Demo 运行报告

生成时间：{datetime.now(timezone.utc).isoformat()}

## 1. 需求摘要

- 输入电压：{requirement['input_voltage']} V
- 输出电压：{requirement['output_voltage']} V
- 功率：{requirement['power']} W
- 拓扑类型：{requirement['topology_type']}
- 可靠性：{requirement['reliability']}
- 效率下限：{requirement['efficiency_min']:.2%}
- 仿真要求：{", ".join(requirement['simulation_requirements'])}

## 2. 路由结果

- 执行路径：{result['recommendation']['route']}
- 历史库是否命中：{result['search_result']['matched']}
- 历史命中阈值：{result['search_result']['threshold']}

## 3. Top3 推荐

{chr(10).join(top3_lines)}

## 4. Top1 方案

- 名称：{selected['name']}
- 来源：{selected['source']}
- 说明：{selected['selection_reason']}
- 节点数：{len(selected['nodes'])}
- 边数：{len(selected['edges'])}

## 5. Simulink 导出

- 状态：{export_result['status']}
- 脚本路径：{export_result['script_path']}
- 工程路径：{export_result['slx_path']}
- 是否存在 `.slx`：{export_result['slx_exists']}

## 6. 结论

{build_executive_summary(result)}
"""
    return report


def build_bundle(result: dict) -> Path:
    bundle_path = OUTPUT_DIR / "demo_bundle.zip"
    report_path = OUTPUT_DIR / "summary_report.md"
    with zipfile.ZipFile(bundle_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for path in [
            OUTPUT_DIR / "parsed_requirement.json",
            OUTPUT_DIR / "top3_topologies.json",
            OUTPUT_DIR / "selected_topology.json",
            OUTPUT_DIR / "run_log.json",
            OUTPUT_DIR / "build_simulink_model.m",
            report_path,
        ]:
            if path.exists():
                archive.write(path, arcname=path.name)
        slx_path = Path(result["export_result"]["slx_path"])
        if slx_path.exists():
            archive.write(slx_path, arcname=slx_path.name)
    return bundle_path


def make_model_name(requirement: dict, topology: dict) -> str:
    output_voltage = requirement["output_voltage"]
    power_kw = max(1, round(requirement["power"] / 1000))
    topo_stub = topology["id"].replace("topo_", "").replace("gen_", "")
    return f"{MODEL_NAME_PREFIX}_{topo_stub}_{output_voltage}v_{power_kw}kw"


def run_pipeline(requirement: dict) -> dict:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    write_json(OUTPUT_DIR / "parsed_requirement.json", requirement)

    library = load_topology_library(LIBRARY_PATH)
    search_result = search_topologies(requirement, library)
    generated = generate_candidate_topologies(requirement)
    recommendation = recommend_topologies(search_result, generated)

    write_json(OUTPUT_DIR / "top3_topologies.json", recommendation["top3"])
    write_json(OUTPUT_DIR / "selected_topology.json", recommendation["selected_topology"])

    model_name = make_model_name(requirement, recommendation["selected_topology"])
    export_result = export_selected_topology(
        recommendation["selected_topology"],
        COMPONENT_LIBRARY_PATH,
        OUTPUT_DIR,
        model_name=model_name,
    )

    log_payload = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "route": recommendation["route"],
        "matched_history": search_result["matched"],
        "matlab_status": export_result["status"],
        "slx_exists": export_result["slx_exists"],
        "selected_topology": recommendation["selected_topology"]["name"],
        "model_name": model_name,
        "top3_scores": {
            item["rank_label"]: item["score"] for item in recommendation["top3"]
        },
    }
    if export_result.get("returncode") is not None:
        log_payload["matlab_returncode"] = export_result["returncode"]
    if export_result.get("stdout"):
        log_payload["matlab_stdout_preview"] = export_result["stdout"][-1500:]
    if export_result.get("stderr"):
        log_payload["matlab_stderr_preview"] = export_result["stderr"][-1500:]

    write_json(OUTPUT_DIR / "run_log.json", log_payload)
    result = {
        "requirement": requirement,
        "search_result": search_result,
        "generated": generated,
        "recommendation": recommendation,
        "export_result": export_result,
        "log": log_payload,
    }
    report_text = build_report_markdown(result)
    write_markdown(OUTPUT_DIR / "summary_report.md", report_text)
    bundle_path = build_bundle(result)
    result["report_text"] = report_text
    result["bundle_path"] = bundle_path.as_posix()
    return result


def inject_styles() -> None:
    st.markdown(
        """
        <style>
        .stApp {
          background:
            radial-gradient(circle at top right, rgba(15, 118, 110, 0.10), transparent 25%),
            radial-gradient(circle at 0% 10%, rgba(37, 99, 235, 0.10), transparent 28%),
            linear-gradient(180deg, #f6f8fb 0%, #eef3f8 100%);
          color: #12202f;
        }
        .hero {
          padding: 1.55rem 1.7rem;
          border-radius: 18px;
          background: linear-gradient(135deg, rgba(15,23,42,0.97), rgba(14,116,144,0.94));
          color: #eff6ff;
          box-shadow: 0 18px 45px rgba(15, 23, 42, 0.18);
          margin-bottom: 1rem;
        }
        .hero-grid {
          display: grid;
          grid-template-columns: 1.7fr 1fr;
          gap: 0.9rem;
          align-items: end;
        }
        .hero-panel {
          background: rgba(255,255,255,0.08);
          border: 1px solid rgba(255,255,255,0.10);
          border-radius: 14px;
          padding: 0.9rem 1rem;
        }
        .step-shell, .surface-card {
          background: rgba(255,255,255,0.78);
          border: 1px solid rgba(148, 163, 184, 0.18);
          border-radius: 14px;
          padding: 1rem 1rem 0.7rem 1rem;
          box-shadow: 0 12px 28px rgba(15, 23, 42, 0.07);
          margin-bottom: 1rem;
          backdrop-filter: blur(10px);
        }
        .section-kicker {
          text-transform: uppercase;
          letter-spacing: 0.08em;
          color: #0f766e;
          font-size: 0.75rem;
          font-weight: 700;
        }
        .metric-strip {
          display: grid;
          grid-template-columns: repeat(4, minmax(0, 1fr));
          gap: 0.75rem;
          margin-top: 0.8rem;
        }
        .metric-card {
          background: linear-gradient(180deg, #ffffff 0%, #f8fbff 100%);
          border: 1px solid rgba(59, 130, 246, 0.10);
          border-radius: 12px;
          padding: 0.85rem;
        }
        .metric-label {
          color: #516172;
          font-size: 0.82rem;
        }
        .metric-value {
          font-size: 1.35rem;
          font-weight: 700;
          color: #102a43;
          margin-top: 0.2rem;
        }
        .journey {
          display: grid;
          grid-template-columns: repeat(6, minmax(0, 1fr));
          gap: 0.6rem;
          margin-top: 0.75rem;
        }
        .journey-step {
          border-radius: 12px;
          padding: 0.75rem;
          background: #f8fafc;
          border: 1px solid rgba(148, 163, 184, 0.18);
          min-height: 84px;
        }
        .journey-step.active {
          background: linear-gradient(180deg, #dbeafe 0%, #eff6ff 100%);
          border-color: rgba(59, 130, 246, 0.35);
        }
        .journey-index {
          font-size: 0.72rem;
          color: #475569;
          margin-bottom: 0.2rem;
        }
        .journey-title {
          font-weight: 700;
          color: #0f172a;
        }
        .journey-note {
          font-size: 0.8rem;
          color: #475569;
          margin-top: 0.25rem;
        }
        .delivery-card {
          background: linear-gradient(180deg, #ffffff 0%, #f3f9ff 100%);
          border-radius: 18px;
          border: 1px solid rgba(14, 116, 144, 0.16);
          padding: 1.2rem;
          box-shadow: 0 12px 30px rgba(14, 116, 144, 0.10);
        }
        .delivery-header {
          display: flex;
          gap: 0.9rem;
          align-items: center;
        }
        .delivery-icon {
          font-size: 2.3rem;
          font-weight: 800;
          color: #0b6fb8;
          letter-spacing: 0.08em;
        }
        .delivery-title {
          font-size: 1.05rem;
          font-weight: 700;
          color: #0f172a;
        }
        .delivery-caption {
          color: #516172;
          margin-top: 0.18rem;
        }
        .delivery-body {
          margin-top: 0.8rem;
          line-height: 1.55;
          color: #173042;
        }
        .delivery-tag {
          margin-top: 0.8rem;
          display: inline-block;
          padding: 0.3rem 0.65rem;
          border-radius: 999px;
          background: #dbeafe;
          color: #1d4ed8;
          font-size: 0.85rem;
        }
        .badge {
          display: inline-block;
          padding: 0.2rem 0.55rem;
          border-radius: 999px;
          background: #e2e8f0;
          color: #334155;
          font-size: 0.78rem;
          font-weight: 600;
          margin-right: 0.4rem;
        }
        .badge.good {
          background: #dcfce7;
          color: #166534;
        }
        .badge.warn {
          background: #fef3c7;
          color: #92400e;
        }
        .badge.info {
          background: #dbeafe;
          color: #1d4ed8;
        }
        @media (max-width: 900px) {
          .hero-grid, .metric-strip, .journey {
            grid-template-columns: 1fr;
          }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_metric_card(label: str, value: str, caption: str = "") -> None:
    st.markdown(
        f"""
        <div class="metric-card">
          <div class="metric-label">{label}</div>
          <div class="metric-value">{value}</div>
          <div class="metric-label">{caption}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_journey(result: dict) -> None:
    matched = result["search_result"]["matched"]
    route = result["recommendation"]["route"]
    notes = [
        f"{result['requirement']['input_voltage']}V -> {result['requirement']['output_voltage']}V",
        f"历史库 {len(result['search_result']['ranked'])} 条样本已评分",
        "命中成熟拓扑" if matched else "切换到新拓扑生成",
        f"{len(result['generated'])} 个候选模板已校验",
        f"Top1: {result['recommendation']['selected_topology']['name']}",
        result["export_result"]["status"],
    ]
    active_index = 6 if result["export_result"]["status"] else 5
    journey_cols = st.columns(6)
    for column, index, title, note in zip(journey_cols, range(1, 7), PIPELINE_STEPS, notes):
        active = "active" if index <= active_index else ""
        with column:
            st.markdown(
                f"""
                <div class="journey-step {active}">
                  <div class="journey-index">Step {index}</div>
                  <div class="journey-title">{title}</div>
                  <div class="journey-note">{note}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )
    st.caption(
        f"当前执行路线：{'历史库复用' if route == 'library_match' else '规则生成 / GNN 原型'}。"
    )


def render_topology_detail(topology: dict, compact: bool = False) -> None:
    st.markdown(f"**{topology['rank_label']} · {topology['name']}**")
    badges = [
        f'<span class="badge info">{topology["source"]}</span>',
        f'<span class="badge good">score {topology["score"]:.3f}</span>',
        f'<span class="badge">{topology["type"]}</span>',
    ]
    st.markdown("".join(badges), unsafe_allow_html=True)
    st.caption(topology["selection_reason"])
    lane_summary = ", ".join(sorted(set(node.get("lane", "main") for node in topology["nodes"])))
    st.caption(f"节点 {len(topology['nodes'])} · 连线 {len(topology['edges'])} · 分层 {lane_summary}")
    signature = topology_signature(topology)
    st.markdown(
        f"主功率路径：`{' -> '.join(signature['main_path_names'])}`"
    )
    summary_cols = st.columns(2)
    with summary_cols[0]:
        st.dataframe(
            [{"layer": key, "count": value} for key, value in sorted(signature["lane_counts"].items())],
            use_container_width=True,
            hide_index=True,
        )
    with summary_cols[1]:
        st.dataframe(
            [
                {"feature": "分支节点", "value": ", ".join(signature["branching_nodes"]) or "-"},
                {"feature": "汇合节点", "value": ", ".join(signature["merge_nodes"]) or "-"},
                {
                    "feature": "关键器件",
                    "value": ", ".join(
                        name
                        for name, count in sorted(signature["type_counts"].items())
                        if count and name
                        not in {"Source", "Controller", "Feedback", "Load", "VoltageSense", "CurrentSense", "Measurement"}
                    )[:80]
                    or "-",
                },
            ],
            use_container_width=True,
            hide_index=True,
        )
    try:
        st.graphviz_chart(topology_to_graphviz(topology), use_container_width=True)
    except Exception:
        st.json({"nodes": topology["nodes"], "edges": topology["edges"]})
    metrics = topology.get("metrics", {})
    if metrics:
        st.dataframe(
            [
                {"metric": "可靠性", "value": metrics["reliability_score"]},
                {"metric": "效率", "value": metrics["efficiency_score"]},
                {"metric": "复用度", "value": metrics["reuse_score"]},
                {"metric": "复杂度惩罚", "value": metrics["complexity_penalty"]},
            ],
            use_container_width=True,
            hide_index=True,
        )
    if not compact:
        with st.expander("查看拓扑 JSON", expanded=False):
            st.json(topology)


def render_library_rankings(result: dict) -> None:
    ranked = result["search_result"]["ranked"][:8]
    rows = []
    for item in ranked:
        breakdown = item.get("score_breakdown", {})
        rows.append(
            {
                "拓扑名称": item["name"],
                "总分": item["match_score"],
                "输入电压": breakdown.get("input_voltage", 0.0),
                "输出电压": breakdown.get("output_voltage", 0.0),
                "功率": breakdown.get("power", 0.0),
                "类型": breakdown.get("topology_type", 0.0),
                "可靠性": breakdown.get("reliability", 0.0),
                "效率": breakdown.get("efficiency", 0.0),
            }
        )
    st.dataframe(rows, use_container_width=True, hide_index=True)


def render_generated_candidates(result: dict) -> None:
    generated_rows = []
    for item in result["generated"]:
        validation = item["validation"]
        generated_rows.append(
            {
                "候选拓扑": item["name"],
                "主链路完整": validation["main_path_complete"],
                "反馈闭环完整": validation["feedback_path_complete"],
                "整体连通": validation["connected"],
                "是否有效": validation["is_valid"],
                "说明": item["selection_reason"],
            }
        )
    st.dataframe(generated_rows, use_container_width=True, hide_index=True)


def render_export_section(result: dict) -> None:
    export_result = result["export_result"]
    if export_result["slx_exists"]:
        st.success(f"已成功生成：{export_result['slx_path']}")
    elif export_result["status"] == "matlab_unavailable":
        st.error("未找到 MATLAB 可执行文件，已保留 MATLAB 建模脚本与中间结果。")
    else:
        st.error("MATLAB 建模脚本已生成，但 `.slx` 产出失败，请查看日志。")

    st.markdown(build_delivery_card(export_result), unsafe_allow_html=True)
    cols = st.columns(2)
    with cols[0]:
        st.code(export_result["script_path"], language="text")
    with cols[1]:
        st.code(export_result["slx_path"], language="text")
    if export_result.get("stdout"):
        st.text_area("MATLAB 日志摘要", export_result["stdout"][-2400:], height=220)
    if export_result.get("stderr"):
        st.text_area("MATLAB 错误/警告摘要", export_result["stderr"][-1200:], height=160)


def init_state() -> None:
    if "preset_name" not in st.session_state:
        st.session_state["preset_name"] = next(iter(PRESET_SCENARIOS))
    if "requirement_text" not in st.session_state:
        st.session_state["requirement_text"] = PRESET_SCENARIOS[st.session_state["preset_name"]]["text"]


def apply_preset(preset_name: str) -> None:
    st.session_state["preset_name"] = preset_name
    st.session_state["requirement_text"] = PRESET_SCENARIOS[preset_name]["text"]


def main() -> None:
    st.set_page_config(
        page_title="数字电源单机 Demo",
        page_icon=":material/electrical_services:",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    inject_styles()
    init_state()

    st.markdown(
        """
        <div class="hero">
          <div class="hero-grid">
            <div>
              <div class="section-kicker">Digital Power Demo Workbench</div>
              <h1>数字电源单机拓扑智能推荐与 Simulink 自动建模 Demo</h1>
              <p>把“需求约束 -> 历史检索 -> 新拓扑生成 -> Top3 推荐 -> Simulink 自动导出”放到同一个演示台里，适合直接做汇报和现场演示。</p>
            </div>
            <div class="hero-panel">
              <div><span class="badge good">历史拓扑优先</span><span class="badge info">规则生成/GNN 原型</span></div>
              <p style="margin-top:0.65rem;">当前版本强化了候选对比、路由解释、工程交付和报告打包，不再只是简单跑一个按钮流程。</p>
            </div>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    with st.sidebar:
        st.markdown("## 场景配置")
        preset_name = st.selectbox(
            "预置方案",
            options=list(PRESET_SCENARIOS.keys()),
            index=list(PRESET_SCENARIOS.keys()).index(st.session_state["preset_name"]),
        )
        if preset_name != st.session_state["preset_name"]:
            apply_preset(preset_name)

        st.markdown("## 工程说明")
        st.caption("推荐先选择场景，再微调约束，然后运行完整链路。")
        st.markdown(
            "- 历史拓扑库检索\n- 规则生成候选\n- Top3 排序与解释\n- MATLAB 脚本与 .slx 导出\n- 报告与交付包整理"
        )

    with st.container():
        st.markdown('<div class="step-shell">', unsafe_allow_html=True)
        st.markdown("## Step 1：任务需求与约束设定")
        requirement_text = st.text_area(
            "任务需求",
            key="requirement_text",
            height=130,
            help="支持中文或英文描述，系统会自动抽取电压、功率、效率、可靠性与仿真要求。",
        )
        parsed_preview = parse_requirement_text(requirement_text)
        cols = st.columns(4)
        with cols[0]:
            input_voltage = st.number_input("输入电压 (V)", min_value=1, value=parsed_preview["input_voltage"])
        with cols[1]:
            output_voltage = st.number_input("输出电压 (V)", min_value=1, value=parsed_preview["output_voltage"])
        with cols[2]:
            power = st.number_input("额定功率 (W)", min_value=1, value=parsed_preview["power"], step=100)
        with cols[3]:
            efficiency_min = st.number_input(
                "效率下限",
                min_value=0.50,
                max_value=0.999,
                value=float(parsed_preview["efficiency_min"]),
                step=0.01,
                format="%.2f",
            )
        cols = st.columns(3)
        with cols[0]:
            topology_type = st.selectbox(
                "拓扑类型",
                ["isolated_dc_dc", "non_isolated_dc_dc"],
                index=0 if parsed_preview["topology_type"] == "isolated_dc_dc" else 1,
            )
        with cols[1]:
            reliability = st.selectbox(
                "可靠性等级",
                ["high", "medium", "low"],
                index=["high", "medium", "low"].index(parsed_preview["reliability"]),
            )
        with cols[2]:
            simulation_requirements = st.multiselect(
                "仿真要求",
                ["steady_state", "transient"],
                default=parsed_preview["simulation_requirements"],
            )

        run_clicked = st.button("运行复杂 Demo", type="primary", use_container_width=True)
        st.markdown("</div>", unsafe_allow_html=True)

    if run_clicked:
        overrides = {
            "input_voltage": input_voltage,
            "output_voltage": output_voltage,
            "power": power,
            "topology_type": topology_type,
            "reliability": reliability,
            "efficiency_min": efficiency_min,
            "simulation_requirements": simulation_requirements or parsed_preview["simulation_requirements"],
        }
        requirement = apply_overrides(parsed_preview, overrides)
        result = run_pipeline(requirement)
        st.session_state["pipeline_result"] = result

    result = st.session_state.get("pipeline_result")
    if not result:
        st.info("点击“运行复杂 Demo”后，这里会展示完整链路、候选对比、导出物和打包报告。")
        return

    st.markdown('<div class="surface-card">', unsafe_allow_html=True)
    st.markdown("## 总览")
    st.markdown(build_executive_summary(result))
    st.markdown(
        """
        <div class="metric-strip">
        """,
        unsafe_allow_html=True,
    )
    metric_cols = st.columns(4)
    with metric_cols[0]:
        render_metric_card("执行路线", "历史复用" if result["recommendation"]["route"] == "library_match" else "新拓扑生成")
    with metric_cols[1]:
        render_metric_card("Top1 分数", f"{result['recommendation']['selected_topology']['score']:.3f}")
    with metric_cols[2]:
        render_metric_card("候选拓扑数", str(len(result["generated"])))
    with metric_cols[3]:
        render_metric_card("导出状态", result["export_result"]["status"])
    st.markdown("</div>", unsafe_allow_html=True)
    render_journey(result)
    st.markdown("</div>", unsafe_allow_html=True)

    tabs = st.tabs(["需求与路由", "历史检索", "候选与 Top3", "Simulink 导出", "报告与交付"])

    with tabs[0]:
        st.markdown("### 需求结构化结果")
        left, right = st.columns([1, 1])
        with left:
            st.json(result["requirement"])
        with right:
            route_badge = "good" if result["search_result"]["matched"] else "warn"
            st.markdown(
                f'<span class="badge {route_badge}">matched={result["search_result"]["matched"]}</span>'
                f'<span class="badge info">route={result["recommendation"]["route"]}</span>',
                unsafe_allow_html=True,
            )
            st.markdown(
                """
                系统先根据输入需求进行结构化约束建模，再优先检索历史拓扑库。
                如果没有达到阈值的成熟拓扑，就切换到规则生成/GNN 原型链路。
                """
            )
            st.metric("历史检索阈值", result["search_result"]["threshold"])
            st.metric("历史库样本数", len(result["search_result"]["ranked"]))

    with tabs[1]:
        st.markdown("### 历史拓扑检索面板")
        render_library_rankings(result)
        top_history = result["search_result"]["ranked"][0]
        with st.expander("最相近历史拓扑详情", expanded=True):
            st.markdown(f"**{top_history['name']}**")
            st.caption(f"匹配分 {top_history['match_score']:.3f}")
            try:
                st.graphviz_chart(topology_to_graphviz(top_history), use_container_width=True)
            except Exception:
                st.json(top_history)

    with tabs[2]:
        st.markdown("### 生成候选与 Top3 推荐")
        st.caption("这一阶段只展示抽象节点-边关系，不展示物理电路图。")
        render_generated_candidates(result)
        top_cols = st.columns(3)
        for column, topology in zip(top_cols, result["recommendation"]["top3"]):
            with column:
                render_topology_detail(topology, compact=True)

    with tabs[3]:
        st.markdown("### Simulink 工程导出")
        render_export_section(result)

    with tabs[4]:
        st.markdown("### 报告与交付")
        st.text_area("自动生成汇总报告", result["report_text"], height=420)
        bundle_path = Path(result["bundle_path"])
        report_path = OUTPUT_DIR / "summary_report.md"
        cols = st.columns(3)
        with cols[0]:
            st.download_button(
                "下载 summary_report.md",
                data=report_path.read_text(encoding="utf-8"),
                file_name="summary_report.md",
                mime="text/markdown",
                use_container_width=True,
            )
        with cols[1]:
            st.download_button(
                "下载 run_log.json",
                data=json.dumps(result["log"], ensure_ascii=False, indent=2),
                file_name="run_log.json",
                mime="application/json",
                use_container_width=True,
            )
        with cols[2]:
            if bundle_path.exists():
                st.download_button(
                    "下载交付打包 ZIP",
                    data=bundle_path.read_bytes(),
                    file_name=bundle_path.name,
                    mime="application/zip",
                    use_container_width=True,
                )
        st.markdown("#### 输出文件清单")
        output_rows = []
        for path in sorted(OUTPUT_DIR.glob("*")):
            output_rows.append(
                {
                    "文件名": path.name,
                    "大小 (KB)": round(path.stat().st_size / 1024, 2),
                    "路径": path.as_posix(),
                }
            )
        st.dataframe(output_rows, use_container_width=True, hide_index=True)


if __name__ == "__main__":
    main()
