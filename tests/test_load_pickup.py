"""Motor-start check: hand calculations, the ranking of the fixes, and bad input."""

from __future__ import annotations

import math
from dataclasses import replace

import pytest

from protected_dispatch.load_pickup import StartAssumptions, drawn_loads, largest_start
from protected_dispatch.overlay import apply_overlay

from .conftest import SCENARIO

A = StartAssumptions("DB_A2")


@pytest.fixture(scope="module")
def loads():
    return drawn_loads(SCENARIO / "site_sld.dxf")


def _fixed(base_build, fixes, fid):
    return apply_overlay(base_build.network, fixes[fid]["overlay"], label=fid)


def test_loads_come_from_the_drawing(loads):
    assert loads == {"DB_A1": 300, "RACK_A1": 30, "DB_A2": 180, "MSB_B": 150, "DB_B1": 60,
                     "SKT_B1": 5}


def test_low_set_limit_matches_a_hand_calculation(base_build, fixes, loads):
    r = largest_start(_fixed(base_build, fixes, "low-set-one-group"), loads, A)
    # sure-no-trip current of the incomer: 1.5 x 1250 A less the 10 % pickup tolerance
    limit_a = 1.5 * 1250 * 0.9
    run_per_kw = 1 / (math.sqrt(3) * 0.415 * 0.9)
    start_per_kw = 7 / (math.sqrt(3) * 0.415 * 0.86 * 0.94)
    # 510 kW is drawn below the incomer: 300 + 30 + 180
    hand = (limit_a - 510 * run_per_kw) / (start_per_kw - run_per_kw)
    assert r["set_by"] == "Q_A"
    assert r["largest_motor_kw"] == pytest.approx(hand, rel=1e-6)


def test_base_limit_is_the_feeder_long_time_element(base_build, loads):
    r = largest_start(base_build.network, loads, A)
    # t = 0.8 x 6 s x 36 / (I / 320 A)^2 is 10 s at the limit
    limit_a = 320 * math.sqrt(0.8 * 6 * 36 / 10)
    q = next(x for x in r["devices"] if x["device"] == "Q_A2")
    assert r["set_by"] == "Q_A2"
    assert q["current_at_limit_a"] == pytest.approx(limit_a, rel=1e-6)


def test_only_the_low_pickup_costs_starting_capacity(base_build, fixes, loads):
    base = largest_start(base_build.network, loads, A)["largest_motor_kw"]
    low = largest_start(_fixed(base_build, fixes, "low-set-one-group"), loads, A)
    mid = largest_start(_fixed(base_build, fixes, "pcs-2pu-mid-set"), loads, A)
    grp = largest_start(_fixed(base_build, fixes, "island-group"), loads, A)
    assert low["largest_motor_kw"] < base
    assert mid["largest_motor_kw"] == pytest.approx(base)
    # the worst setting group counts, so the island group is as tight as the low set
    assert grp["group"] == "island"
    assert grp["largest_motor_kw"] == pytest.approx(low["largest_motor_kw"])


def test_soft_starter_lets_the_whole_plant_start(base_build, fixes, loads):
    r = largest_start(_fixed(base_build, fixes, "low-set-one-group"), loads,
                      replace(A, start_multiple=3))
    assert r["whole_load_can_start"] and r["largest_motor_kw"] == 180


def test_bad_input_is_an_error(base_build, loads):
    with pytest.raises(ValueError, match="no load drawn"):
        largest_start(base_build.network, loads, replace(A, motor_bus="MV"))
    with pytest.raises(ValueError, match="start_multiple"):
        StartAssumptions("DB_A2", start_multiple=0.5)
    with pytest.raises(ValueError, match="motor_pf"):
        StartAssumptions("DB_A2", motor_pf=0)


def test_report_carries_the_check(small_result):
    r, _ = small_result
    assert set(r.load_pickup["designs"]) == {"base design", "island-group", "low-set-one-group"}
