# E2E 失败证据（文本化留证）· D-004

> 缺陷编号：**D-004**（致命 · 阻断验收）｜ 记录人：**A5 QA** ｜ 日期：**2026-12-05**
> 证据类型：**文本化留证**（可复现用例 + 断言输出 + 环境快照），**不以二进制截图入库**。
> 依据：`README.md` 第八节「测试产物与证据留存策略」；缺陷条目见 `docs/defect-log.md`。

---

## 一、环境快照

| 项 | 值 |
|---|---|
| 前端 dev server | `http://localhost:5173`（Vite，Electron 118，1440×900） |
| 后端 | `http://localhost:8080`（运行期未启动 → `POST /api/v1/auth/login` 返回 500） |
| 被测页面 | `/login` |
| 运行规格 | `e2e/cypress/e2e/01-login.cy.ts`（spec: `E2E 登录与路由守卫`，5 个用例） |
| 重试策略 | Cypress 默认重试 2 次 → 3 个失败用例 × 2 次尝试 = 6 张失败截图 |

## 二、失败用例与断言

| # | 用例 | 断言失败信息 | 判定 |
|---|---|---|---|
| 1 | `test_login_valid_credentials_enter_evaluate_page` | `expected /login to not include /login`；伴随 `(xhr) POST 500 /api/v1/auth/login` | 登录未成功 → 未跳转评估页 |
| 2 | `test_login_request_payload_uses_username_field` | `登录请求体缺少 username 字段（后端 LoginRequest 要求 username）`；`expected { Object (email, password) } to have property 'username'` | **契约字段名漂移（D-004 核心证据）** |
| 3 | `test_login_token_is_stored_in_localstorage` | `登录后未保存令牌`（token 为 null / 空） | 令牌未签发、未写入 `aisspro.token` |
| 4 | `test_login_invalid_credentials_shows_error` | — | **通过**（错误提示可见、仍停留 `/login`） |
| 5 | `test_login_unauthenticated_redirects_to_login_with_redirect` | — | **通过**（未登录访问受保护页重定向并带 `redirect`） |

## 三、页面状态（失败截图的文字化描述）

- 表单：账号输入框 `placeholder="请输入邮箱"`（值 `qa_tester`）、密码框（**掩码显示**，未明文）；
- 提示条：**「后端鉴权接口尚未就绪 —— 可使用本地演示模式进入系统（不调用后端鉴权接口、不产生任何真实业务数据）」**，
  按钮「进入本地演示模式」；
- 页脚标注：`TODO(frontend→backend): 登录接口 POST /api/v1/auth/login 待 @Backend 联调；当前表单已按统一响应体与 JWT 规范实现。`

## 四、根因归因

| 层 | 事实 | 责任方 |
|---|---|---|
| 契约 | 后端 `LoginRequest` 字段名为 `username`（`@NotBlank`）；看板「契约冻结」接口 1 要求 `username` | 契约基准 |
| 前端 | `LoginView.vue` 下发 `{ email, password }` | **@Frontend（A1）主责** |
| 后端 | 登录接口在本轮运行期不可用（`POST 500`），前端页面亦自述「待 @Backend 联调」 | **@Backend（A2）** 会签 |

→ 与 `docs/defect-log.md` 中 **D-004** 一致：前端默认开启本地演示模式，**掩盖了真实登录失败**，
导致切片链路第一环（登录）断裂，垂直切片无法端到端演示。

## 五、复现命令

```bash
cd 07_测试与质量/e2e
npm install
# 需先启动前端 dev server(5173) 与后端(8080)
npx cypress run --spec "cypress/e2e/01-login.cy.ts"
```

## 六、证据完整性说明

1. **二进制不入库**：6 张失败截图（≈3.2 MB）已随提交 `c079b57` 移出版本库索引，
   现仅存在于历史提交 `57004d9`，且由 `e2e/.gitignore` 第 8 行 `cypress/screenshots/` 持续挡在索引之外
   （`git check-ignore -v` 可复核）。
2. **内容核验**：逐张查看确认仅含本地登录页、测试账号 `qa_tester`、密码掩码、断言高亮与 `POST 500` 报错；
   **不含 JWT / token 明文 / 公司名称 / 合同金额 / 个人信息**，不构成公开范围问题，故不做历史重写。
3. **可复现性优先**：本缺陷的证据形态是「可执行用例 + 断言输出」，截图只是辅助；
   `01-login.cy.ts` 已在库中，任何人执行第五节命令即可复现同样的断言失败。
4. **本地留存**：6 张 PNG 仍保留在本机 `e2e/cypress/screenshots/01-login.cy.ts/` 下供排查，不随仓库分发。

## 七、当前状态

| 项 | 状态 |
|---|---|
| 缺陷 | D-004 **未关闭**（致命 · 阻断验收） |
| 修复方 | @Frontend（A1）主责 · @Backend（A2）会签 |
| 关闭条件 | ① 前端请求体字段改为 `username`；② 后端 `/api/v1/auth/login` 可用并签发 JWT；③ 重跑 `01-login.cy.ts` 5/5 通过 |
| 联调前置 | `VITE_DEMO_AUTH=false`（演示模式必须关闭，否则再次掩盖真实链路问题） |
