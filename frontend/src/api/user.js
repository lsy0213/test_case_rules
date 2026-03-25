/**
 * 用户与角色管理 API（管理员端）
 * 依赖后端接口：
 * - GET /api/admin/users
 * - POST /api/admin/users
 * - PUT /api/admin/users/:id
 * - PUT /api/admin/users/:id/roles
 */
import http from './http';

export function listUsers(params = {}) {
  return http.get('/api/admin/users', { params });
}

export function createUser(data) {
  return http.post('/api/admin/users', data);
}

export function updateUser(id, data) {
  return http.put(`/api/admin/users/${id}`, data);
}

export function updateUserRole(id, data) {
  return http.put(`/api/admin/users/${id}/roles`, data);
}

