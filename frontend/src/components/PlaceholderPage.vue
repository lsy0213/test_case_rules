<template>
  <div class="app-container placeholder-page">
    <el-card shadow="hover">
      <template #header>
        <span>{{ title }}</span>
      </template>
      <p class="desc">{{ description }}</p>
      <el-empty v-if="showEmpty" description="功能开发中，敬请期待" />
    </el-card>
  </div>
</template>

<script setup>
defineProps({
  title: { type: String, default: '页面' },
  description: { type: String, default: '' },
  showEmpty: { type: Boolean, default: true },
});
</script>

<style scoped>
.placeholder-page .desc {
  color: #606266;
  margin-bottom: 16px;
}
</style>
