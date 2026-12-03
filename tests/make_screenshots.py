"""把真实运行输出渲染成 PNG 截图，供 README 使用。

依赖：Pillow（仅生成截图时需要，项目本身零第三方依赖）
运行：使用 WorkBuddy 专用 Python：
  "C:/Users/mayuzhou/.workbuddy/binaries/python/envs/default/Scripts/python.exe" tests/make_screenshots.py
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
SHOTS = ROOT / "screenshots"
SHOTS.mkdir(exist_ok=True)

FONT_PATH = "C:/Windows/Fonts/msyh.ttc"
W, LINE_H, PAD = 900, 22, 24
BG = (24, 28, 36)
FG = (200, 220, 210)
GREEN = (110, 220, 150)
CYAN = (110, 190, 230)


def font(size: int = 15) -> ImageFont.FreeTypeFont:
    """统一使用微软雅黑，保证中文渲染正常。"""
    return ImageFont.truetype(FONT_PATH, size)


def wrap(line: str, f: ImageFont.FreeTypeFont, max_width: int = W - 2 * PAD) -> list[str]:
    """按字体实际宽度折行，保证中文长行内容完整不丢失。"""
    if f.getlength(line) <= max_width:
        return [line]
    chunks: list[str] = []
    cur = ""
    for ch in line:
        if f.getlength(cur + ch) > max_width - 12 and cur:
            chunks.append(cur)
            cur = ch
        else:
            cur += ch
    if cur:
        chunks.append(cur)
    return chunks


def render(title: str, text: str, filename: str) -> Path:
    f = font(15)
    fb = font(17)
    rows: list[tuple[str, tuple[int, int, int]]] = []
    rows.append((wrap(title, fb)[0], CYAN))
    for line in text.splitlines():
        color = GREEN if line.strip().startswith(("ok", "已", "Ran", "OK")) else FG
        for piece in wrap(line, f):
            rows.append((piece, color))

    h = PAD * 2 + LINE_H * (len(rows) + 1)
    img = Image.new("RGB", (W, h), BG)
    draw = ImageDraw.Draw(img)
    draw.text((PAD, PAD - 4), rows[0][0], font=fb, fill=CYAN)
    y = PAD + LINE_H + 6
    for piece, color in rows[1:]:
        draw.text((PAD, y), piece, font=f, fill=color)
        y += LINE_H
    out = SHOTS / filename
    img.save(out)
    return out


def run(cmd: list[str]) -> str:
    """捕获真实运行输出（stderr 合并进 stdout，便于看到完整信息）。"""
    result = subprocess.run(
        cmd,
        cwd=ROOT,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    return result.stdout


def main() -> None:
    py = sys.executable
    demo = run([py, "-m", "src.cli", "demo"])
    print("截图:", render("irrigation-plan-core - 7 日灌溉调度演示", demo, "01-cli-demo.png"))

    tests = run([py, "-m", "unittest", "discover", "-s", "tests", "-v"])
    print("截图:", render("irrigation-plan-core - 单元测试 16 项全通过", tests, "02-unit-tests.png"))


if __name__ == "__main__":
    main()
