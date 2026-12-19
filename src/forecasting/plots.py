"""PNG grafikleri (Pillow). Tek eksen, sabit renk sırası, sıfırdan başlayan tutar ekseni."""
import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

# Doğrulanmış varsayılan kategorik sıra (açık zemin); renk seriyi izler.
COLORS = ["#2a78d6", "#1baf7a", "#eda100", "#008300", "#4a3aa7", "#e34948", "#e87ba4", "#eb6834"]
SURFACE, INK, MUTED, GRID = "#fcfcfb", "#0b0b0b", "#6b6a65", "#e4e3de"
WIDTH, HEIGHT, LEFT, RIGHT, TOP, BOTTOM = 1600, 900, 110, 340, 150, 80
FONTS = ["/System/Library/Fonts/Supplemental/Arial.ttf",
         "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "C:/Windows/Fonts/arial.ttf"]


def _font(size: int):
    for path in FONTS:
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default(size)


def _step(span: float) -> float:
    raw = span / 5
    base = 10 ** math.floor(math.log10(raw))
    return next(m * base for m in (1, 2, 2.5, 5, 10) if m * base >= raw)


class _Chart:
    def __init__(self, title: str, subtitle: str, low: float, high: float, unit: str):
        self.image = Image.new("RGB", (WIDTH, HEIGHT), SURFACE)
        self.draw = ImageDraw.Draw(self.image)
        step = _step(high - low)
        self.low, self.high = math.floor(low / step) * step, math.ceil(high / step) * step
        self.draw.text((LEFT, 30), title, fill=INK, font=_font(32))
        self.draw.text((LEFT, 76), subtitle, fill=MUTED, font=_font(21))
        value = self.low
        while value <= self.high + step / 2:
            y = self.y(value)
            self.draw.line([LEFT, y, WIDTH - RIGHT, y], fill=GRID, width=1)
            label = f"{value:,.1f}".rstrip("0").rstrip(".") if step < 1 else f"{value:,.0f}"
            self.draw.text((LEFT - 12, y), label + unit, fill=MUTED, font=_font(19), anchor="rm")
            value += step

    def y(self, value: float) -> float:
        return HEIGHT - BOTTOM - (value - self.low) / (self.high - self.low) * (HEIGHT - TOP - BOTTOM)

    def x_labels(self, labels: list[str], positions: list[float], every: int) -> None:
        for number, (label, x) in enumerate(zip(labels, positions)):
            if number % every == 0:
                self.draw.text((x, HEIGHT - BOTTOM + 14), label, fill=MUTED, font=_font(19), anchor="ma")


def lines(path: Path, title: str, subtitle: str, labels: list[str], series: dict[str, list],
          unit: str = "", band: tuple[list, list] | None = None, every: int = 1) -> None:
    """``series``: ad -> değerler (boş nokta için None). ``band``: ilk serinin dışındaki aralık."""
    values = [v for s in series.values() for v in s if v is not None]
    if band:
        values += [v for edge in band for v in edge if v is not None]
    chart = _Chart(title, subtitle, 0, max(values) * 1.05, unit)
    step = (WIDTH - LEFT - RIGHT - 40) / max(len(labels) - 1, 1)
    xs = [LEFT + 20 + step * i for i in range(len(labels))]
    chart.x_labels(labels, xs, every)
    if band:
        upper = [(x, chart.y(v)) for x, v in zip(xs, band[1]) if v is not None]
        lower = [(x, chart.y(v)) for x, v in zip(xs, band[0]) if v is not None]
        chart.draw.polygon(upper + lower[::-1], fill="#d9e8f8")
    for number, (name, data) in enumerate(series.items()):
        color = COLORS[number % len(COLORS)]
        points = [(x, chart.y(v)) for x, v in zip(xs, data) if v is not None]
        chart.draw.line(points, fill=color, width=4, joint="curve")
        if len(points) <= 12:
            for x, y in points:
                chart.draw.ellipse([x - 6, y - 6, x + 6, y + 6], fill=color, outline=SURFACE, width=2)
        top = TOP + 34 * number
        chart.draw.line([WIDTH - RIGHT + 24, top, WIDTH - RIGHT + 54, top], fill=color, width=5)
        chart.draw.text((WIDTH - RIGHT + 62, top), name, fill=INK, font=_font(18), anchor="lm")
    chart.image.save(path)


def bars(path: Path, title: str, subtitle: str, labels: list[str], values: list[float],
         unit: str = "", decimals: int = 2) -> None:
    chart = _Chart(title, subtitle, min(0.0, min(values) * 1.15), max(values) * 1.15, unit)
    step = (WIDTH - LEFT - RIGHT) / len(labels)
    xs = [LEFT + step * (i + 0.5) for i in range(len(labels))]
    chart.x_labels(labels, xs, 1)
    zero = chart.y(0)
    for x, value in zip(xs, values):
        end = chart.y(value)
        half = step * 0.32
        chart.draw.rounded_rectangle([x - half, min(zero, end), x + half, max(zero, end)], radius=4,
                                     fill=COLORS[0])
        chart.draw.text((x, end - 6 if value >= 0 else end + 6), f"{value:.{decimals}f}", fill=INK,
                        font=_font(17), anchor="mb" if value >= 0 else "ma")
    chart.draw.line([LEFT, zero, WIDTH - RIGHT, zero], fill=MUTED, width=2)
    chart.image.save(path)
