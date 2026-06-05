"""Historical topology library search utilities."""

from __future__ import annotations

import json
from copy import deepcopy
from pathlib import Path

from .topology_generate import find_template_blueprint


def load_topology_library(path: str | Path) -> list[dict]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _range_score(value: float, bounds: list[float], weight: int) -> float:
    low, high = bounds
    if low <= value <= high:
        return float(weight)

    span = max(high - low, 1)
    if value < low:
        distance = low - value
    else:
        distance = value - high

    closeness = max(0.0, 1.0 - (distance / span))
    return round(weight * closeness, 3)


def _value_score(value: float, target: float, weight: int) -> float:
    if value == target:
        return float(weight)
    closeness = max(0.0, 1.0 - (abs(value - target) / max(abs(target), 1)))
    return round(weight * closeness, 3)


def score_topology(requirement: dict, topology: dict) -> tuple[float, dict]:
    breakdown = {
        "input_voltage": _range_score(
            requirement["input_voltage"], topology["input_voltage_range"], 20
        ),
        "output_voltage": _value_score(
            requirement["output_voltage"], topology["output_voltage"], 20
        ),
        "power": _range_score(requirement["power"], topology["power_range"], 20),
        "topology_type": 20.0 if requirement["topology_type"] == topology["type"] else 0.0,
        "reliability": 10.0 if requirement["reliability"] == topology["reliability"] else 0.0,
        "efficiency": 10.0 if topology["efficiency"] >= requirement["efficiency_min"] else 0.0,
    }
    total = round(sum(breakdown.values()) / 100.0, 4)
    return total, breakdown


def enrich_library_entry(requirement: dict, topology: dict) -> dict:
    score, breakdown = score_topology(requirement, topology)
    enriched = deepcopy(topology)
    enriched["source"] = "library"
    enriched["score"] = score
    enriched["match_score"] = score
    enriched["score_breakdown"] = breakdown
    enriched["attributes"] = {
        "vin": requirement["input_voltage"],
        "vout": requirement["output_voltage"],
        "power": requirement["power"],
        "fs": 100000,
        "efficiency_min": requirement["efficiency_min"],
    }
    blueprint = find_template_blueprint(topology["type"], topology["name"])
    if blueprint:
        enriched["nodes"] = [
            {
                "id": f"N{index}",
                "name": node["name"],
                "type": node["type"],
                "lane": node.get("lane", "main"),
                "column": int(node.get("column", index)),
            }
            for index, node in enumerate(blueprint["nodes"])
        ]
        name_to_id = {node["name"]: node["id"] for node in enriched["nodes"]}
        enriched["edges"] = [
            {"from": name_to_id[src], "to": name_to_id[dst]} for src, dst in blueprint["edges"]
        ]
        enriched["selection_reason"] = "历史库命中，并映射为增强结构蓝图"
    else:
        enriched["nodes"] = [
            {
                "id": f"N{index}",
                "name": node["name"],
                "type": node["type"],
                "lane": "main",
                "column": index,
            }
            for index, node in enumerate(topology["nodes"])
        ]
        enriched["edges"] = [
            {"from": f"N{next(i for i, node in enumerate(topology['nodes']) if node['name'] == edge[0])}",
             "to": f"N{next(i for i, node in enumerate(topology['nodes']) if node['name'] == edge[1])}"}
            for edge in topology["edges"]
        ]
    return enriched


def search_topologies(
    requirement: dict, library: list[dict], threshold: float = 0.85
) -> dict:
    ranked = [enrich_library_entry(requirement, topology) for topology in library]
    ranked.sort(key=lambda item: item["score"], reverse=True)
    matched = [item for item in ranked if item["score"] >= threshold]
    return {
        "threshold": threshold,
        "matched": bool(matched),
        "ranked": ranked,
        "matched_items": matched,
    }
