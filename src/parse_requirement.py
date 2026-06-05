"""Requirement parsing utilities for the digital power demo."""

from __future__ import annotations

import re
from copy import deepcopy


DEFAULT_REQUIREMENT = {
    "input_voltage": 400,
    "output_voltage": 48,
    "power": 2000,
    "topology_type": "isolated_dc_dc",
    "reliability": "high",
    "efficiency_min": 0.92,
    "simulation_requirements": ["steady_state", "transient"],
}


def _find_number(patterns: list[str], text: str) -> float | None:
    for pattern in patterns:
        match = re.search(pattern, text, flags=re.IGNORECASE)
        if match:
            return float(match.group(1))
    return None


def _parse_voltage(text: str, kind: str) -> float | None:
    if kind == "input":
        patterns = [
            r"输入\s*([0-9]+(?:\.[0-9]+)?)\s*v",
            r"input(?:\s+voltage)?\s*[:=]?\s*([0-9]+(?:\.[0-9]+)?)\s*v?",
            r"([0-9]+(?:\.[0-9]+)?)\s*v\s*(?:input|input\s+voltage)\b",
            r"vin\s*[:=]?\s*([0-9]+(?:\.[0-9]+)?)",
        ]
    else:
        patterns = [
            r"输出\s*([0-9]+(?:\.[0-9]+)?)\s*v",
            r"output(?:\s+voltage)?\s*[:=]?\s*([0-9]+(?:\.[0-9]+)?)\s*v?",
            r"([0-9]+(?:\.[0-9]+)?)\s*v\s*(?:output|output\s+voltage)\b",
            r"vout\s*[:=]?\s*([0-9]+(?:\.[0-9]+)?)",
        ]
    return _find_number(patterns, text)


def _parse_power(text: str) -> float | None:
    kw = _find_number(
        [
            r"功率\s*([0-9]+(?:\.[0-9]+)?)\s*k\s*w",
            r"power\s*[:=]?\s*([0-9]+(?:\.[0-9]+)?)\s*k\s*w",
            r"([0-9]+(?:\.[0-9]+)?)\s*k\s*w\s*power\b",
            r"([0-9]+(?:\.[0-9]+)?)\s*k\s*w",
        ],
        text,
    )
    if kw is not None:
        return kw * 1000
    watts = _find_number(
        [
            r"功率\s*([0-9]+(?:\.[0-9]+)?)\s*w",
            r"power\s*[:=]?\s*([0-9]+(?:\.[0-9]+)?)\s*w",
            r"([0-9]+(?:\.[0-9]+)?)\s*w\s*power\b",
        ],
        text,
    )
    return watts


def _parse_efficiency(text: str) -> float | None:
    percent = _find_number(
        [
            r"效率(?:不低于|至少|>=|大于等于)?\s*([0-9]+(?:\.[0-9]+)?)\s*%",
            r"efficiency(?:\s*min)?\s*(?:[:=]|>=|<=|>|<|at\s+least|not\s+less\s+than)?\s*([0-9]+(?:\.[0-9]+)?)\s*%",
        ],
        text,
    )
    if percent is not None:
        return round(percent / 100, 4)
    decimal = _find_number(
        [
            r"效率(?:不低于|至少|>=|大于等于)?\s*(0\.[0-9]+)",
            r"efficiency(?:\s*min)?\s*(?:[:=]|>=|<=|>|<|at\s+least|not\s+less\s+than)?\s*(0\.[0-9]+)",
        ],
        text,
    )
    return decimal


def _parse_topology_type(text: str) -> str | None:
    lowered = text.lower()
    if "非隔离" in text or "non-isolated" in lowered:
        return "non_isolated_dc_dc"
    if "隔离" in text or "isolated" in lowered:
        return "isolated_dc_dc"
    return None


def _parse_reliability(text: str) -> str | None:
    lowered = text.lower()
    if "高可靠" in text or "high reliability" in lowered or "high" in lowered:
        return "high"
    if "中可靠" in text or "medium reliability" in lowered or "medium" in lowered:
        return "medium"
    if "低可靠" in text or "low reliability" in lowered or "low" in lowered:
        return "low"
    return None


def _parse_simulation_requirements(text: str) -> list[str]:
    requirements: list[str] = []
    lowered = text.lower()
    if "稳态" in text or "steady" in lowered:
        requirements.append("steady_state")
    if "瞬态" in text or "transient" in lowered:
        requirements.append("transient")
    return requirements or deepcopy(DEFAULT_REQUIREMENT["simulation_requirements"])


def normalize_requirement(requirement: dict) -> dict:
    normalized = deepcopy(DEFAULT_REQUIREMENT)
    normalized.update(requirement)
    normalized["input_voltage"] = int(round(float(normalized["input_voltage"])))
    normalized["output_voltage"] = int(round(float(normalized["output_voltage"])))
    normalized["power"] = int(round(float(normalized["power"])))
    normalized["efficiency_min"] = round(float(normalized["efficiency_min"]), 4)
    normalized["simulation_requirements"] = list(normalized["simulation_requirements"])
    return normalized


def parse_requirement_text(text: str) -> dict:
    parsed = deepcopy(DEFAULT_REQUIREMENT)

    input_voltage = _parse_voltage(text, "input")
    output_voltage = _parse_voltage(text, "output")
    power = _parse_power(text)
    topology_type = _parse_topology_type(text)
    reliability = _parse_reliability(text)
    efficiency_min = _parse_efficiency(text)

    if input_voltage is not None:
        parsed["input_voltage"] = int(round(input_voltage))
    if output_voltage is not None:
        parsed["output_voltage"] = int(round(output_voltage))
    if power is not None:
        parsed["power"] = int(round(power))
    if topology_type is not None:
        parsed["topology_type"] = topology_type
    if reliability is not None:
        parsed["reliability"] = reliability
    if efficiency_min is not None:
        parsed["efficiency_min"] = round(efficiency_min, 4)

    parsed["simulation_requirements"] = _parse_simulation_requirements(text)
    return normalize_requirement(parsed)


def apply_overrides(parsed: dict, overrides: dict) -> dict:
    merged = deepcopy(parsed)
    merged.update(overrides)
    return normalize_requirement(merged)
