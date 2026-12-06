"""Draws the Precision Farm desktop icon (web/src/farm_web/static/icon.png):
prairie sky over a patchwork of fields, in the web app's theme colours.

    uv run --project web python scripts/make_icon.py
"""

from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

OUT = Path(__file__).resolve().parents[1] / "web" / "src" / "farm_web" / "static" / "icon.png"
S = 1024  # drawn large, saved at 512 for smooth edges


def lerp(a: tuple, b: tuple, t: float) -> tuple:
    return tuple(round(x + (y - x) * t) for x, y in zip(a, b))


def hexrgb(h: str) -> tuple:
    return tuple(int(h[i : i + 2], 16) for i in (1, 3, 5))


def main() -> None:
    sky_top, sky_low = hexrgb("#1f4e7a"), hexrgb("#f1d9a6")
    img = Image.new("RGB", (S, S))
    d = ImageDraw.Draw(img)
    horizon = int(S * 0.46)
    for y in range(horizon):
        d.line([(0, y), (S, y)], fill=lerp(sky_top, sky_low, (y / horizon) ** 1.4))
    # sun, half behind the horizon
    d.ellipse([S * 0.58, horizon - S * 0.16, S * 0.86, horizon + S * 0.12], fill=hexrgb("#ffd27a"))

    # fields: bands that widen toward the viewer, split into a patchwork
    colours = ["#5e7d3a", "#e9c84a", "#d9a441", "#7f9bcf", "#8aa064", "#d9a441", "#5e7d3a"]
    bands = [0.46, 0.53, 0.62, 0.74, 0.88, 1.0]
    splits = [0.30, 0.62, 0.45, 0.70, 0.38]
    k = 0
    for i in range(len(bands) - 1):
        y0, y1 = int(S * bands[i]), int(S * bands[i + 1])
        x = int(S * splits[i])
        for x0, x1 in ((0, x), (x, S)):
            colour = hexrgb(colours[k % len(colours)])
            k += 1
            field = Image.new("RGB", (x1 - x0, y1 - y0), colour)
            fd = ImageDraw.Draw(field)
            # crop rows: darker lines that fan out from the horizon's middle
            row = lerp(colour, (0, 0, 0), 0.18)
            for rx in range(-S, 2 * S, 64):
                top = S / 2 + (rx - S / 2) * ((y0 - horizon) / (S - horizon) + 0.05)
                bottom = S / 2 + (rx - S / 2) * ((y1 - horizon) / (S - horizon) + 0.05)
                fd.line([(top - x0, 0), (bottom - x0, y1 - y0)], fill=row, width=4)
            img.paste(field, (x0, y0))
        d.line([(0, y0), (S, y0)], fill=hexrgb("#3f5a2a"), width=6)
    # field edges (shelterbelts) between the two fields of each band
    for i in range(len(bands) - 1):
        y0, y1 = int(S * bands[i]), int(S * bands[i + 1])
        x = int(S * splits[i])
        d.line([(x, y0), (x, y1)], fill=hexrgb("#3f5a2a"), width=8)

    # rounded-square shape, like other Mac app icons
    mask = Image.new("L", (S, S), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, S - 1, S - 1], radius=int(S * 0.22), fill=255)
    out = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    out.paste(img, (0, 0), mask.filter(ImageFilter.GaussianBlur(1)))
    out.resize((512, 512), Image.LANCZOS).save(OUT, optimize=True)
    print(OUT)


if __name__ == "__main__":
    main()
