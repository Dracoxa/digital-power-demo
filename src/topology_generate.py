"""Rule-based topology generation utilities."""

from __future__ import annotations

from collections import defaultdict, deque
from copy import deepcopy


NodeSpec = dict[str, str | int]
EdgeSpec = tuple[str, str]


TEMPLATES = [
    {
        "id": "gen_active_clamp_forward",
        "name": "Generated Active Clamp Forward",
        "type": "isolated_dc_dc",
        "nodes": [
            {"name": "Source", "type": "Source", "lane": "main", "column": 0},
            {"name": "EMIFilter", "type": "EMIFilter", "lane": "main", "column": 1},
            {"name": "Controller", "type": "Controller", "lane": "control", "column": 2},
            {"name": "ForwardPWM", "type": "PWM", "lane": "control", "column": 3},
            {"name": "GateDriver", "type": "GateDriver", "lane": "control", "column": 4},
            {"name": "MainSwitch", "type": "ForwardSwitch", "lane": "main", "column": 4},
            {"name": "ClampCapacitor", "type": "DCLinkCap", "lane": "upper", "column": 5},
            {"name": "ClampSwitch", "type": "ClampStage", "lane": "upper", "column": 6},
            {"name": "HFTransformer", "type": "Transformer", "lane": "main", "column": 6},
            {"name": "OutputRectifier", "type": "Rectifier", "lane": "main", "column": 7},
            {"name": "OutputFilter", "type": "LCFilter", "lane": "main", "column": 8},
            {"name": "VoltageSense", "type": "VoltageSense", "lane": "sense", "column": 8},
            {"name": "Feedback", "type": "Feedback", "lane": "feedback", "column": 3},
            {"name": "Load", "type": "Load", "lane": "main", "column": 9}
        ],
        "edges": [
            ("Source", "EMIFilter"),
            ("EMIFilter", "MainSwitch"),
            ("Controller", "ForwardPWM"),
            ("ForwardPWM", "GateDriver"),
            ("GateDriver", "MainSwitch"),
            ("GateDriver", "ClampSwitch"),
            ("MainSwitch", "HFTransformer"),
            ("MainSwitch", "ClampCapacitor"),
            ("ClampCapacitor", "ClampSwitch"),
            ("ClampSwitch", "HFTransformer"),
            ("HFTransformer", "OutputRectifier"),
            ("OutputRectifier", "OutputFilter"),
            ("OutputFilter", "Load"),
            ("OutputFilter", "VoltageSense"),
            ("VoltageSense", "Feedback"),
            ("Feedback", "Controller")
        ],
        "metrics": {
            "reliability_score": 0.9,
            "efficiency_score": 0.92,
            "reuse_score": 0.57,
            "complexity_penalty": 0.5
        },
        "selection_reason": "有源钳位支路显式展开，兼顾效率与器件应力控制"
    },
    {
        "id": "gen_two_switch_forward",
        "name": "Generated Two-Switch Forward",
        "type": "isolated_dc_dc",
        "nodes": [
            {"name": "Source", "type": "Source", "lane": "main", "column": 0},
            {"name": "InputFilter", "type": "EMIFilter", "lane": "main", "column": 1},
            {"name": "Controller", "type": "Controller", "lane": "control", "column": 2},
            {"name": "ForwardPWM", "type": "PWM", "lane": "control", "column": 3},
            {"name": "DriverA", "type": "GateDriver", "lane": "control", "column": 4},
            {"name": "DriverB", "type": "GateDriver", "lane": "control", "column": 4},
            {"name": "PrimarySwitchA", "type": "ForwardSwitch", "lane": "upper", "column": 5},
            {"name": "PrimarySwitchB", "type": "ForwardSwitch", "lane": "lower", "column": 5},
            {"name": "ResetPath", "type": "ClampStage", "lane": "upper", "column": 6},
            {"name": "HFTransformer", "type": "Transformer", "lane": "main", "column": 6},
            {"name": "SyncRectifier", "type": "SynchronousRectifier", "lane": "main", "column": 7},
            {"name": "OutputFilter", "type": "LCFilter", "lane": "main", "column": 8},
            {"name": "CurrentSense", "type": "CurrentSense", "lane": "sense", "column": 7},
            {"name": "VoltageSense", "type": "VoltageSense", "lane": "sense", "column": 8},
            {"name": "Feedback", "type": "Feedback", "lane": "feedback", "column": 3},
            {"name": "Load", "type": "Load", "lane": "main", "column": 9}
        ],
        "edges": [
            ("Source", "InputFilter"),
            ("InputFilter", "PrimarySwitchA"),
            ("InputFilter", "PrimarySwitchB"),
            ("Controller", "ForwardPWM"),
            ("ForwardPWM", "DriverA"),
            ("ForwardPWM", "DriverB"),
            ("DriverA", "PrimarySwitchA"),
            ("DriverB", "PrimarySwitchB"),
            ("PrimarySwitchA", "HFTransformer"),
            ("PrimarySwitchB", "HFTransformer"),
            ("PrimarySwitchA", "ResetPath"),
            ("PrimarySwitchB", "ResetPath"),
            ("ResetPath", "HFTransformer"),
            ("HFTransformer", "SyncRectifier"),
            ("SyncRectifier", "OutputFilter"),
            ("OutputFilter", "Load"),
            ("SyncRectifier", "CurrentSense"),
            ("OutputFilter", "VoltageSense"),
            ("CurrentSense", "Feedback"),
            ("VoltageSense", "Feedback"),
            ("Feedback", "Controller")
        ],
        "metrics": {
            "reliability_score": 0.91,
            "efficiency_score": 0.93,
            "reuse_score": 0.59,
            "complexity_penalty": 0.48
        },
        "selection_reason": "双开关前向结构与复位路径分开，主功率链路更完整"
    },
    {
        "id": "gen_psfb",
        "name": "Generated Phase-Shift Full Bridge",
        "type": "isolated_dc_dc",
        "nodes": [
            {"name": "Source", "type": "Source", "lane": "main", "column": 0},
            {"name": "InputBridge", "type": "InputBridge", "lane": "main", "column": 1},
            {"name": "DCLinkCap", "type": "DCLinkCap", "lane": "upper", "column": 2},
            {"name": "Controller", "type": "Controller", "lane": "control", "column": 2},
            {"name": "PhaseShiftPWM", "type": "PhaseShiftPWM", "lane": "control", "column": 3},
            {"name": "GateDriverPrimary", "type": "GateDriver", "lane": "control", "column": 4},
            {"name": "LeadingLeg", "type": "FullBridge", "lane": "upper", "column": 4},
            {"name": "LaggingLeg", "type": "FullBridge", "lane": "lower", "column": 4},
            {"name": "HFTransformer", "type": "Transformer", "lane": "main", "column": 5},
            {"name": "SyncRectifier", "type": "SynchronousRectifier", "lane": "main", "column": 6},
            {"name": "OutputFilter", "type": "LCFilter", "lane": "main", "column": 7},
            {"name": "VoltageSense", "type": "VoltageSense", "lane": "sense", "column": 7},
            {"name": "CurrentSense", "type": "CurrentSense", "lane": "sense", "column": 6},
            {"name": "Feedback", "type": "Feedback", "lane": "feedback", "column": 3},
            {"name": "Load", "type": "Load", "lane": "main", "column": 8},
        ],
        "edges": [
            ("Source", "InputBridge"),
            ("InputBridge", "LeadingLeg"),
            ("InputBridge", "LaggingLeg"),
            ("InputBridge", "DCLinkCap"),
            ("Controller", "PhaseShiftPWM"),
            ("PhaseShiftPWM", "GateDriverPrimary"),
            ("GateDriverPrimary", "LeadingLeg"),
            ("GateDriverPrimary", "LaggingLeg"),
            ("LeadingLeg", "HFTransformer"),
            ("LaggingLeg", "HFTransformer"),
            ("HFTransformer", "SyncRectifier"),
            ("SyncRectifier", "OutputFilter"),
            ("OutputFilter", "Load"),
            ("OutputFilter", "VoltageSense"),
            ("SyncRectifier", "CurrentSense"),
            ("VoltageSense", "Feedback"),
            ("CurrentSense", "Feedback"),
            ("Feedback", "Controller"),
        ],
        "metrics": {
            "reliability_score": 0.96,
            "efficiency_score": 0.93,
            "reuse_score": 0.62,
            "complexity_penalty": 0.54,
        },
        "selection_reason": "可靠性优先，桥臂与整流环节分层明确",
    },
    {
        "id": "gen_llc",
        "name": "Generated LLC Resonant Converter",
        "type": "isolated_dc_dc",
        "nodes": [
            {"name": "Source", "type": "Source", "lane": "main", "column": 0},
            {"name": "EMIFilter", "type": "EMIFilter", "lane": "main", "column": 1},
            {"name": "Controller", "type": "Controller", "lane": "control", "column": 2},
            {"name": "ResonantPWM", "type": "PWM", "lane": "control", "column": 3},
            {"name": "GateDriver", "type": "GateDriver", "lane": "control", "column": 4},
            {"name": "HalfBridge", "type": "HalfBridge", "lane": "main", "column": 4},
            {"name": "ResonantInductor", "type": "ResonantInductor", "lane": "upper", "column": 5},
            {"name": "ResonantCapacitor", "type": "ResonantCapacitor", "lane": "lower", "column": 5},
            {"name": "HFTransformer", "type": "Transformer", "lane": "main", "column": 6},
            {"name": "MagnetizingBranch", "type": "MagnetizingBranch", "lane": "upper", "column": 6},
            {"name": "SyncRectifier", "type": "SynchronousRectifier", "lane": "main", "column": 7},
            {"name": "OutputFilter", "type": "LCFilter", "lane": "main", "column": 8},
            {"name": "VoltageSense", "type": "VoltageSense", "lane": "sense", "column": 8},
            {"name": "Feedback", "type": "Feedback", "lane": "feedback", "column": 3},
            {"name": "Load", "type": "Load", "lane": "main", "column": 9},
        ],
        "edges": [
            ("Source", "EMIFilter"),
            ("EMIFilter", "HalfBridge"),
            ("Controller", "ResonantPWM"),
            ("ResonantPWM", "GateDriver"),
            ("GateDriver", "HalfBridge"),
            ("HalfBridge", "ResonantInductor"),
            ("HalfBridge", "ResonantCapacitor"),
            ("ResonantInductor", "HFTransformer"),
            ("ResonantCapacitor", "HFTransformer"),
            ("ResonantInductor", "MagnetizingBranch"),
            ("MagnetizingBranch", "HFTransformer"),
            ("HFTransformer", "SyncRectifier"),
            ("SyncRectifier", "OutputFilter"),
            ("OutputFilter", "Load"),
            ("OutputFilter", "VoltageSense"),
            ("VoltageSense", "Feedback"),
            ("Feedback", "Controller"),
        ],
        "metrics": {
            "reliability_score": 0.90,
            "efficiency_score": 0.97,
            "reuse_score": 0.58,
            "complexity_penalty": 0.56,
        },
        "selection_reason": "效率优先，谐振支路与磁化支路显式展开",
    },
    {
        "id": "gen_dab",
        "name": "Generated Dual Active Bridge",
        "type": "isolated_dc_dc",
        "nodes": [
            {"name": "Source", "type": "Source", "lane": "main", "column": 0},
            {"name": "InputFilter", "type": "EMIFilter", "lane": "main", "column": 1},
            {"name": "Controller", "type": "Controller", "lane": "control", "column": 2},
            {"name": "PrimaryPWM", "type": "PWM", "lane": "control", "column": 3},
            {"name": "SecondaryPWM", "type": "InterleavedPWM", "lane": "control", "column": 4},
            {"name": "PrimaryDriver", "type": "GateDriver", "lane": "control", "column": 3},
            {"name": "SecondaryDriver", "type": "GateDriver", "lane": "control", "column": 4},
            {"name": "PrimaryBridge", "type": "PrimaryBridge", "lane": "upper", "column": 5},
            {"name": "HFTransformer", "type": "Transformer", "lane": "main", "column": 6},
            {"name": "SecondaryBridge", "type": "SecondaryBridge", "lane": "lower", "column": 7},
            {"name": "BidirectionalFilter", "type": "BidirectionalFilter", "lane": "main", "column": 8},
            {"name": "BusVoltageSense", "type": "VoltageSense", "lane": "sense", "column": 8},
            {"name": "PowerFlowSense", "type": "CurrentSense", "lane": "sense", "column": 6},
            {"name": "Feedback", "type": "Feedback", "lane": "feedback", "column": 3},
            {"name": "Load", "type": "Load", "lane": "main", "column": 9},
        ],
        "edges": [
            ("Source", "InputFilter"),
            ("InputFilter", "PrimaryBridge"),
            ("Controller", "PrimaryPWM"),
            ("Controller", "SecondaryPWM"),
            ("PrimaryPWM", "PrimaryDriver"),
            ("SecondaryPWM", "SecondaryDriver"),
            ("PrimaryDriver", "PrimaryBridge"),
            ("SecondaryDriver", "SecondaryBridge"),
            ("PrimaryBridge", "HFTransformer"),
            ("HFTransformer", "SecondaryBridge"),
            ("SecondaryBridge", "BidirectionalFilter"),
            ("BidirectionalFilter", "Load"),
            ("HFTransformer", "PowerFlowSense"),
            ("BidirectionalFilter", "BusVoltageSense"),
            ("PowerFlowSense", "Feedback"),
            ("BusVoltageSense", "Feedback"),
            ("Feedback", "Controller"),
        ],
        "metrics": {
            "reliability_score": 0.92,
            "efficiency_score": 0.95,
            "reuse_score": 0.55,
            "complexity_penalty": 0.62,
        },
        "selection_reason": "双向功率流潜力，主副桥控制链路分离",
    },
    {
        "id": "gen_buck",
        "name": "Generated Synchronous Buck Converter",
        "type": "non_isolated_dc_dc",
        "nodes": [
            {"name": "Source", "type": "Source", "lane": "main", "column": 0},
            {"name": "EMIFilter", "type": "EMIFilter", "lane": "main", "column": 1},
            {"name": "BusSense", "type": "VoltageSense", "lane": "sense", "column": 1},
            {"name": "Controller", "type": "Controller", "lane": "control", "column": 2},
            {"name": "BuckPWM", "type": "PWM", "lane": "control", "column": 3},
            {"name": "GateDriver", "type": "GateDriver", "lane": "control", "column": 4},
            {"name": "BuckSwitch", "type": "BuckStage", "lane": "main", "column": 4},
            {"name": "OutputInductor", "type": "OutputInductor", "lane": "main", "column": 5},
            {"name": "OutputCapacitor", "type": "OutputCapacitor", "lane": "upper", "column": 6},
            {"name": "CurrentSense", "type": "CurrentSense", "lane": "sense", "column": 5},
            {"name": "VoltageSense", "type": "VoltageSense", "lane": "sense", "column": 6},
            {"name": "Feedback", "type": "Feedback", "lane": "feedback", "column": 3},
            {"name": "Load", "type": "Load", "lane": "main", "column": 7},
        ],
        "edges": [
            ("Source", "EMIFilter"),
            ("EMIFilter", "BuckSwitch"),
            ("EMIFilter", "BusSense"),
            ("Controller", "BuckPWM"),
            ("BuckPWM", "GateDriver"),
            ("GateDriver", "BuckSwitch"),
            ("BuckSwitch", "OutputInductor"),
            ("OutputInductor", "OutputCapacitor"),
            ("OutputCapacitor", "Load"),
            ("OutputInductor", "CurrentSense"),
            ("OutputCapacitor", "VoltageSense"),
            ("CurrentSense", "Feedback"),
            ("VoltageSense", "Feedback"),
            ("BusSense", "Controller"),
            ("Feedback", "Controller"),
        ],
        "metrics": {
            "reliability_score": 0.94,
            "efficiency_score": 0.93,
            "reuse_score": 0.66,
            "complexity_penalty": 0.36,
        },
        "selection_reason": "非隔离降压主线，输入侧与输出侧测量清晰分离",
    },
    {
        "id": "gen_interleaved_buck",
        "name": "Generated Interleaved Buck Converter",
        "type": "non_isolated_dc_dc",
        "nodes": [
            {"name": "Source", "type": "Source", "lane": "main", "column": 0},
            {"name": "EMIFilter", "type": "EMIFilter", "lane": "main", "column": 1},
            {"name": "Controller", "type": "Controller", "lane": "control", "column": 2},
            {"name": "InterleavePWM", "type": "InterleavedPWM", "lane": "control", "column": 3},
            {"name": "DriverA", "type": "GateDriver", "lane": "control", "column": 4},
            {"name": "DriverB", "type": "GateDriver", "lane": "control", "column": 4},
            {"name": "PhaseA", "type": "PhaseLeg", "lane": "upper", "column": 5},
            {"name": "PhaseB", "type": "PhaseLeg", "lane": "lower", "column": 5},
            {"name": "InductorA", "type": "OutputInductor", "lane": "upper", "column": 6},
            {"name": "InductorB", "type": "OutputInductor", "lane": "lower", "column": 6},
            {"name": "PhaseCombiner", "type": "OutputCombiner", "lane": "main", "column": 7},
            {"name": "OutputCapacitor", "type": "OutputCapacitor", "lane": "main", "column": 8},
            {"name": "BalanceSense", "type": "CurrentSense", "lane": "sense", "column": 6},
            {"name": "VoltageSense", "type": "VoltageSense", "lane": "sense", "column": 8},
            {"name": "Feedback", "type": "Feedback", "lane": "feedback", "column": 3},
            {"name": "Load", "type": "Load", "lane": "main", "column": 9},
        ],
        "edges": [
            ("Source", "EMIFilter"),
            ("EMIFilter", "PhaseA"),
            ("EMIFilter", "PhaseB"),
            ("Controller", "InterleavePWM"),
            ("InterleavePWM", "DriverA"),
            ("InterleavePWM", "DriverB"),
            ("DriverA", "PhaseA"),
            ("DriverB", "PhaseB"),
            ("PhaseA", "InductorA"),
            ("PhaseB", "InductorB"),
            ("InductorA", "PhaseCombiner"),
            ("InductorB", "PhaseCombiner"),
            ("PhaseCombiner", "OutputCapacitor"),
            ("OutputCapacitor", "Load"),
            ("InductorA", "BalanceSense"),
            ("InductorB", "BalanceSense"),
            ("OutputCapacitor", "VoltageSense"),
            ("BalanceSense", "Feedback"),
            ("VoltageSense", "Feedback"),
            ("Feedback", "Controller"),
        ],
        "metrics": {
            "reliability_score": 0.91,
            "efficiency_score": 0.95,
            "reuse_score": 0.61,
            "complexity_penalty": 0.44,
        },
        "selection_reason": "效率优先，双相并联结构与均流监测显式展开",
    },
    {
        "id": "gen_boost",
        "name": "Generated Boost Converter",
        "type": "non_isolated_dc_dc",
        "nodes": [
            {"name": "Source", "type": "Source", "lane": "main", "column": 0},
            {"name": "InputFilter", "type": "EMIFilter", "lane": "main", "column": 1},
            {"name": "Controller", "type": "Controller", "lane": "control", "column": 2},
            {"name": "BoostPWM", "type": "PWM", "lane": "control", "column": 3},
            {"name": "GateDriver", "type": "GateDriver", "lane": "control", "column": 4},
            {"name": "BoostInductor", "type": "BoostInductor", "lane": "main", "column": 3},
            {"name": "BoostSwitch", "type": "BoostStage", "lane": "lower", "column": 4},
            {"name": "BoostDiode", "type": "BoostDiode", "lane": "upper", "column": 5},
            {"name": "OutputCapacitor", "type": "OutputCapacitor", "lane": "main", "column": 6},
            {"name": "CurrentSense", "type": "CurrentSense", "lane": "sense", "column": 4},
            {"name": "VoltageSense", "type": "VoltageSense", "lane": "sense", "column": 6},
            {"name": "Feedback", "type": "Feedback", "lane": "feedback", "column": 3},
            {"name": "Load", "type": "Load", "lane": "main", "column": 7},
        ],
        "edges": [
            ("Source", "InputFilter"),
            ("InputFilter", "BoostInductor"),
            ("BoostInductor", "BoostDiode"),
            ("BoostInductor", "BoostSwitch"),
            ("Controller", "BoostPWM"),
            ("BoostPWM", "GateDriver"),
            ("GateDriver", "BoostSwitch"),
            ("BoostDiode", "OutputCapacitor"),
            ("OutputCapacitor", "Load"),
            ("BoostSwitch", "CurrentSense"),
            ("OutputCapacitor", "VoltageSense"),
            ("CurrentSense", "Feedback"),
            ("VoltageSense", "Feedback"),
            ("Feedback", "Controller"),
        ],
        "metrics": {
            "reliability_score": 0.88,
            "efficiency_score": 0.90,
            "reuse_score": 0.59,
            "complexity_penalty": 0.31,
        },
        "selection_reason": "结构简单，升压支路与开关回路清晰拆分",
    },
]


def _normalize_topology_name(name: str) -> str:
    normalized = name.lower().replace("generated", "").replace("-", " ")
    return " ".join(normalized.split())


def find_template_blueprint(topology_type: str, topology_name: str) -> dict | None:
    target = _normalize_topology_name(topology_name)
    for template in TEMPLATES:
        if template["type"] != topology_type:
            continue
        if _normalize_topology_name(template["name"]) == target:
            return deepcopy(template)
    return None


def _named_edges_to_ids(nodes: list[dict], edges: list[EdgeSpec]) -> list[dict]:
    name_to_id = {node["name"]: node["id"] for node in nodes}
    return [{"from": name_to_id[src], "to": name_to_id[dst]} for src, dst in edges]


def _to_node_records(node_specs: list[NodeSpec]) -> list[dict]:
    records = []
    for index, spec in enumerate(node_specs):
        record = {
            "id": f"N{index}",
            "name": str(spec["name"]),
            "type": str(spec["type"]),
            "lane": str(spec.get("lane", "main")),
            "column": int(spec.get("column", index)),
        }
        records.append(record)
    return records


def _has_path(adjacency: dict[str, list[str]], start: str, target: str) -> bool:
    queue = deque([start])
    visited = {start}
    while queue:
        current = queue.popleft()
        if current == target:
            return True
        for neighbor in adjacency[current]:
            if neighbor not in visited:
                visited.add(neighbor)
                queue.append(neighbor)
    return False


def validate_topology(topology: dict) -> dict:
    adjacency = defaultdict(list)
    reverse = defaultdict(list)
    node_ids = {node["id"] for node in topology["nodes"]}
    for edge in topology["edges"]:
        adjacency[edge["from"]].append(edge["to"])
        reverse[edge["to"]].append(edge["from"])

    isolated = [
        node["name"]
        for node in topology["nodes"]
        if not adjacency[node["id"]] and not reverse[node["id"]]
    ]
    name_to_id = {node["name"]: node["id"] for node in topology["nodes"]}
    full_reachability = set()
    if topology["nodes"]:
        queue = deque([topology["nodes"][0]["id"]])
        full_reachability.add(topology["nodes"][0]["id"])
        while queue:
            current = queue.popleft()
            neighbors = adjacency[current] + reverse[current]
            for neighbor in neighbors:
                if neighbor not in full_reachability:
                    full_reachability.add(neighbor)
                    queue.append(neighbor)

    has_main_path = _has_path(adjacency, name_to_id["Source"], name_to_id["Load"])
    measurement_nodes = [
        node for node in topology["nodes"] if "Sense" in node["name"] or node["type"] == "Measurement"
    ]
    has_feedback_path = any(
        _has_path(adjacency, node["id"], name_to_id["Controller"]) for node in measurement_nodes
    )

    return {
        "is_valid": not isolated
        and full_reachability == node_ids
        and has_main_path
        and has_feedback_path,
        "isolated_nodes": isolated,
        "main_path_complete": has_main_path,
        "feedback_path_complete": has_feedback_path,
        "connected": full_reachability == node_ids,
    }


def generate_candidate_topologies(requirement: dict) -> list[dict]:
    generated: list[dict] = []
    matching_templates = [
        template for template in TEMPLATES if template["type"] == requirement["topology_type"]
    ]
    template_pool = matching_templates or TEMPLATES

    for template in template_pool:
        nodes = _to_node_records(template["nodes"])
        topology = {
            "id": template["id"],
            "name": template["name"],
            "source": "generated",
            "type": template["type"],
            "score": 0.0,
            "nodes": nodes,
            "edges": _named_edges_to_ids(nodes, template["edges"]),
            "attributes": {
                "vin": requirement["input_voltage"],
                "vout": requirement["output_voltage"],
                "power": requirement["power"],
                "fs": 100000,
                "efficiency_min": requirement["efficiency_min"],
            },
            "metrics": deepcopy(template["metrics"]),
            "selection_reason": template["selection_reason"],
        }
        topology["validation"] = validate_topology(topology)
        generated.append(topology)
    return generated
