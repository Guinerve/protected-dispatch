"""Step 1: drawing to network. boardcheck reads the DXF; the overlay completes the network."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from boardcheck.sld import read_dxf, to_faultline_dict

from .drawing import drawn_inverters
from .overlay import apply_overlay


@dataclass
class NetworkBuild:
    exported: dict  # boardcheck's Faultline export, unchanged
    network: dict  # after the overlay
    drawing: str
    drawn_inverters: list[str]
    boardcheck_warnings: list[str]
    gaps: list[str] = field(default_factory=list)  # what the overlay had to add


def describe_gaps(exported: dict, overlay: dict) -> list[str]:
    """Plain-language list of what the overlay added that the export could not carry."""
    gaps = []
    srcs = [s["id"] for s in overlay.get("add_sources", []) or []]
    if srcs:
        gaps.append(f"inverter sources {', '.join(srcs)} (boardcheck has no inverter block; "
                    "the drawing shows them as SLD_INV, which boardcheck ignores)")
    if "modes" in overlay:
        gaps.append(f"{len(overlay['modes'])} operating modes (the export has one mode, "
                    f"{', '.join(m['id'] for m in exported.get('modes', []))!s}, with every "
                    "drawn source in service)")
    groups = overlay.get("add_setting_groups") or {}
    if groups:
        gaps.append(f"extra setting groups on {', '.join(sorted(groups))} (the export reads one "
                    "group per trip unit from the GROUP attribute)")
    if overlay.get("patch_buses"):
        gaps.append(f"bus flags on {', '.join(sorted(overlay['patch_buses']))} (has_load: false "
                    "for inverter terminals the export cannot recognise as source buses)")
    if overlay.get("study"):
        gaps.append("study parameters (margins, voltage factors, clearing-time limit)")
    if overlay.get("add_grounding"):
        gaps.append("grounding elements")
    return gaps


def build_network(drawing: str | Path, overlay: dict, name: str | None = None) -> NetworkBuild:
    g = read_dxf(drawing)
    exported = to_faultline_dict(g, name)
    inv = drawn_inverters(drawing)
    net = apply_overlay(exported, overlay, label="overlay", drawn_inverters=inv)
    return NetworkBuild(exported, net, str(drawing), inv, list(g.warnings),
                        describe_gaps(exported, overlay))
