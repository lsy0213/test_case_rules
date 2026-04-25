/**
 * 操作日志 API（operation_logs 表）
 * 已支持：GET /api/operation-logs
 */
import http from './http';

export function listOperationLogs(params = {}) {
  return http.get('/api/operation-logs', { params });
}
