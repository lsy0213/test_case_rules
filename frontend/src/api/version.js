/**
 * 规则版本 API（rule_versions 表）
 * 已支持：
 * - GET /api/problems/:problemId/versions
 * - GET /api/versions
 * - GET /api/versions/:id
 * - POST /api/versions/:id/rollback
 */
import http from './http';

export function listVersionsByProblem(problemId, params = {}) {
  // Deprecated: keep as compatibility alias, prefer listVersions({ problem_id }).
  return listVersions({
    ...params,
    problem_id: problemId,
  });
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
