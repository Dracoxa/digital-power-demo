"""Topology ranking and Top3 recommendation logic."""

from __future__ import annotations

from copy import deepcopy


RELIABILITY_MAP = {
    "high": 0.95,
    "medium": 0.75,
    "low": 0.55,
}


def _library_metrics(topology: dict) -> dict:
    node_count = len(topology["nodes"])
    complexity_penalty = min(0.9, node_count / 15.0)
    return {
        "reliability_score": RELIABILITY_MAP.get(topology.get("reliability", "medium"), 0.75),
        "efficiency_score": float(topology.get("efficiency", topology["attributes"]["efficiency_min"])),
        "reuse_score": 1.0,
        "complexity_penalty": complexity_penalty,
    }


def _composite_score(metrics: dict) -> float:
    return round(
        0.4 * metrics["reliability_score"]
        + 0.3 * metrics["efficiency_score"]
        + 0.2 * metrics["reuse_score"]
        + 0.1 * (1 - metrics["complexity_penalty"]),
        4,
    )


def _enrich_for_ranking(topology: dict) -> dict:
    enriched = deepcopy(topology)
    metrics = deepcopy(topology.get("metrics") or _library_metrics(topology))
    enriched["metrics"] = metrics
    enriched["recommendation_score"] = _composite_score(metrics)
    if "selection_reason" not in enriched:
        enriched["selection_reason"] = "历史库高相似匹配"
    return enriched


def _pick_top3(candidates: list[dict]) -> list[dict]:
    remaining = [_enrich_for_ranking(item) for item in candidates]
    if not remaining:
        return []

    top1 = max(remaining, key=lambda item: item["recommendation_score"])
    remaining = [item for item in remaining if item["id"] != top1["id"]]

    if remaining:
        top2 = max(remaining, key=lambda item: item["metrics"]["efficiency_score"])
        remaining = [item for item in remaining if item["id"] != top2["id"]]
    else:
        top2 = None

    if remaining:
        top3 = max(
            remaining,
            key=lambda item: (
                1 - item["metrics"]["complexity_penalty"],
                item["recommendation_score"],
            ),
        )
    else:
        top3 = None

    ordered = [item for item in [top1, top2, top3] if item is not None]
    labels = ["Top1", "Top2", "Top3"]
    for label, item in zip(labels, ordered):
        item["rank_label"] = label
        item["score"] = item["recommendation_score"]
    return ordered


def recommend_topologies(search_result: dict, generated: list[dict]) -> dict:
    if search_result["matched"]:
        pool = search_result["ranked"][: max(3, len(search_result["matched_items"]))]
        if len(pool) < 3:
            pool.extend(generated[: 3 - len(pool)])
        route = "library_match"
    else:
        pool = generated
        route = "rule_generation"

    top3 = _pick_top3(pool)
    selected = deepcopy(top3[0]) if top3 else None
    return {
        "route": route,
        "top3": top3,
        "selected_topology": selected,
    }

