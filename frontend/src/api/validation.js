/**
 * 规则校验 API（rule_validations 表）
 * 后端需实现：GET /api/validations, GET /api/validations/:id
 */
import http from './http';

export function listValidations(params = {}) {
  return http.get('/api/validations', { params });
}

export function getValidation(id) {
  return http.get(`/api/validations/${id}`);
}
