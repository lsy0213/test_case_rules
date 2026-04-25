<template>
  <div class="sidebar-logo-container" :class="{ collapse: isCollapse }">
    <router-link class="sidebar-logo-link" to="/">
      <h1 class="sidebar-title">{{ title }}</h1>
    </router-link>
  </div>
</template>

<script setup>
import { useSidebar } from '../../useSidebar';
import { useSiteInfo } from '@/composables/useSiteInfo';

const { isCollapse } = useSidebar();
const { siteName: title } = useSiteInfo();
</script>

<style lang="scss" scoped>
.sidebar-logo-container {
  position: relative;
  width: 100%;
  height: 50px;
  line-height: 50px;
  text-align: center;
  overflow: hidden;

  .sidebar-logo-link {
    height: 100%;
    width: 100%;
    display: flex;
    align-items: center;
    justify-content: center;
  }

  .sidebar-title {
    display: inline-block;
    margin: 0;
    color: #fff;
    font-weight: 600;
    font-size: 16px;
    font-family: Avenir, Helvetica Neue, Arial, Helvetica, sans-serif;
    white-space: nowrap;
  }

  &.collapse .sidebar-title {
    display: none;
  }
}
</style>
