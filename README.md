# AISSPRO · AI智能选址系统

> 面向餐饮连锁品牌的 AI 智能选址决策系统
> 甲方：委托方　|　开发方：开发方
> 合同工期：2026-12-01 ~ 2027-02-28（90 天），目标第 60 天通过验收

基于多源空间数据（POI / 人口 / 交通 / 竞品 / 租金）与机器学习模型，对候选点位进行
**0–100 分综合评分 + 维度分解 + 权重自定义**，支持多方案比选、竞品热力图与一键生成选址报告。

---

## 目录结构

遵循 `00_项目管理/02_开发规范.md` 第一节的目录规范。

```
AISSPRO/
├── 00_项目管理/              # 章程、开发规范、协同看板、Sprint计划（只读 + 看板可写）
├── 01_合同与需求/            # 合同主文件及附件、需求调研报告、产品Backlog、用户故事（只读）
├── 02_架构设计/              # 技术路线、产品架构、安全架构、多Agent协同评审报告（只读）
├── 03_前端项目/              # A1 Frontend 专属：Vue3 + TS + Vite + Pinia + Element Plus
├── 04_后端项目/              # A2 Backend 专属：Java 17 + Spring Boot 3 + MyBatis Plus
├── 05_AI模型项目/            # A3 AIEngineer 专属：PyTorch + XGBoost + FastAPI
├── 06_数据工程/              # A4 DataEngineer 专属：Airflow + Pandas + PostGIS
├── 07_测试与质量/            # A5 QA 专属：JUnit / Vitest / Cypress / pytest
├── 08_基础设施/              # A6 DevOps 专属：Docker + K8s + CI/CD + Prometheus
├── 09_交付物/                # 交付物归档（开发完成后写入）
└── README.md
```

**每个 Agent 只能写自己的专属目录**，跨目录写入一律禁止。

---

## 技术栈

| 层 | 选型 |
|---|---|
| 前端 | Vue 3 + TypeScript + Vite + Pinia + Element Plus + Mapbox GL JS + ECharts 5 |
| 网关 | Spring Cloud Gateway（路由 / 限流 / 熔断 / 统一鉴权） |
| 后端 | Java 17 + Spring Boot 3 + MyBatis Plus + Flyway + Spring Security (JWT) |
| AI 服务 | Python 3.10+ + PyTorch + XGBoost/LightGBM + Scikit-learn + FastAPI |
| 数据 | PostgreSQL 15 + PostGIS + Redis 7 + MinIO + Elasticsearch 8 |
| 采集 | 高德 / 百度地图 API、国家统计局 API（密钥可插拔，未配置时回退 fixture） |
| 部署 | Docker + Kubernetes + Helm + GitHub Actions + Prometheus + Grafana |

---

## 本机环境说明

| 组件 | 状态 | 说明 |
|---|---|---|
| Node.js | ✅ v22.13.1 | 前端构建 |
| Python | ✅ 3.12.1 | AI / 数据 |
| Docker | ✅ 29.2.0 | **Java 构建与所有中间件均走容器** |
| git | ✅ 2.44.0 | GitFlow |
| JDK / Maven | ❌ 未安装 | 后端编译用 `maven:3.9-eclipse-temurin-17` 容器 |
| psql / redis-server | ❌ 未安装 | 一律用 Docker Compose |

### 后端本地构建（Docker 内编译）

```bash
cd 04_后端项目
docker run --rm -v "$PWD":/w -w /w maven:3.9-eclipse-temurin-17 mvn -q clean package
docker run --rm -v "$PWD":/w -w /w maven:3.9-eclipse-temurin-17 mvn test
```

### 一键起本地依赖

```bash
cd 08_基础设施/docker
docker compose up -d        # PostgreSQL+PostGIS / Redis / MinIO / Elasticsearch
docker compose ps
```

---

## 配置

所有密钥与连接信息走环境变量。复制 `.env.example` 为 `.env` 后按需填写：

```bash
cp .env.example .env
```

未配置外部数据源密钥时，数据层自动回退到**可复现的合成数据（fixture）**，
响应中 `data_source` 字段会标注 `FIXTURE`，报告中同样显式标注 `SYNTHETIC DATA`。
**任何情况下不得把 fixture 数据表述为真实数据。**

---

## 团队与协作

6 个 AI Agent 组成研发团队，位于小程序侧栏「AISSPRO 研发团队」群组中。

| Agent | 职责 | 专属目录 |
|---|---|---|
| @Frontend | Vue3 前端、地图与图表可视化 | `03_前端项目/` |
| @Backend | Spring Boot 服务、API、数据库迁移 | `04_后端项目/` |
| @AIEngineer | 选址评分与推荐模型、FastAPI 服务 | `05_AI模型项目/` |
| @DataEngineer | 多源采集、ETL 管道、数据契约 | `06_数据工程/` |
| @QA | 测试策略、自动化、质量门禁、验收报告 | `07_测试与质量/` |
| @DevOps | Docker/K8s、CI/CD、监控告警、部署 | `08_基础设施/` |

- 群内默认由 **Chief** 统一派工；需要特定 Agent 时用 `@名称` 点名。
- 跨 Agent 协作一律在 `00_项目管理/03_协同看板.md` 留痕。
- 提交遵循 Conventional Commits，分支基于 `develop`，合并需 ≥1 个 Agent Review 且 CI 通过。

---

## 文档索引

| 文档 | 位置 |
|---|---|
| Agent 团队章程 | `00_项目管理/01_Agent团队章程.md` |
| 开发规范 | `00_项目管理/02_开发规范.md` |
| 协同看板（SSOT） | `00_项目管理/03_协同看板.md` |
| SCRUM Sprint 计划 | `00_项目管理/04_SCRUM_Sprint计划.docx` |
| 业务需求调研报告 | `01_合同与需求/AI智能选址系统_业务需求调研报告.docx` |
| 产品 Backlog | `01_合同与需求/05_产品Backlog.docx` |
| 用户故事 | `01_合同与需求/06_用户故事.docx` |
| 技术路线方案 | `02_架构设计/技术路线方案.docx` |
| 产品架构设计 | `02_架构设计/产品架构设计.docx` |
| 安全架构设计 | `02_架构设计/安全架构设计.docx` |
| 多 Agent 协同评审报告 | `02_架构设计/多Agent协同评审报告.docx` |

---

## 交付物（合同第五条，共 12 项）

| # | 交付物 | 阶段 | 形式 |
|---|---|---|---|
| 1 | 需求规格说明书（PRD） | 第 2 周末 | Word/PDF |
| 2 | 交互原型图 | 第 2 周末 | Axure/Figma |
| 3 | UI 设计稿 | 第 2 周末 | Sketch/Figma |
| 4 | 系统架构设计文档 | 第 4 周末 | Word/PDF |
| 5 | 数据库设计文档 | 第 6 周末 | Word/PDF |
| 6 | 接口文档 | 第 8 周末 | Word/PDF |
| 7 | 源代码 | 交付时 | Git 仓库 |
| 8 | 部署文档 | 交付时 | Word/PDF |
| 9 | 用户操作手册 | 交付时 | Word/PDF |
| 10 | 测试报告 | 交付时 | Word/PDF |
| 11 | 培训材料 | 交付时 | PPT/视频 |
| 12 | 运行许可证 | 交付时 | 许可证 |
