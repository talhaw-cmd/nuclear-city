"""The six stations of the Plant Education Hall. Pure data and maths, no rendering code."""
from dataclasses import dataclass
from typing import Callable

from . import models as M


@dataclass(frozen=True)
class Param:
    key: str
    label: str
    lo: float
    hi: float
    default: float
    unit: str
    step: float
    dec: int = 0

    def text(self, v):
        return f"{v:.{self.dec}f} {self.unit}".strip()


PARAMS = {p.key: p for p in (
    Param("thermal", "Heat input to steam cycle", 1000, 3600, 3000, "MW thermal", 50),
    Param("inlet", "Cooling water inlet temperature", 5, 35, 20, "C", 1),
    Param("flow", "Cooling water flow", 10, 60, 40, "m3/s", 1),
    Param("k", "Neutron multiplication factor k", 0.90, 1.10, 1.0, "", 0.005, 3),
    Param("gens", "Neutron generations to show", 1, 50, 10, "", 1),
    Param("foul", "Deposit thickness on tube", 0, 500, 0, "um", 10),
    Param("vel", "Cooling water velocity in tube", 0.5, 3.0, 2.0, "m/s", 0.1, 1),
    Param("dt", "Steam-to-water temperature difference", 5, 30, 15, "K", 1),
    Param("steam", "Steam flow to turbine", 800, 2000, 1650, "kg/s", 50),
    Param("work", "Work taken from each kg of steam", 400, 800, 600, "kJ/kg", 10),
    Param("poles", "Generator poles", 2, 4, 4, "", 2),
    Param("freq", "Grid frequency", 50, 60, 50, "Hz", 10),
    Param("share", "Heat rejected by evaporation", 50, 90, 75, "%", 5),
    Param("cycles", "Cycles of concentration", 1.5, 8, 4, "", 0.5, 1),
    Param("mkcond", "Makeup water conductivity", 100, 600, 300, "uS/cm", 25),
    Param("air", "Condenser air in-leakage (arbitrary)", 0, 100, 0, "%", 5),
)}


def _band(v, warn, alarm, low_is_bad=False):
    if low_is_bad:
        return "alarm" if v < alarm else "warn" if v < warn else "ok"
    return "alarm" if v > alarm else "warn" if v > warn else "ok"


def _flow(v, c):
    return [("Heat source", f"{v['thermal']:,.0f} MWt"), ("Steam", f"{M.STEAM_C:.0f} C"),
            ("Turbine-generator", f"{c['elec']:,.0f} MWe"),
            ("Condenser", f"{c['t_cond']:.0f} C  {c['p_cond']:.1f} kPa"),
            ("Cooling water", f"{v['inlet']:.0f} > {c['outlet']:.0f} C")]


def _cycle(v):
    c = M.power_cycle(v["thermal"], v["inlet"], v["flow"])
    pct = c["eta"] * 100
    return {"readings": [
        ("Electrical output", f"{c['elec']:,.0f} MWe", None),
        ("Thermal efficiency", f"{pct:.1f} %", _band(pct, 31, 28, True)),
        ("Heat rejected to cooling water", f"{c['reject']:,.0f} MW", None),
        ("Cooling water temperature rise", f"{c['rise']:.1f} K", _band(c["rise"], 13, 16)),
        ("Condenser pressure", f"{c['p_cond']:.1f} kPa", _band(c["p_cond"], 10, 15))],
        "bars": [("Electricity", c["elec"], "cyan", f"Electricity   {c['elec']:,.0f} MW   ({pct:.1f}%)"),
                 ("Rejected", c["reject"], "orange", f"Rejected heat   {c['reject']:,.0f} MW   ({100 - pct:.1f}%)")],
        "flow": _flow(v, c)}


def _fission(v):
    f = M.fission(v["thermal"], v["k"], int(v["gens"]))
    status = {"Critical": "ok", "Subcritical": "warn", "Supercritical": "alarm"}[f["state"]]
    return {"readings": [
        ("Fissions per second", f"{f['rate']:.2e}", None),
        ("Fuel fissioned per day (as U-235)", f"{f['kg_day']:.2f} kg", None),
        ("Coal with the same energy per day", f"{f['coal_t_day']:,.0f} tonnes", None),
        (f"Neutron population after {int(v['gens'])} generations", f"x {f['pop']:.2f}", None),
        ("Chain reaction (concept)", f["state"], status)], "bars": [], "flow": []}


def _heat(v):
    cyc = M.power_cycle(v["thermal"], v["inlet"], v["flow"])
    h = M.heat_transfer(v["foul"], v["vel"], v["dt"], cyc["reject"])
    tot = sum(h["r"])
    names = ("Steam film", "Tube wall", "Deposit", "Water film")
    cols = ("cyan", "muted", "orange", "blue")
    return {"readings": [
        ("Heat transfer coefficient U", f"{h['u']:,.0f} W/m2K", None),
        ("U with a clean tube", f"{h['u_clean']:,.0f} W/m2K", None),
        ("Loss caused by deposit", f"{h['loss']:.1f} %", _band(h["loss"], 15, 30)),
        ("Heat flux through the tube", f"{h['flux_kw']:,.1f} kW/m2", None),
        ("Tube area to reject the plant's heat", f"{h['area']:,.0f} m2", None)],
        "bars": [(n, r, c, f"{n}   {r / tot * 100:.0f}% of resistance") for n, r, c in zip(names, h["r"], cols)],
        "flow": []}


def _turbine(v):
    t = M.turbine(v["steam"], v["work"], int(v["poles"]), v["freq"])
    return {"readings": [
        ("Turbine shaft power", f"{t['shaft']:,.0f} MW", None),
        ("Generator electrical output", f"{t['elec']:,.0f} MWe", None),
        ("Generator losses (heat)", f"{t['loss']:,.1f} MW", None),
        ("Shaft speed", f"{t['rpm']:,.0f} rpm", None),
        ("Shaft torque", f"{t['torque_knm']:,.0f} kNm", None)],
        "bars": [("Electricity", t["elec"], "cyan", f"Electricity   {t['elec']:,.0f} MW   (98.5%)"),
                 ("Losses", t["loss"], "orange", f"Generator losses   {t['loss']:,.1f} MW   (1.5%)")],
        "flow": []}


def _cooling(v):
    c = M.power_cycle(v["thermal"], v["inlet"], v["flow"])
    w = M.cooling(c["reject"], v["share"], v["cycles"], v["mkcond"])
    return {"readings": [
        ("Heat to be rejected", f"{c['reject']:,.0f} MW", None),
        ("Evaporation loss", f"{w['evap']:,.0f} m3/h", None),
        ("Blowdown", f"{w['blow']:,.0f} m3/h", None),
        ("Makeup water needed", f"{w['makeup']:,.0f} m3/h", None),
        ("Circulating water conductivity", f"{w['cond']:,.0f} uS/cm", _band(w["cond"], 1500, 2500))],
        "bars": [("Evaporated", w["evap"], "cyan", f"Evaporated   {w['evap']:,.0f} m3/h"),
                 ("Blowdown", w["blow"], "orange", f"Blowdown   {w['blow']:,.0f} m3/h")],
        "flow": []}


def _monitor(v):
    c = M.power_cycle(v["thermal"], v["inlet"], v["flow"], 5.0 + 0.15 * v["air"])
    pct = c["eta"] * 100
    rows = [("Electrical output", f"{c['elec']:,.0f} MWe", "ok"),
            ("Thermal efficiency", f"{pct:.1f} %", _band(pct, 31, 28, True)),
            ("Cooling water temperature rise", f"{c['rise']:.1f} K", _band(c["rise"], 13, 16)),
            ("Condenser pressure", f"{c['p_cond']:.1f} kPa", _band(c["p_cond"], 10, 15))]
    worst = "alarm" if any(r[2] == "alarm" for r in rows) else "warn" if any(r[2] == "warn" for r in rows) else "ok"
    rows.append(("Board status", {"ok": "Normal", "warn": "WARNING", "alarm": "ALARM"}[worst], worst))
    return {"readings": rows, "bars": [], "flow": _flow(v, c)}


@dataclass(frozen=True)
class Station:
    id: str
    title: str
    short: str
    tag: str
    concept: str
    limits: str
    params: tuple
    bar_title: str
    compute: Callable


STATIONS = {s.id: s for s in (
    Station("cycle", "Power Cycle & Efficiency", "POWER CYCLE", "THERMAL SYSTEMS  |  ENERGY EFFICIENCY",
            "Heat from fission makes steam. The steam turns a turbine and generator, is condensed back to water "
            "and is pumped round again. Only part of the heat can become electricity. The rest must leave through "
            "the condenser, and the colder the cooling water, the more electricity the same heat can make. Change "
            "the inputs and watch efficiency, rejected heat and condenser pressure respond together.",
            "Simplified model. Steam is fixed at 275 C (about 6 MPa). Efficiency is 75% of the Carnot limit between "
            "steam and condenser temperature. All rejected heat warms the cooling water and the condenser sits 5 K "
            "above it. For learning only, not plant design or validated analysis.",
            ("thermal", "inlet", "flow"), "Where the heat goes", _cycle),
    Station("fission", "Fission & Reactor Physics", "FISSION", "NUCLEAR ENERGY FUNDAMENTALS",
            "Splitting a heavy nucleus releases about 200 MeV, millions of times more energy per atom than burning "
            "fuel. The plant uses that as heat. The multiplication factor k is the average number of neutrons from "
            "one fission that go on to cause another fission. Below 1 a chain reaction dies away, at 1 it holds "
            "steady and above 1 it grows. Try values and see how quickly the neutron population changes.",
            "Concept only. A real reactor has no such slider: delayed neutrons, engineered feedback, redundant "
            "protection and strict procedures keep power steady. Fuel use counts all fission energy as if it came "
            "from U-235. Neutron generation times are not modelled.",
            ("thermal", "k", "gens"), "", _fission),
    Station("heat", "Heat Transfer", "HEAT TRANSFER", "CONDENSER TUBE  |  RESISTANCES IN SERIES",
            "Heat reaches the cooling water through a chain of resistances: the condensing steam film, the tube "
            "wall, any deposit and the water film. A thicker deposit or slower water adds resistance, so the same "
            "surface moves less heat and more tube area is needed. The bar shows which layer holds the heat back "
            "the most.",
            "Steady one-dimensional model. Steam film 10,000 W/m2K, stainless wall 0.7 mm, deposit conductivity "
            "1 W/mK, water film scaled with velocity to the power 0.8. The temperature difference is an input, "
            "not solved. Area uses the heat rejected on the Power Cycle board.",
            ("foul", "vel", "dt"), "Where the resistance is", _heat),
    Station("turbine", "Turbine-Generator", "TURBINE-GEN", "ROTATING MACHINERY  |  GRID CONNECTION",
            "Expanding steam pushes on the turbine blades and gives up work. The shaft drives a generator that is "
            "locked to the grid frequency: speed = 120 x frequency / poles. Large turbines on saturated steam "
            "usually run at 1500 or 1800 rpm. A small part of the shaft power is lost as heat inside the generator.",
            "Steam flow and work per kg are independent inputs here. In a real plant they follow from the heat "
            "input and steam conditions. Generator efficiency is fixed at 98.5%.",
            ("steam", "work", "poles", "freq"), "Shaft power", _turbine),
    Station("cooling", "Cooling & Water Chemistry", "COOLING & WATER", "COOLING SYSTEMS  |  WATER CHEMISTRY",
            "Heat that cannot become electricity has to go somewhere. A cooling tower rejects most of it by "
            "evaporating a little water. Evaporation leaves dissolved salts behind, so some water is bled off "
            "(blowdown) and replaced. Higher cycles of concentration save water but make the circulating water "
            "saltier, which raises the risk of scale and corrosion.",
            "Evaporation takes 2400 kJ/kg and drift loss is ignored. Conductivity is makeup conductivity times "
            "cycles. Alarm levels are teaching values, not limits for any real plant.",
            ("share", "cycles", "mkcond"), "Makeup water", _cooling),
    Station("monitor", "Plant Monitoring", "MONITORING", "PROCESS INSTRUMENTATION",
            "Operators watch instruments to understand the state of the plant. Every reading has a warning band "
            "and an alarm band. One change, such as warmer cooling water or air leaking into the condenser, shows "
            "up in several readings at once. Change the inputs and watch the board.",
            "Teaching alarm levels: condenser pressure 10 kPa warning and 15 kPa alarm, cooling water rise 13 K "
            "and 16 K, efficiency below 31% and 28%. This is not a control panel and does not represent any real "
            "plant's setpoints.",
            ("thermal", "inlet", "flow", "air"), "", _monitor),
)}


class Lab:
    """Holds the slider values shared by every station."""

    def __init__(self):
        self.values = {}
        self.reset()

    def reset(self):
        self.values = {k: p.default for k, p in PARAMS.items()}

    def set(self, key, value):
        p = PARAMS[key]
        value = min(p.hi, max(p.lo, value))
        self.values[key] = round(round((value - p.lo) / p.step) * p.step + p.lo, 6)

    def fraction(self, key):
        p = PARAMS[key]
        return (self.values[key] - p.lo) / (p.hi - p.lo)

    def set_fraction(self, key, f):
        p = PARAMS[key]
        self.set(key, p.lo + min(1.0, max(0.0, f)) * (p.hi - p.lo))

    def result(self, sid):
        return STATIONS[sid].compute(self.values)
