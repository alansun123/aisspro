#!/usr/bin/env bash
# =============================================================================
# AISSPRO 分支保护上下文可达性诊断（read-only，只判定不修改）
#
# 用法：
#   08_基础设施/scripts/check-required-contexts.sh <PR编号>
#
# 判定规则：
#   1. 读 main 的 required_status_checks.contexts（平台侧必过检查清单）；
#   2. 读该 PR 的 head SHA 上**实际存在**的 check-run；
#   3. 逐个 context 判定：
#      - 「缺失」  = 该 context 在 head SHA 上没有任何 check-run
#                   → 平台会永久 BLOCK，且 --admin 也绕不过（enforce_admins=true）；
#      - 「未通过」= 有记录但存在非 success 的状态；
#      - 「通过」  = 全部 success。
#   4. 存在「缺失」或「未通过」→ 退出码 1。
#
# 为什么需要这个脚本（2026-12-21 Chief 事故复盘）：
#   `Merge Gate` 曾用 `workflow_run` 事件触发，而该事件的 GITHUB_SHA 恒等于
#   **默认分支 main 的 HEAD** —— 其 check-run 因此挂在 main 的 SHA 上，
#   **不会挂到 PR 的 head SHA**。而 required_status_checks 按 context 名在
#   PR head 上查找同名 check，于是这一项**永远匹配不到**，PR 被永久卡在
#   mergeStateStatus=BLOCKED。该缺陷静默存在，直到第一次真正要合并才暴露。
#
#   本脚本把「这类问题」从「合并时才发现」提前到「合并前就能自检」。
#   注意它与 08_基础设施/scripts/pr-merge-gate.sh 的分工：
#     - pr-merge-gate.sh      判定「五项 CI 必过检查是否全 pass」（内容判定）
#     - 本脚本               判定「required 清单里的每一项是否真的会出现在 PR head 上」
#                            （可达性判定）
# =============================================================================
set -uo pipefail

REPO="${REPO:-alansun123/aisspro}"
PR="${1:?用法: check-required-contexts.sh <PR编号>}"

HEAD_SHA=$(gh pr view "${PR}" --repo "${REPO}" --json headRefOid --jq .headRefOid 2>/dev/null)
if [ -z "${HEAD_SHA}" ]; then
  echo "BLOCK: 无法读取 PR #${PR} 的 head SHA"
  exit 1
fi

CONTEXTS=$(gh api "repos/${REPO}/branches/main/protection" --jq '.required_status_checks.contexts[]' 2>/dev/null)
if [ -z "${CONTEXTS}" ]; then
  echo "BLOCK: 无法读取 main 的 required_status_checks.contexts"
  exit 1
fi

echo "PR #${PR} head = ${HEAD_SHA}"
echo "main 必过检查清单："
printf '%s\n' "${CONTEXTS}" | sed 's/^/  - /'
echo

CHECKS=$(gh api "repos/${REPO}/commits/${HEAD_SHA}/check-runs" --jq '.check_runs[] | "\(.name)|\(.status)|\(.conclusion)"' 2>/dev/null)

# 判定该 head 上是否还有活跃的 workflow run —— 用于区分
# 「这个 context 还没跑出来」与「这个 context 永远挂不到 PR head 上」。
ACTIVE_RUNS=$(gh api "repos/${REPO}/actions/runs" --jq ".workflow_runs[] | select(.head_sha == \"${HEAD_SHA}\") | .status" 2>/dev/null | grep -cE "in_progress|queued" || true)

rc=0
pending=0
while IFS= read -r ctx; do
  [ -z "${ctx}" ] && continue
  matched=$(printf '%s\n' "${CHECKS}" | awk -F'|' -v c="${ctx}" '$1 == c {print $0}')
  if [ -z "${matched}" ]; then
    if [ "${ACTIVE_RUNS}" -gt 0 ]; then
      echo "  [待产出] ${ctx} —— head SHA 上暂无该 check-run，但该 SHA 仍有 ${ACTIVE_RUNS} 个 workflow run 在进行中（CI 未跑完）"
      pending=1
    else
      echo "  [缺失]   ${ctx} —— head SHA 上没有任何 check-run，且该 SHA 无在跑的 workflow run；平台会永久 BLOCK"
      rc=1
    fi
    continue
  fi
  bad=$(printf '%s\n' "${matched}" | awk -F'|' '$2 != "completed" || $3 != "success"')
  if [ -n "${bad}" ]; then
    echo "  [未通过] ${ctx} ——"
    printf '%s\n' "${bad}" | sed 's/^/             /'
    rc=1
  else
    n=$(printf '%s\n' "${matched}" | wc -l | tr -d ' ')
    echo "  [通过]   ${ctx} —— ${n} 条同名检查全部 success"
  fi
done <<< "${CONTEXTS}"

echo
if [ "${rc}" -ne 0 ]; then
  echo "判定：BLOCK —— required 上下文未全部可达且通过，禁止合并。"
  echo "提示：若某 context 恒为「缺失」，多半是该检查的 check-run 没有挂在 PR head SHA 上"
  echo "      （典型成因：用 workflow_run 事件触发，其 GITHUB_SHA = 默认分支 HEAD）。"
  exit 1
fi
if [ "${pending}" -ne 0 ]; then
  echo "判定：BLOCK（暂定）—— 所有 context 均已可达，但仍有检查未产出；CI 跑完后请复跑本脚本。"
  exit 1
fi
echo "判定：PASS —— required 清单每一项都在 PR head 上存在且全部 success。"
exit 0
