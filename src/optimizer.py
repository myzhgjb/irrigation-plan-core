"""灌溉时段优化：按峰谷电价把灌溉安排到最便宜的时段。

1 亩 ≈ 666.67 m²，因此 1 mm 水层 / 亩 ≈ 0.6667 m³。
成本 = 灌水量(mm) × 面积(亩) × 0.6667 × 电价(元/m³)。
"""

from __future__ import annotations

from dataclasses import dataclass

from .scheduler import PlanDay

MU_SQM = 666.67


@dataclass(frozen=True)
class TariffWindow:
    """一个电价时段，start/end 为小时，支持跨午夜。"""

    name: str
    start: int
    end: int
    price: float  # 元 / m³

    def contains(self, hour: int) -> bool:
        if self.start <= self.end:
            return self.start <= hour < self.end
        return hour >= self.start or hour < self.end

    def label(self) -> str:
        return f"{self.start:02d}:00-{self.end:02d}:00"


DEFAULT_TARIFFS: tuple[TariffWindow, ...] = (
    TariffWindow("峰段", 8, 11, 1.20),
    TariffWindow("平段", 11, 17, 0.80),
    TariffWindow("谷段", 17, 8, 0.40),
)


def window_of(hour: int, windows: tuple[TariffWindow, ...] = DEFAULT_TARIFFS) -> TariffWindow:
    """查询某小时所属电价时段。"""
    if not 0 <= hour <= 23:
        raise ValueError("小时需在 0 ~ 23 之间")
    for w in windows:
        if w.contains(hour):
            return w
    raise ValueError("该小时未落入任何电价时段")


@dataclass(frozen=True)
class OptimizedSlot:
    """一次优化后的灌溉时段安排。"""

    day: int
    amount_mm: float
    window: TariffWindow
    volume_m3: float
    cost_yuan: float


class ScheduleOptimizer:
    """把灌溉日计划映射到最便宜的电价窗口。"""

    def __init__(self, area_mu: float, tariffs: tuple[TariffWindow, ...] = DEFAULT_TARIFFS):
        if area_mu <= 0:
            raise ValueError("灌溉面积必须为正数")
        self.area_mu = area_mu
        self.tariffs = tariffs

    def volume_m3(self, amount_mm: float) -> float:
        return round(amount_mm / 1000.0 * self.area_mu * MU_SQM, 2)

    def optimize(self, plan: list[PlanDay]) -> list[OptimizedSlot]:
        cheapest = min(self.tariffs, key=lambda w: w.price)
        slots: list[OptimizedSlot] = []
        for p in plan:
            if p.irrigation_mm <= 0:
                continue
            volume = self.volume_m3(p.irrigation_mm)
            slots.append(OptimizedSlot(
                day=p.day, amount_mm=p.irrigation_mm, window=cheapest,
                volume_m3=volume, cost_yuan=round(volume * cheapest.price, 2),
            ))
        return slots

    def report(self, slots: list[OptimizedSlot]) -> dict:
        """计算实际电费、全峰段对照电费与节省比例。"""
        peak = max(self.tariffs, key=lambda w: w.price)
        actual = round(sum(s.cost_yuan for s in slots), 2)
        peak_cost = round(
            sum(self.volume_m3(s.amount_mm) * peak.price for s in slots), 2
        )
        saving = round(peak_cost - actual, 2)
        return {
            "slots": len(slots),
            "window": slots[0].window.name if slots else "无",
            "price": slots[0].window.price if slots else 0.0,
            "actual_cost_yuan": actual,
            "peak_cost_yuan": peak_cost,
            "saving_yuan": saving,
            "saving_ratio": round(saving / peak_cost, 4) if peak_cost else 0.0,
        }
