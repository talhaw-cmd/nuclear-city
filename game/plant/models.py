"""Simplified educational plant models. Pure maths, no rendering code."""
import math

CP_WATER = 4.18                         # kJ/(kg K)
STEAM_C = 275.0                         # saturated steam at roughly 6 MPa
QUALITY = 0.75                          # real cycle efficiency as a share of the Carnot limit
LATENT = 2400.0                         # kJ/kg, evaporating water near 35 C
J_PER_FISSION = 200e6 * 1.602176634e-19  # about 200 MeV
AMU_KG = 1.66053907e-27
U235_AMU = 235.0
COAL_J_PER_KG = 24e6
GEN_EFF = 0.985
H_STEAM = 10000.0                       # condensing steam film, W/(m2 K)
WALL_T, WALL_K = 0.0007, 16.0           # stainless tube wall: 0.7 mm, W/(m K)
FOUL_K = 1.0                            # deposit conductivity, W/(m K)


def sat_pressure_kpa(t_c):
    """Saturation pressure of water (Buck equation), valid for roughly 0-100 C."""
    return 0.61121 * math.exp((18.678 - t_c / 234.5) * (t_c / (257.14 + t_c)))


def power_cycle(thermal_mw, inlet_c, flow_m3s, approach=5.0):
    """Heat balance of a steam plant cooled by a flow of water.

    The cooling water is warmed by all the rejected heat, the condenser sits
    `approach` kelvin above the warmed water, and cycle efficiency is a fixed
    share of the Carnot limit. The three depend on each other, so iterate.
    """
    mcp = flow_m3s * 1000.0 * CP_WATER / 1000.0       # MW per kelvin
    hot = STEAM_C + 273.15
    eta = 0.3
    for _ in range(200):
        rise = thermal_mw * (1 - eta) / mcp
        t_cond = inlet_c + rise + approach
        carnot = max(0.0, 1 - (t_cond + 273.15) / hot)
        new = QUALITY * carnot
        done = abs(new - eta) < 1e-10
        eta = new
        if done:
            break
    elec = thermal_mw * eta
    reject = thermal_mw - elec
    rise = reject / mcp
    t_cond = inlet_c + rise + approach
    return {"eta": eta, "elec": elec, "reject": reject, "rise": rise, "t_cond": t_cond,
            "p_cond": sat_pressure_kpa(t_cond), "carnot": carnot, "outlet": inlet_c + rise}


def fission(thermal_mw, k, gens):
    rate = thermal_mw * 1e6 / J_PER_FISSION
    kg_day = rate * 86400 * U235_AMU * AMU_KG
    coal_t_day = thermal_mw * 1e6 * 86400 / COAL_J_PER_KG / 1000
    state = "Critical" if abs(k - 1) < 0.0025 else ("Subcritical" if k < 1 else "Supercritical")
    return {"rate": rate, "kg_day": kg_day, "coal_t_day": coal_t_day, "pop": k ** gens, "state": state}


def heat_transfer(foul_um, vel, dt_k, reject_mw):
    h_water = 5000.0 * (vel / 2.0) ** 0.8
    r = [1 / H_STEAM, WALL_T / WALL_K, foul_um * 1e-6 / FOUL_K, 1 / h_water]
    u = 1 / sum(r)
    clean = 1 / (sum(r) - r[2])
    return {"r": r, "u": u, "u_clean": clean, "loss": (1 - u / clean) * 100,
            "flux_kw": u * dt_k / 1000, "area": reject_mw * 1e6 / (u * dt_k)}


def turbine(steam_kgs, work_kjkg, poles, freq):
    shaft = steam_kgs * work_kjkg / 1000.0               # MW
    elec = shaft * GEN_EFF
    rpm = 120.0 * freq / poles
    omega = 2 * math.pi * rpm / 60.0
    return {"shaft": shaft, "elec": elec, "loss": shaft - elec, "rpm": rpm,
            "torque_knm": shaft * 1e6 / omega / 1000.0}


def cooling(reject_mw, share_pct, cycles, makeup_us):
    evap_kgs = reject_mw * 1000.0 * share_pct / 100.0 / LATENT
    evap = evap_kgs / 1000.0 * 3600.0                    # m3/h
    blow = evap / (cycles - 1.0)
    return {"evap": evap, "blow": blow, "makeup": evap + blow, "cond": cycles * makeup_us}
