"""灌溉调度器：结合湿度阈值、蒸散预报与次日降雨决定「何时灌、灌多少」。

决策逻辑：
1. 先算出今日不灌溉时的预计湿度；
2. 预计湿度低于作物下限才考虑灌溉，补到上限留 1% 安全余量；
3. 单次灌水量受作物 max_irrigation_mm 限制；
4. 若次日降雨足以覆盖需求且当前不是严重干旱，则暂缓灌溉以节水。
"""

from __future__ import annotations

from dataclasses import dataclass

from .budget import WaterBudget
from .crop import CropProfile
from .et import ETCalculator, WeatherDay
from .soil import SoilMoistureModel


@dataclass
class PlanDay:
    """单日灌溉决策。"""

    day: int
    date: str
    rain_mm: float
    et0: float
    etc_mm: float
    moisture_before: float
    irrigation_mm: float
    moisture_after: float
    drainage_mm: float
    reason: str


class IrrigationScheduler:
    """按 7 天天气生成灌溉计划。"""

    def __init__(self, crop: CropProfile, et_calc: ETCalculator, soil: SoilMoistureModel):
        self.crop = crop
        self.et_calc = et_calc
        self.soil = soil

    def plan(self, weather: list[WeatherDay], lookahead: bool = True,
             budget: WaterBudget | None = None) -> list[PlanDay]:
        plan: list[PlanDay] = []
        depth = self.crop.root_depth_m
        target = self.crop.upper - 0.01

        for i, w in enumerate(weather):
            before = self.soil.moisture
            et0 = self.et_calc.reference_et(w)
            etc = self.et_calc.crop_et(et0, self.crop.kc)
            expected = self.soil.forecast_moisture(w.rain_mm, etc)

            amount = 0.0
            reason = "预计湿度充足，不灌溉"
            if expected < self.crop.lower:
                need_mm = max(0.0, target - expected) * 1000.0 * depth
                amount = round(min(self.crop.max_irrigation_mm, need_mm), 1)
                reason = f"预计湿度 {expected:.3f} 低于下限 {self.crop.lower}，补至目标"
                if lookahead and i + 1 < len(weather):
                    next_rain = weather[i + 1].rain_mm
                    if next_rain >= need_mm and expected > self.crop.lower - 0.03:
                        amount = 0.0
                        reason = f"次日降雨 {next_rain:.1f}mm 足够，暂缓灌溉"

            if budget is not None and amount > 0:
                granted = budget.consume(amount)
                if granted < amount:
                    reason += f"；配额限制，实际批准 {granted:.1f}mm"
                amount = granted

            state = self.soil.apply(w.day, w.rain_mm, etc, amount)
            plan.append(PlanDay(
                day=w.day, date=w.date, rain_mm=w.rain_mm, et0=et0, etc_mm=etc,
                moisture_before=before, irrigation_mm=state.irrigation_mm,
                moisture_after=state.moisture, drainage_mm=state.drainage_mm,
                reason=reason,
            ))
        return plan

    @staticmethod
    def summary(plan: list[PlanDay]) -> dict:
        """汇总计划：灌溉次数、总水量、渗漏与蒸散。"""
        irrigated = [p for p in plan if p.irrigation_mm > 0]
        return {
            "days": len(plan),
            "irrigation_times": len(irrigated),
            "total_irrigation_mm": round(sum(p.irrigation_mm for p in plan), 1),
            "total_rain_mm": round(sum(p.rain_mm for p in plan), 1),
            "total_etc_mm": round(sum(p.etc_mm for p in plan), 1),
            "total_drainage_mm": round(sum(p.drainage_mm for p in plan), 1),
            "irrigated_days": [p.day for p in irrigated],
        }
