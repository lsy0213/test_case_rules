<template>
  <div class="sidebar-container">
    <Logo />
    <el-scrollbar wrap-class="scrollbar-wrapper">
      <el-menu
        :default-active="activeMenu"
        :collapse="isCollapse"
        :background-color="variables.menuBg"
        :text-color="variables.menuText"
        :active-text-color="variables.menuActiveText"
        :collapse-transition="false"
        mode="vertical"
        router
      >
        <!-- 工作台 -->
        <el-menu-item index="/">
          <el-icon><HomeFilled /></el-icon>
          <template #title>工作台</template>
        </el-menu-item>

        <!-- 统计看板 -->
        <el-menu-item index="/dashboard/board">
          <el-icon><Histogram /></el-icon>
          <template #title>统计看板</template>
        </el-menu-item>

        <!-- 题目与规则 -->
        <el-sub-menu index="problems-group">
          <template #title>
            <el-icon><Document /></el-icon>
            <span>题目与规则</span>
          </template>
          <el-menu-item index="/problems">题目列表</el-menu-item>
          <el-menu-item index="/problems/drafts">我的草稿</el-menu-item>
          <el-menu-item index="/problems/parse">批量解析新题</el-menu-item>
        </el-sub-menu>

        <!-- 规则模板 -->
        <el-sub-menu index="templates-group">
          <template #title>
            <el-icon><Collection /></el-icon>
            <span>规则模板</span>
          </template>
          <el-menu-item index="/templates">模板库</el-menu-item>
          <el-menu-item index="/templates/create">新建模板</el-menu-item>
        </el-sub-menu>

        <!-- 规则校验 -->
        <el-sub-menu index="validation-group">
          <template #title>
            <el-icon><CircleCheck /></el-icon>
            <span>规则校验</span>
          </template>
          <el-menu-item index="/validation">校验记录</el-menu-item>
        </el-sub-menu>

        <!-- 导出与版本 -->
        <el-sub-menu index="version-group">
          <template #title>
            <el-icon><Histogram /></el-icon>
            <span>导出与版本</span>
          </template>
          <el-menu-item index="/versions">版本历史</el-menu-item>
          <el-menu-item index="/exports">导出记录</el-menu-item>
        </el-sub-menu>

        <!-- 内容组织 -->
        <el-sub-menu index="content-group">
          <template #title>
            <el-icon><Files /></el-icon>
            <span>内容组织</span>
          </template>
          <el-menu-item v-if="isAdmin" index="/system/subjects">学科管理</el-menu-item>
          <el-menu-item v-if="isAdmin || isCourseLead" index="/system/chapters">章节 / 知识点</el-menu-item>
        </el-sub-menu>

        <!-- 系统 -->
        <el-sub-menu index="system-group">
          <template #title>
            <el-icon><Setting /></el-icon>
            <span>系统</span>
          </template>
          <el-menu-item index="/system/logs">操作日志</el-menu-item>
          <el-menu-item v-if="isAdmin" index="/system/users">用户管理</el-menu-item>
          <el-menu-item v-if="isAdmin" index="/system/configs">系统配置</el-menu-item>
          <el-menu-item index="/system/profile">个人中心</el-menu-item>
          <el-menu-item index="/system/help">使用说明</el-menu-item>
        </el-sub-menu>
      </el-menu>
    </el-scrollbar>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue';
import { useRoute } from 'vue-router';
import {
  HomeFilled,
  Document,
  Collection,
  CircleCheck,
  Histogram,
  Setting,
  Files,
} from '@element-plus/icons-vue';
import Logo from './Logo.vue';
import { useSidebar } from '../../useSidebar';

const route = useRoute();
const { isCollapse } = useSidebar();
const currentUser = ref(null);

// 高亮当前路由所在的一级或二级菜单项（详情页如 /problems/1 高亮为 /problems）
const activeMenu = computed(() => {
  const path = route.path;
  if (path.startsWith('/problems/drafts')) return '/problems/drafts';
  if (path.startsWith('/problems/') && path !== '/problems/parse') return '/problems';
  if (path.startsWith('/templates/') && path !== '/templates/create') return '/templates';
  if (path.startsWith('/validation/')) return '/validation';
  if (path.startsWith('/system/users')) return '/system/users';
  if (path.startsWith('/system/configs')) return '/system/configs';
  if (path.startsWith('/system/subjects')) return '/system/subjects';
  if (path.startsWith('/system/chapters')) return '/system/chapters';
  return path || '/';
});

const variables = {
  menuBg: '#304156',
  menuText: '#bfcbd9',
  menuActiveText: '#409eff',
};

const isAdmin = computed(() => currentUser.value?.role === 'admin');
const isCourseLead = computed(() => currentUser.value?.role === 'course_lead');

function loadUser() {
  const userStr = localStorage.getItem('auth_user');
  if (!userStr) {
    currentUser.value = null;
    return;
  }
  try {
    currentUser.value = JSON.parse(userStr);
  } catch {
    currentUser.value = null;
  }
}

onMounted(() => {
  loadUser();
});
</script>

<style lang="scss" scoped>
.sidebar-container {
  height: 100%;
  background-color: #304156;

  :deep(.el-menu) {
    border: none;
    height: 100%;
    width: 100% !important;
  }

  :deep(.el-menu-item),
  :deep(.el-sub-menu__title) {
    color: #bfcbd9;
  }

  :deep(.el-menu-item:hover),
  :deep(.el-sub-menu__title:hover),
  :deep(.el-menu-item.is-active) {
    background-color: #263445 !important;
    color: #409eff;
  }

  :deep(.el-sub-menu .el-menu-item) {
    min-width: auto;
    padding-left: 50px !important;
  }

  :deep(.el-scrollbar) {
    height: calc(100% - 50px);
  }

  :deep(.scrollbar-wrapper) {
    overflow-x: hidden !important;
  }
}
</style>
