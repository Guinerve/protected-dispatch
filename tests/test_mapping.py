from __future__ import annotations

import copy
import dataclasses

import pytest

from protected_dispatch.mapping import MappingError, allowed_modes, check_schedule, map_modes


def test_identity_mapping(site, base_build):
    m = map_modes(site, base_build.network)
    assert m == {k: k for k in ["G1", "G1+G2", "G1+G2+G3", "G1+BESS", "G1+G2+BESS",
                                "G1+G2+G3+BESS", "BESS"]}


def test_missing_faultline_mode_fails(site, base_build):
    net = copy.deepcopy(base_build.network)
    net["modes"] = [m for m in net["modes"] if m["id"] != "BESS"]
    with pytest.raises(MappingError, match="'BESS' is not a Faultline mode"):
        map_modes(site, net)


def test_source_mismatch_fails(site, base_build):
    net = copy.deepcopy(base_build.network)
    for m in net["modes"]:
        if m["id"] == "G1+BESS":
            m["sources"] = ["G1", "G2", "BESS", "PV"]
    with pytest.raises(MappingError, match="differ from Faultline"):
        map_modes(site, net)


def test_renamed_source_fails(site, base_build):
    net = copy.deepcopy(base_build.network)
    for s in net["sources"]:
        if s["id"] == "PV":
            s["id"] = "SOLAR"
    for m in net["modes"]:
        m["sources"] = ["SOLAR" if x == "PV" else x for x in m["sources"]]
    with pytest.raises(MappingError, match="not Faultline sources"):
        map_modes(site, net)


def test_undeclared_modes_fail(site, base_build):
    s = dataclasses.replace(site, modes=None)
    with pytest.raises(MappingError, match="declares no modes"):
        map_modes(s, base_build.network)


def test_allowed_and_schedule_checks(site, base_build):
    m = map_modes(site, base_build.network)
    assert allowed_modes(m, ["BESS", "G1+BESS", "not-a-mode"]) == ["G1+BESS", "BESS"]
    check_schedule(["G1+BESS", "BESS"], m)
    with pytest.raises(MappingError, match="unmapped"):
        check_schedule(["G1+BESS", "G9"], m)
    with pytest.raises(MappingError, match="outside the allowed"):
        check_schedule(["G1+BESS", "BESS"], m, allowed=["G1+BESS"])
