# -*- coding: utf-8 -*-
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from p0_data import MODULES, counts, iter_functions


ROOT = Path(__file__).resolve().parent
OUT_PNG = ROOT / "匠魂_P0核心功能点_v0.3.png"
OUT_XLSX = ROOT / "匠魂_P0核心功能点_v0.3.xlsx"
OUT_MD = ROOT / "匠魂_P0核心功能点_v0.3.md"

REGULAR = r"C:\Windows\Fonts\Deng.ttf"
BOLD = r"C:\Windows\Fonts\Dengb.ttf"

BG = "#FBF9F4"
INK = "#1D1D1B"
MUTED = "#756E61"
LINE = "#CFC6B6"
ACCENT = "#A7472E"
MODULE_BG = "#F1EDE4"
ROOT_BG = "#1D1D1B"


def font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(BOLD if bold else REGULAR, size=size)


def fit(draw: ImageDraw.ImageDraw, text: str, fnt, max_width: int) -> str:
    if draw.textlength(text, font=fnt) <= max_width:
        return text
    text = text[:-1]
    while text and draw.textlength(text + "…", font=fnt) > max_width:
        text = text[:-1]
    return text + "…"


def build_map():
    W = 1440

    fnt_header = font(36, True)
    fnt_header_sub = font(18)
    fnt_column = font(14)
    fnt_root = font(56, True)
    fnt_root_sub = font(20)
    fnt_root_small = font(14)
    fnt_module_id = font(14, True)
    fnt_module = font(25, True)
    fnt_module_count = font(13)
    fnt_function = font(22)
    fnt_meta = font(15)
    fnt_footer = font(15)

    ROW_H = 36
    MODULE_GAP = 54
    MODULE_H = 70
    MODULE_W = 300
    MODULE_X = 480
    ROOT_X = 80
    ROOT_W, ROOT_H = 300, 200
    SPINE_X = 430
    RAIL_X = 810
    FUNCTION_X = 850
    RIGHT_X = W - 100
    BODY_TOP = 250
    FOOTER_H = 130

    block_heights = []
    for module in MODULES:
        block_heights.append(max(MODULE_H, len(module["functions"]) * ROW_H))
    body_h = sum(block_heights) + (len(MODULES) - 1) * MODULE_GAP
    H = BODY_TOP + body_h + FOOTER_H

    img = Image.new("RGB", (W, H), BG)
    draw = ImageDraw.Draw(img)

    # Header.
    draw.text((100, 62), "P0 核心功能点清单", font=fnt_header, fill=INK, anchor="lm")
    sub = f"{counts()['modules']} 个业务模块 / {counts()['functions']} 个功能点 / 只写用户能做的事"
    draw.text((100, 110), sub, font=fnt_header_sub, fill=MUTED, anchor="lm")
    draw.line((100, 174, W - 100, 174), fill=INK, width=2)

    # Column labels.
    draw.text((MODULE_X, 207), "业务模块", font=fnt_column, fill=MUTED, anchor="lm")
    draw.text((FUNCTION_X, 207), "功能点 / 动词 + 对象", font=fnt_column, fill=MUTED, anchor="lm")
    draw.text((RIGHT_X, 207), "谁 · 前中后", font=fnt_column, fill=MUTED, anchor="rm")

    # Tree lines.
    module_centers = []
    module_positions = []
    y = BODY_TOP
    for module, block_h in zip(MODULES, block_heights):
        module_y = y + (block_h - MODULE_H) / 2
        module_centers.append(module_y + MODULE_H / 2)
        module_positions.append((y, module_y, block_h))
        leaf_centers = [y + i * ROW_H + ROW_H / 2 for i in range(len(module["functions"]))]
        # module rail
        draw.line((RAIL_X, leaf_centers[0], RAIL_X, leaf_centers[-1]), fill=LINE, width=2)
        # module to rail
        draw.line((MODULE_X + MODULE_W, module_y + MODULE_H / 2, RAIL_X, module_y + MODULE_H / 2),
                  fill=LINE, width=2)
        # ticks to functions
        for cy in leaf_centers:
            draw.line((RAIL_X, cy, FUNCTION_X - 10, cy), fill=LINE, width=2)
        y += block_h + MODULE_GAP

    root_y = BODY_TOP + body_h / 2 - ROOT_H / 2
    root_cy = root_y + ROOT_H / 2
    first_center, last_center = module_centers[0], module_centers[-1]
    draw.line((ROOT_X + ROOT_W, root_cy, SPINE_X, root_cy), fill=LINE, width=2)
    draw.line((SPINE_X, first_center, SPINE_X, last_center), fill=LINE, width=2)
    for mc in module_centers:
        draw.line((SPINE_X, mc, MODULE_X, mc), fill=LINE, width=2)

    # Root block.
    draw.rectangle((ROOT_X, root_y, ROOT_X + ROOT_W, root_y + ROOT_H), fill=ROOT_BG)
    draw.text((ROOT_X + ROOT_W / 2, root_y + 66), "匠魂", font=fnt_root, fill="#FFFFFF", anchor="mm")
    draw.text((ROOT_X + ROOT_W / 2, root_y + 119), "P0 核心", font=fnt_root_sub, fill="#E8E1D4", anchor="mm")
    draw.text((ROOT_X + ROOT_W / 2, root_y + 153), f"{counts()['functions']} 个功能点",
              font=fnt_root_small, fill="#BEB5A4", anchor="mm")

    # Modules and functions.
    y = BODY_TOP
    for module, block_h in zip(MODULES, block_heights):
        module_y = y + (block_h - MODULE_H) / 2
        draw.rectangle((MODULE_X, module_y, MODULE_X + MODULE_W, module_y + MODULE_H), fill=MODULE_BG)
        draw.rectangle((MODULE_X, module_y, MODULE_X + 4, module_y + MODULE_H), fill=ACCENT)
        draw.text((MODULE_X + 16, module_y + 15), module["id"], font=fnt_module_id, fill=ACCENT, anchor="lm")
        draw.text((MODULE_X + MODULE_W - 16, module_y + 17), f"{len(module['functions'])} 项",
                  font=fnt_module_count, fill=MUTED, anchor="rm")
        module_name = fit(draw, module["name"], fnt_module, MODULE_W - 32)
        draw.text((MODULE_X + 16, module_y + 45), module_name, font=fnt_module, fill=INK, anchor="lm")

        for i, (fid, fname, actor, stage, desc) in enumerate(module["functions"]):
            cy = y + i * ROW_H + ROW_H / 2
            max_width = W - 100 - 160 - FUNCTION_X
            label = fit(draw, fname, fnt_function, max_width)
            draw.text((FUNCTION_X, cy), label, font=fnt_function, fill=INK, anchor="lm")
            meta = f"{actor} · {stage}"
            draw.text((RIGHT_X, cy), meta, font=fnt_meta, fill=MUTED, anchor="rm")
        y += block_h + MODULE_GAP

    # Footer.
    draw.line((100, H - 104, W - 100, H - 104), fill=LINE, width=1)
    draw.text(
        (100, H - 74),
        "角色：员工 / 学徒 / 老师傅 / 主管 / 管理员 / 交接人 / 接班人",
        font=fnt_footer, fill=MUTED, anchor="lm",
    )
    draw.text(
        (100, H - 44),
        "阶段：前 = 准备/进入  ·  中 = 执行/协作  ·  后 = 确认/沉淀/反馈    ｜    系统规则不单独列点，写进说明",
        font=fnt_footer, fill=MUTED, anchor="lm",
    )

    img.save(OUT_PNG, optimize=True)
    print(f"wrote {OUT_PNG} ({W}x{H})")


def build_xlsx():
    wb = Workbook()
    ws = wb.active
    ws.title = "P0功能点"
    headers = ["编号", "业务模块", "功能点（动词+对象）", "谁", "前中后", "说明"]
    ws.append(headers)
    for module, fid, name, actor, stage, desc in iter_functions():
        ws.append([fid, module["name"], name, actor, stage, desc])

    black = "1D1D1B"
    pale = "F1EDE4"
    line = Side(style="thin", color="D8D1C4")
    border = Border(left=line, right=line, top=line, bottom=line)
    for cell in ws[1]:
        cell.fill = PatternFill("solid", fgColor=black)
        cell.font = Font(name="等线", color="FFFFFF", bold=True, size=11)
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = border
    ws.row_dimensions[1].height = 32
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions

    for i, width in enumerate([11, 21, 30, 11, 9, 62], start=1):
        ws.column_dimensions[get_column_letter(i)].width = width

    for row_idx in range(2, ws.max_row + 1):
        ws.row_dimensions[row_idx].height = 30
        for col_idx in range(1, 7):
            cell = ws.cell(row=row_idx, column=col_idx)
            cell.border = border
            cell.font = Font(name="等线", size=10, color="2B2924")
            cell.alignment = Alignment(
                horizontal="center" if col_idx in (1, 4, 5) else "left",
                vertical="center",
                wrap_text=col_idx in (3, 6),
            )

    # 前中后检查
    check = wb.create_sheet("前中后检查")
    check.append(["业务模块", "前（准备/进入）", "中（执行/协作）", "后（确认/沉淀/反馈）", "这次补/改了什么"])
    notes = {
        "01": "选择采集模板（旧P0“自动预填结构”改为用户动作）",
        "02": "补审核知识、发布知识（原P1，闭环补齐）",
        "03": "系统规则改写为用户动作（查看条件/出处、反馈等）",
        "04": "确认机台信息（旧P0“自动带入”改为用户动作）",
        "05": "补签收交接（原P1，闭环补齐）",
        "06": "开始每日一练（旧P0“自动生成考题”改为用户动作）",
        "07": "查看消息通知（旧P0“发送通知”改为用户动作）",
    }
    for module in MODULES:
        stage_cells = []
        for stage in ("前", "中", "后"):
            names = [x[1] for x in module["functions"] if x[3] == stage]
            stage_cells.append("；".join(names) if names else "—")
        check.append([f"{module['id']}  {module['name']}", *stage_cells, notes[module["id"]]])

    for cell in check[1]:
        cell.fill = PatternFill("solid", fgColor=black)
        cell.font = Font(name="等线", color="FFFFFF", bold=True, size=10)
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = border
    check.row_dimensions[1].height = 32
    check.freeze_panes = "A2"
    for i, width in enumerate([22, 52, 58, 52, 38], start=1):
        check.column_dimensions[get_column_letter(i)].width = width
    for row_idx in range(2, check.max_row + 1):
        check.row_dimensions[row_idx].height = 82
        for col_idx in range(1, 6):
            cell = check.cell(row=row_idx, column=col_idx)
            cell.border = border
            cell.font = Font(name="等线", size=10, color="2B2924")
            cell.alignment = Alignment(vertical="center", wrap_text=True)
            cell.fill = PatternFill("solid", fgColor=pale) if col_idx == 1 else PatternFill(fill_type=None)

    # 说明
    info = wb.create_sheet("说明")
    info.append(["项目", "说明"])
    rows = [
        ("结构", "只有两层：一级业务模块 → 功能点。没有中间的“多模态采集/现场上下文/工艺卡片/知识质量”等分类名词节点。"),
        ("写法", "功能点用“动词 + 对象”，回答“谁，可以做什么”。右侧“谁 · 前中后”是元数据，不是层级。"),
        ("前中后", "“前”是准备/进入，“中”是执行/协作，“后”是确认/沉淀/反馈。每个模块内按前→中→后排序。"),
        ("不单列系统规则", "如“答案必须基于已审核知识”“答案必须带适用条件”“提交前完整性校验”，写进功能点说明，不单独占功能点。"),
        ("系统规则改用户动作", "自动带入机台上下文 → 确认机台信息；自动生成考题 → 开始每日一练；发送消息通知 → 查看消息通知。"),
        ("P0基线", "以 v0.2 的 P0 为基线。前中后检查发现原 P0 的“后”段缺审核、发布、签收，补了审核知识、发布知识、签收交接；这三项原在 P1。"),
        ("按你的例子合并", "“关联产线/设备/工序”与“关联班次/工单”合并为“绑定设备工单信息”。"),
        ("角色", "员工 / 学徒 / 老师傅 / 主管 / 管理员 / 交接人 / 接班人。"),
        ("P1/P2", "这版只做 P0 核心，不混入 P1/P2。"),
    ]
    for row in rows:
        info.append(row)
    for cell in info[1]:
        cell.fill = PatternFill("solid", fgColor=black)
        cell.font = Font(name="等线", color="FFFFFF", bold=True, size=11)
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = border
    info.column_dimensions["A"].width = 24
    info.column_dimensions["B"].width = 110
    for row_idx in range(2, info.max_row + 1):
        info.row_dimensions[row_idx].height = 40
        for col_idx in (1, 2):
            cell = info.cell(row=row_idx, column=col_idx)
            cell.font = Font(name="等线", size=10, color="2B2924")
            cell.alignment = Alignment(vertical="center", wrap_text=True)
            cell.border = border

    # 角色与阶段图例
    legend = wb.create_sheet("图例")
    legend.append(["字段", "取值", "含义"])
    for actor, meaning in [
        ("员工", "通用员工入口"),
        ("学徒", "新员工/学习中的操作人"),
        ("老师傅", "经验提供者/回答者"),
        ("主管", "审核与发布"),
        ("管理员", "组织与角色配置"),
        ("交接人", "交班/交接待办的人"),
        ("接班人", "接收并签收交接的人"),
    ]:
        legend.append(["谁", actor, meaning])
    for stage, meaning in [
        ("前", "准备/进入：选模板、搜索、发起求助、查看任务"),
        ("中", "执行/协作：录入、上传、回复、学习、审核"),
        ("后", "确认/沉淀/反馈：提交、发布、签收、反馈答案质量"),
    ]:
        legend.append(["前中后", stage, meaning])
    for cell in legend[1]:
        cell.fill = PatternFill("solid", fgColor=black)
        cell.font = Font(name="等线", color="FFFFFF", bold=True, size=11)
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = border
    for i, width in enumerate([14, 18, 76], start=1):
        legend.column_dimensions[get_column_letter(i)].width = width
    for row_idx in range(2, legend.max_row + 1):
        legend.row_dimensions[row_idx].height = 26
        for col_idx in range(1, 4):
            cell = legend.cell(row=row_idx, column=col_idx)
            cell.font = Font(name="等线", size=10, color="2B2924")
            cell.alignment = Alignment(vertical="center", wrap_text=True)
            cell.border = border

    wb.save(OUT_XLSX)
    print(f"wrote {OUT_XLSX}")


def build_markdown():
    c = counts()
    lines = [
        "# 匠魂 · P0 核心功能点 v0.3",
        "",
        "> 一级业务模块 → 功能点；功能点 = 动词 + 对象。",
        "",
        "这版只保留 P0。结构只有两层，中间不设“内容分类”层；“谁 / 前中后”是元数据。",
        "",
        f"{c['modules']} 个业务模块 / {c['functions']} 个功能点；"
        f"前 {c['前']} 条、中 {c['中']} 条、后 {c['后']} 条。",
        "",
    ]
    for module in MODULES:
        lines.append(f"## {module['id']} {module['name']}")
        lines.append("")
        for fid, name, actor, stage, desc in module["functions"]:
            lines.append(f"- **{name}**  ｜ {actor} · {stage}  ｜ {desc}")
        lines.append("")
    lines.extend([
        "## 写法说明",
        "",
        "1. 只写“谁可以做什么”，不写页面、按钮、控件、分类名词。",
        "2. 系统规则（答案基于已审核知识、答案带适用条件、提交前完整性校验等）写进功能点说明，不单独列点。",
        "3. 前中后：前=准备/进入，中=执行/协作，后=确认/沉淀/反馈。",
        "4. 以 v0.2 的 P0 为基线；前中后检查补了审核知识、发布知识、签收交接（原 P1，闭环必需）。",
        "",
    ])
    OUT_MD.write_text("\n".join(lines), encoding="utf-8")
    print(f"wrote {OUT_MD}")


if __name__ == "__main__":
    build_map()
    build_xlsx()
    build_markdown()
