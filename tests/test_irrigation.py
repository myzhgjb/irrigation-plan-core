"""irrigation-plan-core 单元测试：作物、蒸散、水量平衡、调度、预算、时段优化。

运行：python -m unittest discover -s tests -v
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.budget import WaterBudget  # noqa: E402
from src.crop import available_crops, get_crop  # noqa: E402
from src.et import DEFAULT_WEEK, ETCalculator, WeatherDay  # noqa: E402
from src.optimizer import DEFAULT_TARIFFS, ScheduleOptimizer, window_of  # noqa: E402
from src.scheduler import IrrigationScheduler  # noqa: E402
from src.soil import SoilMoistureModel  # noqa: E402


class TestCrop(unittest.TestCase):
    def test_default_profile(self):
        crop = get_crop("番茄")
        self.assertEqual(crop.kc, 1.05)
        self.assertLess(crop.lower, crop.upper)
        self.assertEqual(len(available_crops()), 4)

    def test_unknown_crop_raises(self):
        with self.assertRaises(ValueError):
            get_crop("棉花")


class TestET(unittest.TestCase):
    def setUp(self):
        self.calc = ETCalculator(32.0)

    def test_reference_et_positive(self):
        et0 = self.calc.reference_et(DEFAULT_WEEK[0])
        self.assertGreater(et0, 5.0)
        self.assertLess(et0, 20.0)
        self.assertAlmostEqual(ETCalculator.crop_et(et0, 1.05), round(et0 * 1.05, 2))

    def test_diurnal_range_and_radiation(self):
        low = WeatherDay(1, 201, 28.0, 26.0, 0.0)
        high = WeatherDay(1, 201, 32.0, 22.0, 0.0)
        self.assertGreater(self.calc.reference_et(high), self.calc.reference_et(low))
        self.assertGreater(self.calc.extraterrestrial_radiation(201),
                           self.calc.extraterrestrial_radiation(20))

    def test_invalid_inputs(self):
        with self.assertRaises(ValueError):
            WeatherDay(1, 201, 20.0, 25.0, 0.0)
        with self.assertRaises(ValueError):
            ETCalculator(70.0)
        with self.assertRaises(ValueError):
            self.calc.extraterrestrial_radiation(0)


class TestSoil(unittest.TestCase):
    def setUp(self):
        self.crop = get_crop("番茄")
        self.model = SoilMoistureModel(self.crop, 0.22)

    def test_unit_conversion(self):
        self.assertAlmostEqual(SoilMoistureModel.mm_to_delta(6.0, 0.6), 0.01)
        self.assertAlmostEqual(self.model.delta_to_mm(0.01, 0.6), 6.0)

    def test_water_balance(self):
        state = self.model.apply(1, 6.0, 6.0)
        self.assertAlmostEqual(state.moisture, 0.22)
        self.assertEqual(state.drainage_mm, 0.0)
        state = self.model.apply(2, 0.0, 0.0, 6.0)
        self.assertAlmostEqual(state.moisture, 0.23)

    def test_drainage_cap_and_deficit(self):
        state = self.model.apply(1, 100.0, 0.0, 100.0)
        self.assertAlmostEqual(state.moisture, self.crop.upper)
        self.assertGreater(state.drainage_mm, 0.0)
        self.assertEqual(SoilMoistureModel(self.crop, 0.22).deficit_mm(), 54.0)

    def test_invalid_initial_moisture(self):
        with self.assertRaises(ValueError):
            SoilMoistureModel(self.crop, 0.01)


class TestScheduler(unittest.TestCase):
    def setUp(self):
        self.crop = get_crop("番茄")
        self.calc = ETCalculator(32.0)

    def test_seven_day_plan(self):
        soil = SoilMoistureModel(self.crop, 0.22)
        plan = IrrigationScheduler(self.crop, self.calc, soil).plan(DEFAULT_WEEK)
        summary = IrrigationScheduler.summary(plan)
        self.assertEqual(len(plan), 7)
        self.assertEqual(summary["irrigation_times"], 3)
        self.assertEqual(summary["irrigated_days"], [1, 5, 7])
        self.assertAlmostEqual(summary["total_irrigation_mm"], 90.0)

    def test_lookahead_skips_before_rain(self):
        dry = WeatherDay(1, 201, 25.0, 25.0, 0.0)
        rainy = WeatherDay(2, 202, 25.0, 25.0, 80.0)
        soil = SoilMoistureModel(self.crop, 0.199)
        plan = IrrigationScheduler(self.crop, self.calc, soil).plan([dry, rainy])
        self.assertEqual(plan[0].irrigation_mm, 0.0)
        self.assertIn("次日降雨", plan[0].reason)

    def test_budget_caps_irrigation(self):
        budget = WaterBudget(10.0)
        soil = SoilMoistureModel(self.crop, 0.22)
        plan = IrrigationScheduler(self.crop, self.calc, soil).plan(DEFAULT_WEEK, budget=budget)
        summary = IrrigationScheduler.summary(plan)
        self.assertAlmostEqual(summary["total_irrigation_mm"], 10.0)
        self.assertGreater(budget.status().denied_mm, 0.0)


class TestBudget(unittest.TestCase):
    def test_normal_consumption(self):
        budget = WaterBudget(20.0)
        self.assertEqual(budget.consume(15.0), 15.0)
        status = budget.status()
        self.assertEqual(status.remaining_mm, 5.0)
        self.assertEqual(status.warnings, ())
        self.assertFalse(status.over)

    def test_over_quota_warning(self):
        budget = WaterBudget(20.0)
        self.assertEqual(budget.consume(25.0), 20.0)
        status = budget.status()
        self.assertTrue(status.over)
        self.assertEqual(status.denied_mm, 5.0)
        self.assertTrue(any("拒绝" in w for w in status.warnings))
        with self.assertRaises(ValueError):
            WaterBudget(0)
        with self.assertRaises(ValueError):
            budget.consume(-1)


class TestOptimizer(unittest.TestCase):
    def test_tariff_window_lookup(self):
        self.assertEqual(window_of(7).name, "谷段")
        self.assertEqual(window_of(9).name, "峰段")
        self.assertEqual(window_of(14).name, "平段")
        self.assertEqual(window_of(20).name, "谷段")
        self.assertEqual(len(DEFAULT_TARIFFS), 3)
        with self.assertRaises(ValueError):
            window_of(24)

    def test_volume_and_cheapest_slot(self):
        optimizer = ScheduleOptimizer(12.0)
        self.assertAlmostEqual(optimizer.volume_m3(30.0), 240.0)
        soil = SoilMoistureModel(get_crop("番茄"), 0.22)
        plan = IrrigationScheduler(get_crop("番茄"), ETCalculator(32.0), soil).plan(
            DEFAULT_WEEK[:2])
        slots = optimizer.optimize(plan)
        self.assertEqual(len(slots), 1)
        self.assertEqual(slots[0].window.name, "谷段")
        self.assertAlmostEqual(slots[0].cost_yuan, 96.0)
        report = optimizer.report(slots)
        self.assertAlmostEqual(report["peak_cost_yuan"], 288.0)
        self.assertAlmostEqual(report["saving_ratio"], 0.6667, places=3)


if __name__ == "__main__":
    unittest.main()
