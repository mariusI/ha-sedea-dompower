"""Offline tests for the six-outlet energy accumulator."""

import unittest
from importlib.util import module_from_spec, spec_from_file_location
from math import inf, nan
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "custom_components" / "sedea_dompower" / "energy.py"
spec = spec_from_file_location("dompower_energy", SOURCE)
assert spec is not None and spec.loader is not None
energy = module_from_spec(spec)
spec.loader.exec_module(energy)

ZERO = (0.0,) * 6
LOAD = (360.0,) * 6  # 0.0001 kWh per second on each outlet.


class EnergyTests(unittest.TestCase):
    def setUp(self):
        self.meter = energy.EnergyAccumulator()

    def test_irregular_intervals_keep_channels_separate(self):
        self.meter.update((0, 100, 200, 300, 400, 500), 50)
        self.assertEqual(self.meter.totals, ZERO)
        self.meter.update((0, 100, 0, 300, 0, 500), 57.5)
        self.meter.update((0, 100, 0, 0, 400, 500), 80)
        watt_seconds = (0, 3000, 750, 5625, 6000, 15000)
        for actual, expected in zip(self.meter.totals, watt_seconds, strict=True):
            self.assertAlmostEqual(actual, expected / 3_600_000, places=14)

    def test_small_load_does_not_round_each_sample(self):
        for now in range(0, 86_401, 20):
            self.meter.update((0.05, 18.0, 0, 0, 0, 0), now)
        self.assertAlmostEqual(self.meter.totals[0], 0.0012, places=12)
        self.assertAlmostEqual(self.meter.totals[1], 0.432, places=12)
        self.assertEqual(self.meter.totals[2:], ZERO[2:])

    def test_restore_keeps_readings_and_excludes_downtime(self):
        self.meter.restore(5, 5.0)
        self.meter.update(LOAD, 50_000)
        self.assertEqual(self.meter.totals, (0, 0, 0, 0, 0, 5))
        self.meter.update(LOAD, 50_010)
        self.meter.restore(0, 1.0)
        self.meter.restore(0, 999.0)
        self.meter.restore(5, 999.0)
        self.meter.update(LOAD, 50_020)
        self.assertAlmostEqual(self.meter.totals[0], 1.002)
        self.assertAlmostEqual(self.meter.totals[5], 5.002)
        for value in self.meter.totals[1:5]:
            self.assertAlmostEqual(value, 0.002)

    def test_invalid_restore_does_not_claim_slot(self):
        for value in (None, -1.0, True, nan, inf, -inf, "3", 10**400):
            self.meter.restore(0, value)
        for index in (-1, 6, 0.0, False, "1", None):
            self.meter.restore(index, 9.0)
        self.assertEqual(self.meter.totals, ZERO)
        self.meter.restore(0, 1.25)
        self.meter.restore(1, 0.0)
        self.meter.restore(1, 2.0)
        self.assertEqual(self.meter.totals, (1.25, 0, 0, 0, 0, 0))

    def test_disconnect_skips_even_a_short_outage(self):
        self.meter.update(LOAD, 0)
        self.meter.update(LOAD, 10)
        previous = self.meter.totals
        self.meter.disconnect()
        self.meter.update(LOAD, 20)
        self.assertEqual(self.meter.totals, previous)
        self.meter.update(LOAD, 30)
        self.assertAlmostEqual(self.meter.totals[3], 0.002)
        self.assertAlmostEqual(previous[3], 0.001)

    def test_gap_boundary_and_resumption(self):
        self.assertEqual(energy.MAX_GAP_SECONDS, 60)
        self.meter.update(LOAD, 0)
        self.meter.update(LOAD, 60)
        self.meter.update(LOAD, 121)
        self.assertAlmostEqual(self.meter.totals[2], 0.006)
        self.meter.update(LOAD, 131)
        self.assertAlmostEqual(self.meter.totals[2], 0.007)

    def test_invalid_packet_breaks_continuity_for_all_outlets(self):
        packets = [(), LOAD[:-1], LOAD + (0,), None]
        packets.extend(LOAD[:5] + (v,) for v in (None, -1, nan, inf, True, "23"))
        for bad in packets:
            with self.subTest(bad=bad):
                meter = energy.EnergyAccumulator()
                meter.update(LOAD, 0)
                meter.update(bad, 10)
                meter.update(LOAD, 20)
                self.assertEqual(meter.totals, ZERO)
                meter.update(LOAD, 30)
                for value in meter.totals:
                    self.assertAlmostEqual(value, 0.001)

    def test_invalid_clock_does_not_count_an_interval_twice(self):
        for now in (9, nan, inf, -1, False, None):
            with self.subTest(now=now):
                meter = energy.EnergyAccumulator()
                meter.update(LOAD, 10)
                meter.update(LOAD, now)
                meter.update(LOAD, 20)
                self.assertEqual(meter.totals, ZERO)

    def test_same_timestamp_replaces_the_baseline(self):
        self.meter.update(ZERO, 10)
        self.meter.update(LOAD, 10)
        self.meter.update(LOAD, 20)
        for value in self.meter.totals:
            self.assertAlmostEqual(value, 0.001)


if __name__ == "__main__":
    unittest.main()
