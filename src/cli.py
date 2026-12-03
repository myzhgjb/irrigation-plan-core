"""CLI 演示入口：作物配置 → 蒸散 → 水量平衡 → 7 日计划 → 预算 → 时段优化。

用法：
  python -m src.cli demo   # 完整演示（默认）
  python -m src.cli tariff # 查看峰谷电价时段
"""

from __future__ import annotations

import sys

from .budget import WaterBudget
from .crop import available_crops, get_crop
from .et import DEFAULT_WEEK, ETCalculator
from .optimizer import DEFAULT_TARIFFS, ScheduleOptimizer, window_of
from .scheduler import IrrigationScheduler
from .soil import SoilMoistureModel

QUOTA_MM = 45.0
AREA_MU = 12.0


def line(char: str = "-", n: int = 60) -> None:
    print(char * n)


def show_tariff() -> None:
    print("峰谷电价时段（元/m³）")
    for w in DEFAULT_TARIFFS:
        print(f"  {w.name} {w.label()}  {w.price:.2f}")
    for hour in (7, 9, 14, 20):
        print(f"  {hour:02d}:00 属于 {window_of(hour).name}")


def demo() -> None:
    crop = get_crop("番茄")
    et_calc = ETCalculator(latitude=32.0)
    soil = SoilMoistureModel(crop, initial_moisture=0.22)
    scheduler = IrrigationScheduler(crop, et_calc, soil)
    budget = WaterBudget(QUOTA_MM, warn_ratio=0.8)
    optimizer = ScheduleOptimizer(AREA_MU)

    print("=" * 60)
    print("智能灌溉调度 - 7 日水量平衡与计划演示")
    print("=" * 60)

    # 1) 作物与初始状态
    print("[1] 作物与初始土壤状态")
    print(f"  可选作物: {available_crops()}")
    print(f"  当前作物: {crop.name}  Kc={crop.kc}  湿度下限={crop.lower} 上限={crop.upper}")
    print(f"  根层深度={crop.root_depth_m}m  单次上限={crop.max_irrigation_mm}mm")
    print(f"  初始湿度={soil.moisture:.3f} m³/m³  补至目标需 {soil.deficit_mm():.1f}mm")

    # 2) 蒸散估算
    print("\n[2] 7 天天气预报与参考蒸散（纬度 32°N）")
    print("  日期  最高/最低  降雨   ET0    ETc")
    for w in DEFAULT_WEEK:
        et0 = et_calc.reference_et(w)
        etc = et_calc.crop_et(et0, crop.kc)
        print(f"  {w.date}  {w.tmax:>4.0f}/{w.tmin:>2.0f}℃ {w.rain_mm:>4.0f}mm "
              f"{et0:>5.2f}  {etc:>5.2f} mm")

    # 3) 灌溉计划
    plan = scheduler.plan(DEFAULT_WEEK, budget=budget)
    print("\n[3] 7 日灌溉计划（水量平衡决策）")
    print("  日  日期   灌前湿度  降雨  ETc   灌溉量  灌后湿度  决策依据")
    for p in plan:
        print(f"  {p.day:>2}  {p.date}   {p.moisture_before:.3f}   "
              f"{p.rain_mm:>4.1f}  {p.etc_mm:>4.2f}  {p.irrigation_mm:>5.1f}mm  "
              f"{p.moisture_after:.3f}   {p.reason}")

    # 4) 用水统计与预算
    summary = scheduler.summary(plan)
    print("\n[4] 用水统计与配额预算")
    print(f"  灌溉 {summary['irrigation_times']} 次 / {summary['total_irrigation_mm']:.1f}mm  "
          f"降雨 {summary['total_rain_mm']:.1f}mm  蒸散 {summary['total_etc_mm']:.1f}mm  "
          f"渗漏 {summary['total_drainage_mm']:.1f}mm")
    status = budget.status()
    print(f"  配额 {status.quota_mm:.1f}mm  批准 {status.used_mm:.1f}mm  "
          f"拒绝 {status.denied_mm:.1f}mm  剩余 {status.remaining_mm:.1f}mm  超支={status.over}")
    for warning in status.warnings:
        print(f"  预警: {warning}")
    if not status.warnings:
        print("  预警: 无，用水在配额范围内")

    # 5) 峰谷电价优化
    slots = optimizer.optimize(plan)
    report = optimizer.report(slots)
    print("\n[5] 峰谷电价时段优化")
    print(f"  最便宜时段: {report['window']} 电价 {report['price']:.2f} 元/m³（面积 {AREA_MU} 亩）")
    for s in slots:
        print(f"  Day{s.day} 灌 {s.amount_mm:.1f}mm ≈ {s.volume_m3:.1f}m³ "
              f"→ {s.window.name} {s.window.label()} 费用 {s.cost_yuan:.2f} 元")
    print(f"  优化后电费 {report['actual_cost_yuan']:.2f} 元，峰段对照 "
          f"{report['peak_cost_yuan']:.2f} 元，节省 {report['saving_yuan']:.2f} 元 "
          f"({report['saving_ratio']:.0%})")

    line("=")
    print("提示：灌溉调度为工程演示，实际生产请结合土壤墒情监测与农技专家意见。")


def main() -> None:
    cmd = sys.argv[1] if len(sys.argv) > 1 else "demo"
    if cmd == "demo":
        demo()
    elif cmd == "tariff":
        show_tariff()
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
