/**
 * 用户与角色管理 API（管理员端）
 * 依赖后端接口：
 * - GET    /api/admin/users
 * - POST   /api/admin/users
 * - PUT    /api/admin/users/:id
 * - PUT    /api/admin/users/:id/roles
 * - GET    /api/admin/users/:id/member-subjects
 * - PUT    /api/admin/users/:id/member-subjects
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

// 获取某用户的「所属学科」(subject_members) ID 列表（不含 leads）
export function getUserMemberSubjects(id) {
  return http.get(`/api/admin/users/${id}/member-subjects`);
}

// 覆盖式批量设置某用户的「所属学科」集合（subject_members）
export function setUserMemberSubjects(id, subjectIds) {
  return http.put(`/api/admin/users/${id}/member-subjects`, {
    subject_ids: subjectIds || [],
  });
}

/**
 * 批量为多个用户配置「所属学科」(subject_members)
 * @param {object} payload
 * @param {number[]} payload.user_ids   非空
 * @param {number[]} payload.subject_ids
 * @param {'add'|'replace'} [payload.mode='add']
 *   - add     : 追加（已存在的不会重复）
 *   - replace : 整体替换（含清空）
 */
export function bulkSetUserMemberSubjects({ user_ids, subject_ids, mode = 'add' }) {
  return http.post('/api/admin/users/member-subjects/bulk', {
    user_ids: user_ids || [],
    subject_ids: subject_ids || [],
    mode,
  });
}

