/**
 * 规则校验 API（rule_validations 表）
 * Flask：GET /api/validations，GET /api/validations/:id
 */
import http from './http';

export function listValidations(params = {}) {
  return http.get('/api/validations', { params });
}

export function getValidation(id) {
  return http.get(`/api/validations/${id}`);
}
