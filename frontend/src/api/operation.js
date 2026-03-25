/**
 * 操作日志 API（operation_logs 表）
 * 后端需实现：GET /api/operation-logs
 */
import http from './http';

export function listOperationLogs(params = {}) {
  return http.get('/api/operation-logs', { params });
}
