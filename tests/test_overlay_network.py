from __future__ import annotations

import copy

import pytest
from faultline import network_from_dict

from protected_dispatch.drawing import drawn_inverters, make_site_dxf
from protected_dispatch.network import build_network
from protected_dispatch.overlay import OverlayError, apply_overlay, without_source

from .conftest import SCENARIO

TINY = {
    "schema_version": "0.1", "name": "tiny",
    "buses": [{"id": "B1", "kv": 0.415}, {"id": "B2", "kv": 0.415}],
    "branches": [{"kind": "switch", "id": "S1", "from": "B1", "to": "B2"}],
    "sources": [{"kind": "grid", "id": "GRID", "bus": "B1", "sk_mva": 10}],
    "devices": [{"kind": "mccb", "id": "Q1", "branch": "S1", "in_a": 400,
                 "settings": {"normal": {"ir_a": 400, "tr_s": 6}}},
                {"kind": "mcb", "id": "M1", "branch": "S1", "rating_a": 32, "curve": "C"}],
    "modes": [{"id": "normal", "sources": ["GRID"], "setting_group": "normal"}],
}
INV = {"kind": "inverter", "id": "BESS", "bus": "B1", "control": "grid_forming", "sn_kva": 100}


def test_overlay_rules_and_no_mutation():
    src = copy.deepcopy(TINY)
    out = apply_overlay(src, {
        "add_sources": [INV],
        "add_setting_groups": {"Q1": {"island": {"ir_a": 200, "tr_s": 6}}},
        "patch_devices": {"M1": {"curve": "B"}},
        "modes": [{"id": "grid", "sources": ["GRID"]}, {"id": "island", "sources": ["BESS"]}],
        "patch_modes": {"island": {"setting_group": "island"}},
        "assumptions": ["x"],
    }, drawn_inverters=["BESS"])
    assert src == TINY  # input untouched
    assert [s["id"] for s in out["sources"]] == ["GRID", "BESS"]
    assert set(out["devices"][0]["settings"]) == {"normal", "island"}
    assert out["devices"][1]["curve"] == "B"
    assert out["modes"][1]["setting_group"] == "island"
    assert out["assumptions"] == ["x"]
    network_from_dict(out)  # Faultline accepts the result


@pytest.mark.parametrize("ov, msg", [
    ({"bogus": 1}, "unknown keys"),
    ({"add_sources": [{**INV, "id": "GRID"}]}, "already exists"),
    ({"add_sources": [{**INV, "bus": "NOPE"}]}, "unknown bus"),
    ({"patch_sources": {"NOPE": {"sk_mva": 1}}}, "not in the network"),
    ({"add_setting_groups": {"M1": {"g": {}}}}, "not a trip unit"),
    ({"add_setting_groups": {"Q1": {"normal": {}}}}, "already has group"),
    ({"patch_settings": {"Q1": {"island": {"ir_a": 1}}}}, "has no group"),
    ({"modes": [{"id": "m", "sources": ["NOPE"]}]}, "unknown sources"),
    ({"patch_modes": {"normal": {"sources": []}}}, "may not change the sources"),
])
def test_overlay_fails_loudly(ov, msg):
    with pytest.raises(OverlayError, match=msg):
        apply_overlay(TINY, ov)


def test_overlay_refuses_undrawn_inverter():
    with pytest.raises(OverlayError, match="not drawn"):
        apply_overlay(TINY, {"add_sources": [INV]}, drawn_inverters=["PV"])


def test_without_source_removes_it_from_every_mode():
    net = apply_overlay(TINY, {"add_sources": [INV], "modes": [
        {"id": "a", "sources": ["GRID", "BESS"]}, {"id": "b", "sources": ["BESS"]}]})
    out = without_source(net, "BESS", "night")
    assert [m["sources"] for m in out["modes"]] == [["GRID"], []]
    assert [m["sources"] for m in net["modes"]] == [["GRID", "BESS"], ["BESS"]]


def test_shipped_drawing_is_reproducible(tmp_path):
    p = make_site_dxf(tmp_path / "site.dxf")
    assert drawn_inverters(p) == ["BESS", "PV"]
    from boardcheck.sld import read_dxf, to_faultline_dict

    a = to_faultline_dict(read_dxf(p), "x")
    b = to_faultline_dict(read_dxf(SCENARIO / "site_sld.dxf"), "x")
    for key in ("buses", "branches", "sources", "devices", "modes"):
        assert a[key] == b[key]


def test_drawing_to_network(overlay, base_build):
    ex = base_build.exported
    # boardcheck reads the gensets, transformers, cables and breakers from the drawing
    assert {s["id"] for s in ex["sources"]} == {"G1", "G2", "G3"}
    assert {d["id"] for d in ex["devices"]} == {"Q_A", "Q_A1", "Q_A2", "Q_B", "Q_B1", "F_RA1",
                                                "F_SB1"}
    assert [m["id"] for m in ex["modes"]] == ["normal"]
    net = base_build.network
    assert {s["id"] for s in net["sources"]} == {"G1", "G2", "G3", "BESS", "PV"}
    assert len(net["modes"]) == 7
    assert any("inverter" in g for g in base_build.gaps)
    assert any("operating modes" in g for g in base_build.gaps)
    network_from_dict(copy.deepcopy(net))


def test_build_network_rejects_overlay_inverter_not_in_drawing(overlay):
    ov = copy.deepcopy(overlay)
    ov["add_sources"].append({**ov["add_sources"][0], "id": "BESS2"})
    with pytest.raises(OverlayError, match="BESS2"):
        build_network(SCENARIO / "site_sld.dxf", ov)
