<template>
  <div class="login-view">
    <div class="login-view__card">
      <h1 class="login-view__title">AISSPRO · AI智能选址系统</h1>
      <p class="login-view__subtitle">请选择登录方式</p>

      <el-tabs v-model="activeTab" class="login-view__tabs">
        <el-tab-pane label="邮箱 + 密码" name="password">
          <el-form label-position="top" @submit.prevent="onPasswordLogin">
            <el-form-item label="邮箱">
              <el-input v-model="passwordForm.account" placeholder="请输入邮箱" autocomplete="username" />
              <div class="text-muted">后端登录契约字段为 username，此处填写的邮箱即作为 username 下发。</div>
            </el-form-item>
            <el-form-item label="密码">
              <el-input
                v-model="passwordForm.password"
                type="password"
                show-password
                placeholder="请输入密码"
                autocomplete="current-password"
                @keyup.enter="onPasswordLogin"
              />
            </el-form-item>
            <el-button type="primary" class="login-view__submit" native-type="submit" :loading="loading">
              登录
            </el-button>
          </el-form>
        </el-tab-pane>

        <el-tab-pane label="手机号 + 验证码" name="sms">
          <el-alert class="login-view__sms-alert" type="warning" :closable="false" show-icon>
            <template #title>后端尚未提供短信验证码登录接口</template>
            <div class="text-muted">
              当前后端登录契约只有 <code>POST /api/v1/auth/login</code>（username + password），
              短信验证码登录（US-002）待 @Backend 提供接口后再启用，本页暂不发起请求。
            </div>
          </el-alert>
          <el-form label-position="top" @submit.prevent="onSmsLogin">
            <el-form-item label="手机号">
              <el-input v-model="smsForm.phone" placeholder="请输入手机号" disabled />
            </el-form-item>
            <el-form-item label="验证码">
              <div class="login-view__sms">
                <el-input v-model="smsForm.code" placeholder="请输入验证码" disabled />
                <el-button :disabled="true">获取验证码</el-button>
              </div>
            </el-form-item>
            <el-button type="primary" class="login-view__submit" native-type="submit" disabled>登录</el-button>
          </el-form>
        </el-tab-pane>
      </el-tabs>

      <el-divider />

      <div v-if="demoAuthEnabled" class="login-view__demo">
        <el-alert type="warning" :closable="false" show-icon>
          <template #title>本地演示模式</template>
          <div class="text-muted">
            仅在本机排查界面问题时使用：不调用后端鉴权接口，令牌为本地占位串，后端会拒绝该令牌，
            因此评估等需要鉴权的接口仍会失败。联调请使用真实账号登录。
          </div>
        </el-alert>
        <el-button class="login-view__submit" plain type="warning" @click="enterDemo">进入本地演示模式</el-button>
      </div>

      <p class="login-view__tip text-muted">
        登录接口：<code>POST /api/v1/auth/login</code>，请求体 <code>{ username, password }</code>（后端
        <code>LoginRequest</code> 契约），响应 <code>data.token</code> 为 JWT，后续请求以
        <code>Authorization: Bearer &lt;token&gt;</code> 携带。
      </p>
    </div>
  </div>
</template>

<script setup lang="ts">
/**
 * 登录页（US-003 邮箱+密码；US-002 手机号+验证码待后端提供接口）
 *
 * 契约：后端 `LoginRequest { username, password }` → `ApiResponse.data.token`（JWT）。
 * 缺陷 D-004 修复：请求体由 `email` 改为 `username`，与后端逐字段对齐。
 */
import { ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { DEMO_AUTH_ENABLED, post } from '@/utils/request'
import { buildLoginPayload, type ILoginPayload } from '@/utils/contract-payloads'
import { useAuthStore } from '@/stores/auth'

interface ILoginResult {
  /** JWT 访问令牌 */
  token: string
  /** 令牌类型，后端固定为 Bearer */
  token_type?: string
  /** 有效期（秒） */
  expires_in?: number
  /** 登录账号 */
  username?: string
}

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()

const activeTab = ref('password')
const loading = ref(false)
const passwordForm = ref({ account: '', password: '' })
const smsForm = ref({ phone: '', code: '' })

const demoAuthEnabled = DEMO_AUTH_ENABLED

async function login(payload: ILoginPayload, redirectPath: string | undefined): Promise<void> {
  loading.value = true
  try {
    const result = await post<ILoginResult>('/api/v1/auth/login', payload)
    if (result && result.token) {
      auth.setAuthToken(result.token)
      ElMessage.success('登录成功')
      await router.replace(redirectPath || '/')
    }
  } catch {
    // 错误提示已由 request 层统一处理
  } finally {
    loading.value = false
  }
}

/**
 * 账号 + 密码登录（US-003）
 *
 * 请求体字段名必须与后端 `LoginRequest` 一致：`username` / `password`。
 * 缺陷 D-004：此前下发 `email`，与后端契约漂移，真实登录必然 400 / 4001。
 */
async function onPasswordLogin(): Promise<void> {
  const username = passwordForm.value.account.trim()
  if (!username || !passwordForm.value.password) {
    ElMessage.warning('请输入邮箱与密码')
    return
  }
  const { redirect } = route.query
  await login(
    buildLoginPayload(username, passwordForm.value.password),
    typeof redirect === 'string' ? redirect : undefined,
  )
}

/** 短信验证码登录（US-002）：后端尚未提供接口，暂不发起请求 */
async function onSmsLogin(): Promise<void> {
  ElMessage.warning('短信验证码登录接口尚未由后端提供')
}

async function enterDemo(): Promise<void> {
  auth.enableDemoSession()
  ElMessage.success('已进入本地演示模式')
  const { redirect } = route.query
  await router.replace(typeof redirect === 'string' ? redirect : '/')
}
</script>

<style scoped>
.login-view {
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 100vh;
  padding: 16px;
  background: linear-gradient(135deg, #eaf2ff 0%, #f5f7fa 100%);
}

.login-view__card {
  width: 100%;
  max-width: 420px;
  padding: 28px 24px;
  background: #fff;
  border-radius: 10px;
  box-shadow: 0 6px 24px rgb(0 0 0 / 8%);
}

.login-view__title {
  margin: 0;
  font-size: 20px;
  text-align: center;
}

.login-view__subtitle {
  margin: 6px 0 16px;
  color: #909399;
  font-size: 13px;
  text-align: center;
}

.login-view__submit {
  width: 100%;
}

.login-view__sms {
  display: flex;
  gap: 8px;
}

.login-view__sms .el-input {
  flex: 1;
}

.login-view__demo {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.login-view__tip {
  margin: 12px 0 0;
  font-size: 12px;
  line-height: 1.6;
}
</style>
