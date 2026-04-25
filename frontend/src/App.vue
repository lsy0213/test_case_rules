<template>
  <el-config-provider namespace="el">
    <router-view />
  </el-config-provider>
</template>

<script setup>
import { initSiteInfo } from '@/composables/useSiteInfo';

initSiteInfo();
</script>

<style>
/* 全局样式在 main.js 中通过 index.scss 引入 */
</style>
