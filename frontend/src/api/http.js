import axios from 'axios';
import router from '../router';
import { ElMessage } from 'element-plus';

// 创建 axios 实例，统一添加 Token 与错误处理
const http = axios.create({
  // baseURL 由 Vite 代理处理，保持相对路径即可
});

http.interceptors.request.use(
  (config) => {
    const token = localStorage.getItem('auth_token');
    if (token) {
      config.headers = config.headers || {};
      config.headers.Authorization = `Bearer ${token}`;
    }
    return config;
  },
  (error) => Promise.reject(error),
);

http.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response && error.response.status === 401) {
      // Token 失效或未登录
      localStorage.removeItem('auth_token');
      localStorage.removeItem('auth_user');
      if (router.currentRoute.value.name !== 'login') {
        ElMessage.warning('登录已过期，请重新登录');
        router.push({ name: 'login' });
      }
    }
    return Promise.reject(error);
  },
);

export default http;