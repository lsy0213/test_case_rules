<template>
  <el-breadcrumb class="app-breadcrumb" separator="/">
    <el-breadcrumb-item v-for="(item, index) in levelList" :key="index">
      <span v-if="index === levelList.length - 1" class="no-redirect">
        {{ item.meta?.title || item.name }}
      </span>
      <router-link v-else :to="item.path || '/'">
        {{ item.meta?.title || item.name }}
      </router-link>
    </el-breadcrumb-item>
  </el-breadcrumb>
</template>

<script setup>
import { computed } from 'vue';
import { useRoute } from 'vue-router';

const route = useRoute();

const levelList = computed(() => {
  const matched = route.matched.filter((item) => item.meta?.title);
  if (route.path === '/' || !matched.length) {
    return [{ path: '/', meta: { title: '首页' } }];
  }
  return [{ path: '/', meta: { title: '首页' } }, ...matched];
});
</script>

<style lang="scss" scoped>
.app-breadcrumb.el-breadcrumb {
  display: inline-block;
  font-size: 14px;
  line-height: 50px;
  margin-left: 8px;
}

.no-redirect {
  color: #97a8be;
  cursor: text;
}
</style>
