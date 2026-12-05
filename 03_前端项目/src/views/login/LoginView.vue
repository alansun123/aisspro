<template>
  <div class="login-view">
    <div class="login-view__card">
      <h1 class="login-view__title">AISSPRO · AI智能选址系统</h1>
      <p class="login-view__subtitle">请选择登录方式</p>

      <el-tabs v-model="activeTab" class="login-view__tabs">
        <el-tab-pane label="邮箱 + 密码" name="password">
          <el-form label-position="top" @submit.prevent="onPasswordLogin">
            <el-form-item label="邮箱">
              <el-input v-model="passwordForm.email" placeholder="请输入邮箱" autocomplete="username" />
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
          <el-form label-position="top" @submit.prevent="onSmsLogin">
            <el-form-item label="手机号">
              <el-input v-model="smsForm.phone" placeholder="请输入手机号" />
            </el-form-item>
            <el-form-item label="验证码">
              <div class="login-view__sms">
                <el-input v-model="smsForm.code" placeholder="请输入验证码" />
                <el-button :disabled="countdown > 0" @click="startCountdown">
                  {{ countdown > 0 ? `${countdown}s` : '获取验证码' }}
                </el-button>
              </div>
            </el-form-item>
            <el-button type="primary" class="login-view__submit" native-type="submit" :loading="loading">
              登录
            </el-button>
          </el-form>
        </el-tab-pane>
      </el-tabs>

      <el-divider />

      <div v-if="demoAuthEnabled" class="login-view__demo">
        <el-alert type="warning" :closable="false" show-icon>
          <template #title>后端鉴权接口尚未就绪</template>
          <div class="text-muted">可使用本地演示模式进入系统（不调用后端鉴权接口、不产生任何真实业务数据）。</div>
        </el-alert>
        <el-button class="login-view__submit" plain type="warning" @click="enterDemo">进入本地演示模式</el-button>
      </div>

      <p class="login-view__tip text-muted">
        TODO(frontend→backend)：登录接口 <code>POST /api/v1/auth/login</code> 待 @Backend 联调；
        当前表单已按统一响应体与 JWT 规范实现。
      </p>
    </div>
  </div>
</template>

<script setup lang="ts">
/**
 * 登录页（US-002 手机号+验证码 / US-003 邮箱+密码）
 *
 * 接口 `POST /api/v1/auth/login` 由 @Backend 提供，未就绪前不做任何 mock。
 */
import { ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { DEMO_AUTH_ENABLED, post } from '@/utils/request'
import { useAuthStore } from '@/stores/auth'

interface ILoginResult {
  token: string
}

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()

const activeTab = ref('password')
const loading = ref(false)
const countdown = ref(0)
const passwordForm = ref({ email: '', password: '' })
const smsForm = ref({ phone: '', code: '' })

const demoAuthEnabled = DEMO_AUTH_ENABLED

async function login(payload: Record<string, string>, redirectPath: string | undefined): Promise<void> {
  loading.value = true
  try {
    // TODO(frontend→backend): 确认后端登录接口路径与响应字段（当前按看板统一响应体约定）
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

async function onPasswordLogin(): Promise<void> {
  if (!passwordForm.value.email || !passwordForm.value.password) {
    ElMessage.warning('请输入邮箱与密码')
    return
  }
  const { redirect } = route.query
  await login(
    { email: passwordForm.value.email, password: passwordForm.value.password },
    typeof redirect === 'string' ? redirect : undefined,
  )
}

async function onSmsLogin(): Promise<void> {
  if (!smsForm.value.phone || !smsForm.value.code) {
    ElMessage.warning('请输入手机号与验证码')
    return
  }
  const { redirect } = route.query
  await login(
    { phone: smsForm.value.phone, code: smsForm.value.code },
    typeof redirect === 'string' ? redirect : undefined,
  )
}

function startCountdown(): void {
  countdown.value = 60
  const timer = window.setInterval(() => {
    countdown.value -= 1
    if (countdown.value <= 0) {
      window.clearInterval(timer)
    }
  }, 1000)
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
