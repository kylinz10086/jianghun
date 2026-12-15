# -*- coding: utf-8 -*-
from __future__ import annotations

import math
import os
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from featurelist_data import DOMAINS, counts, iter_items


ROOT = Path(__file__).resolve().parent
OUT_PNG = ROOT / "匠魂_功能点清单_v0.2.png"
OUT_OVERVIEW = ROOT / "匠魂_功能点清单_v0.2_总览.png"
OUT_XLSX = ROOT / "匠魂_功能点清单_v0.2.xlsx"
OUT_MD = ROOT / "匠魂_功能点清单_v0.2.md"

FONT_REGULAR = r"C:\Windows\Fonts\msyh.ttc"
FONT_BOLD = r"C:\Windows\Fonts\msyhbd.ttc"

NAVY = "#0D2A44"
NAVY_2 = "#123B5E"
BLUE = "#2E6C9F"
PALE_BLUE = "#EAF2FA"
PALE_BORDER = "#B7CCDF"
LEAF_BORDER = "#D8E2EC"
TEXT = "#19334C"
MUTED = "#657C92"
LINE = "#C3D2E1"
AMBER = "#E69A2B"
P0 = "#E69A2B"
P1 = "#3F7FB5"
P2 = "#8D9BAA"
BG = "#FFFFFF"
DOT = "#EDF2F7"


def font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(FONT_BOLD if bold else FONT_REGULAR, size=size)


def rounded(draw: ImageDraw.ImageDraw, box, radius, fill, outline=None, width=1):
    draw.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=width)


def fit_text(draw: ImageDraw.ImageDraw, text: str, fnt, max_width: int):
    """Truncate with an ellipsis if needed (keeps labels inside a node)."""
    if draw.textlength(text, font=fnt) <= max_width:
        return text
    ellipsis = "…"
    while text and draw.textlength(text + ellipsis, font=fnt) > max_width:
        text = text[:-1]
    return text + ellipsis


def bezier_points(p0, p1, p2, p3, steps=40):
    points = []
    for i in range(steps + 1):
        t = i / steps
        mt = 1 - t
        x = mt**3 * p0[0] + 3 * mt**2 * t * p1[0] + 3 * mt * t**2 * p2[0] + t**3 * p3[0]
        y = mt**3 * p0[1] + 3 * mt**2 * t * p1[1] + 3 * mt * t**2 * p2[1] + t**3 * p3[1]
        points.append((x, y))
    return points


def draw_connector(draw: ImageDraw.ImageDraw, x0, y0, x1, y1, color=LINE, width=2):
    dx = x1 - x0
    points = bezier_points(
        (x0, y0),
        (x0 + dx * 0.48, y0),
        (x1 - dx * 0.48, y1),
        (x1, y1),
    )
    draw.line(points, fill=color, width=width, joint="curve")


def draw_leaf(draw, x, y, w, h, name, priority, right_side: bool, fnt_leaf, fnt_badge):
    rounded(draw, (x, y, x + w, y + h), 12, "#FFFFFF", LEAF_BORDER, 2)
    badge_w, badge_h = 48, 26
    if right_side:
        badge_x = x + w - 16 - badge_w
        text_x = x + 20
    else:
        badge_x = x + 16
        text_x = badge_x + badge_w + 14
    badge_y = y + (h - badge_h) // 2
    rounded(draw, (badge_x, badge_y, badge_x + badge_w, badge_y + badge_h), 13, {
        "P0": P0, "P1": P1, "P2": P2
    }[priority])
    draw.text((badge_x + badge_w / 2, badge_y + badge_h / 2), priority, font=fnt_badge,
              fill="#FFFFFF", anchor="mm")
    max_text_w = (badge_x - 10) - text_x if right_side else (x + w - 18) - text_x
    label = fit_text(draw, name, fnt_leaf, max_text_w)
    draw.text((text_x, y + h / 2), label, font=fnt_leaf, fill=TEXT, anchor="lm")


def draw_group(draw, x, y, w, h, name, fnt_group):
    rounded(draw, (x, y, x + w, y + h), 14, PALE_BLUE, PALE_BORDER, 2)
    # A small domain-neutral accent: makes the group layer legible without adding a page feel.
    rounded(draw, (x + 14, y + 17, x + 19, y + h - 17), 2, "#6E9CC7")
    label = fit_text(draw, name, fnt_group, w - 48)
    draw.text((x + w / 2 + 8, y + h / 2), label, font=fnt_group, fill=TEXT, anchor="mm")


def calc_group_block(group):
    return max(62, len(group["items"]) * 60 - 10)


def layout_side(domains, top):
    """Return positioned domains. All coordinates are absolute."""
    positioned = []
    y = top
    for domain in domains:
        group_blocks = [calc_group_block(g) for g in domain["groups"]]
        group_area_h = sum(group_blocks) + (len(group_blocks) - 1) * 32
        block_h = max(100, group_area_h)
        group_area_top = y + (block_h - group_area_h) / 2
        domain_y = y + (block_h - 100) / 2

        groups = []
        gy = group_area_top
        for group, gh in zip(domain["groups"], group_blocks):
            group_y = gy + (gh - 62) / 2
            leaves = []
            for idx, (item_id, name, priority, desc) in enumerate(group["items"]):
                leaf_y = gy + idx * 60
                leaves.append({
                    "id": item_id,
                    "name": name,
                    "priority": priority,
                    "desc": desc,
                    "y": leaf_y,
                })
            groups.append({
                "id": group["id"],
                "name": group["name"],
                "y": group_y,
                "block_y": gy,
                "block_h": gh,
                "leaves": leaves,
            })
            gy += gh + 32
        positioned.append({
            "id": domain["id"],
            "name": domain["name"],
            "y": domain_y,
            "block_y": y,
            "block_h": block_h,
            "groups": groups,
        })
        y += block_h + 110
    return positioned, y - top - 110


def build_full_map():
    left_ids = {"01", "02", "05"}
    right_ids = {"03", "04", "06"}
    left_src = [d for d in DOMAINS if d["id"] in left_ids]
    right_src = [d for d in DOMAINS if d["id"] in right_ids]

    # Constants are in final pixels. The whole map is kept in one image for zooming.
    W = 3400
    CX = 1700
    ROOT_W, ROOT_H = 400, 280
    DOMAIN_W, DOMAIN_H = 330, 100
    GROUP_W, GROUP_H = 300, 62
    LEAF_W, LEAF_H = 520, 50
    DOMAIN_GAP = 110
    header_h = 210
    bottom_h = 210

    # Heights only depend on counts; compute once to set the canvas.
    _, left_h = layout_side(left_src, 0)
    _, right_h = layout_side(right_src, 0)
    side_h = max(left_h, right_h)
    H = int(side_h + header_h + bottom_h)

    left_pos, _ = layout_side(left_src, (H - left_h) / 2)
    right_pos, _ = layout_side(right_src, (H - right_h) / 2)

    img = Image.new("RGB", (W, H), BG)
    draw = ImageDraw.Draw(img)

    # Subtle dot grid, echoed from the original mind-map canvas.
    for gx in range(0, W, 48):
        for gy in range(0, H, 48):
            draw.ellipse((gx - 1, gy - 1, gx + 1, gy + 1), fill=DOT)

    fnt_leaf = font(24)
    fnt_badge = font(15, True)
    fnt_group = font(25, True)
    fnt_domain = font(26, True)
    fnt_domain_num = font(17, True)
    fnt_root_title = font(62, True)
    fnt_root_sub = font(28, True)
    fnt_root_small = font(19)
    fnt_root_tag = font(19)
    fnt_header = font(30, True)
    fnt_header_sub = font(18)
    fnt_legend = font(17)
    fnt_footer = font(19)

    # Geometry for both sides.
    right_domain_x = CX + 290
    right_group_x = CX + 700
    right_leaf_x = CX + 1080
    left_domain_x = CX - 290 - DOMAIN_W
    left_group_x = CX - 700 - GROUP_W
    left_leaf_x = CX - 1080 - LEAF_W

    # Draw connectors first so nothing crosses node faces.
    root_x = CX - ROOT_W // 2
    root_y = (H - ROOT_H) // 2
    root_cy = root_y + ROOT_H // 2

    for side, positioned, x_domain, x_group, x_leaf in (
        ("left", left_pos, left_domain_x, left_group_x, left_leaf_x),
        ("right", right_pos, right_domain_x, right_group_x, right_leaf_x),
    ):
        for d in positioned:
            domain_cy = d["y"] + DOMAIN_H / 2
            if side == "right":
                draw_connector(draw, root_x + ROOT_W, root_cy, x_domain, domain_cy, LINE, 3)
            else:
                draw_connector(draw, root_x, root_cy, x_domain + DOMAIN_W, domain_cy, LINE, 3)
            for g in d["groups"]:
                group_cy = g["y"] + GROUP_H / 2
                if side == "right":
                    draw_connector(draw, x_domain + DOMAIN_W, domain_cy, x_group, group_cy)
                else:
                    draw_connector(draw, x_domain, domain_cy, x_group + GROUP_W, group_cy)
                for leaf in g["leaves"]:
                    leaf_cy = leaf["y"] + LEAF_H / 2
                    if side == "right":
                        draw_connector(draw, x_group + GROUP_W, group_cy, x_leaf, leaf_cy)
                    else:
                        draw_connector(draw, x_group, group_cy, x_leaf + LEAF_W, leaf_cy)

    # Root.
    draw.rounded_rectangle((root_x + 8, root_y + 12, root_x + ROOT_W + 8, root_y + ROOT_H + 12),
                           radius=30, fill="#E8EEF5")
    rounded(draw, (root_x, root_y, root_x + ROOT_W, root_y + ROOT_H), 30, NAVY)
    draw.text((CX, root_cy - 72), "匠魂", font=fnt_root_title, fill="#FFFFFF", anchor="mm")
    draw.text((CX, root_cy - 4), "功能点清单", font=fnt_root_sub, fill="#DCE9F5", anchor="mm")
    draw.text((CX, root_cy + 44), "范围层 · 小验收版 v0.2", font=fnt_root_small, fill="#ADC3D8", anchor="mm")
    draw.text((CX, root_cy + 92), "让经验留在产线上", font=fnt_root_tag, fill="#E8B256", anchor="mm")

    # Nodes.
    for side, positioned, x_domain, x_group, x_leaf in (
        ("left", left_pos, left_domain_x, left_group_x, left_leaf_x),
        ("right", right_pos, right_domain_x, right_group_x, right_leaf_x),
    ):
        for d in positioned:
            # Domain.
            rounded(draw, (x_domain, d["y"], x_domain + DOMAIN_W, d["y"] + DOMAIN_H), 18, NAVY_2)
            draw.text((x_domain + 20, d["y"] + 18), d["id"], font=fnt_domain_num, fill="#EDB35B", anchor="lm")
            label = fit_text(draw, d["name"], fnt_domain, DOMAIN_W - 36)
            draw.text((x_domain + DOMAIN_W / 2, d["y"] + 62), label, font=fnt_domain,
                      fill="#FFFFFF", anchor="mm")
            for g in d["groups"]:
                draw_group(draw, x_group, g["y"], GROUP_W, GROUP_H, g["name"], fnt_group)
                for leaf in g["leaves"]:
                    draw_leaf(
                        draw, x_leaf, leaf["y"], LEAF_W, LEAF_H,
                        leaf["name"], leaf["priority"], side == "right",
                        fnt_leaf, fnt_badge,
                    )

    # Header.
    draw.text((100, 72), "匠魂 · 功能点清单", font=fnt_header, fill=NAVY, anchor="lm")
    draw.text((100, 116), "系统能力清单 / 范围层 / 小验收版 v0.2", font=fnt_header_sub,
              fill=MUTED, anchor="lm")
    # Legend.
    lx = W - 100
    for priority, label in (("P2", "规模化后置"), ("P1", "后续补齐"), ("P0", "小验收必须")):
        label_w = draw.textlength(label, font=fnt_legend)
        block_w = 42 + 10 + label_w
        lx -= block_w
        rounded(draw, (lx, 93, lx + 42, 117), 12, {
            "P0": P0, "P1": P1, "P2": P2
        }[priority])
        draw.text((lx + 21, 105), priority, font=fnt_badge, fill="#FFFFFF", anchor="mm")
        draw.text((lx + 52, 105), label, font=fnt_legend, fill=MUTED, anchor="lm")
        lx -= 30

    # Footer.
    draw.line((100, H - 142, W - 100, H - 142), fill="#DCE6EF", width=2)
    footer = "层级：能力域 → 能力组 → 能力点 ｜ 能力点 = 可独立验收的系统能力 ｜ 页面、导航、控件与流程另见结构层"
    draw.text((100, H - 92), footer, font=fnt_footer, fill=MUTED, anchor="lm")
    stat_text = f"共 {counts()['domains']} 个能力域 / {counts()['groups']} 个能力组 / {counts()['items']} 个能力点"
    draw.text((W - 100, H - 92), stat_text, font=fnt_footer, fill=NAVY_2, anchor="rm")

    img.save(OUT_PNG, optimize=True)
    print(f"wrote {OUT_PNG} ({W}x{H})")
    return img


def build_overview():
    left_ids = {"01", "02", "05"}
    right_ids = {"03", "04", "06"}
    left_src = [d for d in DOMAINS if d["id"] in left_ids]
    right_src = [d for d in DOMAINS if d["id"] in right_ids]

    W = 2500
    CX = 1250
    ROOT_W, ROOT_H = 380, 250
    DOMAIN_W, DOMAIN_H = 320, 96
    GROUP_W, GROUP_H = 360, 52
    DOMAIN_GAP = 90
    top_margin = 190
    bottom_margin = 170

    def side_layout(domains, top):
        out = []
        y = top
        for d in domains:
            gh = len(d["groups"]) * GROUP_H + (len(d["groups"]) - 1) * 16
            block_h = max(DOMAIN_H, gh)
            group_top = y + (block_h - gh) / 2
            out_d = {
                "id": d["id"],
                "name": d["name"],
                "y": y + (block_h - DOMAIN_H) / 2,
                "block_h": block_h,
                "groups": [],
            }
            gy = group_top
            for g in d["groups"]:
                out_d["groups"].append({"id": g["id"], "name": g["name"], "y": gy})
                gy += GROUP_H + 16
            out.append(out_d)
            y += block_h + DOMAIN_GAP
        return out, y - top - DOMAIN_GAP

    _, left_h = side_layout(left_src, 0)
    _, right_h = side_layout(right_src, 0)
    H = int(max(left_h, right_h) + top_margin + bottom_margin)
    left_pos, _ = side_layout(left_src, (H - left_h) / 2)
    right_pos, _ = side_layout(right_src, (H - right_h) / 2)

    img = Image.new("RGB", (W, H), BG)
    draw = ImageDraw.Draw(img)
    for gx in range(0, W, 48):
        for gy in range(0, H, 48):
            draw.ellipse((gx - 1, gy - 1, gx + 1, gy + 1), fill=DOT)

    fnt_root_title = font(58, True)
    fnt_root_sub = font(26, True)
    fnt_root_small = font(18)
    fnt_domain = font(25, True)
    fnt_domain_num = font(16, True)
    fnt_group = font(23, True)
    fnt_header = font(28, True)
    fnt_header_sub = font(17)
    fnt_footer = font(18)

    right_domain_x = CX + 260
    right_group_x = CX + 260 + DOMAIN_W + 70
    left_domain_x = CX - 260 - DOMAIN_W
    left_group_x = CX - 260 - DOMAIN_W - 70 - GROUP_W

    root_x = CX - ROOT_W // 2
    root_y = (H - ROOT_H) // 2
    root_cy = root_y + ROOT_H // 2

    for side, positioned, x_domain, x_group in (
        ("left", left_pos, left_domain_x, left_group_x),
        ("right", right_pos, right_domain_x, right_group_x),
    ):
        for d in positioned:
            dcy = d["y"] + DOMAIN_H / 2
            if side == "right":
                draw_connector(draw, root_x + ROOT_W, root_cy, x_domain, dcy, LINE, 3)
            else:
                draw_connector(draw, root_x, root_cy, x_domain + DOMAIN_W, dcy, LINE, 3)
            for g in d["groups"]:
                gcy = g["y"] + GROUP_H / 2
                if side == "right":
                    draw_connector(draw, x_domain + DOMAIN_W, dcy, x_group, gcy)
                else:
                    draw_connector(draw, x_domain, dcy, x_group + GROUP_W, gcy)

    # Root.
    draw.rounded_rectangle((root_x + 8, root_y + 12, root_x + ROOT_W + 8, root_y + ROOT_H + 12),
                           radius=28, fill="#E8EEF5")
    rounded(draw, (root_x, root_y, root_x + ROOT_W, root_y + ROOT_H), 28, NAVY)
    draw.text((CX, root_cy - 64), "匠魂", font=fnt_root_title, fill="#FFFFFF", anchor="mm")
    draw.text((CX, root_cy - 2), "能力地图总览", font=fnt_root_sub, fill="#DCE9F5", anchor="mm")
    draw.text((CX, root_cy + 42), "能力域 → 能力组", font=fnt_root_small, fill="#ADC3D8", anchor="mm")
    draw.text((CX, root_cy + 82), "详细能力点见完整清单", font=fnt_root_small, fill="#E8B256", anchor="mm")

    for side, positioned, x_domain, x_group in (
        ("left", left_pos, left_domain_x, left_group_x),
        ("right", right_pos, right_domain_x, right_group_x),
    ):
        for d in positioned:
            rounded(draw, (x_domain, d["y"], x_domain + DOMAIN_W, d["y"] + DOMAIN_H), 17, NAVY_2)
            draw.text((x_domain + 18, d["y"] + 17), d["id"], font=fnt_domain_num, fill="#EDB35B", anchor="lm")
            label = fit_text(draw, d["name"], fnt_domain, DOMAIN_W - 32)
            draw.text((x_domain + DOMAIN_W / 2, d["y"] + 60), label, font=fnt_domain,
                      fill="#FFFFFF", anchor="mm")
            for g in d["groups"]:
                rounded(draw, (x_group, g["y"], x_group + GROUP_W, g["y"] + GROUP_H),
                        12, PALE_BLUE, PALE_BORDER, 2)
                label = fit_text(draw, g["name"], fnt_group, GROUP_W - 30)
                draw.text((x_group + GROUP_W / 2, g["y"] + GROUP_H / 2), label, font=fnt_group,
                          fill=TEXT, anchor="mm")

    draw.text((100, 66), "匠魂 · 能力地图总览", font=fnt_header, fill=NAVY, anchor="lm")
    draw.text((100, 108), "能力域与能力组（不含页面/控件；详细能力点、优先级见 v0.2 完整清单）",
              font=fnt_header_sub, fill=MUTED, anchor="lm")
    draw.line((100, H - 125, W - 100, H - 125), fill="#DCE6EF", width=2)
    draw.text((100, H - 78),
              "本图只表达能力结构，不表达页面结构；页面载体、导航、控件与页面内动作属于结构层。",
              font=fnt_footer, fill=MUTED, anchor="lm")
    draw.text((W - 100, H - 78), f"当前完整清单：{counts()['items']} 个能力点",
              font=fnt_footer, fill=NAVY_2, anchor="rm")

    img.save(OUT_OVERVIEW, optimize=True)
    print(f"wrote {OUT_OVERVIEW} ({W}x{H})")


def build_xlsx():
    wb = Workbook()
    ws = wb.active
    ws.title = "能力清单"

    headers = ["编号", "能力域", "能力组", "能力点", "能力说明", "优先级", "小验收"]
    ws.append(headers)
    for domain, group, item_id, name, priority, desc in iter_items():
        ws.append([
            item_id,
            domain["name"],
            group["name"],
            name,
            desc,
            priority,
            "是" if priority == "P0" else "否",
        ])

    header_fill = PatternFill("solid", fgColor="0F2A44")
    header_font = Font(color="FFFFFF", bold=True, size=11)
    thin = Side(style="thin", color="D8E2EC")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)
    for cell in ws[1]:
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = border
    ws.row_dimensions[1].height = 32
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions

    widths = [11, 22, 18, 23, 62, 10, 10]
    for i, width in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(i)].width = width

    priority_style = {
        "P0": ("FCE8C8", "9C5700"),
        "P1": ("DCEBF8", "1F4E79"),
        "P2": ("E7EBEF", "546478"),
    }
    for row_idx in range(2, ws.max_row + 1):
        ws.row_dimensions[row_idx].height = 32
        for col_idx in range(1, 8):
            cell = ws.cell(row=row_idx, column=col_idx)
            cell.border = border
            cell.alignment = Alignment(
                horizontal="center" if col_idx in (1, 6, 7) else "left",
                vertical="center",
                wrap_text=col_idx in (4, 5),
            )
            cell.font = Font(size=10, color="20364D")
        p = ws.cell(row=row_idx, column=6).value
        fill, color = priority_style[p]
        for c in (6, 7):
            cell = ws.cell(row=row_idx, column=c)
            cell.fill = PatternFill("solid", fgColor=fill)
            cell.font = Font(size=10, color=color, bold=(c == 6))

    # Layer rules.
    rules = wb.create_sheet("层级规则")
    rules.append(["层级/对象", "定义", "本清单如何处理"])
    rules_rows = [
        ("L1 能力域", "围绕一个业务结果的一组能力，用名词短语命名。", "只保留 6 个；不按页面或角色设置域。"),
        ("L2 能力组", "同一能力域下的相关能力分组。", "只做分组，不单独验收。"),
        ("L3 能力点", "系统必须具备、可独立验收的一个能力；用动词+对象描述。", "本清单的所有叶子节点；带 P0/P1/P2。"),
        ("页面载体", "答案页、求助墙、学习看板、个人中心等页面/容器。", "不放入本层；进入结构层的信息架构图与流程图。"),
        ("页面内动作", "按钮、菜单、快捷入口、卡片式展示、输入与显示等控件/交互。", "不放入本层；必要的业务约束改写为能力或规则。"),
        ("数据/配置/支撑", "标签字典、模板、权限、统计、导入导出、审计等横切能力。", "集中放入 06 平台支撑与治理；不在业务域重复。"),
    ]
    for row in rules_rows:
        rules.append(row)
    rules.append([])
    rules.append(["判断方法", "问法", "结论"])
    checks = [
        ("能力点", "能否说“系统支持 X”，并独立验证 X 是否成立？", "是 → 可以作为 L3 能力点。"),
        ("结构层", "是否必须先说明“用户先到哪个页面、点哪个控件、下一步跳哪里”？", "是 → 属于结构层，不进本清单。"),
        ("移出本层", "节点名只是一个页面、表单、按钮、菜单项或展示方式？", "是 → 不是能力点。"),
        ("平台域", "是否被多个业务域共用（权限、标签、通知、审计）？", "是 → 放到 06，不在业务域重复。"),
    ]
    for row in checks:
        rules.append(row)
    rules.freeze_panes = "A2"
    for i, width in enumerate([18, 62, 55], start=1):
        rules.column_dimensions[get_column_letter(i)].width = width
    for cell in rules[1]:
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center")
    for row_idx in range(2, rules.max_row + 1):
        rules.row_dimensions[row_idx].height = 34
        for col_idx in range(1, 4):
            cell = rules.cell(row=row_idx, column=col_idx)
            cell.alignment = Alignment(vertical="center", wrap_text=True)
            cell.font = Font(size=10, color="20364D")
    rules["A8"].fill = PatternFill("solid", fgColor="DCEBF8")
    rules["B8"].fill = PatternFill("solid", fgColor="DCEBF8")
    rules["C8"].fill = PatternFill("solid", fgColor="DCEBF8")

    # Change notes.
    change = wb.create_sheet("变更说明")
    change.append(["项目", "说明"])
    notes = [
        ("本次修订", "把“模块—页面—动作—数据/配置”混排，改成固定的“能力域—能力组—能力点”三层。"),
        ("原 01 知识检索与问答", "拆分到 03 知识检索与问答（检索、提问、答案、反馈）和 02 知识资产与版本治理（案例/问答资产）。"),
        ("原 02 互动与求助", "并入 04 现场协同与记录：求助发起、处理、专家协同、求助转知识。"),
        ("原 03 协同与记录", "交接与参数变更留在 04；权限、审计上移到 06 平台支撑与治理。"),
        ("原 04 学习与成长", "保留为 05 学习带教与成长；去掉“看板/快捷进入”等页面化措辞。"),
        ("原 05 知识生产与审核协同", "拆分到 01 经验采集与知识生产、02 知识资产与版本治理；审核和版本放在 02.5。"),
        ("原 06 个人中心与基础支撑", "“个人资料/偏好/匿名”进入 06.2；“我的贡献/我的知识”改写为 01.6 贡献管理；页面名不再作为节点。"),
        ("不放在本层", "答案详情页、求助回答墙、内容沉淀草稿、学习路径看板、个人中心、我的贡献、我的知识等页面。"),
        ("不放在本层", "卡片式展示、快捷进入、状态筛选、输入与显示、分类筛选器式入口等页面/控件动作。"),
        ("必要的改写", "“强制显示适用条件”改写为“答案附带适用条件”；“机台参数一键校验”改写为“校验机台参数适用性”；“一键匿名提问”改写为“发起匿名/实名求助”。"),
        ("合并重复", "“历史版本入口”和“历史版本追溯”合并为“追溯历史版本”；采集转知识草稿与问答转知识草稿合并为 01.4 的“生成知识草稿”；贡献统计在 01.6 与 05.5 重复，统一保留在 01.6。"),
        ("保留的优先级", "P0=小验收必须，P1=小验收后补齐，P2=规模化后置。优先级按原清单保留；拆分出的细粒度项按原节点最接近的优先级标注。"),
    ]
    for row in notes:
        change.append(row)
    change.column_dimensions["A"].width = 28
    change.column_dimensions["B"].width = 100
    for cell in change[1]:
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center")
    for row_idx in range(2, change.max_row + 1):
        change.row_dimensions[row_idx].height = 40
        for col_idx in (1, 2):
            cell = change.cell(row=row_idx, column=col_idx)
            cell.alignment = Alignment(vertical="center", wrap_text=True)
            cell.font = Font(size=10, color="20364D")

    # Statistics.
    stats = wb.create_sheet("统计")
    stats.append(["能力域", "能力组数", "能力点数", "P0", "P1", "P2"])
    for domain in DOMAINS:
        items = [i for g in domain["groups"] for i in g["items"]]
        stats.append([
            f"{domain['id']} {domain['name']}",
            len(domain["groups"]),
            len(items),
            sum(1 for x in items if x[2] == "P0"),
            sum(1 for x in items if x[2] == "P1"),
            sum(1 for x in items if x[2] == "P2"),
        ])
    c = counts()
    stats.append(["合计", c["groups"], c["items"], c["P0"], c["P1"], c["P2"]])
    for i, width in enumerate([28, 12, 12, 9, 9, 9], start=1):
        stats.column_dimensions[get_column_letter(i)].width = width
    for cell in stats[1]:
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center")
    for row_idx in range(2, stats.max_row + 1):
        stats.row_dimensions[row_idx].height = 26
        for col_idx in range(1, 7):
            cell = stats.cell(row=row_idx, column=col_idx)
            cell.border = border
            cell.alignment = Alignment(horizontal="center" if col_idx > 1 else "left", vertical="center")
            cell.font = Font(size=10, color="20364D", bold=(row_idx == stats.max_row))

    wb.save(OUT_XLSX)
    print(f"wrote {OUT_XLSX}")


def build_markdown():
    c = counts()
    lines = [
        "# 匠魂 · 功能点清单 v0.2",
        "",
        "> 范围层 / 系统能力清单 / 小验收版",
        "",
        "这版只回答一个问题：**系统要支持什么能力**。页面载体、导航、控件、页面内动作和流程步骤不放进来；",
        "它们属于结构层的信息架构与流程图，后续单独展开。",
        "",
        "## 层级约定",
        "",
        "- **L1 能力域**：围绕一个业务结果的能力范围。",
        "- **L2 能力组**：同一能力域内的相关能力分组，只用做阅读和排序，不单独验收。",
        "- **L3 能力点**：可独立验收的系统能力，带 P0/P1/P2。",
        "",
        "优先级：**P0 = 小验收必须**；**P1 = 小验收后补齐**；**P2 = 规模化后置**。",
        "",
        f"当前共 {c['domains']} 个能力域、{c['groups']} 个能力组、{c['items']} 个能力点；"
        f"其中 P0 {c['P0']} 项、P1 {c['P1']} 项、P2 {c['P2']} 项。",
        "",
        "## 能力清单",
        "",
    ]
    for domain in DOMAINS:
        lines.append(f"### {domain['id']} {domain['name']}")
        lines.append("")
        for group in domain["groups"]:
            lines.append(f"#### {group['id']} {group['name']}")
            lines.append("")
            for item_id, name, priority, desc in group["items"]:
                lines.append(f"- **{priority}｜{item_id} {name}**：{desc}")
            lines.append("")
    lines.extend([
        "## 本次修订说明",
        "",
        "1. 原清单把模块、页面、页面内动作、数据/配置混在同一层；本版固定为“能力域—能力组—能力点”三层，叶子只写能力点。",
        "2. 页面名（答案详情页、求助回答墙、学习路径看板、个人中心等）不进入能力清单，交给结构层的信息架构图。",
        "3. 按钮/控件类动作（卡片式展示、快捷进入、状态筛选、输入与显示等）不进入能力清单；必要的业务约束改写成能力。",
        "4. 标签、模板、权限、消息、统计、导入导出、审计等横切能力集中到 06 平台支撑与治理，不在业务域重复。",
        "5. 合并了重复节点：历史版本入口/历史版本追溯；采集转知识草稿与问答转知识草稿合并为 01.4 的“生成知识草稿”；贡献统计在 01.6 与 05.5 重复，统一保留在 01.6。",
        "6. 优先级沿用原清单；拆分出的细粒度项按原节点最接近的优先级标注。",
        "",
        "## 原模块到新能力域的映射",
        "",
        "| 原模块 | 新能力域 |",
        "|---|---|",
        "| 01 知识检索与问答 | 03 知识检索与问答 + 02 知识资产与版本治理 |",
        "| 02 互动与求助 | 04 现场协同与记录（求助部分） |",
        "| 03 协同与记录 | 04 现场协同与记录（交接/参数部分）+ 06 平台支撑与治理 |",
        "| 04 学习与成长 | 05 学习带教与成长 |",
        "| 05 知识生产与审核协同 | 01 经验采集与知识生产 + 02 知识资产与版本治理 |",
        "| 06 个人中心与基础支撑 | 01.6 贡献管理 + 06 平台支撑与治理 |",
        "",
    ])
    OUT_MD.write_text("\n".join(lines), encoding="utf-8")
    print(f"wrote {OUT_MD}")


if __name__ == "__main__":
    build_full_map()
    build_overview()
    build_xlsx()
    build_markdown()
