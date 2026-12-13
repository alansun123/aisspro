# AISSPRO 合并门禁（Chief 2026-12-07 P0-①）

## 一、漏洞取证

### 事实
| 项 | 值 |
|---|---|
| main 当前 | `dadb17c` = `Merge pull request #6 from alansun123/develop` |
| PR#6 mergedAt | `2026-12-06T12:14:32Z`，mergedBy `alansun123` |
| PR#6 head | `be2c87fa` |
| 合并后 main 的 run | `47648135715`（event=push, branch=main, sha=`dadb17cf`）→ **conclusion=failure**，其中 `Integration Test` = failure（job `146078233103`） |

### PR#6 合并时刻的检查状态（原文）
`gh pr checks 6` 共 **10 条**检查 —— 五项必过检查**各出现两次**，分别来自两个 run：

| 检查 | pull_request run `47647487716` | develop-push run `47647454478` |
|---|---|---|
| Lint | SUCCESS（12:07:55 完成） | SUCCESS |
| Unit Test | SUCCESS（12:08:33） | SUCCESS |
| Integration Test | SUCCESS（12:09:53） | SUCCESS |
| Build Images | SUCCESS（12:12:04） | SUCCESS |
| Image Audit | SUCCESS（12:13:42） | **12:12:06 开始，12:14:59 结束 → 合并时仍 pending，结束后 CANCELLED** |

合并时刻 = `12:14:32Z`。即：**pull_request run 的五项在合并前全部完成且为绿，但同一 head 上 develop-push run 的 Image Audit 尚未完成**。

### 分支保护配置（原文）
```
required_status_checks.contexts = ["Lint","Unit Test","Integration Test","Build Images","Image Audit"]
required_status_checks.strict   = false
enforce_admins.enabled          = false      ← 关键
required_approving_review_count = 1
allow_force_pushes.enabled      = false
```

## 二、漏洞定性（三个独立缺陷）

1. **检查集不匹配（主因）**：必过检查按**名称**匹配。PR 的 statusCheckRollup 同时聚合了
   `pull_request` 与 `push` 两类 run 的同名检查；只要存在一条同名绿灯即可满足要求，
   另一条 pending / cancel **不会被拦截**。PR#6 正是如此。

2. **绕过**：`enforce_admins.enabled = false` 时，`gh pr merge --admin` 会连同
   **状态检查一起绕过**，而不仅是绕过「1 个审批」。因此「--admin 仅用于绕过审批数、
   不得绕过状态检查」这条规则在当前平台配置下**无法由 GitHub 强制**，只能靠流程遵守。

3. **合并后无门禁**：merge commit 推送到 main 后触发的新 run（`47648135715`）转红，
   但 main 已推进，没有回退或阻断机制。

## 三、门禁规则

`08_基础设施/scripts/pr-merge-gate.sh`（只判定、不合并）：

1. 五个必过检查必须**全部存在**：`Lint` / `Unit Test` / `Integration Test` / `Build Images` / `Image Audit`；
2. 同名检查可能来自多个 run，因此要求**每一条**同名检查的 `bucket` 都必须是 `pass`；
3. 任何 `fail` / `pending` / `cancel` / `skipping` / `missing` 一律判定**禁止合并**；
4. 脚本不接受任何绕过参数，也不执行合并。

`.github/workflows/merge-gate.yml` 在 `AISSPRO CI` 每次完成后对同一 head 的**全部**检查
执行同一判定（与脚本同源），任何不满足即判红。

## 四、用法

```bash
# 判定真实 PR
08_基础设施/scripts/pr-merge-gate.sh 6

# 构造 fail / pending / missing / 全绿 的自检演练
08_基础设施/scripts/pr-merge-gate.sh --selftest
```

## 五、演练记录（实测）

| 演练 | 期望 | 实测 |
|---|---|---|
| 自检：五项全绿 | PASS | PASS（exit 0） |
| 自检：Integration Test = fail | BLOCK | BLOCK（exit 1） |
| 自检：存在 pending 的同名检查 | BLOCK | BLOCK（exit 1） |
| 自检：Image Audit 缺失 | BLOCK | BLOCK（exit 1） |
| **真实 PR#6**（漏洞样本） | BLOCK | **BLOCK（exit 1）**，命中 `Image Audit state=CANCELLED bucket=cancel event=push` |
| **真实 PR#5**（全绿对照） | PASS | **PASS（exit 0）**，10 条同名检查全部 pass |

`actionlint .github/workflows/ci.yml .github/workflows/merge-gate.yml` → **exit=0**。

## 六、仍需设置侧 / 流程侧配合（不在文件改动范围内）

1. 把 `Merge Gate` 加入 `main` 的 `required_status_checks.contexts`
   —— 这是仓库设置变更，需 Chief / 产品负责人执行。
2. `enforce_admins` 是否由 `false` 改为 `true`：改为 true 后管理员也无法绕过状态检查，
   是本漏洞的**结构性**修复；但该设置当初为产品负责人裁决事项，需其确认。
3. **同步任务提示词侧**需与本门禁口径一致：合并前必须先跑
   `08_基础设施/scripts/pr-merge-gate.sh <PR编号>`，五项全 pass 才可合并；
   任何 fail / pending / cancel 一律不合并；`--admin` 不得用于绕过状态检查。
   同步任务由 Chief 维护，需 Chief 侧同步更新。
4. main 当前停在 `dadb17c`，其 post-merge run 为红（Integration Test 失败）。
   是否回退或补绿，属 Chief / 产品负责人决策。
