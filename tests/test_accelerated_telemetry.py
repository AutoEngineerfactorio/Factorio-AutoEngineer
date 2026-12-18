import sys
import unittest
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"agent"))
from accelerated_telemetry import measure_speed


class AcceleratedTelemetryTests(unittest.TestCase):
    def test_1x_4x_16x_64x(self):
        for speed in (1,4,16,64):
            with self.subTest(speed=speed):
                measured=measure_speed(0,60*speed,1,120*speed,speed)
                self.assertEqual(measured.actual_ups,60*speed)
                self.assertEqual(measured.game_units_per_second,120)
                self.assertEqual(measured.real_units_per_second,120*speed)
                self.assertEqual(measured.speed_achieved,speed)

    def test_real_ups_lag_behind_requested(self):
        measured=measure_speed(0,120,1,240,64)
        self.assertEqual(measured.actual_ups,120)
        self.assertEqual(measured.speed_achieved,2)

    def test_no_zero_delta_or_negative_production(self):
        for args in [(0,0,1,5,1),(0,60,0,5,1),(0,60,1,-1,1)]:
            with self.assertRaises(ValueError):
                measure_speed(*args)
