<template>
  <div class="page-container home-view">
    <PageHeader title="AISSPRO · AI智能选址系统" description="Sprint 1 垂直切片 MVP —— 选址评估链路前端" />

    <el-alert class="home-view__alert" type="info" show-icon :closable="false">
      <template #title>数据来源声明</template>
      <div>
        本演示所用点位与评分来自 A4 生成的合成数据（SYNTHETIC DATA / data_source=FIXTURE），甲方真实业务数据尚未提供；
        评分结果不代表真实经营结论。前端不 mock 后端接口，后端未就绪时页面展示真实错误提示。
      </div>
    </el-alert>

    <el-row :gutter="12">
      <el-col :xs="24" :sm="12" :md="8">
        <div class="card-block home-view__card" @click="go('/location/evaluate')">
          <h3 class="home-view__card-title">选址评估</h3>
          <p class="text-muted">
            填写业态、坐标、半径、预算与 5 维权重 → 提交评估 → 地图标注候选点位 → 雷达图与贡献度图 → 保存方案。
          </p>
          <el-button type="primary" plain>进入</el-button>
        </div>
      </el-col>

      <el-col :xs="24" :sm="12" :md="8">
        <div class="card-block home-view__card" @click="go('/location/plans')">
          <h3 class="home-view__card-title">方案与对比</h3>
          <p class="text-muted">查看已保存方案（US-025），选择 2–5 个方案进行评分对比（US-024），支持取消收藏。</p>
          <el-button type="primary" plain>进入</el-button>
        </div>
      </el-col>

      <el-col :xs="24" :sm="24" :md="8">
        <div class="card-block">
          <h3 class="home-view__card-title">本迭代范围</h3>
          <ul class="home-view__list">
            <li>V4 切片：工程骨架 / 请求封装 / 契约类型 / 评估页 / 方案对比</li>
            <li>数据看板、竞品分析、报告中心、管理后台：US-030+ / US-040+ / US-050+ / US-060+，本迭代外</li>
            <li>移动端适配：基准断点 768px（评审问题 4）</li>
          </ul>
        </div>
      </el-col>
    </el-row>
  </div>
</template>

<script setup lang="ts">
import { useRouter } from 'vue-router'
import PageHeader from '@/components/common/PageHeader.vue'

const router = useRouter()

function go(path: string): void {
  void router.push(path)
}
</script>

<style scoped>
.home-view__alert {
  margin-bottom: 12px;
}

.home-view__card {
  cursor: pointer;
  transition: box-shadow 0.2s;
}

.home-view__card:hover {
  box-shadow: 0 4px 14px rgb(0 0 0 / 10%);
}

.home-view__card-title {
  margin: 0 0 8px;
  font-size: 16px;
}

.home-view__list {
  margin: 0;
  padding-left: 18px;
  color: #606266;
  font-size: 13px;
  line-height: 1.9;
}
</style>
