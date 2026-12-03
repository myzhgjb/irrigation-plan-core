"""作物水分档案：需水系数 Kc、根系深度与土壤湿度容忍上下限。

湿度使用体积含水率 (m³/m³)：
- lower：低于此值开始缺水胁迫，触发灌溉判断；
- upper：灌溉/target 上限，超过部分视为深层渗漏损失。
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class CropProfile:
    name: str
    kc: float                # 作物系数，ETc = ET0 × Kc
    lower: float             # 容忍湿度下限
    upper: float             # 容忍湿度上限
    root_depth_m: float      # 有效根层深度
    max_irrigation_mm: float # 单次最大灌水量


DEFAULT_CROPS: dict[str, CropProfile] = {
    "水稻": CropProfile("水稻", 1.20, 0.28, 0.38, 0.40, 40.0),
    "小麦": CropProfile("小麦", 0.95, 0.18, 0.30, 0.60, 35.0),
    "玉米": CropProfile("玉米", 1.05, 0.17, 0.30, 0.70, 40.0),
    "番茄": CropProfile("番茄", 1.05, 0.20, 0.32, 0.60, 30.0),
}


def get_crop(name: str) -> CropProfile:
    """按名称取作物档案；未知作物明确报错，避免静默使用错误参数。"""
    if name not in DEFAULT_CROPS:
        raise ValueError(f"未知作物: {name}，可选: {list(DEFAULT_CROPS)}")
    return DEFAULT_CROPS[name]


def available_crops() -> list[str]:
    return list(DEFAULT_CROPS)
