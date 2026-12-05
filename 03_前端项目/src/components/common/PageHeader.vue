<template>
  <div class="page-header">
    <div>
      <h2 class="page-header__title">{{ title }}</h2>
      <p v-if="description" class="page-header__desc">{{ description }}</p>
    </div>
    <div class="page-header__extra">
      <slot name="extra" />
    </div>
  </div>
</template>

<script setup lang="ts">
interface Props {
  title: string
  description?: string
}

withDefaults(defineProps<Props>(), {
  description: '',
})
</script>

<style scoped>
.page-header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 12px;
}

.page-header__title {
  margin: 0;
  font-size: 18px;
  font-weight: 600;
}

.page-header__desc {
  margin: 4px 0 0;
  color: #909399;
  font-size: 12px;
}

@media (max-width: 767px) {
  .page-header {
    flex-direction: column;
  }

  .page-header__title {
    font-size: 16px;
  }
}
</style>
