"""Simulink export helpers for the digital power demo."""

from __future__ import annotations

import json
import shutil
import subprocess
from collections import defaultdict
from pathlib import Path


DEFAULT_MATLAB_PATHS = [
    "/Applications/MATLAB_R2025b.app/bin/matlab",
    "/Applications/MATLAB_R2024b.app/bin/matlab",
]

LANE_Y = {
    "control": 60,
    "upper": 130,
    "main": 210,
    "lower": 290,
    "sense": 380,
    "feedback": 460,
}

CATEGORY_STYLE = {
    "source": {"size": (90, 36), "color": "cyan"},
    "control": {"size": (110, 44), "color": "lightBlue"},
    "driver": {"size": (100, 40), "color": "blue"},
    "power_stage": {"size": (120, 52), "color": "orange"},
    "magnetic": {"size": (125, 56), "color": "green"},
    "resonant": {"size": (120, 44), "color": "yellow"},
    "filter": {"size": (120, 44), "color": "magenta"},
    "storage": {"size": (110, 44), "color": "gray"},
    "rectification": {"size": (120, 48), "color": "red"},
    "measurement": {"size": (110, 40), "color": "lightGreen"},
    "feedback": {"size": (100, 38), "color": "green"},
    "merge": {"size": (70, 44), "color": "white"},
    "load": {"size": (96, 58), "color": "white"},
}


def load_component_library(path: str | Path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _matlab_quote(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"


def _safe_block_name(name: str) -> str:
    return name.replace("/", "_").replace(" ", "_")


def _is_subsystem_block(block_path: str) -> bool:
    return block_path.endswith("/Subsystem")


def _resolve_param_value(value: str, topology: dict) -> str:
    token_map = {
        "vin": str(topology["attributes"]["vin"]),
        "vout": str(topology["attributes"]["vout"]),
        "power_rating": str(topology["attributes"]["power"]),
        "fs": str(topology["attributes"]["fs"]),
    }
    stripped = value.strip()
    if stripped in token_map:
        return token_map[stripped]
    resolved = value
    for token, replacement in token_map.items():
        resolved = resolved.replace(token, replacement)
    return resolved


def _resolve_matlab_executable() -> str | None:
    discovered = shutil.which("matlab")
    if discovered:
        return discovered
    for candidate in DEFAULT_MATLAB_PATHS:
        if Path(candidate).exists():
            return candidate
    return None


def _block_position(node: dict, category: str, index: int) -> list[int]:
    lane = node.get("lane", "main")
    column = int(node.get("column", index))
    x = 60 + column * 150
    y = LANE_Y.get(str(lane), LANE_Y["main"])
    width, height = CATEGORY_STYLE.get(category, {"size": (110, 44)})["size"]
    return [x, y, x + width, y + height]


def _subsystem_detail_lines(node: dict, block_name: str, component: dict, topology: dict) -> list[str]:
    if not _is_subsystem_block(component["simulink_block"]):
        return []

    subsystem = f"[model '/{block_name}']"
    node_type = node["type"]
    lines: list[str] = []
    turns_ratio = topology["attributes"]["vout"] / max(topology["attributes"]["vin"], 1)

    def add_block(lib: str, name: str, position: list[int], extra: list[str] | None = None) -> None:
        args = [
            _matlab_quote(lib),
            f"[model '/{block_name}/{name}']",
            "'Position'",
            f"[{position[0]} {position[1]} {position[2]} {position[3]}]",
        ]
        if extra:
            args.extend(extra)
        lines.append("add_block(" + ", ".join(args) + ");")

    def add_line(src: str, dst: str) -> None:
        lines.append(
            f"add_line({subsystem}, '{src}', '{dst}', 'autorouting', 'on');"
        )

    def terminate(port_name: str, y: int) -> None:
        add_block("simulink/Sinks/Terminator", f"Term_{port_name}", [220, y, 240, y + 20])
        add_line(f"{port_name}/1", f"Term_{port_name}/1")

    if node_type == "Controller":
        add_block("simulink/Math Operations/Sum", "ErrorSum", [70, 20, 105, 55], ["'Inputs'", _matlab_quote("+-+")])
        add_block("simulink/Math Operations/Gain", "Proportional", [130, 18, 180, 52], ["'Gain'", _matlab_quote("0.8")])
        add_block("simulink/Discrete/Unit Delay", "StateMemory", [130, 72, 175, 102])
        add_block("simulink/Math Operations/Sum", "ControlMix", [210, 28, 245, 63], ["'Inputs'", _matlab_quote("++")])
        add_block("simulink/Discontinuities/Saturation", "DutyLimit", [280, 28, 335, 62], ["'UpperLimit'", _matlab_quote("1"), "'LowerLimit'", _matlab_quote("0")])
        add_line("In1/1", "ErrorSum/1")
        add_line("In2/1", "ErrorSum/2")
        add_line("In3/1", "ErrorSum/3")
        add_line("ErrorSum/1", "Proportional/1")
        add_line("ErrorSum/1", "StateMemory/1")
        add_line("Proportional/1", "ControlMix/1")
        add_line("StateMemory/1", "ControlMix/2")
        add_line("ControlMix/1", "DutyLimit/1")
        add_line("DutyLimit/1", "Out1/1")
    elif node_type in {"PWM", "BuckPWM", "BoostPWM", "ResonantPWM", "PrimaryPWM"}:
        add_block("simulink/Sources/Pulse Generator", "Carrier", [70, 18, 130, 48], ["'Amplitude'", _matlab_quote("1"), "'Period'", _matlab_quote("1e-5")])
        add_block("simulink/Math Operations/Gain", "Modulator", [165, 62, 220, 96], ["'Gain'", _matlab_quote("1.0")])
        add_block("simulink/Math Operations/Sum", "Blend", [250, 40, 285, 75], ["'Inputs'", _matlab_quote("++")])
        add_line("In1/1", "Modulator/1")
        add_line("Carrier/1", "Blend/1")
        add_line("Modulator/1", "Blend/2")
        add_line("Blend/1", "Out1/1")
    elif node_type in {"InterleavedPWM", "PhaseShiftPWM"}:
        add_block("simulink/Sources/Pulse Generator", "PulseA", [70, 18, 130, 48], ["'Amplitude'", _matlab_quote("1"), "'Period'", _matlab_quote("1e-5")])
        add_block("simulink/Sources/Pulse Generator", "PulseB", [70, 78, 130, 108], ["'Amplitude'", _matlab_quote("1"), "'Period'", _matlab_quote("1e-5"), "'PhaseDelay'", _matlab_quote("5e-6")])
        add_block("simulink/Math Operations/Gain", "DutyRef", [165, 48, 220, 82], ["'Gain'", _matlab_quote("1.0")])
        add_block("simulink/Math Operations/Sum", "BlendA", [250, 20, 285, 55], ["'Inputs'", _matlab_quote("++")])
        add_block("simulink/Math Operations/Sum", "BlendB", [250, 78, 285, 113], ["'Inputs'", _matlab_quote("++")])
        add_line("In1/1", "DutyRef/1")
        add_line("PulseA/1", "BlendA/1")
        add_line("DutyRef/1", "BlendA/2")
        add_line("PulseB/1", "BlendB/1")
        add_line("DutyRef/1", "BlendB/2")
        add_line("BlendA/1", "Out1/1")
        add_line("BlendB/1", "Out2/1")
    elif node_type == "GateDriver":
        add_block("simulink/Discontinuities/Saturation", "Limiter", [90, 22, 145, 56], ["'UpperLimit'", _matlab_quote("1"), "'LowerLimit'", _matlab_quote("0")])
        add_block("simulink/Math Operations/Gain", "DriveA", [180, 15, 230, 49], ["'Gain'", _matlab_quote("1")])
        add_block("simulink/Math Operations/Gain", "DriveB", [180, 72, 230, 106], ["'Gain'", _matlab_quote("-1")])
        add_line("In1/1", "Limiter/1")
        add_line("Limiter/1", "DriveA/1")
        add_line("Limiter/1", "DriveB/1")
        add_line("DriveA/1", "Out1/1")
        if int(component["ports"].get("out", 1)) > 1:
            add_line("DriveB/1", "Out2/1")
    elif node_type in {"BuckStage", "BoostStage", "ForwardSwitch", "ClampStage", "PrimaryBridge", "SecondaryBridge", "FullBridge", "HalfBridge", "PhaseLeg", "InputBridge", "PushPullStage", "FlybackStage"}:
        add_block("simulink/Math Operations/Product", "SwitchingCore", [95, 28, 145, 62])
        add_block("simulink/Math Operations/Gain", "StageGain", [180, 28, 235, 62], ["'Gain'", _matlab_quote("0.95")])
        add_line("In1/1", "SwitchingCore/1")
        add_line("In2/1", "SwitchingCore/2")
        add_line("SwitchingCore/1", "StageGain/1")
        add_line("StageGain/1", "Out1/1")
        if int(component["ports"].get("out", 1)) > 1:
            add_block("simulink/Math Operations/Gain", "AuxOut", [180, 88, 235, 122], ["'Gain'", _matlab_quote("1.0")])
            add_line("StageGain/1", "AuxOut/1")
            add_line("AuxOut/1", "Out2/1")
    elif node_type in {"EMIFilter", "LCFilter", "BidirectionalFilter"}:
        add_block("simulink/Continuous/Transfer Fcn", "FilterDynamics", [100, 28, 175, 62], ["'Numerator'", _matlab_quote("[1]"), "'Denominator'", _matlab_quote("[1e-4 1]")])
        add_block("simulink/Math Operations/Gain", "Tap", [205, 82, 250, 116], ["'Gain'", _matlab_quote("1.0")])
        add_line("In1/1", "FilterDynamics/1")
        add_line("FilterDynamics/1", "Out1/1")
        if int(component["ports"].get("out", 1)) > 1:
            add_line("FilterDynamics/1", "Tap/1")
            add_line("Tap/1", "Out2/1")
    elif node_type in {"OutputInductor", "BoostInductor", "ResonantInductor"}:
        add_block("simulink/Continuous/Integrator", "CurrentState", [100, 28, 140, 58])
        add_block("simulink/Math Operations/Gain", "CurrentScaling", [180, 28, 240, 62], ["'Gain'", _matlab_quote("1")])
        add_line("In1/1", "CurrentState/1")
        add_line("CurrentState/1", "CurrentScaling/1")
        add_line("CurrentScaling/1", "Out1/1")
        if int(component["ports"].get("out", 1)) > 1:
            add_line("CurrentScaling/1", "Out2/1")
    elif node_type in {"OutputCapacitor", "DCLinkCap", "ResonantCapacitor"}:
        add_block("simulink/Continuous/Transfer Fcn", "VoltageDynamics", [100, 28, 175, 62], ["'Numerator'", _matlab_quote("[1]"), "'Denominator'", _matlab_quote("[5e-5 1]")])
        add_line("In1/1", "VoltageDynamics/1")
        add_line("VoltageDynamics/1", "Out1/1")
        if int(component["ports"].get("out", 1)) > 1:
            add_line("VoltageDynamics/1", "Out2/1")
    elif node_type == "Transformer":
        add_block("simulink/Math Operations/Sum", "PrimaryCombine", [70, 35, 105, 70], ["'Inputs'", _matlab_quote("+++")])
        add_block("simulink/Math Operations/Gain", "TurnsRatio", [145, 35, 205, 69], ["'Gain'", _matlab_quote(f"{turns_ratio:.6f}")])
        add_block("simulink/Math Operations/Gain", "MagnetizingTap", [145, 95, 205, 129], ["'Gain'", _matlab_quote("0.2")])
        add_line("In1/1", "PrimaryCombine/1")
        add_line("In2/1", "PrimaryCombine/2")
        add_line("In3/1", "PrimaryCombine/3")
        add_line("PrimaryCombine/1", "TurnsRatio/1")
        add_line("PrimaryCombine/1", "MagnetizingTap/1")
        add_line("TurnsRatio/1", "Out1/1")
        if int(component["ports"].get("out", 1)) > 1:
            add_line("MagnetizingTap/1", "Out2/1")
    elif node_type in {"VoltageSense", "CurrentSense", "Measurement"}:
        add_block("simulink/Math Operations/Gain", "SensorGain", [95, 28, 150, 62], ["'Gain'", _matlab_quote("1.0")])
        add_line("In1/1", "SensorGain/1")
        add_line("SensorGain/1", "Out1/1")
        if int(component["ports"].get("in", 1)) > 1:
            terminate("In2", 70)
    elif node_type in {"Rectifier", "SynchronousRectifier", "BoostDiode"}:
        add_block("simulink/Math Operations/Abs", "Rectify", [95, 28, 145, 62])
        add_block("simulink/Math Operations/Gain", "ConductionLoss", [180, 28, 245, 62], ["'Gain'", _matlab_quote("0.97")])
        add_line("In1/1", "Rectify/1")
        add_line("Rectify/1", "ConductionLoss/1")
        add_line("ConductionLoss/1", "Out1/1")
        if int(component["ports"].get("out", 1)) > 1:
            add_line("ConductionLoss/1", "Out2/1")
    elif node_type == "Feedback":
        add_block("simulink/Math Operations/Sum", "FeedbackMerge", [85, 32, 120, 68], ["'Inputs'", _matlab_quote("+++")])
        add_block("simulink/Discrete/Unit Delay", "FeedbackState", [155, 35, 200, 65])
        add_block("simulink/Math Operations/Gain", "Compensator", [230, 35, 285, 69], ["'Gain'", _matlab_quote("0.6")])
        add_line("In1/1", "FeedbackMerge/1")
        add_line("In2/1", "FeedbackMerge/2")
        add_line("In3/1", "FeedbackMerge/3")
        add_line("FeedbackMerge/1", "FeedbackState/1")
        add_line("FeedbackState/1", "Compensator/1")
        add_line("Compensator/1", "Out1/1")
    elif node_type == "OutputCombiner":
        add_block("simulink/Math Operations/Sum", "Combine", [95, 28, 130, 64], ["'Inputs'", _matlab_quote("++")])
        add_line("In1/1", "Combine/1")
        add_line("In2/1", "Combine/2")
        add_line("Combine/1", "Out1/1")
    elif node_type == "Load":
        add_block("simulink/Math Operations/Gain", "LoadScaling", [95, 28, 155, 62], ["'Gain'", _matlab_quote("1.0")])
        add_block("simulink/Sinks/Display", "NumericReadout", [185, 18, 255, 52])
        add_block("simulink/Sinks/To Workspace", "WaveformLog", [185, 72, 275, 104], ["'VariableName'", _matlab_quote("load_waveform")])
        add_line("In1/1", "LoadScaling/1")
        add_line("LoadScaling/1", "NumericReadout/1")
        add_line("LoadScaling/1", "WaveformLog/1")
    else:
        add_block("simulink/Math Operations/Gain", "PassThrough", [100, 28, 155, 62], ["'Gain'", _matlab_quote("1")])
        add_line("In1/1", "PassThrough/1")
        add_line("PassThrough/1", "Out1/1")

    return lines


def generate_matlab_script(
    topology: dict,
    component_library: dict,
    output_dir: str | Path,
    script_path: str | Path,
    model_name: str = "digital_power_unit",
) -> Path:
    output_dir = Path(output_dir).resolve()
    script_path = Path(script_path).resolve()
    slx_path = (output_dir / f"{model_name}.slx").resolve()

    incoming_ports = defaultdict(int)
    node_to_block = {}
    lines = [
        "% Auto-generated by digital_power_demo",
        f"model = {_matlab_quote(model_name)};",
        f"vin = {topology['attributes']['vin']};",
        f"vout = {topology['attributes']['vout']};",
        f"power_rating = {topology['attributes']['power']};",
        f"fs = {topology['attributes']['fs']};",
        "",
        "if bdIsLoaded(model)",
        "    close_system(model, 0);",
        "end",
        "",
        "new_system(model);",
        "",
    ]

    for index, node in enumerate(topology["nodes"]):
        component = component_library[node["type"]]
        block_name = _safe_block_name(node["name"])
        node_to_block[node["id"]] = block_name
        position = _block_position(node, component["category"], index)
        args = [
            _matlab_quote(component["simulink_block"]),
            f"[model '/{block_name}']",
            "'Position'",
            f"[{position[0]} {position[1]} {position[2]} {position[3]}]",
        ]
        for key, value in component.get("default_params", {}).items():
            resolved = _resolve_param_value(str(value), topology)
            args.extend([_matlab_quote(key), _matlab_quote(resolved)])
        lines.append("add_block(" + ", ".join(args) + ");")
        lines.append(
            f"set_param([model '/{block_name}'], 'AttributesFormatString', {_matlab_quote(node['type'])});"
        )
        if _is_subsystem_block(component["simulink_block"]):
            lines.extend(
                [
                    "try",
                    f"    delete_line([model '/{block_name}'], 'In1/1', 'Out1/1');",
                    "catch",
                    "end",
                ]
            )
            in_count = max(1, int(component["ports"].get("in", 1)))
            out_count = max(1, int(component["ports"].get("out", 1)))
            for port_index in range(2, in_count + 1):
                y = 25 + (port_index - 1) * 40
                lines.append(
                    "add_block('simulink/Sources/In1', "
                    f"[model '/{block_name}/In{port_index}'], 'Position', [20 {y} 50 {y + 14}]);"
                )
            for port_index in range(2, out_count + 1):
                y = 25 + (port_index - 1) * 40
                lines.append(
                    "add_block('simulink/Sinks/Out1', "
                    f"[model '/{block_name}/Out{port_index}'], 'Position', [150 {y} 180 {y + 14}]);"
                )
            lines.extend(_subsystem_detail_lines(node, block_name, component, topology))

    lines.extend(
        [
            "",
            "% Store key design parameters in the model metadata.",
            "set_param(model, 'StopTime', '0.02');",
            "set_param(model, 'Description', sprintf('vin=%g V, vout=%g V, power=%g W, fs=%g Hz', vin, vout, power_rating, fs));",
            "",
        ]
    )

    for edge in topology["edges"]:
        source_block = node_to_block[edge["from"]]
        dest_block = node_to_block[edge["to"]]
        dest_node = next(node for node in topology["nodes"] if node["id"] == edge["to"])
        component = component_library[dest_node["type"]]
        max_inputs = component["ports"].get("in", 1)
        incoming_ports[edge["to"]] += 1
        port_index = min(incoming_ports[edge["to"]], max_inputs)
        lines.append(
            f"add_line(model, '{source_block}/1', '{dest_block}/{port_index}', 'autorouting', 'on');"
        )

    lines.extend(
        [
            "",
            f"save_system(model, {_matlab_quote(slx_path.as_posix())});",
            "close_system(model, 0);",
        ]
    )

    script_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return script_path


def run_matlab_script(script_path: str | Path) -> dict:
    script_path = Path(script_path).resolve()
    matlab_executable = _resolve_matlab_executable()
    if not matlab_executable:
        return {
            "status": "matlab_unavailable",
            "message": "MATLAB executable was not found.",
            "stdout": "",
            "stderr": "",
            "returncode": None,
        }

    command = [
        matlab_executable,
        "-batch",
        f"run('{script_path.as_posix()}')",
    ]
    completed = subprocess.run(
        command,
        capture_output=True,
        text=True,
        timeout=180,
    )
    status = "success" if completed.returncode == 0 else "matlab_failed"
    return {
        "status": status,
        "message": "MATLAB script executed." if completed.returncode == 0 else "MATLAB script failed.",
        "stdout": completed.stdout,
        "stderr": completed.stderr,
        "returncode": completed.returncode,
        "command": command,
    }


def export_selected_topology(
    topology: dict,
    component_library_path: str | Path,
    output_dir: str | Path,
    model_name: str = "digital_power_unit",
) -> dict:
    output_dir = Path(output_dir).resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    component_library = load_component_library(component_library_path)
    script_path = output_dir / "build_simulink_model.m"
    slx_path = output_dir / f"{model_name}.slx"

    generate_matlab_script(
        topology=topology,
        component_library=component_library,
        output_dir=output_dir,
        script_path=script_path,
        model_name=model_name,
    )
    matlab_result = run_matlab_script(script_path)
    matlab_result["script_path"] = script_path.as_posix()
    matlab_result["slx_path"] = slx_path.as_posix()
    matlab_result["slx_exists"] = slx_path.exists()
    return matlab_result
