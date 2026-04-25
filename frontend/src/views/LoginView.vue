<template>
  <div class="login">
    <div class="neon-card ui-panel-enter">
      <div class="neon-card__border" aria-hidden="true" />
      <div class="neon-card__surface">
        <el-form
          ref="formRef"
          :model="loginForm"
          :rules="loginRules"
          label-position="left"
          label-width="0"
          class="neon-card__form"
          @submit.prevent="handleLogin"
        >
          <div class="neon-card__title-block">
            <span class="neon-card__title">
              测试用例<span class="neon-card__title-brand">规则</span>生成系统
            </span>
            <p class="neon-card__paragraph">登录后即可使用规则生成、模板与校验</p>
          </div>
          <hr class="neon-card__line" />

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
              <div class="login-code ui-captcha-tap" @click="getCode">
                <img v-if="codeUrl" :src="codeUrl" alt="验证码" title="点击刷新" />
                <span v-else class="code-loading">加载中...</span>
              </div>
            </div>
          </el-form-item>

          <el-form-item>
            <el-checkbox v-model="loginForm.rememberMe">记住我</el-checkbox>
          </el-form-item>

          <el-form-item class="neon-card__submit-wrap">
            <el-button
              class="neon-submit"
              size="large"
              :loading="loading"
              @click="handleLogin"
            >
              <span v-if="!loading">登 录</span>
              <span v-else>登 录 中...</span>
            </el-button>
          </el-form-item>
        </el-form>
      </div>
    </div>

    <div class="login-footer">
      <span>{{ siteName }}</span>
      <span v-if="allowSelfRegistration" class="register-link">
        ｜ 没有账号？
        <a href="javascript:void(0)" @click.prevent="openRegisterDialog">注册新用户</a>
      </span>
    </div>

    <el-dialog
      v-model="registerDialogVisible"
      width="440px"
      :close-on-click-modal="false"
      class="neon-register-dialog"
      align-center
      destroy-on-close
      :show-close="false"
    >
      <div class="neon-card neon-card--dialog">
        <button type="button" class="neon-dialog-close" aria-label="关闭" @click="registerDialogVisible = false">
          ×
        </button>
        <div class="neon-card__border" aria-hidden="true" />
        <div class="neon-card__surface neon-card__surface--dialog">
          <div class="neon-card__title-block">
            <span class="neon-card__title">注册新用户</span>
            <p class="neon-card__paragraph">创建账号后即可登录系统</p>
          </div>
          <hr class="neon-card__line" />
          <el-form
            ref="registerFormRef"
            :model="registerForm"
            :rules="registerRules"
            label-position="top"
            label-width="0"
            class="neon-register-form"
          >
            <el-form-item label="用户名" prop="username">
              <el-input v-model="registerForm.username" maxlength="50" size="large" />
            </el-form-item>
            <el-form-item label="密码" prop="password">
              <el-input
                v-model="registerForm.password"
                type="password"
                show-password
                autocomplete="new-password"
                size="large"
              />
            </el-form-item>
            <el-form-item label="确认密码" prop="confirmPassword">
              <el-input
                v-model="registerForm.confirmPassword"
                type="password"
                show-password
                autocomplete="new-password"
                size="large"
              />
            </el-form-item>
            <el-form-item label="邮箱">
              <el-input
                v-model="registerForm.email"
                placeholder="可选，用于找回密码与通知"
                size="large"
              />
            </el-form-item>
          </el-form>
          <div class="neon-dialog-footer">
            <el-button class="neon-dialog-footer__ghost" size="large" @click="registerDialogVisible = false">
              取 消
            </el-button>
            <el-button class="neon-submit neon-submit--inline" size="large" :loading="loading" @click="handleRegister">
              提 交
            </el-button>
          </div>
        </div>
      </div>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue';
import { useRouter, useRoute } from 'vue-router';
import { ElMessage } from 'element-plus';
import { User, Lock, Picture } from '@element-plus/icons-vue';
import { getCodeImg, login, getAuthOptions } from '@/api/login';
import { useSiteInfo } from '@/composables/useSiteInfo';
import { resetBatchImportState } from '@/composables/useBatchImport';

const router = useRouter();
const route = useRoute();
const formRef = ref(null);
const loading = ref(false);
const codeUrl = ref('');
const allowSelfRegistration = ref(false);
const { siteName } = useSiteInfo();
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
        resetBatchImportState();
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
  if (!localStorage.getItem('auth_token')) {
    resetBatchImportState();
  }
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
/* 亮色主题：与系统 Element 主色 #409EFF、侧栏 slate #304156 协调；浅色描边 + 磨砂玻璃 */
.login {
  /* 页级变量：页脚等与卡片兄弟节点也可使用 */
  --neon-primary: #409eff;
  --neon-primary-dark: #337ecc;

  display: flex;
  flex-direction: column;
  justify-content: center;
  align-items: center;
  min-height: 100vh;
  padding: 1.5rem 1rem;
  background-color: #f0f5fc;
  background-image:
    radial-gradient(ellipse 100% 70% at 50% -15%, hsla(210, 100%, 97%, 1) 0%, transparent 55%),
    radial-gradient(ellipse 80% 50% at 100% 10%, hsla(210, 90%, 96%, 0.9) 0%, transparent 45%),
    radial-gradient(ellipse 70% 45% at 0% 90%, hsla(210, 55%, 94%, 0.85) 0%, transparent 50%),
    radial-gradient(at 80% 85%, hsla(210, 100%, 50%, 0.07) 0%, transparent 45%),
    linear-gradient(165deg, #f7fbff 0%, #eef4fc 42%, #f2f7fd 100%);
  background-size: cover;
  background-position: center;
}

.neon-card {
  --neon-white: #ffffff;
  --neon-black: #303133;
  --neon-paragraph: #606266;
  --neon-line: rgba(48, 65, 86, 0.14);
  --neon-primary: #409eff;
  --neon-primary-dark: #337ecc;
  --neon-slate: #304156;

  position: relative;
  width: 100%;
  max-width: 26rem;
  border-radius: 1rem;
  filter: drop-shadow(0 12px 40px rgba(48, 65, 86, 0.1));
}

.neon-card__border {
  overflow: hidden;
  pointer-events: none;
  position: absolute;
  z-index: 0;
  inset: 0;
  border-radius: inherit;
  background-image: linear-gradient(145deg, hsl(210, 40%, 92%), hsl(210, 25%, 98%) 55%, hsl(210, 35%, 90%));
}

.neon-card__surface {
  position: relative;
  z-index: 1;
  display: flex;
  flex-direction: column;
  gap: 1rem;
  margin: 1px;
  padding: 1.25rem 1.25rem 1rem;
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
}

.neon-card__form {
  display: flex;
  flex-direction: column;
  gap: 0.35rem;
}

.neon-card__title-block {
  text-align: center;
}

.neon-card__title {
  display: block;
  font-size: 1rem;
  font-weight: 600;
  color: var(--neon-black);
  line-height: 1.35;
}

/* 标题中强调「规则」，与按钮同色系 */
.neon-card__title-brand {
  color: #5a8a94;
}

.neon-card__paragraph {
  margin: 0.35rem auto 0;
  max-width: 95%;
  font-size: 0.75rem;
  line-height: 1.45;
  color: var(--neon-paragraph);
}

.neon-card__line {
  width: 100%;
  height: 1px;
  margin: 0.15rem 0 0.25rem;
  border: none;
  background-color: var(--neon-line);
}

.neon-card__submit-wrap {
  margin-bottom: 0 !important;
  margin-top: 0.35rem;
}

:deep(.neon-card__form .el-form-item) {
  margin-bottom: 14px;
}

:deep(.neon-card__form .el-input__wrapper) {
  padding: 4px 12px;
  background-color: #f5f7fa;
  box-shadow: 0 0 0 1px #e4e7ed inset;
  transition: box-shadow 0.2s ease;
}

:deep(.neon-card__form .el-input__wrapper:hover) {
  box-shadow: 0 0 0 1px #dcdfe6 inset;
}

:deep(.neon-card__form .el-input__wrapper.is-focus) {
  box-shadow: 0 0 0 1px var(--neon-primary) inset;
}

:deep(.neon-card__form .el-input__inner) {
  color: var(--neon-black);
}

:deep(.neon-card__form .el-input__inner::placeholder) {
  color: #a8abb2;
}

:deep(.neon-card__form .el-input__prefix) {
  color: var(--neon-primary);
}

:deep(.neon-card__form .el-checkbox) {
  --el-checkbox-text-color: var(--neon-paragraph);
  --el-checkbox-checked-text-color: var(--neon-black);
}

:deep(.neon-card__form .el-checkbox__input.is-checked .el-checkbox__inner) {
  background-color: var(--neon-primary);
  border-color: var(--neon-primary);
}

/* 主按钮：与参考 .card .button 一致 — 青绿渐变 + 白字 + 底部内高光 */
:deep(.neon-submit.el-button) {
  --el-button-text-color: hsl(0, 0%, 100%);
  --el-button-bg-color: transparent;
  --el-button-border-color: transparent;
  --el-button-hover-text-color: hsl(0, 0%, 100%);
  --el-button-hover-bg-color: transparent;
  --el-button-hover-border-color: transparent;

  width: 100%;
  height: auto;
  padding: 0.65rem 1rem;
  border: none;
  border-radius: 9999px;
  font-size: 0.875rem;
  font-weight: 600;
  color: hsl(0, 0%, 100%);
  background-image: linear-gradient(0deg, hsl(189, 39.50%, 61.80%), hsl(189, 99%, 26%) 100%);
  box-shadow: inset 0 -2px 25px -4px hsl(0, 0%, 100%);
  transition:
    filter 0.2s ease,
    box-shadow 0.2s ease;
}

:deep(.neon-submit.el-button:hover),
:deep(.neon-submit.el-button:focus) {
  color: hsl(0, 0%, 100%);
  filter: brightness(1.06);
  box-shadow: inset 0 -2px 25px -4px hsl(0, 0%, 100%);
}

:deep(.neon-submit.el-button.is-loading) {
  color: hsl(0, 0%, 100%);
  background-image: linear-gradient(0deg, hsl(188, 44.00%, 70.60%), hsl(189, 99%, 26%) 100%);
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
  border: 1px solid #dcdfe6;
  border-radius: 8px;
  overflow: hidden;
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
  background: #fff;
  transition: border-color 0.2s ease, box-shadow 0.2s ease;

  &:hover {
    border-color: var(--neon-primary);
    box-shadow: 0 0 0 1px rgba(64, 158, 255, 0.25);
  }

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
  margin-top: 1.5rem;
  font-size: 12px;
  color: #909399;
  text-align: center;
}

.register-link {
  margin-left: 8px;
  a {
    color: var(--neon-primary);
    transition: color 0.15s ease;
    &:hover {
      color:rgb(131, 167, 206);
    }
  }
}

.neon-card--dialog {
  position: relative;
  max-width: none;
}

.neon-dialog-close {
  position: absolute;
  z-index: 3;
  top: 0.5rem;
  right: 0.55rem;
  width: 2rem;
  height: 2rem;
  padding: 0;
  border: 1px solid rgba(48, 65, 86, 0.12);
  border-radius: 9999px;
  font-size: 1.35rem;
  line-height: 1;
  color: #909399;
  background: rgba(255, 255, 255, 0.9);
  cursor: pointer;
  transition:
    color 0.15s ease,
    background 0.15s ease,
    border-color 0.15s ease;

  &:hover {
    color: var(--neon-primary);
    border-color: rgba(64, 158, 255, 0.45);
    background: #ecf5ff;
  }
}

.neon-card__surface--dialog {
  padding-bottom: 1.15rem;
}

.neon-dialog-footer {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
  justify-content: flex-end;
  margin-top: 0.5rem;
  padding-top: 0.25rem;
}

:deep(.neon-register-form .el-form-item) {
  margin-bottom: 14px;
}

:deep(.neon-register-form .el-form-item__label) {
  margin-bottom: 4px !important;
  color: var(--neon-paragraph) !important;
  font-size: 0.75rem;
}

:deep(.neon-register-form .el-input__wrapper) {
  background-color: #f5f7fa;
  box-shadow: 0 0 0 1px #e4e7ed inset;
  transition: box-shadow 0.2s ease;
}

:deep(.neon-register-form .el-input__wrapper:hover) {
  box-shadow: 0 0 0 1px #dcdfe6 inset;
}

:deep(.neon-register-form .el-input__wrapper.is-focus) {
  box-shadow: 0 0 0 1px var(--neon-primary) inset;
}

:deep(.neon-register-form .el-input__inner) {
  color: var(--neon-black);
}

:deep(.neon-register-form .el-input__inner::placeholder) {
  color: #a8abb2;
}

:deep(.neon-dialog-footer .neon-dialog-footer__ghost.el-button) {
  border-radius: 9999px;
  padding: 0.65rem 1.25rem;
  color: #606266;
  background: #fff;
  border: 1px solid #dcdfe6;
}

:deep(.neon-dialog-footer .neon-dialog-footer__ghost.el-button:hover) {
  color: var(--neon-primary);
  border-color: rgba(104, 152, 201, 0.55);
  background: #ecf5ff;
}

:deep(.neon-dialog-footer .neon-submit--inline.el-button) {
  --el-button-text-color: hsl(0, 0%, 100%);
  --el-button-bg-color: transparent;
  --el-button-border-color: transparent;
  --el-button-hover-text-color: hsl(0, 0%, 100%);
  --el-button-hover-bg-color: transparent;
  --el-button-hover-border-color: transparent;

  width: auto;
  min-width: 7rem;
  border: none;
  border-radius: 9999px;
  padding: 0.65rem 1.25rem;
  font-weight: 600;
  color: hsl(0, 0%, 100%);
  background-image: linear-gradient(0deg, hsl(190, 16.90%, 65.10%), hsl(189, 99%, 26%) 100%);
  box-shadow: inset 0 -2px 25px -4px hsl(0, 0%, 100%);
  transition:
    filter 0.2s ease,
    box-shadow 0.2s ease;
}

:deep(.neon-dialog-footer .neon-submit--inline.el-button:hover),
:deep(.neon-dialog-footer .neon-submit--inline.el-button:focus) {
  color: hsl(0, 0%, 100%);
  filter: brightness(1.06);
  box-shadow: inset 0 -2px 25px -4px hsl(0, 0%, 100%);
}
</style>

<style lang="scss">
/* el-dialog 挂到 body：只处理外壳，霓虹卡片在 scoped 内 */
.neon-register-dialog.el-dialog {
  --el-dialog-bg-color: transparent;
  margin: 1rem;
  padding: 0;
  border: none;
  border-radius: 1rem;
  background: transparent;
  box-shadow: none;
}

.neon-register-dialog .el-dialog__header {
  display: none;
}

.neon-register-dialog .el-dialog__body {
  padding: 0;
}

.neon-register-dialog .el-dialog__footer {
  display: none;
}
</style>
