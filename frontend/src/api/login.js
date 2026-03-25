/**
 * 登录相关 API（验证码、登录）
 * 与 eladmin 前端设计一致：GET 验证码 → POST 登录（含 code、uuid）
 */
import http from './http';

/** 获取图形验证码，返回 { img, uuid } */
export function getCodeImg() {
  return http.get('/api/captcha').then((res) => {
    if (res.data && res.data.success) {
      return { img: res.data.img, uuid: res.data.uuid };
    }
    return Promise.reject(new Error(res.data?.message || '获取验证码失败'));
  });
}

/** 登录：username, password, code, uuid */
export function login(data) {
  return http.post('/api/login', data);
}

/** 登录页公共配置，例如是否允许自助注册 */
export function getAuthOptions() {
  return http.get('/api/auth/options').then((res) => {
    if (res.data && res.data.success) {
      return res.data.data || {};
    }
    return Promise.reject(new Error(res.data?.message || '获取登录配置失败'));
  });
}
