"""用水配额管理：逐笔扣减、超限拒绝与分级预警。"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class BudgetStatus:
    """配额使用现状。"""

    quota_mm: float
    used_mm: float
    remaining_mm: float
    denied_mm: float
    over: bool
    warnings: tuple[str, ...]


class WaterBudget:
    """以 mm 水层为记账单位的灌溉用水配额。"""

    def __init__(self, quota_mm: float, warn_ratio: float = 0.8):
        if quota_mm <= 0:
            raise ValueError("用水配额必须为正数")
        if not 0.0 < warn_ratio <= 1.0:
            raise ValueError("预警比例需在 (0, 1] 之间")
        self.quota_mm = quota_mm
        self.warn_ratio = warn_ratio
        self.used_mm = 0.0
        self.denied_mm = 0.0

    def consume(self, amount_mm: float) -> float:
        """扣减水量，返回实际批准量；超额部分记入 denied_mm。"""
        if amount_mm < 0:
            raise ValueError("申请水量不能为负")
        available = max(0.0, self.quota_mm - self.used_mm)
        granted = round(min(amount_mm, available), 2)
        self.denied_mm = round(self.denied_mm + (amount_mm - granted), 2)
        self.used_mm = round(self.used_mm + granted, 2)
        return granted

    def status(self) -> BudgetStatus:
        ratio = self.used_mm / self.quota_mm
        warnings: list[str] = []
        if ratio >= self.warn_ratio:
            warnings.append(f"用水量已达配额 {ratio:.0%}，请关注后期用水")
        if self.denied_mm > 0:
            warnings.append(f"已拒绝 {self.denied_mm:.1f}mm 超配额申请")
        if ratio >= 1.0:
            warnings.append("配额已用尽，后续灌溉需申请补水")
        return BudgetStatus(
            quota_mm=self.quota_mm,
            used_mm=self.used_mm,
            remaining_mm=round(max(0.0, self.quota_mm - self.used_mm), 2),
            denied_mm=self.denied_mm,
            over=self.denied_mm > 0 or ratio >= 1.0,
            warnings=tuple(warnings),
        )
