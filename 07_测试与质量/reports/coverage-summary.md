# 覆盖率实测报告（A5 QA）

> 全部数字由 `tools/measure_coverage.py` 实测生成，**无估算值**。

## 一、验收用例覆盖率（合同「测试用例覆盖率 100%」口径）

* 验收路径：**22 / 22** 条完全覆盖
* 对应用例：**89 / 89** 已存在并被收集（覆盖率 **100.0%**）

| 编号 | 验收路径 | 用例数 | 已覆盖 | 缺失 |
|---|---|---|---|---|
| AC-01 | 账号 + 口令登录，签发 HS256 JWT（开发规范 7.2 / 7.3） | 4 | 4 | — |
| AC-02 | 未认证访问受保护接口被拒（3001） | 4 | 4 | — |
| AC-03 | 填写业态 + 坐标 + 半径 + 预算，提交后返回候选点位与 0–100 分（看板接口 1） | 4 | 4 | — |
| AC-04 | 五维评分分解（traffic / population / rent / competition / visibility） | 6 | 6 | — |
| AC-05 | 权重可自定义，总和归一化到 1.0（看板「评分维度」） | 8 | 8 | — |
| AC-06 | 参数非法返回 4xxx（错误码分段） | 4 | 4 | — |
| AC-07 | 统一响应体结构（code / message / data / pagination / timestamp） | 3 | 3 | — |
| AC-08 | AI 服务不可用时显式降级（5002 / 503），不得返回伪造分数 | 4 | 4 | — |
| AC-09 | 地图出现候选点位标注，按评分色阶着色 | 2 | 2 | — |
| AC-10 | 评分维度图渲染（雷达图 + 贡献度） | 2 | 2 | — |
| AC-11 | 保存选址方案（US-025） | 3 | 3 | — |
| AC-12 | 方案对比页可见已保存方案并可加入对比（US-024） | 2 | 2 | — |
| AC-13 | 半径圈查询走 GiST 空间索引（500m / 1km / 3km） | 3 | 3 | — |
| AC-14 | 接口 3 数据查询（GET /api/v1/data/poi）含分页与 data_source | 2 | 2 | — |
| AC-15 | 三张冻结表的类型、约束、触发器、幂等性与枚举取值域 | 12 | 12 | — |
| AC-16 | 坐标纠偏 WGS84 / GCJ-02 / BD-09 互转正确 | 6 | 6 | — |
| AC-17 | 响应 data_source 如实标注 FIXTURE / LIVE，合成数据不得标 LIVE | 5 | 5 | — |
| AC-18 | 方案列表接口 GET /api/v1/locations：分页 + 元素内嵌最近一次评分 latest_score（切片范围内补齐） | 3 | 3 | — |
| AC-19 | 方案删除接口 DELETE /api/v1/locations/{id}：逻辑删除（is_deleted=true），返回删除前快照（切片范围内补齐） | 3 | 3 | — |
| AC-20 | 角色型越权返回 3002：USER 调用 ADMIN-only 操作 → 403 / ErrorCode.FORBIDDEN（D-003 裁决方案 B） | 3 | 3 | — |
| AC-21 | 保存方案只接受冻结的 9 字段内属性，评估上下文从 location_scores 读 | 4 | 4 | — |
| AC-22 | 前端维度常量 DIMENSION_CODES 顺序与冻结契约一致（D-005 回归防线） | 2 | 2 | — |

## 二、评审问题覆盖（问题 10 / 11 / 12 / 13 / 14 / 15）

* 问题覆盖：**6 / 6** 完全覆盖
* 对应用例：**23 / 23**（覆盖率 **100.0%**）

| 编号 | 问题 | 责任人 | 交付物 | 已实测执行 | 用例覆盖 |
|---|---|---|---|---|---|
| R10 | AI 准确率 A/B 测试方法 | QA + AIEngineer | `docs/accuracy-ab-plan.md + ab/run_ab_test.py` | 是 | 1/1 |
| R11 | 性能测试场景定义 | QA | `performance/scenarios.md + performance/test_performance_sla.py` | 否（待环境就绪） | 5/5 |
| R12 | 回归测试策略 | QA | `regression/ + docs/test-plan.md` | 否（待环境就绪） | 5/5 |
| R13 | 数据脱敏策略 | Backend + DataEngineer | `security/test_data_masking.py` | 是 | 4/4 |
| R14 | API 限流防刷 | Backend | `security/test_rate_limit.py` | 否（待环境就绪） | 4/4 |
| R15 | 日志审计（导出 / 权限变更） | Backend | `security/test_audit_log.py` | 是 | 4/4 |

## 三、契约字段覆盖率（冻结契约逐字段断言）

* 字段覆盖：**79 / 79**（覆盖率 **100.0%**）

| 契约分组 | 字段数 | 已断言 | 缺失 |
|---|---|---|---|
| 接口2b.方案详情与列表元素 | 9 | 9 | — |
| 接口1.请求 | 6 | 6 | — |
| 接口1.Response.data | 4 | 4 | — |
| 接口1.candidate | 8 | 8 | — |
| 接口1.dimension | 5 | 5 | — |
| 接口2.请求.candidate | 6 | 6 | — |
| 接口2.Response | 3 | 3 | — |
| 统一响应体 | 5 | 5 | — |
| 接口3.查询参数 | 4 | 4 | — |
| locations表 | 9 | 9 | — |
| location_scores表 | 10 | 10 | — |
| pois表 | 10 | 10 | — |

## 四、用例执行统计（实测）

| 指标 | 数量 |
|---|---|
| 通过（passed） | 122 |
| 跳过（skipped，待环境就绪） | 147 |
| 预期失败（xfailed，已登记缺陷） | 0 |
| 失败（failed） | 0 |
| 合计 | 269 |

> 跳过项**不计入通过**。跳过的用例在各自文件中写明了「待环境就绪后执行」的具体条件，
> 依赖服务就绪后可直接执行，无需改写用例。

## 五、代码行覆盖率

Java（后端）由 A2 的 JaCoCo 产出、TS（前端）由 A1 的 Vitest 产出，
两者由各自 Agent 在其目录内测量；QA 基座的行覆盖率见 `reports/coverage/html/`。
