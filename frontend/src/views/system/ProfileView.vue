<template>
  <div class="app-container">
    <el-card shadow="hover" class="card">
      <template #header>
        <div class="card-header">
          <span>个人中心</span>
        </div>
      </template>

      <div class="profile-section">
        <div class="avatar-wrap">
          <el-avatar :size="72" class="avatar" :src="avatarImageUrl">
            {{ user?.username?.charAt(0)?.toUpperCase() || '?' }}
          </el-avatar>
          <el-upload
            class="avatar-uploader"
            :show-file-list="false"
            :http-request="handleAvatarUpload"
            accept="image/jpeg,image/png,image/gif,image/webp"
          >
            <el-button size="small" type="primary" :loading="avatarUploading">更换头像</el-button>
          </el-upload>
        </div>
        <div class="info">
          <p><strong>用户名：</strong>{{ user?.username || '—' }}</p>
          <p><strong>角色：</strong>{{ user?.role || '—' }}</p>
          <p v-if="user?.last_login_at"><strong>最后登录：</strong>{{ user.last_login_at }}</p>
        </div>
      </div>

      <el-divider />

      <h4>修改密码</h4>
      <el-form ref="pwdFormRef" :model="pwdForm" :rules="pwdRules" label-width="100px" style="max-width: 400px">
        <el-form-item label="原密码" prop="old_password">
          <el-input v-model="pwdForm.old_password" type="password" show-password placeholder="请输入原密码" />
        </el-form-item>
        <el-form-item label="新密码" prop="new_password">
          <el-input v-model="pwdForm.new_password" type="password" show-password placeholder="请输入新密码" />
        </el-form-item>
        <el-form-item label="确认新密码" prop="confirm_password">
          <el-input v-model="pwdForm.confirm_password" type="password" show-password placeholder="请再次输入新密码" />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" :loading="pwdSubmitting" @click="submitPwd">修改密码</el-button>
        </el-form-item>
      </el-form>
      <p class="muted">修改密码后需重新登录。</p>
    </el-card>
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
.card {
  border-radius: 4px;
  border: 1px solid #e6ebf5;
  box-shadow: 0 1px 4px rgba(0, 21, 41, 0.08);
}

.card-header {
  font-weight: 600;
  font-size: 15px;
  color: #303133;
}

.profile-section {
  display: flex;
  align-items: center;
  gap: 24px;
}

.avatar-wrap .avatar {
  background: #409eff;
  color: #fff;
  font-size: 28px;
}

.info p {
  margin: 6px 0;
}

.muted {
  font-size: 12px;
  color: #909399;
  margin-top: 8px;
}
</style>
