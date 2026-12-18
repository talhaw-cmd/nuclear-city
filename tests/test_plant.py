"""Plant Education Hall tests. No window needed:  python -m unittest"""
import itertools
import unittest

from game.plant import models as M
from game.plant.stations import PARAMS, STATIONS, Lab


class Models(unittest.TestCase):
    def test_saturation_pressure(self):
        self.assertAlmostEqual(M.sat_pressure_kpa(100), 101.3, delta=1.0)
        self.assertAlmostEqual(M.sat_pressure_kpa(20), 2.34, delta=0.05)

    def test_energy_balance_and_carnot(self):
        for t, inlet, flow in itertools.product((1000, 3000, 3600), (5, 20, 35), (10, 40, 60)):
            c = M.power_cycle(t, inlet, flow)
            self.assertAlmostEqual(c["elec"] + c["reject"], t, places=6)
            self.assertLessEqual(c["eta"], c["carnot"] + 1e-6)
            self.assertGreater(c["eta"], 0)

    def test_default_plant_is_realistic(self):
        c = M.power_cycle(3000, 20, 40)
        self.assertTrue(0.30 < c["eta"] < 0.36)
        self.assertTrue(4 < c["p_cond"] < 9)

    def test_warm_water_costs_electricity(self):
        self.assertGreater(M.power_cycle(3000, 10, 40)["elec"], M.power_cycle(3000, 30, 40)["elec"])
        self.assertGreater(M.power_cycle(3000, 20, 60)["elec"], M.power_cycle(3000, 20, 15)["elec"])

    def test_fission_numbers(self):
        f = M.fission(3000, 1.0, 10)
        self.assertAlmostEqual(f["kg_day"], 3.17, delta=0.1)
        self.assertAlmostEqual(f["coal_t_day"], 10800, delta=50)
        self.assertEqual(f["state"], "Critical")
        self.assertEqual(M.fission(3000, 0.95, 5)["state"], "Subcritical")
        self.assertEqual(M.fission(3000, 1.05, 5)["state"], "Supercritical")
        self.assertAlmostEqual(M.fission(3000, 1.1, 2)["pop"], 1.21)

    def test_fouling_and_velocity(self):
        clean = M.heat_transfer(0, 2.0, 15, 2000)
        self.assertTrue(2000 < clean["u"] < 4000)
        self.assertAlmostEqual(clean["loss"], 0, places=9)
        dirty = M.heat_transfer(300, 2.0, 15, 2000)
        self.assertLess(dirty["u"], clean["u"])
        self.assertGreater(dirty["area"], clean["area"])
        self.assertLess(M.heat_transfer(0, 1.0, 15, 2000)["u"], clean["u"])

    def test_turbine(self):
        self.assertEqual(M.turbine(1500, 600, 4, 50)["rpm"], 1500)
        self.assertEqual(M.turbine(1500, 600, 2, 50)["rpm"], 3000)
        self.assertEqual(M.turbine(1500, 600, 4, 60)["rpm"], 1800)
        t = M.turbine(1500, 600, 4, 50)
        self.assertAlmostEqual(t["shaft"], 900)
        self.assertAlmostEqual(t["elec"] + t["loss"], t["shaft"])

    def test_cooling(self):
        w = M.cooling(2000, 75, 4, 300)
        self.assertAlmostEqual(w["evap"], 2250, delta=1)
        self.assertAlmostEqual(w["blow"], w["evap"] / 3)
        self.assertAlmostEqual(w["makeup"], w["evap"] + w["blow"])
        self.assertEqual(w["cond"], 1200)


class Stations(unittest.TestCase):
    def test_every_corner_of_every_station_computes(self):
        for s in STATIONS.values():
            self.assertLessEqual(len(s.params), 4)
            shape = None
            for corner in itertools.product(*[(PARAMS[k].lo, PARAMS[k].hi) for k in s.params]):
                lab = Lab()
                for k, v in zip(s.params, corner):
                    lab.set(k, v)
                r = lab.result(s.id)
                self.assertLessEqual(len(r["readings"]), 6)
                this = (len(r["readings"]), len(r["bars"]), len(r["flow"]))
                shape = shape or this
                self.assertEqual(shape, this, s.id)
                self.assertTrue(all(b[1] >= 0 for b in r["bars"]))

    def test_lab_clamps_snaps_and_resets(self):
        lab = Lab()
        lab.set("thermal", 99999)
        self.assertEqual(lab.values["thermal"], 3600)
        lab.set("thermal", 2024)
        self.assertEqual(lab.values["thermal"], 2000)
        lab.set_fraction("inlet", 0.5)
        self.assertEqual(lab.values["inlet"], 20)
        lab.reset()
        self.assertEqual(lab.values["thermal"], 3000)

    def test_shared_inputs_connect_stations(self):
        lab = Lab()
        before = lab.result("cooling")["readings"][1][1]
        lab.set("thermal", 1500)
        self.assertNotEqual(before, lab.result("cooling")["readings"][1][1])

    def test_monitor_alarms(self):
        lab = Lab()
        self.assertEqual(lab.result("monitor")["readings"][-1][2], "ok")
        lab.set("air", 100)
        lab.set("inlet", 35)
        lab.set("flow", 10)
        self.assertEqual(lab.result("monitor")["readings"][-1][2], "alarm")


if __name__ == "__main__":
    unittest.main()
