<template>
  <div class="app-container profile-page">
    <!-- 页头 -->
    <div class="profile-header">
      <div class="profile-header__title">
        <h2 class="profile-header__h2">个人中心</h2>
        <p class="profile-header__sub">查看账号基础信息，更换头像或修改登录密码</p>
      </div>
    </div>

    <!-- 基本信息卡 -->
    <div class="neon-card neon-card--profile">
      <div class="neon-card__border" aria-hidden="true" />
      <div class="neon-card__surface neon-card__surface--profile">
        <header class="profile-section__header profile-section__header--blue">
          <span class="profile-section__title">基本信息</span>
        </header>

        <div class="profile-body">
          <div class="profile-avatar-wrap">
            <el-avatar :size="88" class="profile-avatar" :src="avatarImageUrl">
              {{ user?.username?.charAt(0)?.toUpperCase() || '?' }}
            </el-avatar>
            <el-upload
              class="profile-avatar-uploader"
              :show-file-list="false"
              :http-request="handleAvatarUpload"
              accept="image/jpeg,image/png,image/gif,image/webp"
            >
              <el-button
                size="small"
                type="primary"
                plain
                :loading="avatarUploading"
              >
                更换头像
              </el-button>
            </el-upload>
            <p class="profile-avatar-hint">支持 jpg / png / gif / webp，≤2MB</p>
          </div>

          <div class="profile-fields">
            <div class="profile-field">
              <span class="profile-field__label">用户名</span>
              <span class="profile-field__value">{{ user?.username || '—' }}</span>
            </div>
            <div class="profile-field">
              <span class="profile-field__label">角色</span>
              <span class="profile-field__value">
                <el-tag
                  v-if="user?.role"
                  :type="user.role === 'admin' ? 'danger' : 'primary'"
                  size="small"
                  effect="light"
                >
                  {{ user.role }}
                </el-tag>
                <span v-else>—</span>
              </span>
            </div>
            <div v-if="user?.email" class="profile-field">
              <span class="profile-field__label">邮箱</span>
              <span class="profile-field__value">{{ user.email }}</span>
            </div>
            <div v-if="user?.last_login_at" class="profile-field">
              <span class="profile-field__label">最后登录</span>
              <span class="profile-field__value profile-field__value--muted">
                {{ user.last_login_at }}
              </span>
            </div>
            <div v-if="user?.created_at" class="profile-field">
              <span class="profile-field__label">创建时间</span>
              <span class="profile-field__value profile-field__value--muted">
                {{ user.created_at }}
              </span>
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- 修改密码卡 -->
    <div class="neon-card neon-card--profile">
      <div class="neon-card__border" aria-hidden="true" />
      <div class="neon-card__surface neon-card__surface--profile">
        <header class="profile-section__header profile-section__header--lavender">
          <span class="profile-section__title">修改密码</span>
          <span class="profile-section__hint">修改后需重新登录</span>
        </header>

        <div class="profile-body profile-body--form">
          <el-form
            ref="pwdFormRef"
            :model="pwdForm"
            :rules="pwdRules"
            label-width="110px"
            class="profile-pwd-form"
          >
            <el-form-item label="原密码" prop="old_password">
              <el-input
                v-model="pwdForm.old_password"
                type="password"
                show-password
                placeholder="请输入原密码"
              />
            </el-form-item>
            <el-form-item label="新密码" prop="new_password">
              <el-input
                v-model="pwdForm.new_password"
                type="password"
                show-password
                placeholder="至少 6 位"
              />
            </el-form-item>
            <el-form-item label="确认新密码" prop="confirm_password">
              <el-input
                v-model="pwdForm.confirm_password"
                type="password"
                show-password
                placeholder="请再次输入新密码"
              />
            </el-form-item>
            <el-form-item label=" ">
              <el-button
                type="primary"
                :loading="pwdSubmitting"
                @click="submitPwd"
              >
                修改密码
              </el-button>
            </el-form-item>
          </el-form>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, reactive, computed, onMounted } from 'vue';
import { ElMessage } from 'element-plus';
import http from '@/api/http';

const user = ref(null);
const pwdFormRef = ref(null);
const pwdSubmitting = ref(false);
const avatarUploading = ref(false);
const pwdForm = reactive({
  old_password: '',
  new_password: '',
  confirm_password: '',
});

const pwdRules = {
  old_password: [{ required: true, message: '请输入原密码', trigger: 'blur' }],
  new_password: [
    { required: true, message: '请输入新密码', trigger: 'blur' },
    { min: 6, message: '密码长度至少 6 位', trigger: 'blur' },
  ],
  confirm_password: [
    { required: true, message: '请确认新密码', trigger: 'blur' },
    {
      validator: (rule, val, cb) => {
        if (val !== pwdForm.new_password) cb(new Error('两次输入不一致'));
        else cb();
      },
      trigger: 'blur',
    },
  ],
};

const avatarImageUrl = computed(() => {
  const url = user.value?.avatar_url;
  if (!url) return '';
  if (url.startsWith('http')) return url;
  return url;
});

function loadUser() {
  const userStr = localStorage.getItem('auth_user');
  if (userStr) {
    try {
      user.value = JSON.parse(userStr);
    } catch {
      user.value = null;
    }
  } else {
    user.value = null;
  }
}

async function handleAvatarUpload({ file }) {
  if (!file) return;
  const isImage = ['image/jpeg', 'image/png', 'image/gif', 'image/webp'].includes(file.type);
  if (!isImage) {
    ElMessage.warning('请选择 jpg、png、gif 或 webp 图片');
    return;
  }
  if (file.size > 2 * 1024 * 1024) {
    ElMessage.warning('图片大小不能超过 2MB');
    return;
  }
  try {
    avatarUploading.value = true;
    const form = new FormData();
    form.append('file', file);
    const res = await http.post('/api/users/avatar', form);
    if (res.data?.success && res.data.avatar_url) {
      if (user.value) user.value.avatar_url = res.data.avatar_url;
      localStorage.setItem('auth_user', JSON.stringify(user.value));
      window.dispatchEvent(new CustomEvent('user-updated'));
      ElMessage.success('头像已更新');
    } else {
      ElMessage.error(res.data?.message || '上传失败');
    }
  } catch (err) {
    ElMessage.error(err.response?.data?.message || '上传失败');
  } finally {
    avatarUploading.value = false;
  }
}

async function submitPwd() {
  if (!pwdFormRef.value) return;
  await pwdFormRef.value.validate(async (valid) => {
    if (!valid) return;
    try {
      pwdSubmitting.value = true;
      await http.post('/api/users/change-password', {
        old_password: pwdForm.old_password,
        new_password: pwdForm.new_password,
      });
      ElMessage.success('修改成功，请重新登录');
      const { resetBatchImportState } = await import('@/composables/useBatchImport');
      resetBatchImportState();
      localStorage.removeItem('auth_token');
      localStorage.removeItem('auth_user');
      window.location.href = '/#/login';
    } catch (err) {
      console.error(err);
      ElMessage.error(err.response?.data?.message || '接口未就绪或请求失败');
    } finally {
      pwdSubmitting.value = false;
    }
  });
}

onMounted(loadUser);
</script>

<style lang="scss" scoped>
.profile-page {
  max-width: 960px;
  margin: 0 auto;
  padding: 10px 6px 28px;
  background:
    radial-gradient(ellipse 80% 40% at 10% 0%, rgba(120, 170, 242, 0.1), transparent 60%),
    radial-gradient(ellipse 70% 35% at 95% 100%, rgba(168, 164, 230, 0.08), transparent 60%),
    radial-gradient(ellipse 55% 30% at 50% 130%, rgba(123, 203, 192, 0.06), transparent 60%);
  border-radius: 18px;
}

/* ========== 页头 ========== */
.profile-header {
  padding: 4px 6px 18px;
}

.profile-header__title {
  display: flex;
  flex-direction: column;
  gap: 4px;
  min-width: 0;
}

.profile-header__h2 {
  margin: 0;
  font-size: 20px;
  font-weight: 700;
  color: #1f2937;
  letter-spacing: 0.2px;
}

.profile-header__sub {
  margin: 4px 0 0;
  font-size: 13px;
  color: #7a869a;
  line-height: 1.5;
}

/* ========== 磨砂玻璃卡（与系统配置 / 统计看板一致） ========== */
.neon-card--profile {
  position: relative;
  width: 100%;
  border-radius: 1rem;
  filter: drop-shadow(0 12px 40px rgba(48, 65, 86, 0.1));
}

.neon-card--profile + .neon-card--profile {
  margin-top: 20px;
}

.neon-card--profile .neon-card__border {
  overflow: hidden;
  pointer-events: none;
  position: absolute;
  z-index: 0;
  inset: 0;
  border-radius: inherit;
  background-image: linear-gradient(
    145deg,
    hsl(210, 40%, 92%),
    hsl(210, 25%, 98%) 55%,
    hsl(210, 35%, 90%)
  );
}

.neon-card__surface--profile {
  position: relative;
  z-index: 1;
  margin: 1px;
  border-radius: calc(1rem - 1px);
  background-color: rgba(255, 255, 255, 0.82);
  backdrop-filter: blur(18px);
  -webkit-backdrop-filter: blur(18px);
  background-image:
    radial-gradient(at 92% 8%, hsla(210, 100%, 99%, 0.95) 0%, transparent 45%),
    radial-gradient(at 8% 92%, hsla(210, 80%, 97%, 0.75) 0%, transparent 48%),
    radial-gradient(at 50% 120%, hsla(210, 100%, 50%, 0.06) 0%, transparent 42%);
  box-shadow:
    0 1px 0 rgba(255, 255, 255, 0.95) inset,
    0 -1px 0 hsla(210, 100%, 50%, 0.08) inset,
    0 10px 28px rgba(48, 65, 86, 0.07);
  padding: 4px 4px 8px;
}

/* ========== 段标题（带左侧彩色 accent bar） ========== */
.profile-section__header {
  position: relative;
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 18px 22px 10px;
}

.profile-section__header::before {
  content: '';
  position: absolute;
  left: 10px;
  top: 50%;
  transform: translateY(-50%);
  width: 3px;
  height: 16px;
  border-radius: 2px;
}

.profile-section__header--blue::before {
  background: linear-gradient(180deg, #78aaf2 0%, #7bcbc0 100%);
}
.profile-section__header--lavender::before {
  background: linear-gradient(180deg, #a8a4e6 0%, #c3dcf8 100%);
}

.profile-section__title {
  font-size: 15px;
  font-weight: 700;
  color: #1f2937;
  letter-spacing: 0.2px;
}

.profile-section__hint {
  font-size: 12px;
  color: #97a3b7;
  letter-spacing: 0.2px;
}

/* ========== 正文 ========== */
.profile-body {
  display: flex;
  align-items: flex-start;
  gap: 32px;
  padding: 10px 22px 24px;
}

.profile-body--form {
  justify-content: center;
  padding: 14px 22px 28px;
}

/* ========== 左侧头像区 ========== */
.profile-avatar-wrap {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 10px;
  min-width: 130px;
  padding-top: 4px;
}

.profile-avatar-wrap :deep(.profile-avatar) {
  background: linear-gradient(135deg, #78aaf2 0%, #a8a4e6 100%);
  color: #fff;
  font-size: 32px;
  font-weight: 600;
  box-shadow: 0 6px 16px rgba(120, 170, 242, 0.3);
  border: 2px solid rgba(255, 255, 255, 0.8);
}

.profile-avatar-hint {
  margin: 0;
  font-size: 11px;
  color: #97a3b7;
  text-align: center;
  line-height: 1.5;
}

/* ========== 右侧信息字段 ========== */
.profile-fields {
  flex: 1;
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 14px 28px;
  min-width: 0;
}

.profile-field {
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding: 10px 14px;
  background: rgba(195, 220, 248, 0.14);
  border: 1px solid rgba(120, 170, 242, 0.12);
  border-radius: 10px;
  transition: background-color 0.18s ease, border-color 0.18s ease;
}

.profile-field:hover {
  background: rgba(195, 220, 248, 0.22);
  border-color: rgba(120, 170, 242, 0.25);
}

.profile-field__label {
  font-size: 11px;
  color: #97a3b7;
  letter-spacing: 0.4px;
  text-transform: uppercase;
}

.profile-field__value {
  font-size: 14px;
  font-weight: 600;
  color: #344054;
  line-height: 1.4;
  word-break: break-all;
}

.profile-field__value--muted {
  font-weight: 500;
  color: #5f6b7a;
  font-family: 'JetBrains Mono', 'SFMono-Regular', Consolas, monospace;
  font-size: 13px;
}

/* ========== 密码表单 ========== */
.profile-pwd-form {
  width: 100%;
  max-width: 460px;
}

.profile-pwd-form :deep(.el-form-item__label) {
  color: #5f6b7a;
  font-weight: 500;
}

/* ========== 响应式 ========== */
@media (max-width: 768px) {
  .profile-body {
    flex-direction: column;
    align-items: stretch;
    gap: 18px;
  }
  .profile-avatar-wrap {
    flex-direction: row;
    justify-content: flex-start;
    min-width: 0;
  }
  .profile-avatar-hint {
    text-align: left;
  }
  .profile-fields {
    grid-template-columns: minmax(0, 1fr);
  }
  .profile-pwd-form :deep(.el-form-item__label) {
    width: auto !important;
    text-align: left;
  }
}
</style>
