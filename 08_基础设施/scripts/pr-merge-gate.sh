#!/usr/bin/env bash
# =============================================================================
# AISSPRO PR 合并硬门禁（read-only，只判定不合并）
#
# 用法：
#   08_基础设施/scripts/pr-merge-gate.sh <PR编号>     # 判定真实 PR
#   08_基础设施/scripts/pr-merge-gate.sh --selftest   # 构造 fail/pending/missing 演练
#
# 判定规则（Chief 2026-12-07 P0-①）：
#   1. 五个必过检查必须全部存在：Lint / Unit Test / Integration Test /
#      Build Images / Image Audit；
#   2. 同名检查可能来自多个 run（pull_request 与 push 各自产生一条），
#      因此要求每一条同名检查的 bucket 都必须是 pass；
#   3. 任何 fail / pending / cancel / skipping / missing 一律判定为不可合并；
#   4. 本脚本不执行合并，也不接受任何绕过参数。
#
# 为什么必须「每一条都 pass」而不是「存在一条 pass」：
#   PR#6 合并时，pull_request run 的五项全绿，但同一 head 上 develop-push run 的
#   Image Audit 仍在 pending（合并后被 cancel）。按名称匹配的必过检查被「另一条
#   同名绿灯」满足，pending 未被拦截 —— 这正是本次门禁漏洞。
#
# 实现注意（踩过的坑）：
#   - 判定程序用 `python3 -c "$PY_SRC"` 而不是 `python3 - <<'PY'`：后者会把 stdin
#     占用为脚本来源，导致管道传入的检查 JSON 读不到。
#   - 变量展开一律写 `${var}`：bash 会把紧跟的全角标点（如「，」「）」）并入变量名，
#     在 `set -u` 下报 unbound variable。
# =============================================================================
set -euo pipefail

REQUIRED=("Lint" "Unit Test" "Integration Test" "Build Images" "Image Audit")

PY_SRC='
import json, sys

required = sys.argv[1:]
raw = sys.stdin.read()
try:
    checks = json.loads(raw)
except Exception as exc:
    print("BLOCK: 检查状态不是合法 JSON（%s）" % exc)
    sys.exit(1)

if not isinstance(checks, list):
    print("BLOCK: 检查状态结构异常（期望数组）")
    sys.exit(1)

by_name = {}
for c in checks:
    by_name.setdefault(c.get("name"), []).append(c)

problems = []
for name in required:
    entries = by_name.get(name)
    if not entries:
        problems.append("缺失：必过检查「%s」没有任何记录" % name)
        continue
    for c in entries:
        if (c.get("bucket") or "").lower() != "pass":
            problems.append(
                "未通过：「%s」state=%s bucket=%s event=%s link=%s"
                % (name, c.get("state"), c.get("bucket"), c.get("event"), c.get("link"))
            )

total = len(checks)
if problems:
    print("BLOCK: 共 %d 条检查，其中 %d 项不满足合并条件" % (total, len(problems)))
    for p in problems:
        print("  - %s" % p)
    print("禁止合并。不得使用 --admin 绕过未通过或未完成的状态检查。")
    sys.exit(1)

print("PASS: %d 项必过检查全部存在，且全部 %d 条同名检查均为 pass" % (len(required), total))
sys.exit(0)
'

# ---- 判定核心：读 JSON（stdin），退出码 0=可合并 / 1=禁止合并 ----
judge() {
  python3 -c "${PY_SRC}" "${REQUIRED[@]}"
}

# ---- 自检演练：构造 全绿 / fail / pending / missing 四种输入 ----
selftest() {
  local rc=0

  run_case() {
    local label="$1"
    local want="$2"
    local json="$3"
    local out=""
    local verdict=0
    out=$(printf '%s' "${json}" | judge 2>&1) && verdict=0 || verdict=$?
    if [ "${want}" = "PASS" ] && [ "${verdict}" -eq 0 ]; then
      echo "  [OK] ${label} → 判定 PASS（可合并）"
    elif [ "${want}" = "BLOCK" ] && [ "${verdict}" -ne 0 ]; then
      echo "  [OK] ${label} → 判定 BLOCK（禁止合并）"
      printf '%s\n' "${out}" | sed 's/^/        /'
    else
      echo "  [FAIL] ${label} → 期望 ${want}，实际退出码 ${verdict}"
      printf '%s\n' "${out}" | sed 's/^/        /'
      rc=1
    fi
  }

  local all_green fail_case pending_case missing_case
  all_green='[{"name":"Lint","state":"SUCCESS","bucket":"pass","event":"pull_request"},{"name":"Unit Test","state":"SUCCESS","bucket":"pass","event":"pull_request"},{"name":"Integration Test","state":"SUCCESS","bucket":"pass","event":"pull_request"},{"name":"Build Images","state":"SUCCESS","bucket":"pass","event":"pull_request"},{"name":"Image Audit","state":"SUCCESS","bucket":"pass","event":"pull_request"}]'

  fail_case='[{"name":"Lint","state":"SUCCESS","bucket":"pass","event":"pull_request"},{"name":"Unit Test","state":"SUCCESS","bucket":"pass","event":"pull_request"},{"name":"Integration Test","state":"FAILURE","bucket":"fail","event":"pull_request"},{"name":"Build Images","state":"SUCCESS","bucket":"pass","event":"pull_request"},{"name":"Image Audit","state":"SUCCESS","bucket":"pass","event":"pull_request"}]'

  pending_case='[{"name":"Lint","state":"SUCCESS","bucket":"pass","event":"pull_request"},{"name":"Unit Test","state":"SUCCESS","bucket":"pass","event":"pull_request"},{"name":"Integration Test","state":"SUCCESS","bucket":"pass","event":"pull_request"},{"name":"Build Images","state":"SUCCESS","bucket":"pass","event":"pull_request"},{"name":"Image Audit","state":"SUCCESS","bucket":"pass","event":"pull_request"},{"name":"Image Audit","state":"IN_PROGRESS","bucket":"pending","event":"push"}]'

  missing_case='[{"name":"Lint","state":"SUCCESS","bucket":"pass","event":"pull_request"},{"name":"Unit Test","state":"SUCCESS","bucket":"pass","event":"pull_request"},{"name":"Integration Test","state":"SUCCESS","bucket":"pass","event":"pull_request"},{"name":"Build Images","state":"SUCCESS","bucket":"pass","event":"pull_request"}]'

  echo "合并门禁自检演练："
  run_case "五项全绿"                "PASS"  "${all_green}"
  run_case "Integration Test = fail" "BLOCK" "${fail_case}"
  run_case "存在 pending 的同名检查" "BLOCK" "${pending_case}"
  run_case "Image Audit 缺失"        "BLOCK" "${missing_case}"

  if [ "${rc}" -eq 0 ]; then
    echo "自检通过：fail / pending / missing 均被拦截，全绿才放行。"
  else
    echo "自检失败：门禁判定不符合预期。"
  fi
  return "${rc}"
}

if [ "${1:-}" = "--selftest" ]; then
  selftest
  exit $?
fi

PR="${1:?用法: pr-merge-gate.sh <PR编号> | --selftest}"

# gh pr checks 在存在未通过检查时会返回非 0，这里必须容忍并自行判定
JSON=$(gh pr checks "${PR}" --json name,state,bucket,link,event 2>/dev/null || true)

if [ -z "${JSON}" ]; then
  echo "BLOCK: 无法读取 PR #${PR} 的检查状态（gh pr checks 无输出）"
  echo "禁止合并：无法证明五项必过检查全部通过。"
  exit 1
fi

echo "PR #${PR} 合并门禁判定（必过：${REQUIRED[*]}）"
printf '%s' "${JSON}" | judge
