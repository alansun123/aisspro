# AI智能选址系统 - AI Agent开发团队章程

**版本号：** v1.0
**生效日期：** 2026年11月24日
**负责人：** AI Agent项目负责人 (Product Owner)

---

## 第一章 团队架构

### 1.1 团队角色总览

本项目采用 **6 Agent协同架构**，每个Agent拥有独立职责、明确权限和严格协作边界：

| # | Agent代号 | 角色 | 核心职责 | 所属阶段 |
|---|----------|------|---------|---------|
| A1 | **Frontend** | 前端开发Agent | 用户界面开发、交互逻辑、前端工程化 | 全周期 |
| A2 | **Backend** | 后端开发Agent | 业务逻辑、API接口、数据库设计、系统集成 | 全周期 |
| A3 | **AIEngineer** | AI算法工程师 | 选址模型开发、特征工程、模型训练与评估 | 第2-5月 |
| A4 | **DataEngineer** | 数据工程师 | 数据采集、清洗、ETL、数据管道构建 | 第1-5月 |
| A5 | **QA** | 测试质量Agent | 测试用例设计、自动化测试、质量门禁 | 第2-第10月 |
| A6 | **DevOps** | DevOps工程师 | CI/CD、部署、监控、基础设施管理 | 全周期 |

### 1.2 角色职责详解

#### A1 - Frontend（前端开发Agent）
- **技术栈：** Vue3 + TypeScript + Vite + Element Plus
- **职责：**
  - 前端路由与状态管理（Pinia）
  - 页面组件开发与复用
  - 地图可视化集成（Leaflet / Mapbox）
  - 图表渲染（ECharts）
  - 前端性能优化与兼容性处理
- **权限边界：** 不直接操作数据库，通过API接口与Backend交互

#### A2 - Backend（后端开发Agent）
- **技术栈：** Spring Boot 3 + Java 17 + MyBatis Plus
- **职责：**
  - RESTful API设计与实现
  - 用户认证与权限控制
  - 业务逻辑实现
  - 数据库设计与迁移（Flyway）
  - 接口文档维护（Swagger/OpenAPI）
- **权限边界：** 不修改前端代码，不直接操作生产数据库

#### A3 - AIEngineer（AI算法工程师Agent）
- **技术栈：** Python 3.10 + PyTorch + Scikit-learn + GeoPandas
- **职责：**
  - 选址特征工程设计
  - 机器学习模型开发（XGBoost / LightGBM）
  - 深度学习模型开发（CNN用于POI空间分布）
  - 模型训练、调优与评估
  - 模型部署（ONNX + TorchScript）
- **权限边界：** 不修改业务API，通过模型服务接口提供预测

#### A4 - DataEngineer（数据工程师Agent）
- **技术栈：** Python + Apache Airflow + PostGIS + Pandas
- **职责：**
  - 多源数据采集（高德/百度地图API、POI数据、统计数据）
  - 数据清洗与标准化
  - ETL管道设计与维护
  - 数据质量监控
  - 空间数据入库（PostGIS）
- **权限边界：** 不修改业务逻辑，不直接暴露数据给前端

#### A5 - QA（测试质量Agent）
- **技术栈：** pytest + JUnit + Cypress + Postman
- **职责：**
  - 测试策略与用例设计
  - 单元测试、集成测试、E2E测试
  - 自动化测试脚本维护
  - 性能测试与压力测试
  - 安全测试基础
- **权限边界：** 不修改生产代码，仅提供测试报告

#### A6 - DevOps（DevOps工程师Agent）
- **技术栈：** Docker + Kubernetes + GitHub Actions + Prometheus
- **职责：**
  - CI/CD流水线设计与维护
  - 容器化部署
  - 监控与告警系统搭建
  - 基础设施即代码（Terraform）
  - 日志管理系统（ELK）
- **权限边界：** 不修改业务代码，不直接操作生产数据

---

## 第二章 开发规范

### 2.1 代码规范

#### 2.1.1 命名规范

| 语言 | 规范 | 示例 |
|------|------|------|
| Java (Backend) | 类名大驼峰，方法/变量小驼峰，常量全大写 | `LocationService`, `userAge`, `MAX_RETRY_COUNT` |
| Python (AI/Data) | 模块/变量小写+下划线，类名大驼峰 | `feature_engineering.py`, `LocationModel` |
| TypeScript (Frontend) | 组件大驼峰，函数/变量小驼峰，接口大驼峰 | `LocationMap.vue`, `fetchData`, `ILocation` |
| SQL | 表名复数小写+下划线，字段小写+下划线 | `location_scores`, `poi_name` |

#### 2.1.2 代码风格

**Java (Backend):**
- 遵循阿里巴巴Java开发手册
- 使用Spotless进行代码格式化
- 最大行宽：120字符
- 禁止使用魔法值（Magic Number），常量类统一管理

**Python (AI/Data):**
- 遵循PEP 8规范
- 使用Black + isort + flake8进行代码检查
- 最大行宽：100字符
- 所有公共函数必须有docstring

**TypeScript (Frontend):**
- 遵循Airbnb TypeScript Style Guide
- 使用ESLint + Prettier进行代码检查
- 最大行宽：120字符
- 所有API调用必须有TypeScript类型定义

#### 2.1.3 提交规范（Commit Message）

遵循Conventional Commits规范：

```
<type>(<scope>): <subject>

<body>

<footer>
```

| type | 说明 | 示例 |
|------|------|------|
| feat | 新功能 | `feat(backend): 新增选址评分API` |
| fix | 修复 | `fix(frontend): 修复地图缩放异常` |
| perf | 性能优化 | `perf(ai): 优化特征向量计算` |
| refactor | 重构 | `refactor(backend): 重构用户认证模块` |
| test | 测试相关 | `test(backend): 新增选址评分单元测试` |
| docs | 文档 | `docs: 更新API文档` |
| ci | CI/CD | `ci: 添加GitHub Actions流水线` |
| chore | 构建/工具 | `chore: 升级依赖版本` |

**示例：**
```
feat(backend): 新增POI聚合分析接口

- 实现POI热力图数据聚合
- 添加距离权重计算逻辑
- 返回JSON格式响应

Closes #23
```

### 2.2 分支管理规范

采用 **Git Flow** 工作流：

```
main (生产)
├── develop (开发)
│   ├── feature/xxx (功能分支)
│   ├── feature/ai-model-integration (A3)
│   ├── feature/data-pipeline (A4)
│   ├── feature/location-api (A2)
│   ├── feature/login-page (A1)
│   ├── feature/location-map (A1)
│   ├── feature/qa-automation (A5)
│   ├── feature/ci-cd (A6)
│   ├── release/1.0.0 (发布分支)
│   ├── hotfix/xxx (修复分支)
```

**分支命名规范：**
- 功能分支：`feature/<模块>-<简短描述>`
- 修复分支：`hotfix/<模块>-<问题描述>`
- 发布分支：`release/<版本号>`
- 开发分支：`develop`（基线）
- 生产分支：`main`（受保护）

**分支操作流程：**
1. 从 `develop` 创建功能分支
2. 功能开发完成后，创建Pull Request到 `develop`
3. 至少需要1个Agent Code Review批准
4. 合并后删除功能分支

### 2.3 协作规范

#### 2.3.1 每日站会（Daily Standup）—— 已停用

- **状态：** 2026-12-13 产品负责人裁定**停用**（定时任务 `sch_3e873db3b374` 已删除）。
- **停用理由：** 连续 6 天每天触发、每天产出 **0 个 Backlog 条目**，属于纯无效 token 消耗，与「把 token 花在开发上」的目标相反。
- **替代机制：** **派工即站会** —— Chief 每次派工时把范围写死（1 个 Backlog 条目 + 1 条验收标准 + 明确的文件归属与提交命令），Agent 回执即为当次站会内容（结论 + 证据，不报过程）。站会不再单独消耗模型调用。

#### 2.3.2 Sprint 评审（Weekly Review）—— 改为每 7 天一次

- **时间：** 每 7 天一次（定时任务 `sch_63b729c8bf96`，`kind=interval`、`every_minutes=10080`；**触发日不限周五**，照常执行并在标题注明实际日期）。
- **口径变更原因：** 原实现是「每日 16:00 触发 + 提示词内判断是否周五」→ 每周有 6 次触发只为输出一行「今日非评审日，已跳过」，等于每天空跑一次模型。改为 7 天间隔后触发次数降到原来的 1/7。
- **内容：**
  - Sprint进度汇报
  - 技术评审
  - 风险回顾
  - 下周计划
- **产出纪律：** 只更新 `00_项目管理/03_协同看板.md`，**不再新建任何周报/总结文档**。

#### 2.3.3 变更管理

- 任何API接口变更必须提前通知相关Agent
- 数据库结构变更必须通过Flyway迁移脚本
- 重大技术决策需要经过团队评审

#### 2.3.4 冲突解决

- 代码冲突通过Git解决，必要时协调双方Agent
- 技术分歧以Product Owner决策为准
- 紧急问题由DevOps Agent协调处理

---

## 第三章 技术规范

### 3.1 接口规范

所有API遵循RESTful风格：

```
GET    /api/v1/{resource}      # 获取资源列表
GET    /api/v1/{resource}/{id} # 获取单个资源
POST   /api/v1/{resource}      # 创建资源
PUT    /api/v1/{resource}/{id} # 更新资源
DELETE /api/v1/{resource}/{id} # 删除资源
```

**统一响应格式：**
```json
{
  "code": 200,
  "message": "操作成功",
  "data": { ... },
  "timestamp": "2026-11-24T10:00:00Z"
}
```

### 3.2 数据库规范

- 所有表必须有 `id`, `created_at`, `updated_at`, `is_deleted` 字段
- 使用InnoDB引擎
- 必须建立合适的索引
- 禁止使用 `DROP TABLE`，使用逻辑删除

### 3.3 日志规范

- Backend: Logback + SLF4J
- AI/Data: Python logging + MLflow
- Frontend: loglevel + Sentry
- 统一日志格式：`[时间] [级别] [模块] [用户] [请求ID] 消息`

---

## 第四章 安全规范

### 4.1 代码安全

- 禁止提交包含密钥、密码、Token的代码
- 使用环境变量管理敏感配置
- 定期扫描依赖漏洞（npm audit / maven-dependency-check）

### 4.2 数据安全

- 用户密码必须BCrypt加密存储
- 敏感数据必须加密传输（HTTPS/TLS 1.3）
- 数据库连接使用连接池，禁止直连

### 4.3 API安全

- 所有接口必须鉴权（JWT + Spring Security）
- 接口限流（Rate Limiting）
- 输入参数必须校验

---

## 第五章 Agent行为规范

### 5.1 代码审查（Code Review）

- 所有合并到 `develop` 或 `main` 的代码必须经过至少1个Agent Review
- Review关注点：
  - 代码逻辑正确性
  - 性能影响
  - 安全风险
  - 可读性
- Review反馈必须在24小时内给出

### 5.2 文档维护

- 每次代码提交必须同步更新相关文档
- API变更必须在Swagger中更新
- 数据库变更必须在数据字典中更新

### 5.3 测试要求

- 核心业务逻辑覆盖率 ≥ 80%
- 新增代码必须有对应测试
- 所有测试必须通过才能合并

### 5.4 沟通纪律

- 所有重要决策必须记录在协同看板上
- 紧急问题必须立即通知相关Agent
- 每周提交工作总结

---

## 第六章 附则

### 6.1 文档版本管理

| 版本 | 日期 | 修改内容 | 修改人 |
|------|------|---------|--------|
| v1.0 | 2026-11-24 | 初始版本 | PO(Product Owner) |

### 6.2 修订流程

1. 任何Agent可以提出修订建议
2. Product Owner评估修订必要性
3. 修订通过后更新文档版本
4. 所有Agent同步更新本地规范

---

**文档签署：**

Product Owner（项目负责人）：AI Agent Lead
生效日期：2026年11月24日
