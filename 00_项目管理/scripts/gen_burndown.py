#!/usr/bin/env python3
"""生成 Sprint 1 燃尽图（SVG，无第三方依赖）。

口径：验收阻塞项（产品负责人 2026-12-06 裁决 —— 故事点基线暂不可用，
`01_合同与需求/05_产品Backlog.docx` 缺失）。Backlog 恢复后应追加故事点口径列，
**不覆盖**本口径历史。

数据来源：00_项目管理/05_燃尽图.md「三、逐日记录」+ Chief 实测复核。
**不得手工改本脚本产出的数值** —— 数值只应来自仓库文件与实际运行结果。

用法：
    python3 00_项目管理/scripts/gen_burndown.py
产出：
    00_项目管理/05_燃尽图.svg          主图（阻塞项合计，单位「个」）
    00_项目管理/05_燃尽图_分序列.svg   四条序列小图（各自独立 Y 轴）

脚本自带几何自检：所有图元坐标与文字估算宽度必须落在 viewBox 内，否则报错退出，
避免「文件生成了但右侧被裁掉 / 标签被遮住」这类静默缺陷。
"""
from __future__ import annotations

import datetime as dt
import math
import re
import sys
from pathlib import Path

OUT_DIR = Path(__file__).resolve().parents[1]

# ---------------------------------------------------------------- 口径与数据
SPRINT_START = dt.date(2026, 12, 5)
SPRINT_END = dt.date(2026, 12, 21)
TODAY = dt.date(2026, 12, 21)

# 迭代内的全部日期（12-05 ~ 12-21），供各序列按实际观测填点
D12 = [dt.date(2026, 12, d) for d in range(5, 22)]

SERIES = {
    "A": {
        "name": "A 评审未闭环",
        "unit": "项",
        "total": 9,
        "points": [(d, 9) for d in D12[:8]] + [(dt.date(2026, 12, 13), 8)] + [(d, 8) for d in D12[9:]],
        "note": [
            "12-13：#2 AI 独立部署已落地（aisspro-ai-service-1 Up 5 天 healthy）→ 9 → 8",
            "12-21：D8 账号脱敏落地并实测，#13 其余脱敏类别未逐一验收 → 仍 8",
            "余 8：#1/#3/#11/#12 未开始；#4/#13/#14/#15 待验收待补",
        ],
    },
    "B": {
        "name": "B 缺陷未关闭",
        "unit": "个",
        "total": 5,
        "points": [(dt.date(2026, 12, 5), 5), (dt.date(2026, 12, 6), 2)]
        + [(d, 0) for d in D12[2:]],
        "note": [
            "12-07：D-006 与 D-008 双双闭环 → 2 → 0",
            "口径 = D-001~D-008 全关闭且各有回归用例",
        ],
    },
    "C": {
        "name": "C 跳过用例",
        "unit": "条",
        "total": 157,
        "points": [(dt.date(2026, 12, 5), 157), (dt.date(2026, 12, 6), 4)]
        + [(d, 4) for d in D12[2:16]] + [(dt.date(2026, 12, 21), 7)],
        "note": [
            "QA 隔离实例口径 157 → 4；12-07 全量复测同为 4 skipped",
            "12-21 全量复测 7 skipped：审计日志 3 + AI 降级 2 + 限流 2",
            "7 条均为「环境前置未满足」，属覆盖面扩大所致，非质量退步（待复跑）",
        ],
    },
    "D": {
        "name": "D 交付通道",
        "unit": "项",
        "total": 3,
        "points": [(dt.date(2026, 12, 5), 3), (dt.date(2026, 12, 6), 0)]
        + [(d, 0) for d in D12[2:9]] + [(d, 1) for d in D12[9:16]] + [(dt.date(2026, 12, 21), 0)],
        "note": [
            "12-06：CI 五项同跑全绿 + PR #1~#6 合并 → 3 → 0",
            "12-13 曾回退为 1（main 欠 16 个提交、GitHub 无 PR#7）",
            "12-13 晚间 PR #7 经门禁脚本全绿后合并，main = 5beff9c → 归零",
            "同期 main 存量明文口令 33 行 → 0 行",
            "Merge Gate 已加入 required_status_checks.contexts",
            "12-14 ~ 12-20：main 未推进 → 1；12-21 PR #8 合并 → 归零",
        ],
    },
    "S": {
        "name": "S 承诺故事点剩余",
        "unit": "点",
        "total": 11,
        "points": [(d, 11) for d in D12[3:8]] + [(dt.date(2026, 12, 13), 2)]
        + [(d, 2) for d in D12[9:16]] + [(dt.date(2026, 12, 21), 0)],
        "note": [
            "分母 = Sprint 2 承诺 11 点",
            "US-001 1 + US-003 3 + US-005 5 + NF-001 2",
            "12-08 ~ 12-12：连续 5 天零消减",
            "12-13：US-003（3 点）+ US-005（5 点）落地 → 11 → 3 点",
            "12-13 晚：US-001（1 点，评分可导出）落地 → 3 → 2 点",
            "12-14 ~ 12-20：连续 7 天零消减（仅剩 NF-001 2 点，无人派工）",
            "12-21：NF-001 三条验收落定 → 2 → 0 点，Sprint 2 收口",
        ],
    },
}

# 主图口径（2026-12-13 起）：改为「承诺故事点剩余」，分母取 Sprint 2 承诺子集。
# 故事点基线已可用：01_合同与需求/06_用户故事.docx v1.2（功能小计 58 点）。
# A/B/C/D 四序列单位各异（项 / 个 / 条），保留为分序列对照图，混合会制造虚假精度。
COMBINED_KEYS = ("S",)

# ---------------------------------------------------------------- 样式
C_ACTUAL = "#0052CC"
C_IDEAL = "#97A0AF"
C_PROJ = "#FF8B00"
C_TODAY = "#DE350B"
C_GRID = "#EBECF0"
C_AXIS = "#42526E"
C_TEXT = "#172B4D"
C_MUTED = "#6B778C"
C_BG = "#FFFFFF"
FONT = (
    "-apple-system,BlinkMacSystemFont,'Segoe UI','PingFang SC',"
    "'Hiragino Sans GB','Microsoft YaHei',sans-serif"
)


def esc(s: str) -> str:
    return (
        str(s)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def text_width(content: str, size: float) -> float:
    """与 validate() 同一套字宽估算：CJK 按 1 个字宽，ASCII 按 0.55 个字宽。"""
    return sum(size * (1.0 if ord(ch) > 0x2E80 else 0.55) for ch in content)


def days() -> list[dt.date]:
    n = (SPRINT_END - SPRINT_START).days
    return [SPRINT_START + dt.timedelta(days=i) for i in range(n + 1)]


def nice_max(v: float) -> float:
    """取一个留有余量、但不浪费纵向空间的整齐 Y 轴上限。"""
    if v <= 0:
        return 1
    raw = v * 1.1
    mag = 10 ** math.floor(math.log10(raw))
    for step in (1, 1.2, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10):
        if raw <= step * mag:
            return step * mag
    return 10 * mag


def project(points: list[tuple[dt.date, float]], total_days: int) -> list[tuple[int, float]]:
    """按最近一段实际速率外推；速率 <= 0 时保持水平（如实反映「不会归零」）。"""
    if len(points) < 2:
        return []
    (d0, v0), (d1, v1) = points[-2], points[-1]
    span = (d1 - d0).days or 1
    slope = (v0 - v1) / span
    i1 = (d1 - SPRINT_START).days
    out = [(i1, v1)]
    for i in range(i1 + 1, total_days + 1):
        v = max(0.0, v1 - slope * (i - i1))
        out.append((i, v))
        if v <= 0:
            break
    return out


class Chart:
    """单张坐标系。PAD_T 预留「今天」标记，PAD_B 预留 X 轴日期标签。"""

    PAD_L, PAD_R, PAD_T, PAD_B = 62, 26, 22, 48

    def __init__(self, x: float, y: float, w: float, h: float, ymax: float):
        self.x, self.y, self.w, self.h, self.ymax = x, y, w, h, ymax
        self.left = x + self.PAD_L
        self.right = x + w - self.PAD_R
        self.top = y + self.PAD_T
        self.bottom = y + h - self.PAD_B
        self._ds = days()
        self.n = len(self._ds) - 1

    def px(self, i: float) -> float:
        return self.left + (self.right - self.left) * i / self.n

    def py(self, v: float) -> float:
        return self.bottom - (self.bottom - self.top) * v / self.ymax

    def frame(self) -> str:
        p = []
        steps = 4
        for k in range(steps + 1):
            v = self.ymax * k / steps
            yy = self.py(v)
            p.append(
                f'<line x1="{self.left:.1f}" y1="{yy:.1f}" x2="{self.right:.1f}" '
                f'y2="{yy:.1f}" stroke="{C_GRID}" stroke-width="1"/>'
            )
            p.append(
                f'<text x="{self.left - 8:.1f}" y="{yy + 4:.1f}" text-anchor="end" '
                f'font-size="11" fill="{C_MUTED}">{v:g}</text>'
            )
        for i, d in enumerate(self._ds):
            xx = self.px(i)
            p.append(
                f'<line x1="{xx:.1f}" y1="{self.bottom:.1f}" x2="{xx:.1f}" '
                f'y2="{self.bottom + 5:.1f}" stroke="{C_AXIS}" stroke-width="1"/>'
            )
            p.append(
                f'<text x="{xx:.1f}" y="{self.bottom + 21:.1f}" text-anchor="middle" '
                f'font-size="11" fill="{C_MUTED}">{d.strftime("%m-%d")}</text>'
            )
        p.append(
            f'<line x1="{self.left:.1f}" y1="{self.bottom:.1f}" x2="{self.right:.1f}" '
            f'y2="{self.bottom:.1f}" stroke="{C_AXIS}" stroke-width="1.5"/>'
        )
        p.append(
            f'<line x1="{self.left:.1f}" y1="{self.top:.1f}" x2="{self.left:.1f}" '
            f'y2="{self.bottom:.1f}" stroke="{C_AXIS}" stroke-width="1.5"/>'
        )
        return "\n".join(p)

    def today_marker(self) -> str:
        i = (TODAY - SPRINT_START).days
        xx = self.px(i)
        return (
            f'<line x1="{xx:.1f}" y1="{self.top:.1f}" x2="{xx:.1f}" y2="{self.bottom:.1f}" '
            f'stroke="{C_TODAY}" stroke-width="1.5" stroke-dasharray="3 3"/>'
            f'<text x="{xx:.1f}" y="{self.top - 8:.1f}" text-anchor="middle" font-size="11" '
            f'font-weight="600" fill="{C_TODAY}">今天</text>'
        )

    def ideal(self, total: float) -> str:
        return (
            f'<line x1="{self.px(0):.1f}" y1="{self.py(total):.1f}" '
            f'x2="{self.px(self.n):.1f}" y2="{self.py(0):.1f}" '
            f'stroke="{C_IDEAL}" stroke-width="2" stroke-dasharray="6 5"/>'
        )

    @staticmethod
    def polyline(pts, color: str, dash: str = "", width: float = 2.5) -> str:
        if not pts:
            return ""
        d = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
        da = f' stroke-dasharray="{dash}"' if dash else ""
        return f'<polyline points="{d}" fill="none" stroke="{color}" stroke-width="{width}"{da}/>'

    @staticmethod
    def dots(pts, color: str, labels=None) -> str:
        out = []
        for k, (x, y) in enumerate(pts):
            out.append(
                f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4.5" fill="{color}" '
                f'stroke="#fff" stroke-width="1.5"/>'
            )
            if labels and k < len(labels) and labels[k]:
                out.append(
                    f'<text x="{x:.1f}" y="{y - 10:.1f}" text-anchor="middle" font-size="12" '
                    f'font-weight="700" fill="{color}">{esc(labels[k])}</text>'
                )
        return "\n".join(out)


def legend(x: float, y: float) -> str:
    items = [
        (C_IDEAL, "6 5", "理想线（匀速归零）"),
        (C_ACTUAL, "", "实际剩余量（实测）"),
        (C_PROJ, "2 4", "按当前速率外推"),
    ]
    out, cx = [], x
    for color, dash, label in items:
        da = f' stroke-dasharray="{dash}"' if dash else ""
        out.append(
            f'<line x1="{cx:.1f}" y1="{y:.1f}" x2="{cx + 26:.1f}" y2="{y:.1f}" '
            f'stroke="{color}" stroke-width="2.5"{da}/>'
        )
        out.append(
            f'<text x="{cx + 32:.1f}" y="{y + 4:.1f}" font-size="12" fill="{C_TEXT}">{esc(label)}</text>'
        )
        cx += 32 + len(label) * 12 + 28
    return "\n".join(out)


def combined_points() -> tuple[float, list[tuple[dt.date, float]]]:
    total = sum(SERIES[k]["total"] for k in COMBINED_KEYS)
    per_key = {k: dict(SERIES[k]["points"]) for k in COMBINED_KEYS}
    dates = sorted({d for k in COMBINED_KEYS for d, _ in SERIES[k]["points"]})
    pts = [(d, sum(per_key[k].get(d, 0) for k in COMBINED_KEYS)) for d in dates]
    return total, pts


def render_main() -> str:
    total, pts = combined_points()
    W, H = 960, 580
    c = Chart(0, 124, W, 388, nice_max(total))
    actual = [(c.px((d - SPRINT_START).days), c.py(v)) for d, v in pts]
    proj = [(c.px(i), c.py(v)) for i, v in project(pts, c.n)]

    today_v = pts[-1][1]
    done = total - today_v
    rate = (pts[0][1] - pts[-1][1]) / max(1, (pts[-1][0] - pts[0][0]).days)

    # 末日前连续零消减天数 + 最后一天的单日消减（供页脚如实描述，不写死）
    #
    # 口径修正（12-21）：原实现拿「值是否等于序列起始值」判定零消减，
    # 这只在「全程只消减一次」时成立。12-13 之后序列已多次消减
    # （11 → 2 → 0），该写法会把末日前真实的连续平段误判为 0 天。
    #
    # 正确口径：「末日前那一段连续平段有多长」—— 平段 = 末日前最后一个没有发生
    # 消减的连续日期段。段起点 = 末日前最后一次值变化的下一天；若末日前整段都没
    # 变过（例如 12-13 那轮：值从 12-08 一直保持到 12-12），平段延伸到序列起点。
    # 平段点数即天数（每天一个观测点）。
    last_change = None
    for i in range(1, len(pts) - 1):  # 只看「末日前」的区间
        if pts[i][1] != pts[i - 1][1]:
            last_change = i
    start = 0 if last_change is None else last_change + 1
    zero_days = len(pts) - 1 - start
    last_drop = pts[-2][1] - pts[-1][1]
    footer = (
        f"已消减 {done:g} / {total:g} 点　·　当前速率 {rate:.2f} 点/天　·　"
        f"末日前 {zero_days} 天零消减，末日单日消减 {last_drop:g} 点　·　A/B/C/D 单位不同，单独成图"
    )
    fw = text_width(footer, 12)
    if fw > W - 62:
        raise SystemExit(
            f"[主图] 页脚超宽（{fw:.0f}px > {W - 62}px），会溢出画布：{footer[:24]}"
        )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" font-family="{FONT}">
<rect width="{W}" height="{H}" fill="{C_BG}"/>
<text x="24" y="36" font-size="19" font-weight="700" fill="{C_TEXT}">Sprint 1–2 燃尽图 — 承诺故事点剩余</text>
<text x="24" y="58" font-size="12.5" fill="{C_MUTED}">迭代 2026-12-05 ~ 2026-12-21（17 天）｜口径 = S 承诺故事点剩余（单位：点），分母 = Sprint 2 承诺 11 点</text>
<text x="24" y="78" font-size="12.5" fill="{C_MUTED}">故事点基线已可用（01_合同与需求/06_用户故事.docx v1.5 · 功能小计 44 点）；判定权归 Chief，只认仓库文件与实际运行结果</text>
{legend(24, 100)}
{c.frame()}
{c.today_marker()}
{c.ideal(total)}
{c.polyline(proj, C_PROJ, "2 4", 2)}
{c.polyline(actual, C_ACTUAL)}
{c.dots(actual, C_ACTUAL, [f"{v:g}" for _, v in pts])}
<rect x="24" y="{H - 52}" width="{W - 48}" height="32" rx="4" fill="#F4F5F7"/>
<text x="38" y="{H - 31}" font-size="12" fill="{C_TEXT}">{footer}</text>
</svg>"""


def render_series() -> str:
    keys = ["A", "B", "C", "D", "S"]
    cols, cw = 2, 490
    chart_h = 240          # 每个小图的绘图区高度（与原 ch - 90 一致）
    rows = (len(keys) + cols - 1) // cols
    # 行高按该行「注释条数最多的序列」动态计算，保证注释块永远落在本行内
    row_notes = [
        max(len(SERIES[k]["note"]) for k in keys[r * cols:(r + 1) * cols])
        for r in range(rows)
    ]
    row_h = [330 + 15 * n for n in row_notes]
    oy_list, acc = [], 110
    for h in row_h:
        oy_list.append(acc)
        acc += h
    W, H = cols * cw, acc
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" font-family="{FONT}">',
        f'<rect width="{W}" height="{H}" fill="{C_BG}"/>',
        f'<text x="24" y="36" font-size="19" font-weight="700" fill="{C_TEXT}">Sprint 1–2 燃尽图 — 五条序列分图（各自独立 Y 轴）</text>',
        f'<text x="24" y="58" font-size="12.5" fill="{C_MUTED}">五条序列单位不同（项 / 个 / 条 / 点），合并成一条线会制造虚假精度，故分图呈现</text>',
        legend(24, 84),
    ]
    for idx, k in enumerate(keys):
        s = SERIES[k]
        ox = (idx % cols) * cw
        oy = oy_list[idx // cols]
        c = Chart(ox, oy + 44, cw, chart_h, nice_max(s["total"]))
        pts = s["points"]
        actual = [(c.px((d - SPRINT_START).days), c.py(v)) for d, v in pts]
        proj = [(c.px(i), c.py(v)) for i, v in project(pts, c.n)]
        parts.append(
            f'<text x="{ox + 26:.1f}" y="{oy + 28:.1f}" font-size="14" font-weight="700" '
            f'fill="{C_TEXT}">{esc(s["name"])}（单位：{esc(s["unit"])}）</text>'
        )
        parts.append(c.frame())
        parts.append(c.today_marker())
        parts.append(c.ideal(s["total"]))
        parts.append(c.polyline(proj, C_PROJ, "2 4", 2))
        parts.append(c.polyline(actual, C_ACTUAL))
        parts.append(c.dots(actual, C_ACTUAL, [f"{v:g}" for _, v in pts]))
        for j, line in enumerate(s["note"]):
            if text_width(line, 11) > cw - 52:
                raise SystemExit(
                    f"[分序列图] {s['name']} 第 {j + 1} 条注释超宽 "
                    f"({text_width(line, 11):.0f}px > {cw - 52}px)，会压到相邻格：{line[:24]}"
                )
            parts.append(
                f'<text x="{ox + 26:.1f}" y="{c.bottom + 40 + j * 15:.1f}" font-size="11" '
                f'fill="{C_MUTED}">{esc(line)}</text>'
            )
    parts.append("</svg>")
    return "\n".join(parts)


# ---------------------------------------------------------------- 几何自检
def _num(attrs: str, name: str) -> float | None:
    m = re.search(rf'\b{name}="(-?[\d.]+)"', attrs)
    return float(m.group(1)) if m else None


def validate(svg: str, label: str) -> None:
    """所有图元坐标与文字估算宽度必须落在 viewBox 内。"""
    m = re.search(r'viewBox="0 0 ([\d.]+) ([\d.]+)"', svg)
    if not m:
        sys.exit(f"[{label}] 缺少 viewBox")
    W, H = float(m.group(1)), float(m.group(2))
    bad: list[str] = []

    for attrs in re.findall(r"<line\b([^>]*)>", svg):
        for nx, ny in (("x1", "y1"), ("x2", "y2")):
            x, y = _num(attrs, nx), _num(attrs, ny)
            if x is None or y is None:
                continue
            if not (0 <= x <= W and 0 <= y <= H):
                bad.append(f"line {nx},{ny}=({x},{y}) 越界")

    for attrs in re.findall(r"<circle\b([^>]*)>", svg):
        cx, cy = _num(attrs, "cx"), _num(attrs, "cy")
        if cx is not None and cy is not None and not (0 <= cx <= W and 0 <= cy <= H):
            bad.append(f"circle ({cx},{cy}) 越界")

    for attrs in re.findall(r"<polyline\b([^>]*)>", svg):
        pts = re.search(r'points="([^"]+)"', attrs)
        if pts:
            for pair in pts.group(1).split():
                px, py = (float(v) for v in pair.split(","))
                if not (0 <= px <= W and 0 <= py <= H):
                    bad.append(f"polyline 点 ({px},{py}) 越界")

    for attrs in re.findall(r"<rect\b([^>]*)>", svg):
        x, y = _num(attrs, "x"), _num(attrs, "y")
        w, h = _num(attrs, "width"), _num(attrs, "height")
        if x is not None and y is not None and w is not None and h is not None:
            if x < 0 or y < 0 or x + w > W + 0.5 or y + h > H + 0.5:
                bad.append(f"rect ({x},{y},{w}x{h}) 越界")

    for attrs, content in re.findall(r"<text\b([^>]*)>([^<]*)</text>", svg):
        x, y = _num(attrs, "x"), _num(attrs, "y")
        if x is None or y is None:
            continue
        size = _num(attrs, "font-size") or 11.0
        anchor = re.search(r'text-anchor="(\w+)"', attrs)
        anchor = anchor.group(1) if anchor else "start"
        width = sum(size * (1.0 if ord(ch) > 0x2E80 else 0.55) for ch in content)
        if anchor == "middle":
            x0, x1 = x - width / 2, x + width / 2
        elif anchor == "end":
            x0, x1 = x - width, x
        else:
            x0, x1 = x, x + width
        if x0 < -1 or x1 > W + 1 or y < 0 or y > H:
            bad.append(f"text 越界 x=[{x0:.0f},{x1:.0f}] y={y:.0f} «{content[:26]}»")

    if bad:
        print(f"[{label}] 几何自检失败：", file=sys.stderr)
        for b in dict.fromkeys(bad):
            print("  -", b, file=sys.stderr)
        sys.exit(1)
    print(f"[{label}] 几何自检通过（viewBox {W:.0f}x{H:.0f}）")


def main() -> None:
    main_svg = render_main()
    series_svg = render_series()
    validate(main_svg, "主图")
    validate(series_svg, "分序列图")
    (OUT_DIR / "05_燃尽图.svg").write_text(main_svg, encoding="utf-8")
    (OUT_DIR / "05_燃尽图_分序列.svg").write_text(series_svg, encoding="utf-8")
    print("wrote:", OUT_DIR / "05_燃尽图.svg")
    print("wrote:", OUT_DIR / "05_燃尽图_分序列.svg")


if __name__ == "__main__":
    main()
