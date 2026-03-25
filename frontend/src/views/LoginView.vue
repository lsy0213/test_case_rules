<template>
  <div class="login" :style="loginBgStyle">
    <el-form
      ref="formRef"
      :model="loginForm"
      :rules="loginRules"
      label-position="left"
      label-width="0"
      class="login-form"
      @submit.prevent="handleLogin"
    >
      <h3 class="title">测试用例规则生成系统</h3>
      <p class="subtitle">登录</p>

      <el-form-item prop="username">
        <el-input
          v-model="loginForm.username"
          type="text"
          autocomplete="off"
          placeholder="账号"
          size="large"
          :prefix-icon="User"
        />
      </el-form-item>

      <el-form-item prop="password">
        <el-input
          v-model="loginForm.password"
          type="password"
          autocomplete="off"
          placeholder="密码"
          size="large"
          show-password
          :prefix-icon="Lock"
          @keyup.enter="handleLogin"
        />
      </el-form-item>

      <el-form-item prop="code">
        <div class="captcha-row">
          <el-input
            v-model="loginForm.code"
            autocomplete="off"
            placeholder="验证码"
            size="large"
            class="captcha-input"
            :prefix-icon="Picture"
            @keyup.enter="handleLogin"
          />
          <div class="login-code" @click="getCode">
            <img v-if="codeUrl" :src="codeUrl" alt="验证码" title="点击刷新" />
            <span v-else class="code-loading">加载中...</span>
          </div>
        </div>
      </el-form-item>

      <el-form-item>
        <el-checkbox v-model="loginForm.rememberMe">记住我</el-checkbox>
      </el-form-item>

      <el-form-item style="margin-bottom: 0;">
        <el-button
          type="primary"
          size="large"
          :loading="loading"
          style="width: 100%"
          @click="handleLogin"
        >
          <span v-if="!loading">登 录</span>
          <span v-else>登 录 中...</span>
        </el-button>
      </el-form-item>
    </el-form>

    <div class="login-footer">
      <span>测试用例规则生成系统</span>
      <span v-if="allowSelfRegistration" class="register-link">
        ｜ 没有账号？
        <a href="javascript:void(0)" @click.prevent="openRegisterDialog">注册新用户</a>
      </span>
    </div>

    <el-dialog
      v-model="registerDialogVisible"
      title="注册新用户"
      width="420px"
      :close-on-click-modal="false"
    >
      <el-form
        ref="registerFormRef"
        :model="registerForm"
        :rules="registerRules"
        label-width="80px"
      >
        <el-form-item label="用户名" prop="username">
          <el-input v-model="registerForm.username" maxlength="50" />
        </el-form-item>
        <el-form-item label="密码" prop="password">
          <el-input
            v-model="registerForm.password"
            type="password"
            show-password
            autocomplete="new-password"
          />
        </el-form-item>
        <el-form-item label="确认密码" prop="confirmPassword">
          <el-input
            v-model="registerForm.confirmPassword"
            type="password"
            show-password
            autocomplete="new-password"
          />
        </el-form-item>
        <el-form-item label="邮箱">
          <el-input v-model="registerForm.email" placeholder="可选，用于找回密码与通知" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="registerDialogVisible = false">取 消</el-button>
        <el-button type="primary" :loading="loading" @click="handleRegister">
          提 交
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue';
import { useRouter, useRoute } from 'vue-router';
import { ElMessage } from 'element-plus';
import { User, Lock, Picture } from '@element-plus/icons-vue';
import { getCodeImg, login, getAuthOptions } from '@/api/login';

const router = useRouter();
const route = useRoute();
const formRef = ref(null);
const loading = ref(false);
const codeUrl = ref('');
const allowSelfRegistration = ref(false);
const registerDialogVisible = ref(false);

const registerForm = reactive({
  username: '',
  password: '',
  confirmPassword: '',
  email: '',
});

const registerRules = {
  username: [{ required: true, trigger: 'blur', message: '请输入用户名' }],
  password: [{ required: true, trigger: 'blur', message: '请输入密码（至少 6 位）' }],
  confirmPassword: [
    { required: true, trigger: 'blur', message: '请再次输入密码' },
  ],
};

const registerFormRef = ref(null);

const loginForm = reactive({
  username: '',
  password: '',
  code: '',
  uuid: '',
  rememberMe: false,
});

const loginRules = {
  username: [{ required: true, trigger: 'blur', message: '请输入账号' }],
  password: [{ required: true, trigger: 'blur', message: '请输入密码' }],
  code: [{ required: true, trigger: 'blur', message: '请输入验证码' }],
};

// 背景：与 eladmin 风格一致，深色渐变 + 可选背景图
const loginBgStyle = {
  backgroundImage: 'linear-gradient(135deg, #304156 0%, #1f2d3d 50%, #0d1b26 100%)',
};

async function getCode() {
  try {
    const res = await getCodeImg();
    codeUrl.value = res.img;
    loginForm.uuid = res.uuid;
    loginForm.code = '';
  } catch (e) {
    ElMessage.error('验证码加载失败，请刷新页面');
  }
}

async function handleLogin() {
  if (!formRef.value) return;
  await formRef.value.validate(async (valid) => {
    if (!valid) return;
    try {
      loading.value = true;
      const res = await login({
        username: loginForm.username.trim(),
        password: loginForm.password,
        code: loginForm.code.trim(),
        uuid: loginForm.uuid,
      });
      if (res.data && res.data.success) {
        const { token, user } = res.data;
        localStorage.setItem('auth_token', token);
        localStorage.setItem('auth_user', JSON.stringify(user));
        ElMessage.success('登录成功');
        const redirect = route.query.redirect || '/';
        router.push(redirect);
      } else {
        ElMessage.error(res.data?.message || '登录失败');
        getCode();
      }
    } catch (err) {
      console.error(err);
      ElMessage.error(err.response?.data?.message || '登录失败或网络错误');
      getCode();
    } finally {
      loading.value = false;
    }
  });
}

async function openRegisterDialog() {
  if (!allowSelfRegistration.value) {
    ElMessage.warning('当前未开放自助注册，请联系管理员');
    return;
  }
  registerForm.username = '';
  registerForm.password = '';
  registerForm.confirmPassword = '';
  registerForm.email = '';
  registerDialogVisible.value = true;
}

async function handleRegister() {
  if (!registerFormRef.value) return;
  await registerFormRef.value.validate(async (valid) => {
    if (!valid) return;
    if (registerForm.password.length < 6) {
      ElMessage.error('密码长度不能少于 6 位');
      return;
    }
    if (registerForm.password !== registerForm.confirmPassword) {
      ElMessage.error('两次输入的密码不一致');
      return;
    }
    try {
      loading.value = true;
      const res = await fetch('/api/register', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          username: registerForm.username.trim(),
          password: registerForm.password,
          confirm_password: registerForm.confirmPassword,
          email: registerForm.email.trim() || null,
        }),
      });
      const data = await res.json();
      if (!res.ok || !data.success) {
        ElMessage.error(data.message || '注册失败');
        return;
      }
      ElMessage.success('注册成功，请使用新账号登录');
      registerDialogVisible.value = false;
      loginForm.username = registerForm.username.trim();
      loginForm.password = '';
      loginForm.code = '';
      getCode();
    } catch (e) {
      console.error(e);
      ElMessage.error('注册失败或网络错误');
    } finally {
      loading.value = false;
    }
  });
}

onMounted(async () => {
  getCode();
  try {
    const opts = await getAuthOptions();
    allowSelfRegistration.value = !!opts.allow_self_registration;
  } catch (e) {
    console.warn('获取登录配置失败', e);
  }
});
</script>

<style lang="scss" scoped>
.login {
  display: flex;
  flex-direction: column;
  justify-content: center;
  align-items: center;
  min-height: 100vh;
  background-size: cover;
  background-position: center;
}

.login-form {
  border-radius: 8px;
  background: #fff;
  width: 400px;
  padding: 32px 36px 24px;
  box-shadow: 0 4px 24px rgba(0, 0, 0, 0.15);
}

.title {
  margin: 0 auto 8px;
  text-align: center;
  font-size: 22px;
  font-weight: 600;
  color: #303133;
}

.subtitle {
  margin: 0 auto 28px;
  text-align: center;
  font-size: 13px;
  color: #909399;
}

:deep(.el-input__wrapper) {
  padding: 4px 12px;
}

.captcha-row {
  display: flex;
  align-items: center;
  gap: 12px;
  width: 100%;
}

.captcha-input {
  flex: 1;
  min-width: 0;
}

.login-code {
  flex-shrink: 0;
  width: 120px;
  height: 40px;
  border: 1px solid var(--el-border-color);
  border-radius: 4px;
  overflow: hidden;
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
  background: #f5f7fa;

  img {
    width: 100%;
    height: 100%;
    object-fit: fill;
    display: block;
  }
}

.code-loading {
  font-size: 12px;
  color: #909399;
}

.login-footer {
  margin-top: 24px;
  font-size: 12px;
  color: rgba(255, 255, 255, 0.6);
}

.register-link {
  margin-left: 8px;
  a {
    color: #ffd04b;
  }
}
</style>
