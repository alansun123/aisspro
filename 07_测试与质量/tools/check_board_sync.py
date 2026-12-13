#!/usr/bin/env python3
"""台账漂移校验：看板（`00_项目管理/03_协同看板.md`）× QA 台账（`docs/defect-log.md`）× 仓库实际。

**为什么需要**：看板缺陷表与 QA 台账各写各的，修复落库后若不同步更新，
就会出现「看板写待处理、仓库早已修好」的静默脱节（B-001 的真正交付物）。
本脚本把「看板写的」与「仓库实际」逐条比对，任何差异都以**漂移**报出。

**只读脚本**：不写、不改、不删任何文件；只读仓库文件 + 调用 `git` 查询。

判定类别（每类可单独跑，便于逐条修）：

| # | id | 判定 |
|---|---|---|
| 1 | `closed-without-commit` | 标为「已关闭 / 已整改」，但其声明的修复提交在 `git log` 中查不到 |
| 2 | `pending-with-commit` | 标为「待处理 / 待验证 / 待裁决」，但其修复提交已在 `git log` 中存在 |
| 3 | `status-mismatch` | 看板行状态与 QA 台账行状态不一致（含台账缺该缺陷行 / 看板缺该缺陷行） |
| 4 | `closed-without-evidence` | 台账里写「已关闭」但没有对应依据（提交号 / 实测数据） |
| 5 | `missing-file` | 看板口径段落引用的文件在磁盘上不存在（反向：看板称缺失但文件实际存在） |
| 6 | `bad-id` | 缺陷表中出现不在 `D-001~D-0NN` 编号范围内的编号（格式非法 / 同表内重复 / 越界） |

用法::

    python3 tools/check_board_sync.py                 # 全量检查
    python3 tools/check_board_sync.py --check 3       # 只跑第 3 类
    python3 tools/check_board_sync.py --check status-mismatch
    python3 tools/check_board_sync.py --repo-root /path/to/repo

退出码：漂移数 N > 0 → 1；N = 0 → 0。
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Set, Tuple

# ---------------------------------------------------------------------------
# 常量
# ---------------------------------------------------------------------------

#: 看板默认路径（相对仓库根）
DEFAULT_BOARD = Path("00_项目管理/03_协同看板.md")
#: QA 台账默认路径（相对仓库根）
DEFAULT_QA_LOG = Path("07_测试与质量/docs/defect-log.md")
#: 合法缺陷编号格式
DEFECT_ID_RE = re.compile(r"^D-(\d{3})$")
#: 疑似提交号的 token（7 位十六进制；短 SHA 习惯长度）
COMMIT_TOKEN_RE = re.compile(r"(?<![0-9a-zA-Z])([0-9a-f]{7})(?![0-9a-zA-Z])")
#: 依据关键词（实测证据）
EVIDENCE_KEYWORDS = (
    "实测",
    "passed",
    "failing",
    "xpail",
    "http",
    "code=",
    "4 passed",
    "5/5",
    "17/17",
    "0 处",
    "行 0",
    "断言",
    "复跑",
    "回归",
)

#: 判定类别元信息（顺序即输出顺序）
CHECKS: List[Tuple[str, str]] = [
    ("1", "closed-without-commit"),
    ("2", "pending-with-commit"),
    ("3", "status-mismatch"),
    ("4", "closed-without-evidence"),
    ("5", "missing-file"),
    ("6", "bad-id"),
]
CHECK_ALIASES: Dict[str, str] = {}
for _num, _cid in CHECKS:
    CHECK_ALIASES[_num] = _cid
    CHECK_ALIASES[_cid] = _cid

#: 判定 id → 判定编号（供 --check 单项模式使用）
CHECK_NUMBER_BY_ID: Dict[str, str] = {cid: num for num, cid in CHECKS}

# 状态归一化：closed / partial / open
STATUS_CLOSED = "closed"
STATUS_PARTIAL = "partial"
STATUS_OPEN = "open"


# ---------------------------------------------------------------------------
# 数据结构
# ---------------------------------------------------------------------------


@dataclass
class TableBlock:
    """一段连续的 Markdown 表格。"""

    start_line: int
    header: List[str]
    rows: List[Tuple[int, List[str]]]


@dataclass
class DefectRow:
    """缺陷表中的一行。"""

    defect_id: str
    """缺陷编号，如 ``D-008``。"""

    location: str
    """位置描述，如 ``看板 L220`` / ``QA 台账 L39``。"""

    raw_status: str
    """原始状态单元格文本。"""

    status: str
    """归一化状态：closed / partial / open。"""

    commits: List[str] = field(default_factory=list)
    """该行声明的疑似提交号。"""

    evidence: str = ""
    """该行声明的依据文本。"""

    raw_row: str = ""
    """原始整行文本。"""


@dataclass
class Drift:
    """一条漂移记录。"""

    check_id: str
    defect_id: str
    location: str
    claimed: str
    actual: str
    evidence: str


@dataclass
class Notice:
    """一条提示（不计入漂移数）。"""

    check_id: str
    defect_id: str
    location: str
    message: str


# ---------------------------------------------------------------------------
# 工具
# ---------------------------------------------------------------------------


def normalize_status(text: str) -> str:
    """把状态单元格文本归一化为 closed / partial / open。

    归一化规则（按优先级）：
    1. 出现「部分关闭」→ partial；
    2. 出现「已关闭」「已闭环」「✅」→ closed；
    3. 出现「已修复」且不含「未生效 / 未关闭」→ closed；
    4. 其余（待处理 / 待验证 / 待裁决 / 🔴 / ⏸ …）→ open。
    """
    if not text:
        return STATUS_OPEN
    if "部分关闭" in text:
        return STATUS_PARTIAL
    if "已关闭" in text or "已闭环" in text or "✅" in text:
        return STATUS_CLOSED
    if "已修复" in text and "未生效" not in text and "未关闭" not in text:
        return STATUS_CLOSED
    return STATUS_OPEN


def extract_commits(text: str) -> List[str]:
    """抽取文本中疑似短 SHA 的 token（保持出现顺序、去重）。"""
    seen: List[str] = []
    for token in COMMIT_TOKEN_RE.findall(text or ""):
        if token not in seen:
            seen.append(token)
    return seen


def has_evidence(text: str) -> bool:
    """判断依据文本里是否含实测证据或提交号。"""
    if not text:
        return False
    if extract_commits(text):
        return True
    lowered = text.lower()
    return any(keyword.lower() in lowered for keyword in EVIDENCE_KEYWORDS)


def split_row(line: str) -> List[str]:
    """拆 Markdown 表格行（去掉首尾空单元）。"""
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


def is_separator(cells: Sequence[str]) -> bool:
    """判断是否为表格分隔行（``|---|---|``）。"""
    return bool(cells) and all(set(cell) <= set("-: ") for cell in cells if cell)


def strip_markup(text: str) -> str:
    """去掉 Markdown 强调符号，便于展示。"""
    return text.replace("**", "").replace("`", "")


def iter_table_blocks(lines: Sequence[str]) -> List[TableBlock]:
    """把 Markdown 拆成连续的表格块。"""
    blocks: List[TableBlock] = []
    current: Optional[TableBlock] = None
    for number, line in enumerate(lines, start=1):
        stripped = line.strip()
        if stripped.startswith("|"):
            cells = split_row(stripped)
            if is_separator(cells):
                continue
            if current is None:
                current = TableBlock(start_line=number, header=cells, rows=[])
            else:
                current.rows.append((number, cells))
        else:
            if current is not None:
                blocks.append(current)
                current = None
    if current is not None:
        blocks.append(current)
    return blocks


def defect_id_of(cells: Sequence[str]) -> Optional[str]:
    """取首列的缺陷编号（允许 ``**D-008**`` 写法）。"""
    if not cells:
        return None
    candidate = cells[0].replace("**", "").strip()
    return candidate if DEFECT_ID_RE.match(candidate) else None


def rows_from_block(
    block: TableBlock,
    source: str,
    status_index: int,
    evidence_index: Optional[int] = None,
) -> List[DefectRow]:
    """把一个表格块里的缺陷行解析为 :class:`DefectRow`。"""
    rows: List[DefectRow] = []
    for number, cells in block.rows:
        defect_id = defect_id_of(cells)
        if not defect_id:
            continue
        status_cell = cells[status_index] if status_index < len(cells) else cells[-1]
        evidence_parts = []
        if evidence_index is not None and evidence_index < len(cells):
            evidence_parts.append(cells[evidence_index])
        evidence_parts.append(" ".join(cells))
        rows.append(
            DefectRow(
                defect_id=defect_id,
                location=f"{source} L{number}",
                raw_status=status_cell,
                status=normalize_status(status_cell),
                commits=extract_commits(" ".join(cells)),
                evidence=" || ".join(evidence_parts),
                raw_row=" | ".join(cells),
            )
        )
    return rows


# ---------------------------------------------------------------------------
# 解析：看板
# ---------------------------------------------------------------------------


def parse_board_defect_rows(lines: Sequence[str]) -> List[DefectRow]:
    """解析看板「三·一」缺陷表（表头含「缺陷」与「状态」的那一张）。

    说明：看板里另有一张「缺陷 / 变化 / 依据」的**决策日志**表，
    其表头不含「状态」，因此不会被误当作缺陷表。
    """
    for block in iter_table_blocks(lines):
        header = [cell.replace("**", "").strip() for cell in block.header]
        if "缺陷" in header and "状态" in header:
            status_index = header.index("状态")
            return rows_from_block(block, "看板", status_index)
    return []


def parse_board_decision_log(lines: Sequence[str]) -> Dict[str, str]:
    """解析看板决策日志表（表头「缺陷 / 变化 / 依据」）。

    Returns:
        缺陷编号 → 该行的「变化 + 依据」文本（其中常含修复提交号）。
    """
    mapping: Dict[str, str] = {}
    for block in iter_table_blocks(lines):
        header = [cell.replace("**", "").strip() for cell in block.header]
        if header[:2] != ["缺陷", "变化"]:
            continue
        for _, cells in block.rows:
            ids = [
                part.strip().replace("**", "")
                for part in cells[0].split("/")
                if DEFECT_ID_RE.match(part.strip().replace("**", ""))
            ]
            if not ids:
                continue
            rest = " ".join(cells[1:])
            if not extract_commits(rest):
                continue
            for defect_id in ids:
                mapping.setdefault(defect_id, rest)
    return mapping


def parse_burndown_file_refs(lines: Sequence[str]) -> List[Tuple[int, str, str]]:
    """从看板「燃尽图 / 故事点基线」相关段落里抓取引用的文件名与其「缺失」表述。"""
    refs: List[Tuple[int, str, str]] = []
    pattern = re.compile(r"[\w一-鿿\-]*[\w一-鿿\-]+\.(?:docx|xlsx|pdf|md)")
    for number, line in enumerate(lines, start=1):
        if "燃尽" not in line and "故事点" not in line and "Backlog" not in line:
            continue
        for name in pattern.findall(line):
            refs.append((number, name, line.strip()))
    return refs


# ---------------------------------------------------------------------------
# 解析：QA 台账
# ---------------------------------------------------------------------------


def parse_qa_rows(lines: Sequence[str]) -> List[DefectRow]:
    """解析 QA 台账的两张表并合并。

    - 「缺陷状态总表」列序：缺陷 | 本轮变更 | 当前状态 | 依据 → 状态列 idx 2、依据列 idx 3；
    - 「缺陷汇总」列序：编号 | 标题 | 严重程度 | 阻断验收 | 责任人 | 状态 → 状态列在末列。

    状态以「缺陷汇总」表为准（那是结论表），依据取两表文本的合并。
    """
    total_rows: Dict[str, DefectRow] = {}
    summary_rows: Dict[str, DefectRow] = {}
    for block in iter_table_blocks(lines):
        header = [cell.replace("**", "").strip() for cell in block.header]
        if header[:1] == ["缺陷"] and "当前状态" in header:
            for row in rows_from_block(block, "QA 台账", header.index("当前状态"), header.index("依据")):
                total_rows[row.defect_id] = row
        elif header[:1] == ["编号"] and "状态" in header:
            for row in rows_from_block(block, "QA 台账", header.index("状态")):
                summary_rows[row.defect_id] = row

    merged: List[DefectRow] = []
    for defect_id in sorted(set(total_rows) | set(summary_rows)):
        total = total_rows.get(defect_id)
        summary = summary_rows.get(defect_id)
        base = summary or total
        assert base is not None
        evidence_parts = []
        commits: List[str] = []
        for row in (total, summary):
            if row is None:
                continue
            evidence_parts.append(f"{row.location}：{row.evidence}")
            for sha in row.commits:
                if sha not in commits:
                    commits.append(sha)
        base.evidence = " || ".join(evidence_parts)
        base.commits = commits
        merged.append(base)
    return merged


# ---------------------------------------------------------------------------
# Git 查询
# ---------------------------------------------------------------------------


class Git:
    """极简 git 查询封装（只读）。"""

    def __init__(self, repo_root: Path) -> None:
        self.repo_root = repo_root
        self._commits: Optional[Set[str]] = None
        self._files: Optional[Set[str]] = None

    def _run(self, *args: str) -> str:
        result = subprocess.run(
            ["git", *args],
            cwd=str(self.repo_root),
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )
        return result.stdout if result.returncode == 0 else ""

    @property
    def commits(self) -> Set[str]:
        """所有 ref 可达的 SHA 集合（含 7 位短 SHA）。"""
        if self._commits is None:
            raw = self._run("log", "--all", "--format=%H")
            full = {line.strip() for line in raw.splitlines() if line.strip()}
            shorts = {sha[:7] for sha in full}
            self._commits = full | shorts
        return self._commits

    @property
    def files(self) -> Set[str]:
        """受 git 跟踪的文件路径集合。"""
        if self._files is None:
            raw = self._run("ls-files")
            self._files = {line.strip() for line in raw.splitlines() if line.strip()}
        return self._files

    def has_commit(self, sha: str) -> bool:
        """该 SHA 是否存在于仓库历史（任意 ref）。"""
        return sha in self.commits

    def has_file(self, relative: str) -> bool:
        """该文件是否被 git 跟踪。"""
        return relative in self.files


# ---------------------------------------------------------------------------
# 判定
# ---------------------------------------------------------------------------


def check_closed_without_commit(
    board_rows: Sequence[DefectRow],
    qa_rows: Sequence[DefectRow],
    git: Git,
) -> Tuple[List[Drift], List[Notice]]:
    """1. 已关闭 / 已整改，但其声明的修复提交在 git log 中查不到。"""
    drifts: List[Drift] = []
    notices: List[Notice] = []
    for row in list(board_rows) + list(qa_rows):
        if row.status != STATUS_CLOSED or not row.commits:
            continue
        missing = [sha for sha in row.commits if not git.has_commit(sha)]
        existing = [sha for sha in row.commits if git.has_commit(sha)]
        if missing and not existing:
            drifts.append(
                Drift(
                    check_id="1",
                    defect_id=row.defect_id,
                    location=row.location,
                    claimed=strip_markup(row.raw_status)[:80],
                    actual="声明的修复提交在 git log 中查不到",
                    evidence=f"缺失提交号：{', '.join(missing)}（git log --all 未命中）",
                )
            )
        elif missing:
            notices.append(
                Notice(
                    check_id="1",
                    defect_id=row.defect_id,
                    location=row.location,
                    message=(
                        f"部分提交号在 git log 中查不到（不计入漂移）：{', '.join(missing)}；"
                        f"已命中：{', '.join(existing)}"
                    ),
                )
            )
    return drifts, notices


def check_pending_with_commit(
    board_rows: Sequence[DefectRow],
    qa_rows: Sequence[DefectRow],
    git: Git,
) -> List[Drift]:
    """2. 标为待处理 / 待验证 / 待裁决，但其修复提交已在 git log 中存在。"""
    drifts: List[Drift] = []
    for row in list(board_rows) + list(qa_rows):
        if row.status != STATUS_OPEN:
            continue
        existing = [sha for sha in row.commits if git.has_commit(sha)]
        if not existing:
            continue
        drifts.append(
            Drift(
                check_id="2",
                defect_id=row.defect_id,
                location=row.location,
                claimed=strip_markup(row.raw_status)[:80],
                actual=f"修复提交已入库：{', '.join(existing)}",
                evidence="git log --all 命中该提交号 → 状态应更新为已关闭 / 已整改",
            )
        )
    return drifts


def check_status_mismatch(
    board_rows: Sequence[DefectRow],
    qa_rows: Sequence[DefectRow],
) -> List[Drift]:
    """3. 看板行状态与 QA 台账行状态不一致（含任一侧缺行）。"""
    drifts: List[Drift] = []
    board_map = {row.defect_id: row for row in board_rows}
    qa_map = {row.defect_id: row for row in qa_rows}
    for defect_id, board_row in board_map.items():
        qa_row = qa_map.get(defect_id)
        if qa_row is None:
            drifts.append(
                Drift(
                    check_id="3",
                    defect_id=defect_id,
                    location=board_row.location,
                    claimed=strip_markup(board_row.raw_status)[:80],
                    actual="QA 台账缺该缺陷行",
                    evidence="看板有该行，QA 台账无对应行 → 状态无从比对",
                )
            )
            continue
        if board_row.status != qa_row.status:
            drifts.append(
                Drift(
                    check_id="3",
                    defect_id=defect_id,
                    location=f"{board_row.location} ↔ {qa_row.location}",
                    claimed=f"看板：{strip_markup(board_row.raw_status)[:60]}",
                    actual=f"QA 台账：{strip_markup(qa_row.raw_status)[:60]}",
                    evidence=(
                        f"归一化状态 看板={board_row.status} / 台账={qa_row.status}"
                        + ("（看板状态单元格无显式状态词，归一化为 open）" if board_row.status == STATUS_OPEN else "")
                    ),
                )
            )
    for defect_id, qa_row in qa_map.items():
        if defect_id not in board_map:
            drifts.append(
                Drift(
                    check_id="3",
                    defect_id=defect_id,
                    location=qa_row.location,
                    claimed=strip_markup(qa_row.raw_status)[:80],
                    actual="看板缺陷表缺该缺陷行",
                    evidence="QA 台账有该行，看板无对应行 → 状态无从比对",
                )
            )
    return drifts


def check_closed_without_evidence(qa_rows: Sequence[DefectRow]) -> List[Drift]:
    """4. QA 台账里写「已关闭」但没有对应依据（提交号 / 实测数据）。"""
    drifts: List[Drift] = []
    for row in qa_rows:
        if row.status != STATUS_CLOSED:
            continue
        if has_evidence(row.evidence):
            continue
        drifts.append(
            Drift(
                check_id="4",
                defect_id=row.defect_id,
                location=row.location,
                claimed=strip_markup(row.raw_status)[:80],
                actual="标为已关闭但行内无提交号 / 无实测数据",
                evidence="依据列与整行均未命中提交号或实测关键词",
            )
        )
    return drifts


def check_missing_file(
    board_lines: Sequence[str],
    repo_root: Path,
    git: Git,
) -> List[Drift]:
    """5. 看板口径段落引用的文件在磁盘上不存在（反向：看板称缺失但文件实际存在）。"""
    drifts: List[Drift] = []
    seen: Set[Tuple[str, int]] = set()
    for number, name, context in parse_burndown_file_refs(board_lines):
        if (name, number) in seen:
            continue
        seen.add((name, number))
        candidates = [repo_root / "01_合同与需求" / name, repo_root / name]
        existing = [path for path in candidates if path.exists()]
        claims_missing = ("缺失" in context) or ("不可得" in context)
        if not existing:
            drifts.append(
                Drift(
                    check_id="5",
                    defect_id="—",
                    location=f"看板 L{number}",
                    claimed=f"引用文件 {name}",
                    actual="该文件在磁盘上不存在",
                    evidence="；".join(str(path) for path in candidates),
                )
            )
        elif claims_missing:
            relative = str(existing[0].relative_to(repo_root))
            drifts.append(
                Drift(
                    check_id="5",
                    defect_id="—",
                    location=f"看板 L{number}",
                    claimed=f"看板称 {name} 缺失 / 不可得",
                    actual="该文件在磁盘上实际存在",
                    evidence=(
                        f"{existing[0]}（大小 {existing[0].stat().st_size} 字节，"
                        f"git 跟踪={'是' if git.has_file(relative) else '否'}）"
                    ),
                )
            )
    return drifts


def check_bad_id(
    board_rows: Sequence[DefectRow],
    qa_rows: Sequence[DefectRow],
    board_lines: Sequence[str],
    qa_lines: Sequence[str],
) -> List[Drift]:
    """6. 缺陷编号格式非法 / 同表内重复 / 越界。"""
    drifts: List[Drift] = []
    ids: List[int] = []
    for row in list(board_rows) + list(qa_rows):
        match = DEFECT_ID_RE.match(row.defect_id)
        if not match:
            drifts.append(
                Drift(
                    check_id="6",
                    defect_id=row.defect_id,
                    location=row.location,
                    claimed=row.defect_id,
                    actual="编号格式非法",
                    evidence="合法格式为 D-001 ~ D-0NN（三位数字）",
                )
            )
            continue
        ids.append(int(match.group(1)))

    for source, lines in (("看板", board_lines), ("QA 台账", qa_lines)):
        for block in iter_table_blocks(lines):
            counter: Dict[str, int] = {}
            for _, cells in block.rows:
                candidate = cells[0].replace("**", "").strip()
                if not candidate.upper().startswith("D-"):
                    continue
                counter[candidate] = counter.get(candidate, 0) + 1
            for defect_id, times in counter.items():
                if times > 1:
                    drifts.append(
                        Drift(
                            check_id="6",
                            defect_id=defect_id,
                            location=f"{source} L{block.start_line} 表内",
                            claimed=defect_id,
                            actual=f"同一张表内出现 {times} 次",
                            evidence="编号应唯一，重复即口径失真",
                        )
                    )

    if ids:
        max_id = max(ids)
        for row in list(board_rows) + list(qa_rows):
            match = DEFECT_ID_RE.match(row.defect_id)
            if not match:
                continue
            number = int(match.group(1))
            if number < 1 or number > max_id:
                drifts.append(
                    Drift(
                        check_id="6",
                        defect_id=row.defect_id,
                        location=row.location,
                        claimed=row.defect_id,
                        actual=f"编号越界（有效范围 D-001 ~ D-{max_id:03d}）",
                        evidence="超出范围的编号需先在看板登记",
                    )
                )
    return drifts


# ---------------------------------------------------------------------------
# 输出
# ---------------------------------------------------------------------------


def render(drifts: Sequence[Drift], notices: Sequence[Notice], only_check: Optional[str]) -> str:
    """渲染检查结果文本。"""
    out: List[str] = []
    if only_check:
        out.append(f"# 只检查第 {only_check} 类：{CHECK_ALIASES.get(only_check, only_check)}")
    else:
        out.append("# 台账漂移检查（看板 × QA 台账 × 仓库实际）")
    out.append("")
    if not drifts:
        out.append("（无漂移）")
    for index, drift in enumerate(drifts, start=1):
        out.append(
            f"[{index}] 判定 {drift.check_id} · {CHECK_ALIASES.get(drift.check_id, drift.check_id)}"
            f" ｜ 缺陷 {drift.defect_id} ｜ 位置 {drift.location}"
        )
        out.append(f"    看板/台账写的：{drift.claimed}")
        out.append(f"    实际：{drift.actual}")
        out.append(f"    证据：{drift.evidence}")
    if notices:
        out.append("")
        out.append(f"—— 提示（不计入漂移数）：{len(notices)} 条 ——")
        for notice in notices:
            out.append(
                f"    · 判定 {notice.check_id} · {notice.defect_id} ｜ {notice.location} ｜ {notice.message}"
            )
    out.append("")
    out.append(f"漂移 {len(drifts)} 处")
    return "\n".join(out)


# ---------------------------------------------------------------------------
# 入口
# ---------------------------------------------------------------------------


def main(argv: Optional[Sequence[str]] = None) -> int:
    """脚本入口。"""
    parser = argparse.ArgumentParser(
        description="校验看板 / QA 台账 / 仓库实际三者之间的缺陷口径漂移（只读）"
    )
    parser.add_argument("--repo-root", default=None, help="仓库根目录（默认按脚本位置推断）")
    parser.add_argument("--board", default=None, help="看板文件路径（相对仓库根）")
    parser.add_argument("--qa-log", default=None, help="QA 台账路径（相对仓库根）")
    parser.add_argument(
        "--check",
        default=None,
        help="只跑某一类判定（1~6 或判定 id，如 status-mismatch）；默认全跑",
    )
    args = parser.parse_args(argv)

    script_dir = Path(__file__).resolve().parent
    qa_dir = script_dir.parent
    repo_root = Path(args.repo_root).resolve() if args.repo_root else qa_dir.parent
    board_path = repo_root / (args.board or DEFAULT_BOARD)
    qa_log_path = repo_root / (args.qa_log or DEFAULT_QA_LOG)

    only_check: Optional[str] = None
    only_check_number: Optional[str] = None
    if args.check:
        only_check = CHECK_ALIASES.get(args.check.strip())
        if only_check is None:
            print(
                f"未知判定类别：{args.check}（可选：{', '.join(sorted(CHECK_ALIASES))}）",
                file=sys.stderr,
            )
            return 2
        only_check_number = CHECK_NUMBER_BY_ID[only_check]

    if not board_path.exists():
        print(f"看板文件不存在：{board_path}", file=sys.stderr)
        return 2
    if not qa_log_path.exists():
        print(f"QA 台账不存在：{qa_log_path}", file=sys.stderr)
        return 2

    board_lines = board_path.read_text(encoding="utf-8").splitlines()
    qa_lines = qa_log_path.read_text(encoding="utf-8").splitlines()

    board_rows = parse_board_defect_rows(board_lines)
    qa_rows = parse_qa_rows(qa_lines)
    decision_log = parse_board_decision_log(board_lines)
    git = Git(repo_root)

    # 看板决策日志里声明的提交号，也算「该缺陷声明的修复提交」
    for row in board_rows:
        extra = decision_log.get(row.defect_id)
        if extra:
            for sha in extract_commits(extra):
                if sha not in row.commits:
                    row.commits.append(sha)

    all_drifts: List[Drift] = []
    all_notices: List[Notice] = []

    def want(check_id: str) -> bool:
        return only_check_number is None or only_check_number == check_id

    if want("1"):
        drifts, notices = check_closed_without_commit(board_rows, qa_rows, git)
        all_drifts.extend(drifts)
        all_notices.extend(notices)
    if want("2"):
        all_drifts.extend(check_pending_with_commit(board_rows, qa_rows, git))
    if want("3"):
        all_drifts.extend(check_status_mismatch(board_rows, qa_rows))
    if want("4"):
        all_drifts.extend(check_closed_without_evidence(qa_rows))
    if want("5"):
        all_drifts.extend(check_missing_file(board_lines, repo_root, git))
    if want("6"):
        all_drifts.extend(check_bad_id(board_rows, qa_rows, board_lines, qa_lines))

    print(render(all_drifts, all_notices, only_check))
    return 1 if all_drifts else 0


if __name__ == "__main__":
    sys.exit(main())
