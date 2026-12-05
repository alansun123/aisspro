<template>
  <el-container class="app-shell">
    <el-header class="app-header">
      <div class="app-header__brand">
        <el-button v-if="isMobile" class="app-header__menu-btn" text @click="menuVisible = true">
          <el-icon><Menu /></el-icon>
        </el-button>
        <router-link to="/" class="app-header__title">AISSPRO · AI智能选址系统</router-link>
      </div>

      <nav v-if="!isMobile" class="app-header__nav">
        <router-link
          v-for="item in menuItems"
          :key="item.path"
          :to="item.path"
          class="app-header__nav-item"
          :class="{ 'is-active': route.path === item.path }"
        >
          {{ item.label }}
        </router-link>
      </nav>

      <div class="app-header__extra">
        <el-tag v-if="auth.isDemo" type="warning" size="small" effect="plain">本地演示模式</el-tag>
        <el-dropdown v-if="auth.isAuthenticated" @command="onCommand">
          <span class="app-header__user">
            {{ auth.isDemo ? '演示用户' : '已登录' }}
            <el-icon><ArrowDown /></el-icon>
          </span>
          <template #dropdown>
            <el-dropdown-menu>
              <el-dropdown-item command="logout">退出登录</el-dropdown-item>
            </el-dropdown-menu>
          </template>
        </el-dropdown>
        <el-button v-else type="primary" size="small" @click="goLogin">登录</el-button>
      </div>
    </el-header>

    <el-main class="app-main">
      <router-view />
    </el-main>

    <el-drawer v-model="menuVisible" direction="ltr" size="70%" title="导航">
      <div class="app-drawer__nav">
        <router-link
          v-for="item in menuItems"
          :key="item.path"
          :to="item.path"
          class="app-drawer__nav-item"
          @click="menuVisible = false"
        >
          {{ item.label }}
        </router-link>
      </div>
    </el-drawer>
  </el-container>
</template>

<script setup lang="ts">
import { computed, onMounted, onBeforeUnmount, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ArrowDown, Menu } from '@element-plus/icons-vue'
import { useAuthStore } from '@/stores/auth'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()

const menuVisible = ref(false)
const viewportWidth = ref(typeof window !== 'undefined' ? window.innerWidth : 1280)

/** 移动端断点（评审问题 4：≥768px 桌面/平板，<768px 移动端） */
const MOBILE_BREAKPOINT = 768
const isMobile = computed(() => viewportWidth.value < MOBILE_BREAKPOINT)

const menuItems = [
  { path: '/', label: '首页' },
  { path: '/location/evaluate', label: '选址评估' },
  { path: '/location/plans', label: '方案与对比' },
]

function onResize(): void {
  viewportWidth.value = window.innerWidth
}

onMounted(() => {
  window.addEventListener('resize', onResize)
})

onBeforeUnmount(() => {
  window.removeEventListener('resize', onResize)
})

function goLogin(): void {
  void router.push({ name: 'login' })
}

function onCommand(command: string): void {
  if (command === 'logout') {
    auth.logout()
    void router.push({ name: 'login' })
  }
}
</script>

<style scoped>
.app-shell {
  min-height: 100vh;
}

.app-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  padding: 0 20px;
  background: #fff;
  border-bottom: 1px solid #e4e7ed;
}

.app-header__brand {
  display: flex;
  align-items: center;
  gap: 8px;
}

.app-header__title {
  color: #303133;
  font-size: 16px;
  font-weight: 600;
  white-space: nowrap;
}

.app-header__nav {
  display: flex;
  gap: 20px;
}

.app-header__nav-item {
  padding: 4px 0;
  color: #606266;
  font-size: 14px;
  border-bottom: 2px solid transparent;
}

.app-header__nav-item.is-active {
  color: #409eff;
  border-bottom-color: #409eff;
}

.app-header__extra {
  display: flex;
  align-items: center;
  gap: 12px;
}

.app-header__user {
  display: flex;
  align-items: center;
  gap: 4px;
  color: #606266;
  font-size: 13px;
  cursor: pointer;
}

.app-main {
  background: #f5f7fa;
}

.app-drawer__nav {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.app-drawer__nav-item {
  padding: 10px 4px;
  color: #303133;
  border-bottom: 1px solid #ebeef5;
}

@media (max-width: 767px) {
  .app-header {
    padding: 0 10px;
  }

  .app-header__title {
    font-size: 14px;
  }
}
</style>
