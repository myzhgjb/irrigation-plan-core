"""参考蒸散量 ET0 估算：简化的 Penman-Monteith 温度法（FAO-56 温度公式）。

ET0 = 0.0023 × (Tmean + 17.8) × √(Tmax − Tmin) × Ra
其中 Ra 为由纬度与年积日计算的地球外辐射（MJ/m²/d）。
该方法只需要气温和纬度，适合无辐射/风速观测数据的演示场景。
"""

from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass(frozen=True)
class WeatherDay:
    """一天的气象输入。julian 为年积日（1~365/366）。"""

    day: int
    julian: int
    tmax: float
    tmin: float
    rain_mm: float
    date: str = ""

    def __post_init__(self) -> None:
        if self.tmax < self.tmin:
            raise ValueError(f"第 {self.day} 天最高温低于最低温")
        if self.rain_mm < 0:
            raise ValueError("降雨量不能为负")

    @property
    def tmean(self) -> float:
        return (self.tmax + self.tmin) / 2.0


class ETCalculator:
    """按纬度计算 ET0，并换算作物蒸散 ETc。"""

    def __init__(self, latitude: float = 32.0):
        if not -60.0 <= latitude <= 60.0:
            raise ValueError("纬度需在 -60 ~ 60 之间")
        self.latitude = latitude

    def extraterrestrial_radiation(self, julian: int) -> float:
        """FAO-56 地球外辐射 Ra，单位 MJ/m²/d。"""
        if not 1 <= julian <= 366:
            raise ValueError("年积日需在 1 ~ 366 之间")
        lat = math.radians(self.latitude)
        dr = 1.0 + 0.033 * math.cos(2.0 * math.pi * julian / 365.0)
        delta = 0.409 * math.sin(2.0 * math.pi * julian / 365.0 - 1.39)
        arg = max(-1.0, min(1.0, -math.tan(lat) * math.tan(delta)))
        ws = math.acos(arg)
        ra = (24.0 * 60.0 / math.pi) * 0.0820 * dr * (
            ws * math.sin(lat) * math.sin(delta)
            + math.cos(lat) * math.cos(delta) * math.sin(ws)
        )
        return max(0.0, ra)

    def reference_et(self, weather: WeatherDay) -> float:
        """参考作物蒸散 ET0（mm/d）。"""
        ra = self.extraterrestrial_radiation(weather.julian)
        diff = max(0.0, weather.tmax - weather.tmin)
        et0 = 0.0023 * (weather.tmean + 17.8) * math.sqrt(diff) * ra
        return round(max(0.0, et0), 2)

    @staticmethod
    def crop_et(et0: float, kc: float) -> float:
        """作物实际蒸散 ETc = ET0 × Kc。"""
        return round(et0 * kc, 2)


DEFAULT_WEEK: list[WeatherDay] = [
    WeatherDay(1, 201, 33.0, 24.0, 0.0, "07-20"),
    WeatherDay(2, 202, 34.0, 25.0, 0.0, "07-21"),
    WeatherDay(3, 203, 29.0, 23.0, 12.0, "07-22"),
    WeatherDay(4, 204, 32.0, 24.0, 0.0, "07-23"),
    WeatherDay(5, 205, 35.0, 26.0, 0.0, "07-24"),
    WeatherDay(6, 206, 30.0, 22.0, 5.0, "07-25"),
    WeatherDay(7, 207, 33.0, 24.0, 0.0, "07-26"),
]
