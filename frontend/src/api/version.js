/**
 * 规则版本 API（rule_versions 表）
 * 后端需实现：GET /api/problems/:problemId/versions, GET /api/versions/:id
 */
import http from './http';

export function listVersionsByProblem(problemId, params = {}) {
  return http.get(`/api/problems/${problemId}/versions`, { params });
}

export function listVersions(params = {}) {
  return http.get('/api/versions', { params });
}

export function getVersion(id) {
  return http.get(`/api/versions/${id}`);
}

export function rollbackVersion(id) {
  return http.post(`/api/versions/${id}/rollback`);
}
