"""Synthetic single line diagram (DXF) of the expeditionary compute site.

The drawing follows boardcheck's SLD conventions (boardcheck/docs/sld-dxf.md): busbars on
layer ``SLD_BUS``, wires on ``SLD_WIRE``, equipment as block inserts whose terminals are
``POINT`` entities on layer ``PIN``, and electrical data as block attributes.

boardcheck has no inverter block. The drawing shows the BESS and PV inverters as ``SLD_INV``
inserts. boardcheck ignores that block name, so the inverter data reach Faultline through the
overlay (see ``overlay.py`` and docs/pipeline.md). ``drawn_inverters`` lists the ``SLD_INV``
tags so that the overlay can only add an inverter that the drawing shows.

Every value is synthetic and illustrative. It is not a real site, product or design.
"""

from __future__ import annotations

from pathlib import Path

import ezdxf

BUS_LAYER, WIRE_LAYER, PIN_LAYER = "SLD_BUS", "SLD_WIRE", "PIN"
TWO_PIN = ("SLD_CB", "SLD_FUSE", "SLD_TX", "SLD_CABLE")
ONE_PIN_DOWN = ("SLD_GRID", "SLD_GEN")  # pin below the symbol (source above its bus)
ONE_PIN_UP = ("SLD_LOAD", "SLD_INV")  # pin above the symbol (equipment below its bus)

# Cable data per km at 20 degC (generic copper XLPE values, illustrative). r0 = 4 r1 and
# x0 = 4 x1 follow the convention of Faultline's Narara example; they are assumptions.
CABLES = {
    "2x240": {"R1": 0.0754, "X1": 0.0710, "PARALLEL": 2},
    "185": {"R1": 0.0991, "X1": 0.0720},
    "120": {"R1": 0.153, "X1": 0.0720},
    "16": {"R1": 1.15, "X1": 0.0800},
    "6": {"R1": 3.08, "X1": 0.0900},
}


def _cable(kind: str, tag: str, length_m: float) -> dict:
    c = dict(CABLES[kind])
    par = c.pop("PARALLEL", None)
    vals = {"TAG": tag, "LENGTH_M": length_m, "R1": c["R1"], "X1": c["X1"],
            "R0": round(4 * c["R1"], 4), "X0": round(4 * c["X1"], 4)}
    if par:
        vals["PARALLEL"] = par
    return vals


def _define_blocks(doc) -> None:
    for name in TWO_PIN:
        blk = doc.blocks.new(name)
        blk.add_lwpolyline([(-2, -3), (2, -3), (2, 3), (-2, 3)], close=True)
        blk.add_line((0, 3), (0, 5))
        blk.add_line((0, -3), (0, -5))
        blk.add_point((0, 5), dxfattribs={"layer": PIN_LAYER})
        blk.add_point((0, -5), dxfattribs={"layer": PIN_LAYER})
    for name in ONE_PIN_DOWN:
        blk = doc.blocks.new(name)
        blk.add_circle((0, 3), 2.5)
        blk.add_line((0, 0.5), (0, -5))
        blk.add_point((0, -5), dxfattribs={"layer": PIN_LAYER})
    for name in ONE_PIN_UP:
        blk = doc.blocks.new(name)
        if name == "SLD_LOAD":
            blk.add_lwpolyline([(-2, -3), (2, -3), (0, -6)], close=True)
        else:  # inverter: a box with a sine-wave-like slash
            blk.add_lwpolyline([(-3, -9), (3, -9), (3, -3), (-3, -3)], close=True)
            blk.add_line((-3, -9), (3, -3))
        blk.add_line((0, 5), (0, -3))
        blk.add_point((0, 5), dxfattribs={"layer": PIN_LAYER})
    blk = doc.blocks.new("SLD_BUSTAG")
    blk.add_point((0, 0), dxfattribs={"layer": PIN_LAYER})


def make_site_dxf(path: str | Path) -> Path:
    """Write the synthetic site SLD and return its path."""
    doc = ezdxf.new("R2010")
    for layer in (BUS_LAYER, WIRE_LAYER, PIN_LAYER):
        doc.layers.add(layer)
    _define_blocks(doc)
    msp = doc.modelspace()

    def place(name: str, x: float, y: float, values: dict) -> None:
        ref = msp.add_blockref(name, (x, y))
        for k, (tag, val) in enumerate(values.items()):
            ref.add_attrib(tag, str(val), insert=(x + 3, y + 2 - 1.6 * k),
                           dxfattribs={"height": 1.2})

    def bus(x0: float, x1: float, y: float, bid: str, kv: float, desc: str,
            fault_study: str = "") -> None:
        msp.add_line((x0, y), (x1, y), dxfattribs={"layer": BUS_LAYER})
        place("SLD_BUSTAG", x0, y, {"ID": bid, "KV": kv, "DESC": desc,
                                    "FAULT_STUDY": fault_study})

    def wire(a: tuple[float, float], b: tuple[float, float]) -> None:
        msp.add_line(a, b, dxfattribs={"layer": WIRE_LAYER})

    def chain_down(x: float, y_top: float, items: list[tuple[str, dict]]) -> float:
        """Place two-terminal blocks in a vertical chain below ``y_top``; return the bottom."""
        y = y_top
        for name, vals in items:
            wire((x, y), (x, y - 5))
            y -= 5
            place(name, x, y - 5, vals)
            y -= 10
        return y

    # ---- MV switchgear (11 kV). MV protection is not modelled (see overlay assumptions).
    bus(-140, 260, 200, "MV", 11.0, "11 kV site switchgear (MV faults not studied)", "no")
    for i, x in enumerate((-120, -80, -40), start=1):
        place("SLD_GEN", x, 215, {"TAG": f"G{i}", "KV": 11.0, "SN_KVA": 1000, "XD_PP": 0.16,
                                  "XR": 15})
        wire((x, 210), (x, 200))

    # ---- LV board A: compute hall A (the board that gets a DV record)
    tx = {"SN_KVA": 1000, "UK_PCT": 6.0, "XR": 6.0, "VECTOR": "Dyn11", "HV_KV": 11.0,
          "LV_KV": 0.415}
    acb = {"KIND": "acb", "IN_A": 1600, "IR_A": 1250, "TR_S": 12, "ISD_X": 4, "TSD_S": 0.4,
           "GROUP": "normal"}
    y = chain_down(0, 200, [("SLD_TX", {"TAG": "TX_A", **tx})])
    place("SLD_CB", 0, y - 5, {"TAG": "Q_A", **acb})  # pins touch the transformer LV pin
    wire((0, y - 10), (0, 160))
    bus(-60, 60, 160, "MSB_A", 0.415, "LV main switchboard A, compute hall A")
    mccb_a1 = {"TAG": "Q_A1", "KIND": "mccb", "IN_A": 630, "IR_A": 500, "TR_S": 6, "ISD_X": 5,
               "TSD_S": 0.2, "GROUP": "normal"}
    mccb_a2 = {"TAG": "Q_A2", "KIND": "mccb", "IN_A": 400, "IR_A": 320, "TR_S": 6, "ISD_X": 5,
               "TSD_S": 0.2, "GROUP": "normal"}
    # feeder A1: compute row 1, then one 63 A rack circuit
    wire((-40, 160), (-40, 155))
    place("SLD_CB", -40, 150, mccb_a1)
    wire((-40, 145), (-40, 140))
    place("SLD_CABLE", -40, 135, _cable("2x240", "C_A1", 80))
    wire((-40, 130), (-40, 120))
    bus(-58, -22, 120, "DB_A1", 0.415, "compute row 1 distribution board")
    place("SLD_LOAD", -30, 110, {"TAG": "L_A1", "KW": 300})
    wire((-30, 120), (-30, 115))
    wire((-48, 120), (-48, 115))
    place("SLD_CB", -48, 110, {"TAG": "F_RA1", "KIND": "mcb", "RATING_A": 63, "CURVE": "C"})
    place("SLD_CABLE", -48, 100, _cable("16", "C_RA1", 25))
    wire((-48, 95), (-48, 85))
    bus(-56, -40, 85, "RACK_A1", 0.415, "rack row 1 power distribution unit")
    place("SLD_LOAD", -48, 75, {"TAG": "L_RA1", "KW": 30})
    wire((-48, 85), (-48, 80))
    # feeder A2: cooling plant
    wire((40, 160), (40, 155))
    place("SLD_CB", 40, 150, mccb_a2)
    wire((40, 145), (40, 140))
    place("SLD_CABLE", 40, 135, _cable("185", "C_A2", 120))
    wire((40, 130), (40, 120))
    bus(25, 55, 120, "DB_A2", 0.415, "cooling plant distribution board")
    place("SLD_LOAD", 40, 110, {"TAG": "L_A2", "KW": 180})
    wire((40, 120), (40, 115))

    # ---- LV board B: support (camp, communications, workshops)
    y = chain_down(120, 200, [("SLD_TX", {"TAG": "TX_B", **tx})])
    place("SLD_CB", 120, y - 5, {"TAG": "Q_B", **acb})
    wire((120, y - 10), (120, 160))
    bus(90, 160, 160, "MSB_B", 0.415, "LV main switchboard B, support")
    place("SLD_LOAD", 150, 150, {"TAG": "L_B", "KW": 150})
    wire((150, 160), (150, 155))
    wire((105, 160), (105, 155))
    place("SLD_CB", 105, 150, {"TAG": "Q_B1", "KIND": "mccb", "IN_A": 400, "IR_A": 250,
                                "TR_S": 6, "ISD_X": 5, "TSD_S": 0.2, "GROUP": "normal"})
    wire((105, 145), (105, 140))
    place("SLD_CABLE", 105, 135, _cable("120", "C_B1", 150))
    wire((105, 130), (105, 120))
    bus(92, 128, 120, "DB_B1", 0.415, "communications and camp distribution board")
    place("SLD_LOAD", 120, 110, {"TAG": "L_B1", "KW": 60})
    wire((120, 120), (120, 115))
    wire((100, 120), (100, 115))
    place("SLD_CB", 100, 110, {"TAG": "F_SB1", "KIND": "mcb", "RATING_A": 32, "CURVE": "C"})
    place("SLD_CABLE", 100, 100, _cable("6", "C_SB1", 40))
    wire((100, 95), (100, 85))
    bus(94, 106, 85, "SKT_B1", 0.415, "socket-outlet final circuit (far end)")
    place("SLD_LOAD", 100, 75, {"TAG": "L_SB1", "KW": 5})
    wire((100, 85), (100, 80))

    # ---- BESS and PV, each on its own step-up transformer. The inverters are SLD_INV blocks.
    for x, tag, tx_tag, bus_id, kva, inv_kva, desc in (
        (200, "BESS", "TX_BESS", "BESS_LV", 2000, 1500, "BESS inverter terminals (0.69 kV)"),
        (240, "PV", "TX_PV", "PV_LV", 1250, 1000, "PV inverter terminals (0.69 kV)"),
    ):
        y = chain_down(x, 200, [("SLD_TX", {"TAG": tx_tag, "SN_KVA": kva, "UK_PCT": 6.0, "XR": 8.0,
                                        "VECTOR": "Dyn11", "HV_KV": 11.0, "LV_KV": 0.69})])
        wire((x, y), (x, 170))
        bus(x - 10, x + 10, 170, bus_id, 0.69, desc, "no")
        wire((x, 170), (x, 165))
        place("SLD_INV", x, 160, {"TAG": tag, "SN_KVA": inv_kva,
                                  "NOTE": "inverter data in overlay.yaml"})

    out = Path(path)
    doc.saveas(out)
    return out


def drawn_inverters(path: str | Path) -> list[str]:
    """Tags of the ``SLD_INV`` inserts in a drawing (boardcheck does not read them)."""
    doc = ezdxf.readfile(str(path))
    tags = []
    for e in doc.modelspace().query("INSERT"):
        if e.dxf.name.upper() == "SLD_INV":
            attrs = {a.dxf.tag.upper(): a.dxf.text.strip() for a in e.attribs}
            if attrs.get("TAG"):
                tags.append(attrs["TAG"])
    return tags
