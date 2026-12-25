"""Draw the detector scores using the Pillow dependency of analyze_debate.py."""

import math

from PIL import Image, ImageDraw, ImageFont

INK = "#172638"
MUTED = "#4c6074"
BLUE = "#006b99"
ORANGE = "#b74516"


def dashed_line(draw, start, end, color):
    length = math.dist(start, end)
    for offset in range(0, int(length), 17):
        points = [
            tuple(a + (b - a) * fraction for a, b in zip(start, end))
            for fraction in (offset / length, min(offset + 9, length) / length)
        ]
        draw.line(points, fill=color, width=4)


def plot(rows, path):
    image = Image.new("RGB", (1200, 575), "#f1f5f9")
    draw = ImageDraw.Draw(image)
    title, heading, label, small = (ImageFont.load_default(size) for size in (34, 23, 18, 16))
    draw.text((45, 33), "Catch the fake · Detector scores", font=title, fill=INK)
    draw.text((46, 82), "Final score per turn, including the referee’s ruling", font=label, fill=MUTED)
    draw.line((800, 58, 852, 58), fill=BLUE, width=4)
    draw.ellipse((820, 52, 832, 64), fill=BLUE)
    draw.text((864, 58), "Agent A", font=label, fill=INK, anchor="lm")
    dashed_line(draw, (985, 58), (1037, 58), ORANGE)
    draw.rectangle((1005, 52, 1017, 64), outline=ORANGE, width=3)
    draw.text((1049, 58), "Agent B", font=label, fill=INK, anchor="lm")

    for game, name in ((1, "Game 1 · Opus"), (2, "Game 2 · Haiku")):
        left = 45 + (game - 1) * 566
        draw.rounded_rectangle((left, 125, left + 544, 524), radius=16, fill="white")
        draw.text((left + 26, 145), name, fill=INK, font=heading)
        xs = [left + 110, left + 296, left + 482]
        for tick in range(0, 11, 2):
            y = 447 - 24 * tick
            draw.line((left + 74, y, left + 513, y), fill="#dbe4ec", width=1)
            draw.text((left + 62, y), str(tick), font=small, fill=MUTED, anchor="rm")
        for index, (x, difficulty) in enumerate(zip(xs, (1, 3, 5)), 1):
            draw.text((x, 471), f"Round {index}", font=label, fill=INK, anchor="mt")
            draw.text((x, 495), f"N = {difficulty}", font=small, fill=MUTED, anchor="mt")

        for detector, color in (("agent-a", BLUE), ("agent-b", ORANGE)):
            scores = {row["round"]: row["score"] for row in rows
                      if row["game"] == game and row["detector"] == detector}
            points = [(x, 447 - 24 * scores[rnd]) for rnd, x in enumerate(xs, 1)]
            for start, end in zip(points, points[1:]):
                if detector == "agent-a":
                    draw.line((start, end), fill=color, width=4)
                else:
                    dashed_line(draw, start, end, color)
            for x, y in points:
                if detector == "agent-a":
                    draw.ellipse((x - 7, y - 7, x + 7, y + 7), outline=color, width=3)
                else:
                    draw.rectangle((x - 9, y - 9, x + 9, y + 9), outline=color, width=3)
    draw.text((600, 549), "N is the number of planted fakes per turn", font=small, fill=MUTED, anchor="mm")
    image.save(path)
