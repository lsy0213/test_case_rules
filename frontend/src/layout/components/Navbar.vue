<template>
  <div class="navbar">
    <Hamburger
      :is-active="!isCollapse"
      class="hamburger-container"
      @toggle-click="toggleSideBar"
    />
    <Breadcrumb class="breadcrumb-container" />
    <div class="right-menu">
      <el-dropdown class="avatar-container right-menu-item hover-effect" trigger="click">
        <div class="avatar-wrapper">
          <el-avatar v-if="currentUser?.avatar_url" :size="28" :src="currentUser.avatar_url" class="user-avatar-img" />
          <el-icon v-else class="user-avatar"><User /></el-icon>
          <span class="user-name">{{ currentUser?.username || '未登录' }}</span>
          <el-icon><ArrowDown /></el-icon>
        </div>
        <template #dropdown>
          <el-dropdown-menu>
            <el-dropdown-item v-if="currentUser" @click="goProfile">
              个人中心
            </el-dropdown-item>
            <el-dropdown-item v-if="currentUser" divided @click="handleLogout">
              退出登录
            </el-dropdown-item>
            <el-dropdown-item v-else @click="goLogin">
              去登录
            </el-dropdown-item>
          </el-dropdown-menu>
        </template>
      </el-dropdown>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted, onUnmounted } from 'vue';
import { useRouter } from 'vue-router';
import { User, ArrowDown } from '@element-plus/icons-vue';
import Hamburger from '@/components/Hamburger.vue';
import Breadcrumb from '@/components/Breadcrumb.vue';
import { useSidebar } from '../useSidebar';
import http from '@/api/http';
import { resetBatchImportState } from '@/composables/useBatchImport';

const router = useRouter();
const { isCollapse, toggleSideBar } = useSidebar();
const currentUser = ref(null);

function loadUser() {
  const userStr = localStorage.getItem('auth_user');
  if (userStr) {
    try {
      currentUser.value = JSON.parse(userStr);
    } catch {
      currentUser.value = null;
    }
  } else {
    currentUser.value = null;
  }
}

function goLogin() {
  router.push({ name: 'login' });
}

function goProfile() {
  router.push({ name: 'profile' });
}

async function handleLogout() {
  try {
    await http.post('/api/logout');
  } catch (e) {
    console.error(e);
  } finally {
    resetBatchImportState();
    localStorage.removeItem('auth_token');
    localStorage.removeItem('auth_user');
    currentUser.value = null;
    router.push({ name: 'login' });
  }
}

function onUserUpdated() {
  loadUser();
}

onMounted(() => {
  loadUser();
  window.addEventListener('user-updated', onUserUpdated);
});

onUnmounted(() => {
  window.removeEventListener('user-updated', onUserUpdated);
});
</script>

<style lang="scss" scoped>
.navbar {
  height: 50px;
  overflow: hidden;
  position: relative;
  background: #fff;
  box-shadow: 0 1px 4px rgba(0, 21, 41, 0.08);

  .hamburger-container {
    line-height: 46px;
    height: 100%;
    float: left;
    cursor: pointer;
    transition: background 0.3s;
  }

  .breadcrumb-container {
    float: left;
  }

  .right-menu {
    float: right;
    height: 100%;
    line-height: 50px;

    .right-menu-item {
      display: inline-block;
      padding: 0 12px;
      height: 100%;
      font-size: 14px;
      color: #5a5e66;
      vertical-align: middle;

      &.hover-effect {
        cursor: pointer;
        transition: background 0.3s;
        &:hover {
          background: rgba(0, 0, 0, 0.025);
        }
      }
    }

    .avatar-container {
      .avatar-wrapper {
        display: flex;
        align-items: center;
        gap: 8px;

        .user-avatar-img {
          flex-shrink: 0;
        }

        .user-avatar {
          font-size: 22px;
          color: #409eff;
        }

        .user-name {
          font-size: 14px;
          color: #303133;
          max-width: 120px;
          overflow: hidden;
          text-overflow: ellipsis;
          white-space: nowrap;
        }
      }
    }
  }
}
</style>
