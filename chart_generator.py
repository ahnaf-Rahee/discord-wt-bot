import io
from typing import Dict, List, Tuple

from PIL import Image, ImageDraw, ImageFont

import discord


# ── Brand palette — matches the gold/dark theme used in embeds ──────────────
BG_COLOR       = (30, 30, 32)
GRID_COLOR     = (55, 55, 58)
TEXT_COLOR     = (230, 227, 218)
MUTED_COLOR    = (150, 148, 140)
GOLD           = (201, 167, 90)
BLUE           = (55, 138, 221)
CANVAS_WIDTH   = 800


def _font(size: int) -> ImageFont.FreeTypeFont:

    #Loads a font at the given size

    try:
        return ImageFont.truetype("arial.ttf", size)
    except (OSError, IOError):
        return ImageFont.load_default(size)


def _image_to_discord_file(image: Image.Image, filename: str) -> discord.File:
    """Converts a PIL image into a discord.File ready to attach to a message."""
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    buffer.seek(0)
    return discord.File(buffer, filename=filename)


# ---------------------------------------------------------------------------
# Comparison chart — used by /comp
# ---------------------------------------------------------------------------
def build_comparison_chart(
    name_a: str,
    name_b: str,
    stats: Dict[str, Tuple[float, float]],
    filename: str = "comparison.png",
    background_path: str = None,
) -> discord.File:
    row_height    = 76
    header_height = 100
    height = header_height + row_height * len(stats) + 30

    img = Image.new("RGB", (CANVAS_WIDTH, height), BG_COLOR)

    if background_path:
        try:
            bg = Image.open(background_path).convert("RGB")
            bg = bg.resize((CANVAS_WIDTH, height))
            img.paste(bg, (0, 0))
            overlay = Image.new("RGBA", (CANVAS_WIDTH, height), (0, 0, 0, 150))
            img = Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")
        except Exception:
            pass

    draw = ImageDraw.Draw(img)

    title_font = _font(26)
    label_font = _font(15)
    value_font = _font(19)

    centre_x = CANVAS_WIDTH // 2

    draw.text((40, 26), name_a, font=title_font, fill=GOLD)
    b_bbox = draw.textbbox((0, 0), name_b, font=title_font)
    draw.text((CANVAS_WIDTH - 40 - (b_bbox[2] - b_bbox[0]), 26), name_b, font=title_font, fill=BLUE)

    vs_bbox = draw.textbbox((0, 0), "vs", font=label_font)
    draw.text((centre_x - (vs_bbox[2] - vs_bbox[0]) / 2, 32), "vs", font=label_font, fill=MUTED_COLOR)

    draw.line([(40, 74), (CANVAS_WIDTH - 40, 74)], fill=GRID_COLOR, width=1)

    y = header_height
    bar_max_width = (CANVAS_WIDTH / 2) - 90

    for label, (val_a, val_b) in stats.items():
        highest = max(val_a, val_b, 0.0001)
        width_a = int((val_a / highest) * bar_max_width)
        width_b = int((val_b / highest) * bar_max_width)

        bar_y      = y + 32
        bar_height = 20

        l_bbox = draw.textbbox((0, 0), label, font=label_font)
        draw.text((centre_x - (l_bbox[2] - l_bbox[0]) / 2, y + 2), label, font=label_font, fill=TEXT_COLOR)

        # Winner gets full opacity colour, loser gets muted — instant read
        colour_a = GOLD if val_a >= val_b else (120, 104, 62)
        colour_b = BLUE if val_b >= val_a else (38, 82, 130)

        draw.rectangle([centre_x - width_a - 6, bar_y, centre_x - 6, bar_y + bar_height],
                       fill=colour_a)
        draw.rectangle([centre_x + 6, bar_y, centre_x + 6 + width_b, bar_y + bar_height],
                       fill=colour_b)

        draw.text((centre_x - width_a - 14, bar_y - 1), f"{val_a:,g}",
                  font=value_font, fill=GOLD, anchor="ra")
        draw.text((centre_x + width_b + 14, bar_y - 1), f"{val_b:,g}",
                  font=value_font, fill=BLUE)

        y += row_height

    return _image_to_discord_file(img, filename)

# ---------------------------------------------------------------------------
# Squadron K/D bar chart — used by /kd
# ---------------------------------------------------------------------------
def build_kd_bar_chart(
    member_names: List[str],
    kd_values: List[float],
    filename: str = "kd_chart.png",
    background_path: str = None,
) -> discord.File:
    paired = sorted(zip(member_names, kd_values), key=lambda p: p[1], reverse=True)[:15]

    row_height = 34
    height = 60 + row_height * len(paired) + 30

    img = Image.new("RGB", (CANVAS_WIDTH, height), BG_COLOR)

    if background_path:
        try:
            bg = Image.open(background_path).convert("RGB")
            bg = bg.resize((CANVAS_WIDTH, height))
            img.paste(bg, (0, 0))

            overlay = Image.new("RGBA", (CANVAS_WIDTH, height), (0, 0, 0, 140))
            img = Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")
        except Exception:
            pass  # fall back to plain background silently

    draw = ImageDraw.Draw(img)

    title_font = _font(24)
    label_font = _font(16)

    draw.text((30, 20), "Squadron K/D", font=title_font, fill=GOLD)

    max_kd = max((v for _, v in paired), default=1) or 1
    bar_area_x = 220
    bar_max_width = CANVAS_WIDTH - bar_area_x - 100

    y = 70
    for name, kd in paired:
        bar_width = int((kd / max_kd) * bar_max_width)

        draw.text((30, y + 4), name[:22], font=label_font, fill=TEXT_COLOR)
        draw.rectangle([bar_area_x, y, bar_area_x + bar_width, y + 20], fill=GOLD)
        draw.text((bar_area_x + bar_width + 10, y + 2), f"{kd:.2f}", font=label_font, fill=MUTED_COLOR)

        y += row_height

    return _image_to_discord_file(img, filename)

def build_replay_roster_card(
    mission: str,
    team_one_name: str,
    team_two_name: str,
    team_one: List[Tuple[str, str]],
    team_two: List[Tuple[str, str]],
    filename: str = "aar_card.png",
    background_path: str = None,
) -> "discord.File":
    row_height = 30
    header_height = 90
    max_rows = max(len(team_one), len(team_two))
    height = header_height + row_height * max_rows + 30

    img = Image.new("RGB", (CANVAS_WIDTH, height), BG_COLOR)

    if background_path:
        try:
            bg = Image.open(background_path).convert("RGB")
            bg = bg.resize((CANVAS_WIDTH, height))
            img.paste(bg, (0, 0))

            # Dark overlay so text stays readable over any art
            overlay = Image.new("RGBA", (CANVAS_WIDTH, height), (0, 0, 0, 140))
            img = Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")
        except Exception:
            pass  # fall back to plain background silently — card still works

    draw = ImageDraw.Draw(img)

    title_font = _font(26)
    team_font  = _font(20)
    name_font  = _font(15)
    id_font    = _font(12)

    draw.text((30, 15), "AFTER ACTION REPORT", font=title_font, fill=GOLD)
    mission_bbox = draw.textbbox((0, 0), mission, font=name_font)
    draw.text((CANVAS_WIDTH - 30 - (mission_bbox[2] - mission_bbox[0]), 22), mission, font=name_font, fill=MUTED_COLOR)

    col_width = CANVAS_WIDTH // 2
    draw.text((30, 55), team_one_name, font=team_font, fill=GOLD)
    draw.text((col_width + 30, 55), team_two_name, font=team_font, fill=BLUE)
    draw.line([(col_width, header_height - 10), (col_width, height - 10)], fill=GRID_COLOR, width=1)

    y = header_height
    for i in range(max_rows):
        if i < len(team_one):
            username, account_id = team_one[i]
            draw.text((30, y), username, font=name_font, fill=TEXT_COLOR)
            draw.text((30, y + 15), f"ID {account_id}", font=id_font, fill=MUTED_COLOR)

        if i < len(team_two):
            username, account_id = team_two[i]
            draw.text((col_width + 30, y), username, font=name_font, fill=TEXT_COLOR)
            draw.text((col_width + 30, y + 15), f"ID {account_id}", font=id_font, fill=MUTED_COLOR)

        y += row_height

    return _image_to_discord_file(img, filename)

def build_leaderboard_chart(
    tags: List[str],
    ratings: List[int],
    highlight_tag: str = None,
    filename: str = "leaderboard.png",
    background_path: str = None,
) -> discord.File:
    paired = list(zip(tags, ratings))[:15]

    row_height    = 32
    header_height = 70
    height = header_height + row_height * len(paired) + 30

    img = Image.new("RGB", (CANVAS_WIDTH, height), BG_COLOR)

    if background_path:
        try:
            bg = Image.open(background_path).convert("RGB")
            bg = bg.resize((CANVAS_WIDTH, height))
            img.paste(bg, (0, 0))
            overlay = Image.new("RGBA", (CANVAS_WIDTH, height), (0, 0, 0, 150))
            img = Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")
        except Exception:
            pass

    draw = ImageDraw.Draw(img)
    title_font = _font(24)
    label_font = _font(15)

    draw.text((30, 24), "Squadron leaderboard", font=title_font, fill=GOLD)
    draw.line([(30, 60), (CANVAS_WIDTH - 30, 60)], fill=GRID_COLOR, width=1)

    max_rating   = max((r for _, r in paired), default=1) or 1
    bar_area_x   = 190
    bar_max_width = CANVAS_WIDTH - bar_area_x - 120

    y = header_height
    for i, (tag, rating) in enumerate(paired, start=1):
        bar_width = int((rating / max_rating) * bar_max_width)
        is_own    = highlight_tag and tag == highlight_tag
        bar_col   = BLUE if is_own else GOLD
        text_col  = BLUE if is_own else TEXT_COLOR

        draw.text((30, y + 2), f"{i:>2}", font=label_font, fill=MUTED_COLOR)
        draw.text((62, y + 2), f"[{tag}]"[:18], font=label_font, fill=text_col)
        draw.rectangle([bar_area_x, y, bar_area_x + bar_width, y + 18], fill=bar_col)
        draw.text((bar_area_x + bar_width + 10, y + 1), f"{rating:,}",
                  font=label_font, fill=MUTED_COLOR)
        y += row_height

    return _image_to_discord_file(img, filename)