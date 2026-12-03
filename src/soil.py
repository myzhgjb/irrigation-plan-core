"""土壤水量平衡模型：降雨 + 灌溉 − 蒸散 → 根层体积含水率。

换算关系：1 mm 水层铺在 root_depth_m 深的土层上，
使体积含水率变化 Δθ = 1 / (1000 × root_depth_m)。
超过容忍上限的水量记为深层渗漏，不会留在根层。
"""

from __future__ import annotations

from dataclasses import dataclass

from .crop import CropProfile


@dataclass
class SoilState:
    """一天结束时的根层水分状态。"""

    day: int
    moisture: float
    rain_mm: float
    irrigation_mm: float
    etc_mm: float
    drainage_mm: float


class SoilMoistureModel:
    """逐日推进的简化水量平衡模型。"""

    def __init__(self, crop: CropProfile, initial_moisture: float | None = None):
        self.crop = crop
        start = crop.upper - 0.02 if initial_moisture is None else initial_moisture
        if not 0.05 <= start <= crop.upper:
            raise ValueError(f"初始湿度需在 0.05 ~ {crop.upper} 之间")
        self.moisture = start
        self.history: list[SoilState] = []

    @staticmethod
    def mm_to_delta(mm: float, root_depth_m: float) -> float:
        return mm / (1000.0 * root_depth_m)

    @staticmethod
    def delta_to_mm(delta: float, root_depth_m: float) -> float:
        return delta * 1000.0 * root_depth_m

    def forecast_moisture(self, rain_mm: float, etc_mm: float) -> float:
        """不灌溉时、经过今日降雨与蒸散后的预计湿度。"""
        delta = self.mm_to_delta(rain_mm - etc_mm, self.crop.root_depth_m)
        return min(self.crop.upper, max(0.05, self.moisture + delta))

    def deficit_mm(self, target: float | None = None) -> float:
        """把当前湿度补到目标湿度所需的水量（mm）。"""
        goal = self.crop.upper - 0.01 if target is None else target
        return round(max(0.0, goal - self.moisture) * 1000.0 * self.crop.root_depth_m, 2)

    def apply(self, day: int, rain_mm: float, etc_mm: float,
              irrigation_mm: float = 0.0) -> SoilState:
        """推进一天，返回该日水分收支。"""
        if min(rain_mm, etc_mm, irrigation_mm) < 0:
            raise ValueError("水量输入不能为负")
        depth = self.crop.root_depth_m
        raw = self.moisture + self.mm_to_delta(rain_mm + irrigation_mm - etc_mm, depth)
        drainage = max(0.0, raw - self.crop.upper) * 1000.0 * depth
        self.moisture = round(min(self.crop.upper, max(0.05, raw)), 4)
        state = SoilState(day, self.moisture, rain_mm, round(irrigation_mm, 2),
                          round(etc_mm, 2), round(drainage, 2))
        self.history.append(state)
        return state
