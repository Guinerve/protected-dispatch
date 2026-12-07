from __future__ import annotations

import pytest

from protected_dispatch.overlay import apply_overlay
from protected_dispatch.protection import limit_sweep, verify


@pytest.fixture(scope="module")
def base(base_build):
    return verify(base_build.network, "PV")


def test_two_variants_are_checked(base):
    assert set(base.variants) == {"all sources", "PV offline"}
    assert base.faults_solved > 500


def test_base_design_verdicts(base):
    assert base.verified("strict") == ["G1+G2", "G1+G2+G3", "G1+BESS", "G1+G2+BESS",
                                       "G1+G2+G3+BESS"]
    bess = base.mode("BESS")
    assert not bess.verified("strict") and not bess.verified("intended")
    assert bess.failures_by_rule["source-overload race"] > 0
    # the battery-only island has the lowest fault level at the main board
    i = {m.id: m.min_fault_a["MSB_A"] for m in base.modes}
    assert min(i, key=i.get) == "BESS"
    # one set without the BESS fails sensitivity at the main boards with PV offline
    g1 = base.mode("G1")
    assert g1.passes["all sources"] and not g1.passes["PV offline"]


def test_island_group_needs_an_interlock(base_build, fixes):
    net = apply_overlay(base_build.network, fixes["island-group"]["overlay"])
    res = verify(net, "PV")
    bess = res.mode("BESS")
    assert bess.verified("intended")  # passes with the island group active
    assert not bess.verified("strict")  # fails if the normal group is still active
    assert sum(bess.mismatch_failures.values()) > 0
    assert sum(bess.design_failures.values()) == 0


def test_low_set_one_group_verifies_every_mode(base_build, fixes):
    net = apply_overlay(base_build.network, fixes["low-set-one-group"]["overlay"])
    res = verify(net, "PV")
    assert len(res.verified("strict")) == 7


def test_pcs_uprate_alone_does_not_verify(base_build, fixes):
    net = apply_overlay(base_build.network, fixes["pcs-2pu"]["overlay"])
    assert "BESS" not in verify(net, "PV").verified("strict")


def test_limit_sweep_moves_the_overload_point(base_build):
    rows = limit_sweep(base_build.network, "BESS", [1.2, 2.0], "BESS")
    assert [r["limit_pu"] for r in rows] == [1.2, 2.0]
    assert rows[1]["failures"] < rows[0]["failures"]
    assert not any(r["verified_strict"] for r in rows)
