from flask import Flask, request, jsonify, redirect, send_file, send_from_directory, g
from flask_login import LoginManager, UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
import json
import os
import uuid
import base64
import time
import threading
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional
from pathlib import Path
from functools import wraps

import jwt
import re

from sqlalchemy import select, delete, func, update

# 导入核心模块
from core.captcha import create_captcha
from core.parsing.pipeline import parse_problem
from core.rule_generator import RuleGenerator
from core.rule_schema import get_canonical_template, validate_rule_against_schema
from core.llm_validator import validate_with_llm

# 导入数据库模块
from db.user_db import user_db
from db.rule_db import rule_db, _as_dict, normalize_problem_id
from db import operation_log_db
from db import query_helpers
from db.models import User as DBUser, Role as DBRole, UserRole as DBUserRole, Problem
from db.session import SessionLocal

# 导入配置
from config.settings import SERVER_CONFIG, PATHS, JWT_CONFIG, CAPTCHA_CONFIG

import pandas as pd


app = Flask(__name__)
app.secret_key = SERVER_CONFIG['secret_key']

# Flask-Login 仅保留用于 user_loader（API 鉴权使用 JWT + require_token）
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = None  


# 用户模型（仅给 Flask-Login user_loader 用，密码校验走 db.user_db.verify_password + JWT，
# 因此这里不持有 password_hash，避免敏感字段在内存里多绕一圈）
class User(UserMixin):
    def __init__(self, id, username, role='teacher'):
        self.id = id
        self.username = username
        self.role = role


# 验证码存储：uuid -> {'text': 答案, 'expire': 过期时间戳}
captcha_store: Dict[str, Dict[str, Any]] = {}


@login_manager.user_loader
def load_user(user_id):
    """从数据库加载用户（Flask-Login user_loader，API 鉴权以 JWT 为主）"""
    try:
        user_data = user_db.get_user_by_username(user_id)
        if user_data:
            return User(
                id=str(user_data['id']),
                username=user_data['username'],
                role=user_data.get('role', 'teacher'),
            )
    except Exception as e:
        print(f"加载用户失败: {e}")
    return None


# 初始化核心组件（规则目录使用仓库根下的 rules/，与 backend/ 同级）
rule_generator = RuleGenerator(save_dir=str(PATHS['rules_dir']))


def warmup_nlp_models_background():
    """后台预加载 M3E，减轻首次完整解析的冷启动耗时。"""
    try:
        from core.parsing.constraint_extractor import get_m3e_model

        t0 = time.time()
        get_m3e_model()
        print(f"[nlp] 模型预热完成，耗时 {time.time() - t0:.1f}s")
    except Exception as e:
        print(f"[nlp] 模型预热跳过: {e}")


threading.Thread(target=warmup_nlp_models_background, daemon=True).start()


def require_token(func):
    """
    鉴权装饰器：从 Authorization: Bearer <token> 读取 JWT，校验后将用户信息放入 g.current_user。
    """
    @wraps(func)
    def wrapper(*args, **kwargs):
        auth_header = request.headers.get('Authorization', '')
        if not auth_header.startswith('Bearer '):
            return jsonify({'success': False, 'message': '未登录或令牌缺失'}), 401
        token = auth_header[7:].strip()
        user_info = None
        try:
            payload = jwt.decode(
                token,
                JWT_CONFIG['secret_key'],
                algorithms=[JWT_CONFIG['algorithm']]
            )
            user_info = {
                'id': str(payload.get('sub', '')),
                'username': payload.get('username', ''),
                'role': payload.get('role', 'teacher'),
            }
        except jwt.ExpiredSignatureError:
            return jsonify({'success': False, 'message': '登录已过期，请重新登录'}), 401
        except jwt.InvalidTokenError:
            pass
        if not user_info:
            return jsonify({'success': False, 'message': '登录已过期或令牌无效'}), 401
        g.current_user = user_info
        return func(*args, **kwargs)
    return wrapper


def log_operation(action: str, target_type: str = 'system', target_id: Optional[int] = None,
                   status_code: int = 200, request_data: Optional[Dict] = None, user_id_override: Optional[int] = None):
    """写入操作日志（表不存在或失败时静默忽略）"""
    user_id = user_id_override
    if user_id is None and hasattr(g, 'current_user') and g.current_user:
        cu = g.current_user
        if isinstance(cu, dict):
            try:
                user_id = int(cu.get('id', 0))
            except (TypeError, ValueError):
                pass
    operation_log_db.add_log(
        action=action,
        target_type=target_type,
        target_id=target_id,
        user_id=int(user_id) if user_id is not None else None,
        method=request.method if request else None,
        url=request.url[:500] if request else None,
        ip_address=request.remote_addr if request else None,
        user_agent=request.user_agent.string[:500] if request and request.user_agent else None,
        request_data=request_data,
        status_code=status_code,
    )


def require_admin():
    """仅允许 admin 访问的简单检查。"""
    user = getattr(g, 'current_user', None)
    if not user or user.get('role') != 'admin':
        return False
    return True


def require_course_lead_or_admin():
    """admin 或 course_lead 角色可访问。"""
    user = getattr(g, 'current_user', None)
    if not user:
        return False
    return user.get('role') in ('admin', 'course_lead')


def can_manage_subject(subject_id: Optional[int]) -> bool:
    """
    判断当前登录用户是否可管理某学科：
    - admin 全局可管理
    - course_lead 仅可管理自己被授权的学科（subject_leads）
    - subject_id 为 None 时，仅 admin 可管理（视作创建新学科或全局操作）
    """
    raw_user = getattr(g, 'current_user', None)
    user = raw_user if isinstance(raw_user, dict) else None
    if not user:
        return False
    role = user.get('role')
    if role == 'admin':
        return True
    if role != 'course_lead':
        return False
    if subject_id is None:
        return False
    try:
        uid = int(user.get('id', 0))
    except (TypeError, ValueError):
        return False
    try:
        from db import query_helpers as _qh
        return int(subject_id) in (_qh.get_user_lead_subject_ids(uid) or [])
    except Exception:
        return False


# 系统配置默认值（只挑选本系统实际需要的一小部分）
SYSTEM_CONFIG_DEFAULTS: Dict[str, Dict[str, Any]] = {
    'site_name': {
        'data_type': 'string',
        'default': '测试用例生成系统',
        'description': '平台显示名称',
    },
    'allow_self_registration': {
        'data_type': 'boolean',
        'default': False,
        'description': '是否允许用户自助注册',
    },
    'session_timeout_minutes': {
        'data_type': 'integer',
        'default': 120,
        'description': '会话超时（分钟）',
        'min': 5,
        'max': 1440,
    },
    'enable_audit_logging': {
        'data_type': 'boolean',
        'default': True,
        'description': '是否开启操作审计（operation_logs）',
    },
    'audit_log_retention_days': {
        'data_type': 'integer',
        'default': 365,
        'description': '审计日志保留天数',
        'min': 30,
        'max': 3650,
    },
    'parser_service_url': {
        'data_type': 'string',
        'default': '',
        'description': '解析服务地址（留空表示使用内置解析模块）',
    },
    'parser_timeout_seconds': {
        'data_type': 'integer',
        'default': 30,
        'description': '解析超时时间（秒）',
        'min': 5,
        'max': 300,
    },
    'parsing_logs_ttl_days': {
        'data_type': 'integer',
        'default': 30,
        'description': '解析日志自动清理由天数',
        'min': 1,
        'max': 3650,
    },
    'keep_rule_versions_max': {
        'data_type': 'integer',
        'default': 50,
        'description': '每题保留历史规则版本上限',
        'min': 1,
        'max': 1000,
    },
}


def log_parsing(
    problem_id: Optional[int],
    user_info: Dict[str, Any],
    input_text: str,
    final_rule: Optional[Dict[str, Any]],
    status: str = 'success',
    error_message: Optional[str] = None,
    started_at: Optional[float] = None,
    llm_calls: int = 0,
):
    """将解析结果写入 parsing_logs 表（SQLAlchemy）。"""
    try:
        try:
            user_id = int(user_info.get('id')) if user_info and user_info.get('id') is not None else None
        except (TypeError, ValueError):
            user_id = None
        execution_time = None
        if started_at is not None:
            try:
                execution_time = int((time.time() - started_at) * 1000)
            except Exception:
                pass
        query_helpers.write_parsing_log(
            problem_id=problem_id,
            user_id=user_id,
            input_text=input_text or '',
            final_rule=final_rule if isinstance(final_rule, dict) else None,
            status=status,
            error_message=error_message,
            execution_time=execution_time,
            llm_calls=int(llm_calls or 0),
        )
    except Exception as e:
        print(f"写入解析日志失败（可忽略）: {e}")


def _llm_calls_from_parse_meta(meta: Any) -> int:
    """从解析摘要 meta dict 中取 llm_calls。"""
    if isinstance(meta, dict):
        try:
            return int(meta.get("llm_calls") or 0)
        except (TypeError, ValueError):
            return 0
    return 0


def _llm_parse_info_from_nlp(nlp_result: Any) -> Dict[str, Any]:
    """把 parse_problem 内部 LLM 路由结果转换为接口/日志使用的摘要。"""
    result = nlp_result if isinstance(nlp_result, dict) else {}
    meta = result.get("hybrid_meta") if isinstance(result.get("hybrid_meta"), dict) else {}
    strategy = str(meta.get("llm_strategy") or "handled_in_parse_problem")
    called = bool(meta.get("llm_called"))
    return {
        "called": called,
        "reason": strategy,
        "confidence_before": result.get("confidence"),
        "error": meta.get("llm_router_error"),
        "used_path": "parse_problem.execute_llm_strategy",
        "llm_calls": 1 if called else 0,
    }


def get_config_effective(key: str) -> Any:
    """获取某个系统配置的当前有效值（若不存在则返回默认值）。"""
    meta = SYSTEM_CONFIG_DEFAULTS.get(key)
    if not meta:
        return None
    return query_helpers.get_config_effective(
        key,
        default=meta.get('default'),
        data_type=meta.get('data_type', 'string'),
    )


def find_existing_problem_by_input(input_text: str) -> Optional[int]:
    """
    根据题目原文在 parsing_logs 中查找已有的 problem_id（用于相同题目合并）。
    优先返回最近一次成功解析且 problem_id 非空的记录。
    """
    return query_helpers.find_existing_problem_by_input(input_text)


def evaluate_rule_completeness(rule: Dict[str, Any]) -> Dict[str, Any]:
    """
    对标准格式规则做一次“完整性 + 表达式约束语法”快速体检。
    返回结构：
    {
      'validation_type': 'completeness',
      'status': 'passed' | 'warning' | 'failed',
      'score': float (0-1),
      'issues': [...],          # 每个元素包含 type/path/message
      'summary': str,
      'suggestions': [...],     # 文本建议列表
    }
    """
    issues: List[Dict[str, Any]] = []
    suggestions: List[str] = []
    total_checks = 0
    missing_count = 0
    invalid_expr_count = 0

    def add_check(ok: bool, path: str, message: str):
        nonlocal total_checks, missing_count
        total_checks += 1
        if not ok:
            missing_count += 1
            issues.append({
                'type': 'missing_field',
                'path': path,
                'message': message,
            })

    # 顶层字段
    add_check('problemId' in rule, 'problemId', '缺少 problemId（题目ID）')
    add_check('solutionLanguage' in rule, 'solutionLanguage', '缺少 solutionLanguage（标准答案语言）')

    # 嵌套 JSON 若曾被存成 tuple/list，避免 rule.get("inputFormat", {}).get 在 tuple 上报错
    input_fmt = _as_dict(rule.get('inputFormat'))
    add_check(bool(input_fmt), 'inputFormat', '缺少 inputFormat（输入格式定义）')
    if input_fmt:
        add_check(input_fmt.get('type') == 'structured', 'inputFormat.type', "inputFormat.type 应为 'structured'")
        vars_list = input_fmt.get('variables') or []
        add_check(isinstance(vars_list, list) and len(vars_list) > 0, 'inputFormat.variables', '应至少定义一个输入变量')
        add_check(bool(input_fmt.get('format')), 'inputFormat.format', '缺少输入格式模板 format')

        # 变量级别检查
        for idx, var in enumerate(vars_list):
            base_path = f'inputFormat.variables[{idx}]'
            name = var.get('name')
            vtype = var.get('type')
            add_check(bool(name), base_path + '.name', '变量缺少 name')
            add_check(bool(vtype), base_path + '.type', '变量缺少 type')
            if vtype in ('integer', 'float', 'string'):
                rng = var.get('range')
                add_check(bool(rng) and 'min' in rng and 'max' in rng, base_path + '.range', '标量变量应提供 range.min / range.max')
            if vtype == 'array':
                length = var.get('length')
                add_check(bool(length), base_path + '.length', '数组应指定 length（数字或依赖变量）')
                er = var.get('elementRange')
                add_check(bool(er) and 'min' in er and 'max' in er, base_path + '.elementRange', '数组应提供 elementRange.min / elementRange.max')
            if vtype == 'array2d':
                rows = var.get('rows')
                cols = var.get('cols')
                add_check(bool(rows), base_path + '.rows', '二维数组应指定 rows')
                add_check(bool(cols), base_path + '.cols', '二维数组应指定 cols')
                # rows/cols 为变量名时，必须在 variables 中有同名定义，否则下游生成器无法解析依赖
                name_set = {str(v.get('name')) for v in vars_list if v.get('name')}
                for dim_key, dim_val in (('rows', rows), ('cols', cols)):
                    if dim_val is None:
                        continue
                    ds = str(dim_val).strip()
                    if ds.isdigit():
                        continue
                    if re.match(r'^[a-zA-Z_]\w*$', ds) and ds not in name_set:
                        issues.append({
                            'type': 'missing_dependency',
                            'path': f'{base_path}.{dim_key}',
                            'message': f'二维数组 {dim_key}={ds} 在 variables 中缺少同名变量定义',
                        })
                        missing_count += 1

    # 测试用例规则
    tcr = _as_dict(rule.get('testCaseRules'))
    add_check(bool(tcr), 'testCaseRules', '缺少 testCaseRules（测试用例生成规则）')
    if tcr:
        add_check('totalCount' in tcr, 'testCaseRules.totalCount', '建议显式指定 totalCount')
        if tcr.get('strategies') is not None:
            strategies = tcr.get('strategies') or []
            add_check(isinstance(strategies, list) and len(strategies) > 0, 'testCaseRules.strategies', '建议配置至少一个生成策略')

    # 表达式约束语法粗检查
    expr_constraints = input_fmt.get('expressionConstraints') or []
    if expr_constraints:
        # 收集变量名
        var_names = set()
        for v in (input_fmt.get('variables') or []):
            n = v.get('name')
            if n:
                var_names.add(str(n))
        allowed_funcs = {'SUM', 'MAX', 'MIN', 'COUNT', 'AVG'}
        import re
        ident_re = re.compile(r'[A-Za-z_]\w*')
        for idx, c in enumerate(expr_constraints):
            expr = c.get('expression') if isinstance(c, dict) else None
            path = f'inputFormat.expressionConstraints[{idx}].expression'
            if not expr or not isinstance(expr, str):
                invalid_expr_count += 1
                issues.append({
                    'type': 'invalid_expression',
                    'path': path,
                    'message': '表达式缺失或不是字符串',
                })
                continue
            idents = ident_re.findall(expr)
            unknown_idents = []
            for ident in idents:
                if ident in allowed_funcs:
                    continue
                if ident in {'and', 'or', 'not'}:
                    continue
                if ident not in var_names:
                    unknown_idents.append(ident)
            if unknown_idents:
                invalid_expr_count += 1
                issues.append({
                    'type': 'invalid_expression',
                    'path': path,
                    'message': f'表达式中包含未定义变量/标识符: {", ".join(sorted(set(unknown_idents)))}',
                })

    # 评分与状态
    if total_checks <= 0:
        score = 0.0
    else:
        score = max(0.0, 1.0 - missing_count / float(total_checks))
    if missing_count == 0 and invalid_expr_count == 0:
        status = 'passed'
    elif score >= 0.7:
        status = 'warning'
    else:
        status = 'failed'

    summary_parts = [
        f"检查项总数: {total_checks}",
        f"缺失项: {missing_count}",
        f"表达式问题: {invalid_expr_count}",
        f"完整性评分: {score:.2f}",
    ]
    summary = '；'.join(summary_parts)

    if missing_count > 0:
        suggestions.append('补全必需字段（变量名称、类型、范围、数组长度、测试用例策略等），确保 JSON 结构满足文档规范。')
    if invalid_expr_count > 0:
        suggestions.append('检查 expressionConstraints 中的表达式，确保只引用已定义的变量名，并使用支持的函数与运算符。')
    if not suggestions and status == 'passed':
        suggestions.append('当前规则结构完整且表达式约束语法正常，可作为高质量规则基线版本。')

    return {
        'validation_type': 'completeness',
        'status': status,
        'score': round(score, 4),
        'issues': issues,
        'summary': summary,
        'suggestions': suggestions,
    }


def detect_rule_conflicts(rule: Dict[str, Any]) -> Dict[str, Any]:
    """
    对标准格式规则做“冲突检测”，主要聚焦数值范围与简单表达式约束的一致性。
    返回结构与 evaluate_rule_completeness 类似，但 validation_type 为 'conflict'。
    当前实现的冲突类型包括：
    - range / elementRange 中 min > max
    - 数组/二维数组 length/rows/cols 非正数（固定数字时）
    - 针对形如 `x >= N` / `x > N` / `x <= N` / `x < N` 的简单表达式，推导出的区间上下界互相矛盾
    """
    issues: List[Dict[str, Any]] = []
    suggestions: List[str] = []

    # 1) 变量范围冲突
    input_fmt = _as_dict(rule.get('inputFormat'))
    vars_list = input_fmt.get('variables') or []
    for idx, var in enumerate(vars_list):
        base_path = f'inputFormat.variables[{idx}]'
        vtype = var.get('type')
        if vtype in ('integer', 'float', 'string'):
            rng = var.get('range') or {}
            if 'min' in rng and 'max' in rng:
                try:
                    if rng['min'] is not None and rng['max'] is not None and rng['min'] > rng['max']:
                        issues.append({
                            'type': 'range_conflict',
                            'path': base_path + '.range',
                            'message': f"range.min({rng['min']}) > range.max({rng['max']})",
                        })
                except TypeError:
                    pass
        if vtype == 'array':
            er = var.get('elementRange') or {}
            if 'min' in er and 'max' in er:
                try:
                    if er['min'] is not None and er['max'] is not None and er['min'] > er['max']:
                        issues.append({
                            'type': 'range_conflict',
                            'path': base_path + '.elementRange',
                            'message': f"elementRange.min({er['min']}) > elementRange.max({er['max']})",
                        })
                except TypeError:
                    pass
            length = var.get('length')
            if isinstance(length, (int, float)) and length <= 0:
                issues.append({
                    'type': 'length_conflict',
                    'path': base_path + '.length',
                    'message': f'数组长度应为正数，当前为 {length}',
                })
        if vtype == 'array2d':
            er = var.get('elementRange') or {}
            if 'min' in er and 'max' in er:
                try:
                    if er['min'] is not None and er['max'] is not None and er['min'] > er['max']:
                        issues.append({
                            'type': 'range_conflict',
                            'path': base_path + '.elementRange',
                            'message': f"elementRange.min({er['min']}) > elementRange.max({er['max']})",
                        })
                except TypeError:
                    pass
            for key in ('rows', 'cols'):
                val = var.get(key)
                if isinstance(val, (int, float)) and val <= 0:
                    issues.append({
                        'type': 'length_conflict',
                        'path': base_path + f'.{key}',
                        'message': f'{key} 应为正数，当前为 {val}',
                    })

    # 2) 简单表达式区间冲突（基于 x >= n / x > n / x <= n / x < n）
    import re

    expr_constraints = input_fmt.get('expressionConstraints') or []
    # 收集每个标量变量的约束区间
    bounds: Dict[str, Dict[str, Any]] = {}
    simple_cmp_re = re.compile(
        r'^\s*([A-Za-z_]\w*)\s*(>=|>|<=|<)\s*([-+]?\d+)\s*$'
    )
    for c in expr_constraints:
        expr = c.get('expression') if isinstance(c, dict) else None
        if not expr or not isinstance(expr, str):
            continue
        m = simple_cmp_re.match(expr)
        if not m:
            continue
        var_name, op, num_str = m.groups()
        try:
            val = float(num_str)
        except ValueError:
            continue
        b = bounds.setdefault(var_name, {'min': None, 'min_inclusive': True, 'max': None, 'max_inclusive': True})
        if op == '>=':
            if b['min'] is None or val > b['min'] or (val == b['min'] and not b['min_inclusive']):
                b['min'] = val
                b['min_inclusive'] = True
        elif op == '>':
            if b['min'] is None or val > b['min'] or (val == b['min'] and b['min_inclusive']):
                b['min'] = val
                b['min_inclusive'] = False
        elif op == '<=':
            if b['max'] is None or val < b['max'] or (val == b['max'] and not b['max_inclusive']):
                b['max'] = val
                b['max_inclusive'] = True
        elif op == '<':
            if b['max'] is None or val < b['max'] or (val == b['max'] and b['max_inclusive']):
                b['max'] = val
                b['max_inclusive'] = False

    for var_name, b in bounds.items():
        mn = b['min']
        mx = b['max']
        if mn is None or mx is None:
            continue
        conflict = False
        if mn > mx:
            conflict = True
        elif mn == mx and (not b['min_inclusive'] or not b['max_inclusive']):
            # 例如 x > 5 && x < 5
            conflict = True
        if conflict:
            issues.append({
                'type': 'expression_conflict',
                'path': f'inputFormat.expressionConstraints',
                'message': f'变量 {var_name} 的约束区间存在冲突，推导得到的区间为 [{mn}, {mx}]（考虑开闭区间后无可行值）',
            })

    # 3) 测试用例规则内的简单冲突
    tcr = _as_dict(rule.get('testCaseRules'))
    total = tcr.get('totalCount')
    if isinstance(total, (int, float)) and total <= 0:
        issues.append({
            'type': 'testcase_conflict',
            'path': 'testCaseRules.totalCount',
            'message': f'totalCount 应为正数，当前为 {total}',
        })
    for idx, s in enumerate(tcr.get('strategies') or []):
        cnt = s.get('count')
        if isinstance(cnt, (int, float)) and cnt < 0:
            issues.append({
                'type': 'testcase_conflict',
                'path': f'testCaseRules.strategies[{idx}].count',
                'message': f'策略用例数不应为负数，当前为 {cnt}',
            })

    conflict_count = len(issues)
    if conflict_count == 0:
        status = 'passed'
        score = 1.0
        suggestions.append('未发现明显的数值区间或简单表达式冲突，可作为后续生成测试数据的基础。')
    else:
        # 按冲突数量简单衰减评分（示例：1 个冲突 0.6，2 个 0.4，>=3 个 0.2）
        if conflict_count == 1:
            score = 0.6
        elif conflict_count == 2:
            score = 0.4
        else:
            score = 0.2
        status = 'failed'
        suggestions.append('请根据冲突列表逐项检查变量范围、数组长度和表达式约束，确保至少存在一组满足所有条件的输入。')

    summary = f'检测到 {conflict_count} 个潜在冲突；冲突评分: {score:.2f}'
    return {
        'validation_type': 'conflict',
        'status': status,
        'score': round(score, 4),
        'issues': issues,
        'summary': summary,
        'suggestions': suggestions,
    }


def rule_structure_features(rule: Dict[str, Any]) -> set:
    """提取规则的结构特征集合（顶层 key、变量名、类型等），用于简单相似度计算。"""
    features = set()
    if not rule:
        return features
    for k in (rule or {}).keys():
        features.add(f"key:{k}")
    inp = _as_dict(rule.get('inputFormat'))
    for v in inp.get('variables') or []:
        name = v.get('name') or v.get('id')
        if name:
            features.add(f"var:{name}")
        t = v.get('type')
        if t:
            features.add(f"type:{t}")
    tr = _as_dict(rule.get('testCaseRules'))
    for k in tr.keys():
        features.add(f"rule:{k}")
    return features


def compute_rule_structure_similarity(rule_a: Dict[str, Any], rule_b: Dict[str, Any]) -> float:
    """
    计算两条规则的结构相似度（Jaccard 相似度，基于特征集合），返回值 0~1。
    """
    fa = rule_structure_features(rule_a or {})
    fb = rule_structure_features(rule_b or {})
    if not fa and not fb:
        return 1.0
    if not fa or not fb:
        return 0.0
    inter = len(fa & fb)
    union = len(fa | fb)
    return round(inter / union, 4) if union else 0.0


def auto_tag_problem(problem_id: int, rule: Dict[str, Any], problem_text: str):
    """
    根据规则结构和题目文本，自动为 problems 记录补充标签（tags / problem_tags）。
    学科与章节由用户在创建/编辑题目时显式选择，本函数不再做自动分类。
    - 标签示例策略：
      - 含数组/矩阵变量：'数组', '矩阵'
      - 含表达式约束：'表达式约束'
      - 多行输入（format 中含 \\n）：'多行输入'
    """
    try:
        input_fmt = _as_dict(rule.get('inputFormat')) if isinstance(rule, dict) else {}
        variables = input_fmt.get('variables') or []
        fmt_str = input_fmt.get('format') or ''

        has_array = any(v.get('type') in ('array', 'array2d') for v in variables)
        has_matrix = any(v.get('type') == 'array2d' for v in variables)
        has_string = any(v.get('type') == 'string' for v in variables)
        has_expr = bool(input_fmt.get('expressionConstraints'))
        is_multiline = '\\n' in fmt_str or '\n' in fmt_str

        tag_names = set()
        if has_array:
            tag_names.add('数组')
        if has_matrix:
            tag_names.add('矩阵')
        if has_string:
            tag_names.add('字符串')
        if has_expr:
            tag_names.add('表达式约束')
        if is_multiline:
            tag_names.add('多行输入')

        if not tag_names and problem_text:
            text = problem_text
            if '排序' in text:
                tag_names.add('排序')
            if '图' in text or '树' in text:
                tag_names.add('图论/树')

        query_helpers.auto_tag_problem(problem_id, tag_names)
    except Exception as e:
        print(f'auto_tag_problem 总体失败（可忽略）: {e}')


# 兼容旧调用名
auto_categorize_and_tag = auto_tag_problem


@app.route('/')
def index():
    """后端根路径：前后端分离，请使用前端地址"""
    return jsonify({'message': '测试用例生成系统 API，请访问前端 http://localhost:5173'}), 200


@app.route('/api/health', methods=['GET'])
def api_health():
    """探活与编排健康检查，无需鉴权。"""
    return jsonify({'success': True, 'status': 'ok', 'service': 'test_case_rules_api'}), 200


@app.route('/api/docs/<path:filename>')
def serve_doc(filename):
    """提供项目 docs 目录下的文档（如 JSON 格式说明、表达式约束），供前端链接引用。"""
    try:
        docs_dir = Path(__file__).resolve().parent.parent / 'docs'
        path = (docs_dir / filename).resolve()
        docs_resolved = docs_dir.resolve()
        # 禁止目录穿越：path 必须在 docs 目录下
        if not path.is_file():
            return jsonify({'success': False, 'message': '文档不存在'}), 404
        try:
            path.relative_to(docs_resolved)
        except ValueError:
            return jsonify({'success': False, 'message': '文档不存在'}), 404
        return send_file(path, mimetype='text/markdown; charset=utf-8', as_attachment=False, download_name=path.name)
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500


@app.route('/api/captcha', methods=['GET'])
def api_captcha():
    """
    获取图形验证码（毕设标准：防暴力破解）。
    返回 { img: "data:image/png;base64,...", uuid: "..." }，登录时需带上 code 与 uuid。
    """
    try:
        text_lower, png_bytes = create_captcha(length=CAPTCHA_CONFIG.get('length', 4))
        captcha_uuid = uuid.uuid4().hex
        expire = time.time() + CAPTCHA_CONFIG.get('expire_seconds', 300)
        captcha_store[captcha_uuid] = {'text': text_lower, 'expire': expire}
        img_b64 = base64.b64encode(png_bytes).decode('utf-8')
        return jsonify({
            'success': True,
            'img': f'data:image/png;base64,{img_b64}',
            'uuid': captcha_uuid
        })
    except Exception as e:
        import traceback
        tb = traceback.format_exc()
        print(f"验证码生成异常: {tb}")
        out = {'success': False, 'message': '验证码生成失败'}
        if SERVER_CONFIG.get('debug'):
            out['detail'] = str(e)
            out['traceback'] = tb
        return jsonify(out), 500


def verify_captcha(uuid_key: str, code: str) -> bool:
    """校验验证码（忽略大小写），校验后删除该 uuid 防止重复使用。"""
    if not uuid_key or not code:
        return False
    entry = captcha_store.pop(uuid_key, None)
    if not entry:
        return False
    if time.time() > entry['expire']:
        return False
    return entry['text'] == code.strip().lower()


@app.route('/api/auth/options', methods=['GET'])
def auth_options():
    """
    登录页公共配置：例如是否允许自助注册。
    无需登录。
    """
    allow_register = bool(get_config_effective('allow_self_registration'))
    site_name = get_config_effective('site_name') or '测试用例规则生成系统'
    return jsonify({
        'success': True,
        'data': {
            'allow_self_registration': allow_register,
            'site_name': site_name,
        }
    })


@app.route('/api/login', methods=['POST'])
def api_login():
    """
    前后端分离登录接口（验证码 + JWT）。
    接收 JSON { username, password, code, uuid }，先校验验证码再校验用户，返回 JWT。
    """
    try:
        data = request.get_json() or {}
        username = data.get('username', '').strip()
        password = data.get('password', '').strip()
        code = data.get('code', '').strip()
        captcha_uuid = data.get('uuid', '').strip()

        if not username or not password:
            return jsonify({'success': False, 'message': '用户名和密码不能为空'}), 400

        # 验证码校验
        if not verify_captcha(captcha_uuid, code):
            return jsonify({'success': False, 'message': '验证码错误或已过期'}), 400

        # 从数据库验证用户
        user = user_db.verify_password(username, password)
        if not user:
            return jsonify({'success': False, 'message': '用户名或密码错误'}), 401

        # 更新最后登录时间
        user_db.update_last_login(username)

        # 使用 JWT 签发 token（毕设常用：无状态、可扩展）
        expire = datetime.utcnow() + timedelta(days=JWT_CONFIG.get('expire_days', 1))
        payload = {
            'sub': str(user['id']),
            'username': user['username'],
            'role': user.get('role', 'teacher'),
            'exp': expire,
            'iat': datetime.utcnow()
        }
        token = jwt.encode(
            payload,
            JWT_CONFIG['secret_key'],
            algorithm=JWT_CONFIG['algorithm']
        )
        if hasattr(token, 'decode'):
            token = token.decode('utf-8')

        resp_user = {
            'id': str(user['id']),
            'username': user['username'],
            'role': user.get('role', 'teacher'),
            'real_name': user.get('real_name', ''),
        }
        if user.get('last_login_at'):
            resp_user['last_login_at'] = user['last_login_at']
        if user.get('avatar_url'):
            resp_user['avatar_url'] = user['avatar_url']
        log_operation('login', 'system', None, 200, None, user_id_override=int(user['id']))
        return jsonify({
            'success': True,
            'token': token,
            'user': resp_user,
        })
    except Exception as e:
        import traceback
        tb = traceback.format_exc()
        print(f"登录异常: {tb}")
        out = {'success': False, 'message': f'登录失败: {str(e)}'}
        if SERVER_CONFIG.get('debug'):
            out['detail'] = str(e)
            out['traceback'] = tb
        return jsonify(out), 500


@app.route('/api/register', methods=['POST'])
def api_register():
    """
    自助注册接口：受系统配置 allow_self_registration 控制。
    默认关闭，仅当配置为 True 时才允许注册。
    """
    allow_register = bool(get_config_effective('allow_self_registration'))
    if not allow_register:
        return jsonify({'success': False, 'message': '当前未开放自助注册，请联系管理员创建账号'}), 403

    data = request.get_json() or {}
    username = (data.get('username') or '').strip()
    password = (data.get('password') or '').strip()
    confirm = (data.get('confirm_password') or '').strip()
    email = (data.get('email') or '').strip() or None

    if not username or not password:
        return jsonify({'success': False, 'message': '用户名和密码不能为空'}), 400
    if len(username) > 50:
        return jsonify({'success': False, 'message': '用户名长度不能超过 50 个字符'}), 400
    if password != confirm:
        return jsonify({'success': False, 'message': '两次输入的密码不一致'}), 400
    if len(password) < 6:
        return jsonify({'success': False, 'message': '密码长度不能少于 6 位'}), 400
    if email and '@' not in email:
        return jsonify({'success': False, 'message': '邮箱格式不正确'}), 400

    try:
        if user_db.get_user_by_username(username):
            return jsonify({'success': False, 'message': '用户名已存在'}), 400
        if email:
            from db.session import SessionLocal
            db = SessionLocal()
            try:
                if db.scalars(select(DBUser).where(DBUser.email == email)).first():
                    return jsonify({'success': False, 'message': '邮箱已被使用'}), 400
            finally:
                SessionLocal.remove()
        password_hash = generate_password_hash(password)
        user_id = user_db.register_user(username, email, password_hash, default_role='teacher')
        if user_id is None:
            return jsonify({'success': False, 'message': '注册失败，请稍后重试'}), 500
    except Exception as e:
        print(f'注册用户失败: {e}')
        return jsonify({'success': False, 'message': '注册失败，请稍后重试'}), 500

    return jsonify({'success': True, 'message': '注册成功，请使用新账号登录'})


@app.route('/api/logout', methods=['POST'])
def api_logout():
    """
    前端注销接口：前端应同时清理本地 token。服务端无状态（JWT），仅返回成功。
    """
    return jsonify({'success': True, 'message': '已注销'})


@app.route('/api/users/change-password', methods=['POST'])
@require_token
def change_password():
    """
    修改当前登录用户密码。
    请求体：{ old_password, new_password }
    """
    try:
        data = request.get_json() or {}
        old_password = (data.get('old_password') or '').strip()
        new_password = (data.get('new_password') or '').strip()

        if not old_password or not new_password:
            return jsonify({'success': False, 'message': '原密码和新密码不能为空'}), 400
        if len(new_password) < 6:
            return jsonify({'success': False, 'message': '新密码长度至少 6 位'}), 400

        user_info = g.current_user if hasattr(g, 'current_user') else None
        if not user_info:
            return jsonify({'success': False, 'message': '未登录或会话已失效'}), 401

        username = user_info.get('username', '')
        if not username:
            return jsonify({'success': False, 'message': '当前用户信息异常'}), 400

        # 校验原密码
        user = user_db.verify_password(username, old_password)
        if not user:
            return jsonify({'success': False, 'message': '原密码不正确'}), 400

        # 更新密码哈希
        user_db.update_password_hash(username, new_password)

        # 写入操作日志
        try:
            uid = int(user_info.get('id', 0))
        except (TypeError, ValueError):
            uid = None
        log_operation('change_password', 'user', uid, 200, None, user_id_override=uid)

        return jsonify({'success': True, 'message': '密码修改成功，请重新登录'})
    except Exception as e:
        import traceback
        print(f"修改密码异常: {traceback.format_exc()}")
        return jsonify({'success': False, 'message': f'修改失败: {str(e)}'}), 500


@app.route('/api/admin/users', methods=['GET'])
@require_token
def admin_list_users():
    """
    管理员：用户列表。
    支持查询参数：
      - username: 按用户名模糊匹配
      - email: 按邮箱模糊匹配
      - status: active / inactive / suspended
      - page: 页码（从 1 开始）
      - page_size: 每页数量（默认 20，上限 100）
    """
    if not require_admin():
        return jsonify({'success': False, 'message': '仅管理员可以查看用户列表'}), 403
    try:
        username = (request.args.get('username') or '').strip()
        email = (request.args.get('email') or '').strip()
        status = (request.args.get('status') or '').strip()
        try:
            page = max(1, int(request.args.get('page', 1)))
        except ValueError:
            page = 1
        try:
            page_size = int(request.args.get('page_size', 20))
        except ValueError:
            page_size = 20
        page_size = max(1, min(page_size, 100))
        offset = (page - 1) * page_size

        db = SessionLocal()
        try:
            conds = []
            if username:
                like = f"%{username}%"
                conds.append(DBUser.username.like(like))
            if email:
                like = f"%{email}%"
                conds.append(DBUser.email.like(like))
            if status:
                conds.append(DBUser.status == status)

            count_stmt = select(func.count(DBUser.id))
            stmt = select(DBUser)
            if conds:
                count_stmt = count_stmt.where(*conds)
                stmt = stmt.where(*conds)

            total = db.scalar(count_stmt) or 0
            rows = (
                db.scalars(
                    stmt.order_by(DBUser.id).offset(offset).limit(page_size)
                ).all()
            )

            items = []
            for u in rows:
                role_name = user_db.get_user_primary_role(db, u.id)
                item = {
                    'id': u.id,
                    'username': u.username,
                    'email': u.email,
                    'real_name': u.real_name,
                    'status': u.status,
                    'avatar_url': u.avatar_url,
                    'role': role_name,
                }
                if u.last_login_at and hasattr(u.last_login_at, 'strftime'):
                    item['last_login_at'] = u.last_login_at.strftime('%Y-%m-%d %H:%M:%S')
                else:
                    item['last_login_at'] = u.last_login_at
                if u.created_at and hasattr(u.created_at, 'strftime'):
                    item['created_at'] = u.created_at.strftime('%Y-%m-%d %H:%M:%S')
                else:
                    item['created_at'] = u.created_at
                items.append(item)

            return jsonify({
                'success': True,
                'data': {
                    'items': items,
                    'total': total,
                    'page': page,
                    'page_size': page_size,
                },
            })
        finally:
            SessionLocal.remove()
    except Exception as e:
        import traceback
        print(f"admin_list_users 异常: {traceback.format_exc()}")
        return jsonify({'success': False, 'message': f'获取用户列表失败: {str(e)}'}), 500


@app.route('/api/admin/users', methods=['POST'])
@require_token
def admin_create_user():
    """
    管理员：创建用户。
    请求体示例：
    {
      "username": "teacher01",
      "password": "123456",
      "email": "t1@example.com",
      "real_name": "张三",
      "role": "teacher" | "course_lead" | "admin"
    }
    """
    if not require_admin():
        return jsonify({'success': False, 'message': '仅管理员可以创建用户'}), 403
    data = request.get_json() or {}
    username = (data.get('username') or '').strip()
    password = (data.get('password') or '').strip()
    email = (data.get('email') or '').strip()
    real_name = (data.get('real_name') or '').strip() or None
    role_name = (data.get('role') or 'teacher').strip() or 'teacher'

    if not username or not password:
        return jsonify({'success': False, 'message': '用户名和密码不能为空'}), 400
    if len(username) > 50:
        return jsonify({'success': False, 'message': '用户名长度不能超过 50 个字符'}), 400
    if len(password) < 6:
        return jsonify({'success': False, 'message': '密码长度不能少于 6 位'}), 400
    if email and '@' not in email:
        return jsonify({'success': False, 'message': '邮箱格式不正确'}), 400

    try:
        # 检查用户名重复
        if user_db.get_user_by_username(username):
            return jsonify({'success': False, 'message': '用户名已存在'}), 400

        # 检查邮箱唯一
        if email:
            db = SessionLocal()
            try:
                if db.scalars(select(DBUser).where(DBUser.email == email)).first():
                    return jsonify({'success': False, 'message': '邮箱已被使用'}), 400
            finally:
                SessionLocal.remove()

        password_hash = generate_password_hash(password)
        # 注册用户并绑定角色
        user_id = user_db.register_user(username, email or None, password_hash, default_role=role_name)
        if user_id is None:
            return jsonify({'success': False, 'message': '创建失败，请稍后重试'}), 500

        log_operation('admin_create_user', 'user', int(user_id), 200, {
            'username': username,
            'email': email,
            'role': role_name,
        })
        return jsonify({'success': True, 'data': {'id': user_id}, 'message': '用户创建成功'})
    except Exception as e:
        import traceback
        print(f"admin_create_user 异常: {traceback.format_exc()}")
        return jsonify({'success': False, 'message': f'创建失败: {str(e)}'}), 500


@app.route('/api/admin/users/<int:user_id>', methods=['PUT'])
@require_token
def admin_update_user(user_id: int):
    """
    管理员：更新用户基本信息（邮箱、真实姓名、状态）。
    请求体字段可选：email, real_name, status
    """
    if not require_admin():
        return jsonify({'success': False, 'message': '仅管理员可以修改用户信息'}), 403
    data = request.get_json() or {}
    email = (data.get('email') or '').strip() or None
    real_name = (data.get('real_name') or '').strip() or None
    status = (data.get('status') or '').strip() or None

    if email and '@' not in email:
        return jsonify({'success': False, 'message': '邮箱格式不正确'}), 400
    if status and status not in ('active', 'inactive', 'suspended'):
        return jsonify({'success': False, 'message': '状态值不合法'}), 400

    try:
        db = SessionLocal()
        try:
            user = db.scalars(select(DBUser).where(DBUser.id == user_id)).first()
            if not user:
                return jsonify({'success': False, 'message': '用户不存在'}), 404

            if email is not None and email != user.email:
                if db.scalars(select(DBUser).where(DBUser.email == email)).first():
                    return jsonify({'success': False, 'message': '邮箱已被使用'}), 400
                user.email = email
            if real_name is not None:
                user.real_name = real_name
            if status:
                user.status = status

            db.commit()
            log_operation('admin_update_user', 'user', user_id, 200, {
                'email': email,
                'real_name': real_name,
                'status': status,
            })
            return jsonify({'success': True, 'message': '用户信息已更新'})
        finally:
            SessionLocal.remove()
    except Exception as e:
        import traceback
        print(f"admin_update_user 异常: {traceback.format_exc()}")
        return jsonify({'success': False, 'message': f'更新失败: {str(e)}'}), 500


@app.route('/api/admin/users/<int:user_id>/roles', methods=['PUT'])
@require_token
def admin_update_user_roles(user_id: int):
    """
    管理员：修改用户主角色。
    请求体示例：{ "role": "admin" | "course_lead" | "teacher" }
    """
    if not require_admin():
        return jsonify({'success': False, 'message': '仅管理员可以修改用户角色'}), 403
    data = request.get_json() or {}
    role_name = (data.get('role') or '').strip()
    if not role_name:
        return jsonify({'success': False, 'message': '角色不能为空'}), 400
    allowed_roles = {'admin', 'course_lead', 'teacher'}
    if role_name not in allowed_roles:
        return jsonify({'success': False, 'message': f'非法角色：{role_name}，可选 admin/course_lead/teacher'}), 400

    # 防止管理员将自己改成非 admin 导致无法管理
    current_user_info = g.current_user if hasattr(g, 'current_user') else None
    try:
        current_id = int(current_user_info.get('id', 0)) if current_user_info else None
    except (TypeError, ValueError):
        current_id = None
    if current_id == user_id and role_name != 'admin':
        return jsonify({'success': False, 'message': '不能修改自己为非管理员角色'}), 400

    try:
        db = SessionLocal()
        try:
            user = db.scalars(select(DBUser).where(DBUser.id == user_id)).first()
            if not user:
                return jsonify({'success': False, 'message': '用户不存在'}), 404

            role = db.scalars(select(DBRole).where(DBRole.name == role_name)).first()
            if not role:
                # 若角色不存在则创建一个简单角色记录
                role = DBRole(name=role_name, description=None)
                db.add(role)
                db.flush()

            # 清空旧角色关系，绑定新角色
            db.execute(delete(DBUserRole).where(DBUserRole.user_id == user_id))
            db.add(DBUserRole(user_id=user_id, role_id=role.id))
            db.commit()

            log_operation('admin_update_user_roles', 'user', user_id, 200, {
                'role': role_name,
            })
            return jsonify({'success': True, 'message': '用户角色已更新'})
        finally:
            SessionLocal.remove()
    except Exception as e:
        import traceback
        print(f"admin_update_user_roles 异常: {traceback.format_exc()}")
        return jsonify({'success': False, 'message': f'更新角色失败: {str(e)}'}), 500


# 头像上传与访问
AVATAR_ALLOWED_EXT = {'jpg', 'jpeg', 'png', 'gif', 'webp'}
AVATAR_MAX_SIZE = 2 * 1024 * 1024  # 2MB


@app.route('/api/users/avatar', methods=['POST'])
@require_token
def upload_avatar():
    """
    上传当前用户头像。表单字段名：file。
    图片保存到 uploads/avatars/，数据库更新 users.avatar_url。
    """
    try:
        user_info = g.current_user if hasattr(g, 'current_user') else None
        if not user_info:
            return jsonify({'success': False, 'message': '未登录或会话已失效'}), 401
        try:
            user_id = int(user_info.get('id', 0))
        except (TypeError, ValueError):
            return jsonify({'success': False, 'message': '用户信息异常'}), 400

        if 'file' not in request.files:
            return jsonify({'success': False, 'message': '请选择要上传的图片'}), 400
        f = request.files['file']
        if not f or not f.filename:
            return jsonify({'success': False, 'message': '请选择要上传的图片'}), 400

        ext = (f.filename.rsplit('.', 1)[-1] or '').lower()
        if ext not in AVATAR_ALLOWED_EXT:
            return jsonify({'success': False, 'message': '仅支持 jpg、png、gif、webp 格式'}), 400

        f.seek(0, 2)
        size = f.tell()
        f.seek(0)
        if size > AVATAR_MAX_SIZE:
            return jsonify({'success': False, 'message': '图片大小不能超过 2MB'}), 400

        avatars_dir = Path(PATHS['uploads_dir']) / 'avatars'
        avatars_dir.mkdir(parents=True, exist_ok=True)
        safe_name = f"{user_id}_{datetime.now().strftime('%Y%m%d%H%M%S')}.{ext}"
        save_path = avatars_dir / safe_name
        f.save(str(save_path))

        avatar_url = f"/api/uploads/avatars/{safe_name}"
        # 尝试更新数据库中的头像地址，如果失败仅记录日志但不影响本次上传结果
        try:
            db_ok = user_db.update_avatar_url(user_id, avatar_url)
            if not db_ok:
                print(f"更新头像地址失败，但文件已保存: user_id={user_id}, avatar_url={avatar_url}")
        except Exception as db_e:
            print(f"更新头像地址异常（已忽略，文件已保存）: {db_e}")

        log_operation('upload_avatar', 'user', user_id, 200, None)
        return jsonify({'success': True, 'message': '头像已更新', 'avatar_url': avatar_url})
    except Exception as e:
        import traceback
        print(f"上传头像异常: {traceback.format_exc()}")
        return jsonify({'success': False, 'message': str(e)}), 500


@app.route('/api/uploads/avatars/<path:filename>')
def serve_avatar(filename):
    """提供头像文件访问（同源，不鉴权便于 img 标签加载）"""
    try:
        if '..' in filename or '/' in filename.replace('\\', '/'):
            return jsonify({'message': 'not found'}), 404
        avatars_dir = Path(PATHS['uploads_dir']) / 'avatars'
        path = (avatars_dir / filename).resolve()
        root = avatars_dir.resolve()
        if not path.is_file() or not str(path).startswith(str(root)):
            return jsonify({'message': 'not found'}), 404
        # 转为字符串路径，兼容旧版本 Flask 的 send_from_directory
        return send_from_directory(str(avatars_dir), filename)
    except Exception as e:
        import traceback
        print(f"头像访问异常: {traceback.format_exc()}")
        return jsonify({'message': f'avatar serve error: {str(e)}'}), 500


# API 路由统一加 /api 前缀，供前端应用（Vue3）调用
@app.route('/api/analyze', methods=['POST'])
@require_token
def analyze_problem():
    """分析问题，生成标准格式的规则。

    所有已登录用户（admin / course_lead / teacher）均可调用。
    """
    try:
        started_at = time.time()
        data = request.get_json() or {}
        problem_text = (data.get('problem_text') or '').strip()
        solution_language = data.get('solution_language') or ""  # 解析时不假定语言，留空由后续环节填写

        if not problem_text:
            return jsonify({'success': False, 'message': '请输入问题描述'})

        # 可选的学科 / 章节归属（方案 C：解析时建议归类、发布前强制归类）
        raw_subject_id = data.get('subject_id')
        raw_chapter_id = data.get('chapter_id')
        try:
            subject_id_in = int(raw_subject_id) if raw_subject_id not in (None, '') else None
        except (TypeError, ValueError):
            return jsonify({'success': False, 'message': 'subject_id 不合法'}), 400
        try:
            chapter_id_in = int(raw_chapter_id) if raw_chapter_id not in (None, '') else None
        except (TypeError, ValueError):
            return jsonify({'success': False, 'message': 'chapter_id 不合法'}), 400

        # 校验学科/章节的合法性（存在、启用、章节属于该学科）
        if subject_id_in is not None:
            try:
                subjects_list = query_helpers.list_subjects(active_only=True) or []
                valid_ids = {int(s.get('id')) for s in subjects_list if s.get('id') is not None}
            except Exception:
                valid_ids = set()
            if subject_id_in not in valid_ids:
                return jsonify({'success': False, 'message': '所选学科不存在或已停用'}), 400
        if chapter_id_in is not None:
            try:
                chapters_list = query_helpers.list_chapters(
                    subject_id=subject_id_in, active_only=True
                ) or []
                valid_chapter_ids = {int(c.get('id')) for c in chapters_list if c.get('id') is not None}
            except Exception:
                valid_chapter_ids = set()
            if chapter_id_in not in valid_chapter_ids:
                return jsonify({'success': False, 'message': '所选章节不存在，或不属于该学科'}), 400

        # 权限：course_lead 只能把题目归到自己授权的学科；teacher / admin 不做额外限制
        if subject_id_in is not None:
            user_info_preview = g.current_user if hasattr(g, 'current_user') else {}
            role_preview = user_info_preview.get('role', 'teacher')
            if role_preview == 'course_lead' and not can_manage_subject(subject_id_in):
                return jsonify({
                    'success': False,
                    'message': '当前账号非该学科的课程负责人，无法归入此学科',
                }), 403
        
        # 使用 NLP 解析器分析问题（规则主解析通道）
        nlp_result = parse_problem(
            "题目",
            problem_text,
            solution_language=solution_language,
            save_dir=str(PATHS["rules_dir"]),
        )
        
        # 当前用户信息与角色
        user_info = g.current_user if hasattr(g, 'current_user') else {}
        role = user_info.get('role', 'teacher')

        # 统一转换为标准规则格式（下游格式无顶层 description；inputFormat.description 已在 RuleGenerator 中设为「输入格式」段落）
        standard_rule = rule_generator.convert_to_standard_format(nlp_result)
        # LLM 解析只在 parse_problem 内部执行一次，避免转换标准格式后重复调用本地模型。
        llm_parse_info = _llm_parse_info_from_nlp(nlp_result)
        title = nlp_result.get('title') or ''
        full_desc = nlp_result.get('description') or problem_text
        # 下游格式无 title 字段，不写入 rule_json，仅用于 problems 表与接口返回
        # 不再写入 standard_rule['description']，题目全文存 problems 表；inputFormat.description 已由 RuleGenerator 从全文提取「输入格式」段
        input_format = standard_rule.get('inputFormat', {}) or {}
        variables = input_format.get('variables', []) or []

        # 可选：大模型 / 外部解析服务辅助通道
        llm_calls = _llm_calls_from_parse_meta(llm_parse_info)
        try:
            parser_service_url = get_config_effective('parser_service_url') or ''
            if parser_service_url:
                import json as _json
                import urllib.request

                payload = _json.dumps(
                    {
                        'problem_text': problem_text,
                        'solution_language': solution_language,
                        'base_rule': standard_rule,
                    }
                ).encode('utf-8')
                req = urllib.request.Request(
                    parser_service_url,
                    data=payload,
                    headers={'Content-Type': 'application/json'},
                    method='POST',
                )
                timeout = get_config_effective('parser_timeout_seconds') or 30
                try:
                    with urllib.request.urlopen(req, timeout=timeout) as resp:
                        body = resp.read().decode('utf-8')
                        if body:
                            llm_calls += 1
                            try:
                                ext = _json.loads(body)
                            except Exception:
                                ext = None
                            # 若外部服务返回结构化建议，则挂载到标准规则的辅助字段中
                            if isinstance(ext, dict):
                                standard_rule.setdefault('llmSuggestions', ext)
                except Exception as e:
                    # 外部服务失败不影响主流程，仅在日志中记录
                    print(f'外部解析服务调用失败（可忽略）: {e}')
        except Exception as e:
            print(f'调用大模型辅助解析时出现异常（可忽略）: {e}')

        # 所有登录用户（teacher/course_lead/admin）：保存到数据库，获取数字ID
        created_by = user_info.get('username', 'teacher')
        try:
            created_by_user_id = int(user_info.get('id', 1))
        except (TypeError, ValueError):
            created_by_user_id = 1

        # 相同题目合并：仅当已有题目属于当前用户时才复用，否则新建题目以保证出现在「我的草稿」
        existing_problem_id = find_existing_problem_by_input(problem_text)
        if existing_problem_id:
            try:
                db_session = SessionLocal()
                try:
                    prob = db_session.scalars(
                        select(Problem).where(
                            Problem.id == int(existing_problem_id),
                            Problem.is_active == True,
                        )
                    ).first()
                    if not prob or prob.created_by != created_by_user_id:
                        existing_problem_id = None
                finally:
                    SessionLocal.remove()
            except Exception:
                existing_problem_id = None

        db_id = rule_db.save_rule(
            existing_problem_id,
            standard_rule,
            created_by=created_by,
            created_by_user_id=created_by_user_id,
            problem_full_description=full_desc,
            problem_title=title,
            subject_id=subject_id_in,
            chapter_id=chapter_id_in,
        )

        if not db_id:
            return jsonify({'success': False, 'message': '保存规则到数据库失败'})
        
        # 更新 standard_rule 中的 problemId 为数字ID
        standard_rule['problemId'] = str(db_id)
        
        # 保存到文件（使用数字ID作为文件名）
        rule_path = rule_generator.save_rule(standard_rule)

        log_operation('analyze', 'problem', db_id, 200, {
            'problem_id': str(db_id),
            'subject_id': subject_id_in,
            'chapter_id': chapter_id_in,
        })
        log_parsing(
            problem_id=db_id,
            user_info=user_info,
            input_text=problem_text,
            final_rule=standard_rule,
            status='success',
            error_message=None,
            started_at=started_at,
            llm_calls=llm_calls,
        )

        # 自动为题目补充标签（失败时不影响主流程；学科/章节由用户后续显式选择）
        try:
            auto_tag_problem(int(db_id), standard_rule, problem_text)
        except Exception as e:
            print(f'auto_tag_problem 调用失败（可忽略）: {e}')

        # 写入规则版本快照：
        # - 如果是首次创建该题目：标记为主版本（major）
        # - 如果是相同题目的再次解析：标记为小版本（minor）
        try:
            from db import extra_queries as _extra_q
            try:
                pid_int = int(db_id)
            except (TypeError, ValueError):
                pid_int = None
            if pid_int:
                _extra_q.create_version(
                    problem_id=pid_int,
                    rule_json=standard_rule,
                    created_by_user_id=created_by_user_id,
                    change_type='minor' if existing_problem_id else 'major',
                    change_summary='相同题目重新解析生成新版本' if existing_problem_id else '首次解析生成规则',
                    version_name=None,
                )
        except Exception as e:
            print(f'create_version on analyze failed: {e}')

        # 返回标准格式的数据（兼容前端显示）
        # 确保 solutionLanguage 字段存在，解析阶段留空由后续测试用例生成环节填写
        if 'solutionLanguage' not in standard_rule:
            standard_rule['solutionLanguage'] = ''
        
        return jsonify({
            'success': True,
            'data': {
                'problemId': str(db_id),  # 使用数字ID
                'problem_id': str(db_id),  # 兼容旧字段
                'solutionLanguage': standard_rule.get('solutionLanguage') or '',
                'title': nlp_result.get('title', ''),
                'description': full_desc,
                'inputFormat': input_format,
                'variables': variables,  # 扁平化的变量列表
                'format': input_format.get('format', ''),
                'expressionConstraints': input_format.get('expressionConstraints', []),
                'testCaseRules': standard_rule.get('testCaseRules', {}),
                # 完整规则（用于前端编辑）
                'rule': standard_rule,
                # 兼容旧格式的返回（用于前端显示）
                'input_lines': [
                    {
                        'line_number': idx + 1,
                        'variables': [v for v in variables if v.get('name')],
                        'description': f"变量定义"
                    }
                    for idx in range(len(variables)) if variables
                ] if variables else [],
                'constraints': nlp_result.get('constraints', []),
                'confidence': nlp_result.get('confidence', 0.8),
                'parsing_steps': nlp_result.get('parsing_steps', []),
                'parse_timings_ms': (nlp_result.get('hybrid_meta') or {}).get('stage_timings_ms'),
                'llm_parse': {
                    'called': llm_parse_info.get('called'),
                    'reason': llm_parse_info.get('reason'),
                    'error': llm_parse_info.get('error'),
                    'used_path': llm_parse_info.get('used_path'),
                },
            }
        })
        
    except Exception as e:
        import traceback
        print(f"分析异常: {traceback.format_exc()}")
        return jsonify({'success': False, 'message': f'分析失败: {str(e)}'})


# 注：本系统只生成「测试用例规则」JSON，不生成具体测试用例数据，
# 也不执行测试。原 /api/generate、/api/execute 等接口已彻底删除，
# 下游测试数据生成模块请通过 /api/rules/<problemId> 拉取规则后自行处理。


@app.route('/api/rule-template', methods=['GET'])
def api_rule_template():
    """返回规范规则模版（符合下游 JSON 格式说明），用于新建规则/模板的默认值。"""
    try:
        include_example = request.args.get('example', 'false').lower() == 'true'
        template = get_canonical_template(include_example=include_example)
        return jsonify({'success': True, 'template': template})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500


@app.route('/api/save_rule', methods=['POST'])
@require_token
def save_rule():
    """保存JSON规则文件（标准格式）- 同时保存到文件和数据库"""
    try:
        data = request.get_json()
        rule = data.get('rule')
        
        if not rule:
            return jsonify({'success': False, 'message': '没有提供规则数据'})
        
        # 如果是旧格式，转换为标准格式
        if 'problemId' not in rule:
            rule = rule_generator.convert_to_standard_format(rule)
        
        # 确保 solutionLanguage 字段存在（可为空，由后续测试用例生成环节填写）
        if 'solutionLanguage' not in rule:
            rule['solutionLanguage'] = ''
        
        # 保存/导出前按规范校验，保证下游可解析
        valid, schema_errors = validate_rule_against_schema(rule)
        if not valid:
            return jsonify({
                'success': False,
                'message': '规则不符合规范，无法保存',
                'schemaErrors': schema_errors,
            }), 400
        
        # 提取 problemId（可能是字符串或数字）
        problem_id = rule.get('problemId')
        
        # 保存到数据库（会返回数字ID）
        user_info = g.current_user if hasattr(g, 'current_user') else {}
        if not isinstance(user_info, dict):
            user_info = {}
        created_by = user_info.get('username', 'teacher')
        try:
            created_by_user_id = int(user_info.get('id', 1))
        except (TypeError, ValueError):
            created_by_user_id = 1
        role = user_info.get('role')

        # 更新已有题目时：与发布/撤回一致，仅创建者、admin、或该学科课程负责人可改规则
        pid_existing = normalize_problem_id(problem_id)
        if pid_existing is not None:
            owner_id_int, sid_int = query_helpers.get_problem_owner_subject(int(pid_existing))
            is_owner = owner_id_int is not None and owner_id_int == created_by_user_id
            if role != 'admin' and not is_owner and not can_manage_subject(sid_int):
                return jsonify({
                    'success': False,
                    'message': '没有修改该题目的权限（仅创建者、管理员或对应学科负责人可编辑）',
                }), 403

        set_status_draft = bool(data.get('set_status_draft')) if isinstance(data, dict) else False
        db_id = rule_db.save_rule(
            problem_id, rule,
            created_by=created_by,
            created_by_user_id=created_by_user_id,
            set_status_draft=set_status_draft,
        )
        
        if not db_id:
            return jsonify({'success': False, 'message': '保存规则到数据库失败'})
        
        # 更新 rule 中的 problemId 为数字ID
        rule['problemId'] = str(db_id)
        
        # 保存到文件（使用数字ID）
        rule_path = rule_generator.save_rule(rule)

        # 写入规则版本快照
        change_summary = (data.get('change_summary') or '').strip() if isinstance(data, dict) else ''
        try:
            from db import extra_queries as _extra_q
            try:
                pid_int = int(db_id)
            except (TypeError, ValueError):
                pid_int = None
            if pid_int:
                _extra_q.create_version(
                    problem_id=pid_int,
                    rule_json=rule,
                    created_by_user_id=created_by_user_id,
                    change_type='minor',
                    change_summary=change_summary or '手工编辑 JSON 规则',
                    version_name=None,
                )
        except Exception as e:
            print(f'create_version on save_rule failed: {e}')
        
        log_operation('save_rule', 'rule', db_id, 200, {'problemId': str(db_id)})
        return jsonify({
            'success': True, 
            'message': f'规则已保存到文件和数据库',
            'file_path': rule_path,
            'database_saved': True,
            'problemId': str(db_id)
        })
        
    except Exception as e:
        import traceback
        print(f"保存规则异常: {traceback.format_exc()}")
        return jsonify({'success': False, 'message': f'保存失败: {str(e)}'})


@app.route('/api/export', methods=['POST'])
@require_token
def export_results():
    """
    导出规则（支持多种格式）。
    本系统仅生成规则，不导出具体测试用例文件。
    
    请求体示例：
    {
      "problem_id": 1,
      "format": "json" | "yaml" | "xml"   # 默认 json
    }
    """
    try:
        data = request.get_json() or {}
        problem_id = data.get('problem_id')
        export_format = (data.get('format') or 'json').lower()
        if not problem_id:
            return jsonify({'success': False, 'message': '缺少问题ID'}), 400

        # 从数据库获取标准规则
        standard_rule = rule_db.get_rule(problem_id)
        if not standard_rule:
            # 兼容：如数据库未同步，可尝试从规则文件读取
            rule_path = PATHS['rules_dir'] / f'{problem_id}.json'
            if rule_path.exists():
                with open(rule_path, 'r', encoding='utf-8') as f:
                    standard_rule = json.load(f)
        if not standard_rule:
            return jsonify({'success': False, 'message': '未找到该题目的规则 JSON'}), 404

        # 导出前按规范校验，保证下游可解析
        valid, schema_errors = validate_rule_against_schema(standard_rule)
        if not valid:
            return jsonify({
                'success': False,
                'message': '规则不符合规范，无法导出',
                'schemaErrors': schema_errors,
            }), 400

        # 根据导出格式构造内容
        mimetype = 'application/json; charset=utf-8'
        ext = 'json'
        payload = ''

        if export_format == 'yaml':
            try:
                import yaml  # type: ignore
            except ImportError:
                return jsonify({'success': False, 'message': '服务器未安装 PyYAML，无法导出 YAML 格式'}), 500
            payload = yaml.safe_dump(standard_rule, allow_unicode=True, sort_keys=False)
            mimetype = 'application/x-yaml; charset=utf-8'
            ext = 'yaml'
        elif export_format == 'xml':
            from xml.etree.ElementTree import Element, tostring

            def to_xml(parent, key, value):
                import numbers
                if isinstance(value, dict):
                    elem = Element(str(key))
                    for k, v in value.items():
                        to_xml(elem, k, v)
                    parent.append(elem)
                elif isinstance(value, list):
                    list_elem = Element(str(key))
                    for item in value:
                        to_xml(list_elem, 'item', item)
                    parent.append(list_elem)
                elif isinstance(value, (str, bytes, numbers.Number, bool)) or value is None:
                    elem = Element(str(key))
                    if value is None:
                        elem.text = ''
                    else:
                        elem.text = str(value)
                    parent.append(elem)
                else:
                    elem = Element(str(key))
                    elem.text = str(value)
                    parent.append(elem)

            root = Element('rule')
            for k, v in standard_rule.items():
                to_xml(root, k, v)
            payload = tostring(root, encoding='utf-8', xml_declaration=True).decode('utf-8')
            mimetype = 'application/xml; charset=utf-8'
            ext = 'xml'
        else:
            # 默认 JSON
            payload = json.dumps(standard_rule, ensure_ascii=False, indent=2)
            mimetype = 'application/json; charset=utf-8'
            ext = 'json'

        try:
            pid = int(problem_id) if isinstance(problem_id, str) and problem_id.isdigit() else None
        except (TypeError, ValueError):
            pid = None
        log_operation('export_rule', 'problem', pid, 200, {'problem_id': str(problem_id), 'format': export_format})

        from flask import Response
        filename = f"problem_{problem_id}_rule.{ext}"
        resp = Response(payload, mimetype=mimetype)
        resp.headers['Content-Disposition'] = f'attachment; filename="{filename}"'
        return resp
    except Exception as e:
        return jsonify({'success': False, 'message': f'导出规则失败: {str(e)}'}), 500


@app.route('/api/problems')
@require_token
def list_problems():
    """列出所有问题（优先从数据库读取），支持按关键字、学科、章节和标签筛选。

    查询参数：
      - q              关键字（标题/描述/ID 模糊）
      - subject_id     学科 ID
      - chapter_id     章节 ID（兼容 category_id 别名）
      - tag_ids        标签 ID 逗号分隔
    """
    try:
        keyword = (request.args.get('q') or '').strip()
        subject_id_q = (request.args.get('subject_id') or '').strip() or None
        chapter_id_q = (request.args.get('chapter_id') or request.args.get('category_id') or '').strip() or None
        tag_ids_param = (request.args.get('tag_ids') or '').strip() or None

        # 优先从数据库读取（仅已发布题目；草稿只在「我的草稿」）
        db_rules = rule_db.list_rules(limit=1000, published_only=True)

        if db_rules:
            items = [
                {
                    'id': rule.get('id') or rule['problemId'],
                    'problemId': rule['problemId'],
                    'title': rule.get('title', ''),
                    'description': rule.get('description', ''),
                    'solutionLanguage': (rule.get('rule', {}) or {}).get('solutionLanguage') or '',
                    'created_at': rule.get('created_at', ''),
                    'updated_at': rule.get('updated_at', ''),
                    'created_by': rule.get('created_by', 'teacher')
                }
                for rule in db_rules
            ]

            # 补充学科 / 章节 / 标签信息
            try:
                id_ints = []
                for it in items:
                    pid = it.get('id')
                    if pid is not None:
                        try:
                            id_ints.append(int(pid))
                        except (TypeError, ValueError):
                            pass
                if id_ints:
                    chap_map, tag_map, sub_map = query_helpers.get_problems_categories_tags(id_ints)
                    for it in items:
                        pid = it.get('id')
                        pid_int = None
                        if pid is not None:
                            try:
                                pid_int = int(pid)
                            except (TypeError, ValueError):
                                pass
                        it['chapter'] = chap_map.get(pid_int) if pid_int is not None else None
                        it['subject'] = sub_map.get(pid_int) if pid_int is not None else None
                        # 兼容旧前端字段名 category（实际为 chapter）
                        it['category'] = it['chapter']
                        it['tags'] = tag_map.get(pid_int, []) if pid_int is not None else []
            except Exception as e:
                print(f"list_problems 补充学科/章节/标签失败（可忽略）: {e}")

            if keyword:
                kw = keyword.lower()
                items = [
                    item for item in items
                    if kw in (item.get('title') or '').lower()
                    or kw in (item.get('description') or '').lower()
                    or kw in str(item.get('id', ''))
                ]

            if subject_id_q:
                try:
                    sid_int = int(subject_id_q)
                    items = [
                        item for item in items
                        if (item.get('subject') or {}).get('id') == sid_int
                    ]
                except ValueError:
                    pass

            if chapter_id_q:
                try:
                    cid_int = int(chapter_id_q)
                    items = [
                        item for item in items
                        if (item.get('chapter') or {}).get('id') == cid_int
                    ]
                except ValueError:
                    pass

            if tag_ids_param:
                try:
                    want_ids = {
                        int(x) for x in tag_ids_param.split(',') if x.strip().isdigit()
                    }
                    if want_ids:
                        def has_tag(it):
                            tags = it.get('tags') or []
                            return any(
                                (t.get('id') in want_ids) for t in tags if t.get('id') is not None
                            )
                        items = [item for item in items if has_tag(item)]
                except ValueError:
                    pass

            return jsonify({'success': True, 'data': items})
        else:
            # 规则生成只依赖数据库/规则文件；本接口在“数据库无规则”时返回空列表。
            return jsonify({'success': True, 'data': []})
    except Exception as e:
        import traceback
        print(f"列出问题异常: {traceback.format_exc()}")
        return jsonify({'success': False, 'message': f'获取问题列表失败: {str(e)}'})


@app.route('/api/problems/<problem_id>')
@require_token
def get_problem(problem_id):
    """获取问题详情（标准格式）- 优先从数据库读取，如果不存在则从文件读取"""
    try:
        # 1. 优先从数据库读取
        standard_rule = rule_db.get_rule(problem_id)
        
        # 2. 如果数据库中没有，从文件读取
        if not standard_rule:
            rule_path = PATHS['rules_dir'] / f'{problem_id}.json'
            if rule_path.exists():
                with open(rule_path, 'r', encoding='utf-8') as f:
                    standard_rule = json.load(f)
                # 读取后保存到数据库（同步）
                if standard_rule:
                    user_info = g.current_user if hasattr(g, 'current_user') else {}
                    created_by = user_info.get('username', 'teacher')
                    try:
                        created_by_user_id = int(user_info.get('id', 1))
                    except (TypeError, ValueError):
                        created_by_user_id = 1
                    rule_db.save_rule(problem_id, standard_rule, created_by=created_by, created_by_user_id=created_by_user_id)
        
        if not standard_rule:
            return jsonify({'success': False, 'message': '问题不存在'}), 404
        
        # 返回标准格式的数据（兼容 inputFormat 缺失或为 null）
        input_format = _as_dict(standard_rule.get('inputFormat'))

        # 额外查询 problems 表中的状态、可见性、分类与标签等（SQLAlchemy）
        pid_val = standard_rule.get('problemId', problem_id)
        try:
            pid_int = int(pid_val) if pid_val is not None else problem_id
        except (TypeError, ValueError):
            pid_int = problem_id
        status, visibility, chapter, tags, subject = query_helpers.get_problem_meta(pid_int)
        # 题目全文与标题从 problems 表按 id 取（下游格式规则无 description/title 字段）
        problem_description = query_helpers.get_problem_description(pid_int)
        if problem_description is None:
            problem_description = standard_rule.get('description') or input_format.get('description', '')
        problem_title = query_helpers.get_problem_title(pid_int)
        if problem_title is None:
            problem_title = standard_rule.get('title', '')
        return jsonify({
            'success': True,
            'data': {
                'problemId': standard_rule.get('problemId', problem_id),
                'problem_id': standard_rule.get('problemId', problem_id),  # 兼容旧字段
                'solutionLanguage': standard_rule.get('solutionLanguage') or '',
                'inputFormat': input_format,
                'testCaseRules': standard_rule.get('testCaseRules', {}),
                'expressionConstraints': input_format.get('expressionConstraints', []),
                'title': problem_title or '',
                'description': problem_description or '',
                'variables': input_format.get('variables', []),
                'format': input_format.get('format', ''),
                'status': status,
                'visibility': visibility,
                'subject': subject,
                'chapter': chapter,
                # 兼容旧前端字段名 category（实际为 chapter）
                'category': chapter,
                'tags': tags,
                # 完整规则（用于前端编辑）
                'rule': standard_rule
            }
        })
    except Exception as e:
        import traceback
        print(f"获取问题异常: {traceback.format_exc()}")
        return jsonify({'success': False, 'message': f'获取问题失败: {str(e)}'})


@app.route('/api/problems/<int:problem_id>/validate', methods=['POST'])
@require_token
def validate_problem_rule(problem_id: int):
    """
    对指定题目的规则做一次完整性校验，并写入 rule_validations 表。
    - 任意已登录用户均可调用（admin / course_lead / teacher）
    - 使用 evaluate_rule_completeness 做结构与表达式约束体检
    - 若存在对应 rule_versions 记录，则同时更新其 validation_status 字段
    返回：
    {
      success: true,
      data: { id, problem_id, rule_version_id, validation_type, status, score, summary }
    }
    """
    try:
        user_info = g.current_user if hasattr(g, 'current_user') else None
        if not user_info:
            return jsonify({'success': False, 'message': '未登录或会话已失效'}), 401
        role = user_info.get('role', 'teacher')
        try:
            user_id = int(user_info.get('id', 0))
        except (TypeError, ValueError):
            user_id = None

        # 获取规则（标准格式）
        standard_rule = rule_db.get_rule(problem_id)
        if not standard_rule:
            return jsonify({'success': False, 'message': '未找到该题目的规则 JSON'}), 404

        # 计算完整性指标
        result = evaluate_rule_completeness(standard_rule)
        validation_type = result['validation_type']
        status = result['status']
        score = float(result['score'])
        summary = result['summary']
        issues = result['issues']
        suggestions = result['suggestions']

        # 查找最新规则版本（若存在）
        latest_version_id = query_helpers.get_latest_rule_version_id(problem_id)

        # 写入 rule_validations
        from db import extra_queries as _extra_q
        vid = _extra_q.create_validation(
            problem_id=problem_id,
            rule_version_id=latest_version_id,
            validation_type=validation_type,
            status=status,
            score=score,
            result_summary=summary,
            result_details={'issues': issues},
            suggestions=suggestions,
            validated_by=user_id,
        )

        # 更新最新版本的 validation_status（若存在版本与校验记录）
        if latest_version_id and vid:
            query_helpers.update_rule_version_validation_status(latest_version_id, status)

        log_operation(
            'validate_rule',
            'problem',
            problem_id,
            200,
            {
                'problem_id': problem_id,
                'validation_type': validation_type,
                'status': status,
                'score': score,
            },
        )

        return jsonify({
            'success': True,
            'data': {
                'id': vid,
                'problem_id': problem_id,
                'rule_version_id': latest_version_id,
                'validation_type': validation_type,
                'status': status,
                'score': score,
                'summary': summary,
            }
        })
    except Exception as e:
        import traceback
        print(f"规则校验异常: {traceback.format_exc()}")
        return jsonify({'success': False, 'message': f'规则校验失败: {str(e)}'}), 500


@app.route('/api/problems/<int:problem_id>/validate-conflict', methods=['POST'])
@require_token
def validate_problem_conflict(problem_id: int):
    """
    对指定题目的规则做一次“冲突检测”，写入 rule_validations 表，validation_type='conflict'。
    逻辑与 /validate 类似，但使用 detect_rule_conflicts，并且不会覆盖完整性校验记录。
    """
    try:
        user_info = g.current_user if hasattr(g, 'current_user') else None
        if not user_info:
            return jsonify({'success': False, 'message': '未登录或会话已失效'}), 401
        role = user_info.get('role', 'teacher')
        try:
            user_id = int(user_info.get('id', 0))
        except (TypeError, ValueError):
            user_id = None

        standard_rule = rule_db.get_rule(problem_id)
        if not standard_rule:
            return jsonify({'success': False, 'message': '未找到该题目的规则 JSON'}), 404

        result = detect_rule_conflicts(standard_rule)
        validation_type = result['validation_type']
        status = result['status']
        score = float(result['score'])
        summary = result['summary']
        issues = result['issues']
        suggestions = result['suggestions']

        latest_version_id = query_helpers.get_latest_rule_version_id(problem_id)

        from db import extra_queries as _extra_q
        vid = _extra_q.create_validation(
            problem_id=problem_id,
            rule_version_id=latest_version_id,
            validation_type=validation_type,
            status=status,
            score=score,
            result_summary=summary,
            result_details={'issues': issues},
            suggestions=suggestions,
            validated_by=user_id,
        )

        if latest_version_id and vid and status in ('failed', 'warning', 'passed'):
            query_helpers.update_rule_version_validation_status(latest_version_id, status)

        log_operation(
            'validate_conflict',
            'problem',
            problem_id,
            200,
            {
                'problem_id': problem_id,
                'validation_type': validation_type,
                'status': status,
                'score': score,
            },
        )

        return jsonify({
            'success': True,
            'data': {
                'id': vid,
                'problem_id': problem_id,
                'rule_version_id': latest_version_id,
                'validation_type': validation_type,
                'status': status,
                'score': score,
                'summary': summary,
            }
        })
    except Exception as e:
        import traceback
        print(f"规则冲突检测异常: {traceback.format_exc()}")
        return jsonify({'success': False, 'message': f'规则冲突检测失败: {str(e)}'}), 500


@app.route('/api/problems/<int:problem_id>/validate-consistency', methods=['POST'])
@require_token
def validate_problem_consistency(problem_id: int):
    """
    对指定题目的规则做一次“一致性校验”，检查规则与题目原文的一致程度。
    简单实现：比较变量名在题目原文中的出现情况，给出一个 0~1 的得分。
    结果写入 rule_validations 表，validation_type='consistency'。
    """
    try:
        user_info = g.current_user if hasattr(g, 'current_user') else None
        if not user_info:
            return jsonify({'success': False, 'message': '未登录或会话已失效'}), 401
        role = user_info.get('role', 'teacher')
        try:
            user_id = int(user_info.get('id', 0))
        except (TypeError, ValueError):
            user_id = None

        standard_rule = rule_db.get_rule(problem_id)
        if not standard_rule:
            return jsonify({'success': False, 'message': '未找到该题目的规则 JSON'}), 404

        from db import query_helpers as _qh
        problem_text = _qh.get_latest_parsing_input(problem_id) or standard_rule.get('description') or ''
        if not problem_text:
            return jsonify({'success': False, 'message': '未找到题目原文，无法进行一致性校验'}), 400

        input_format = _as_dict(standard_rule.get('inputFormat'))
        vars_list = input_format.get('variables') or []

        text_lower = problem_text.lower()
        total_vars = 0
        mentioned = 0
        for v in vars_list:
            name = (v.get('name') or '').strip()
            if not name:
                continue
            total_vars += 1
            if name.lower() in text_lower or f'`{name}`'.lower() in text_lower:
                mentioned += 1

        if total_vars == 0:
            score_raw = 0.5
        else:
            ratio = mentioned / total_vars
            score_raw = 0.4 + 0.6 * ratio

        score = round(score_raw, 2)
        if score >= 0.75:
            status = 'passed'
            summary = f'规则与题目原文在变量层面高度一致：{mentioned}/{total_vars} 个变量在原文中有明确提及。'
        elif score >= 0.5:
            status = 'warning'
            summary = f'规则与题目原文在变量层面部分一致：{mentioned}/{total_vars} 个变量在原文中被提及，建议人工检查未提及变量。'
        else:
            status = 'failed'
            summary = f'规则与题目原文的一致性较差：仅 {mentioned}/{total_vars} 个变量在原文中有明确提及，请重点检查规则定义是否遗漏或命名不一致。'

        suggestions = []
        if total_vars > 0 and mentioned < total_vars:
            suggestions.append('请检查未在题目原文中出现的变量名，确认是否命名不一致或规则中多出无关变量。')
        if total_vars == 0:
            suggestions.append('规则中尚未识别任何变量，请先完善输入格式后再进行一致性校验。')

        latest_version_id = query_helpers.get_latest_rule_version_id(problem_id)
        from db import extra_queries as _extra_q
        vid = _extra_q.create_validation(
            problem_id=problem_id,
            rule_version_id=latest_version_id,
            validation_type='consistency',
            status=status,
            score=score,
            result_summary=summary,
            result_details={
                'total_variables': total_vars,
                'mentioned_variables': mentioned,
            },
            suggestions=suggestions,
            validated_by=user_id,
        )

        if latest_version_id and vid:
            query_helpers.update_rule_version_validation_status(latest_version_id, status)

        log_operation(
            'validate_consistency',
            'problem',
            problem_id,
            200,
            {
                'problem_id': problem_id,
                'validation_type': 'consistency',
                'status': status,
                'score': score,
            },
        )

        return jsonify({
            'success': True,
            'data': {
                'id': vid,
                'problem_id': problem_id,
                'rule_version_id': latest_version_id,
                'validation_type': 'consistency',
                'status': status,
                'score': score,
                'summary': summary,
            }
        })
    except Exception as e:
        import traceback
        print(f"规则一致性校验异常: {traceback.format_exc()}")
        return jsonify({'success': False, 'message': f'规则一致性校验失败: {str(e)}'}), 500


@app.route('/api/problems/<int:problem_id>/validate-llm', methods=['POST'])
@require_token
def validate_problem_llm(problem_id: int):
    """
    对指定题目使用本地大模型做辅助校验：将题目描述与规则 JSON 发给本地模型（如 Ollama），
    检查一致性、遗漏约束、格式合理性等，结果写入 rule_validations 表，validation_type='llm'。
    触发方式：前端手动点击「大模型辅助校验」；所有已登录用户均可调用。
    """
    try:
        user_info = g.current_user if hasattr(g, 'current_user') else None
        if not user_info:
            return jsonify({'success': False, 'message': '未登录或会话已失效'}), 401
        try:
            user_id = int(user_info.get('id', 0))
        except (TypeError, ValueError):
            user_id = None

        standard_rule = rule_db.get_rule(problem_id)
        if not standard_rule:
            return jsonify({'success': False, 'message': '未找到该题目的规则 JSON'}), 404

        from db import query_helpers as _qh
        problem_text = _qh.get_latest_parsing_input(problem_id) or standard_rule.get('description') or ''
        if not problem_text:
            return jsonify({'success': False, 'message': '未找到题目原文，无法进行大模型辅助校验'}), 400

        result = validate_with_llm(problem_text, standard_rule)
        status = result['status']
        score = float(result['score'])
        summary = result['result_summary']
        suggestions = result.get('suggestions') or []

        latest_version_id = query_helpers.get_latest_rule_version_id(problem_id)
        from db import extra_queries as _extra_q
        vid = _extra_q.create_validation(
            problem_id=problem_id,
            rule_version_id=latest_version_id,
            validation_type='llm',
            status=status,
            score=score,
            result_summary=summary,
            result_details=result.get('result_details'),
            suggestions=suggestions,
            validated_by=user_id,
        )

        if latest_version_id and vid:
            query_helpers.update_rule_version_validation_status(latest_version_id, status)

        log_operation(
            'validate_llm',
            'problem',
            problem_id,
            200,
            {'problem_id': problem_id, 'validation_type': 'llm', 'status': status, 'score': score},
        )

        return jsonify({
            'success': True,
            'data': {
                'id': vid,
                'problem_id': problem_id,
                'rule_version_id': latest_version_id,
                'validation_type': 'llm',
                'status': status,
                'score': score,
                'summary': summary,
            }
        })
    except Exception as e:
        import traceback
        print(f"规则大模型辅助校验异常: {traceback.format_exc()}")
        return jsonify({'success': False, 'message': f'大模型辅助校验失败: {str(e)}'}), 500


@app.route('/api/problems/<int:problem_id>/validate-similarity', methods=['POST'])
@require_token
def validate_problem_similarity(problem_id: int):
    """
    对指定题目做一次“相似度校验”：与库中其他题目的规则做结构相似度比对，
    结果写入 rule_similarities 表，并写入一条 rule_validations（validation_type='similarity'）。
    """
    try:
        user_info = g.current_user if hasattr(g, 'current_user') else None
        if not user_info:
            return jsonify({'success': False, 'message': '未登录或会话已失效'}), 401
        role = user_info.get('role', 'teacher')
        try:
            user_id = int(user_info.get('id', 0))
        except (TypeError, ValueError):
            user_id = None

        current_rule = rule_db.get_rule(problem_id)
        if not current_rule:
            return jsonify({'success': False, 'message': '未找到该题目的规则 JSON'}), 404

        all_rules = rule_db.list_rules(limit=500)
        similar_pairs = []  # [(other_id, score, details), ...]
        for item in all_rules:
            other_id = item.get('id') or item.get('problemId')
            try:
                other_id = int(other_id)
            except (TypeError, ValueError):
                continue
            if other_id == problem_id:
                continue
            other_rule = item.get('rule') if isinstance(item.get('rule'), dict) else rule_db.get_rule(other_id)
            if not other_rule:
                continue
            score = compute_rule_structure_similarity(current_rule, other_rule)
            if score <= 0:
                continue
            details = {
                'other_problem_id': other_id,
                'other_title': item.get('title', ''),
            }
            similar_pairs.append((other_id, score, details))
            from db import extra_queries as _eq
            _eq.add_or_update_similarity(
                problem_id, other_id, 'structure', score,
                comparison_details=details,
            )

        # 按相似度降序，取最高分作为本次校验的“代表”
        similar_pairs.sort(key=lambda x: x[1], reverse=True)
        max_score = similar_pairs[0][1] if similar_pairs else 0.0
        count = len(similar_pairs)
        if max_score >= 0.8:
            status = 'warning'
            summary = f'与 {count} 道题目进行了结构相似度比对，最高相似度 {max_score:.2%}，存在高度相似规则，请确认是否重复或可复用。'
        elif max_score >= 0.5:
            status = 'warning'
            summary = f'与 {count} 道题目进行了结构相似度比对，最高相似度 {max_score:.2%}。'
        else:
            status = 'passed'
            summary = f'与 {count} 道题目进行了结构相似度比对，最高相似度 {max_score:.2%}，未发现高度相似规则。'
        score_val = 1.0 - max_score  # 得分：越不相似越高

        latest_version_id = query_helpers.get_latest_rule_version_id(problem_id)
        from db import extra_queries as _eq
        vid = _eq.create_validation(
            problem_id=problem_id,
            rule_version_id=latest_version_id,
            validation_type='similarity',
            status=status,
            score=round(score_val, 2),
            result_summary=summary,
            result_details={'similar_count': count, 'max_similarity': max_score, 'pairs': [p[:2] for p in similar_pairs[:10]]},
            suggestions=['可前往「相似题目」列表查看并对比具体题目。'] if similar_pairs else None,
            validated_by=user_id,
        )

        log_operation(
            'validate_similarity',
            'problem',
            problem_id,
            200,
            {'problem_id': problem_id, 'similar_count': count, 'max_similarity': max_score},
        )

        return jsonify({
            'success': True,
            'data': {
                'id': vid,
                'problem_id': problem_id,
                'rule_version_id': latest_version_id,
                'validation_type': 'similarity',
                'status': status,
                'score': round(score_val, 2),
                'summary': summary,
                'similar_count': count,
                'max_similarity': max_score,
            }
        })
    except Exception as e:
        import traceback
        print(f"相似度校验异常: {traceback.format_exc()}")
        return jsonify({'success': False, 'message': f'相似度校验失败: {str(e)}'}), 500


def _batch_pick_cell(row, aliases):
    """按别名顺序读取 Excel 列（大小写/前后空格不敏感），返回去首尾空白后的字符串。"""
    alias_norm = {_batch_norm_text(a) for a in (aliases or []) if _batch_norm_text(a)}
    if not alias_norm:
        return ''

    candidates = []
    try:
        if hasattr(row, 'index'):
            candidates = list(row.index)
    except Exception:
        candidates = []
    # 兜底：确保显式 aliases 仍会被尝试
    candidates.extend(list(aliases or []))

    seen = set()
    for key in candidates:
        key_str = str(key)
        key_norm = _batch_norm_text(key_str)
        if not key_norm or key_norm not in alias_norm:
            continue
        if key_norm in seen:
            continue
        seen.add(key_norm)
        try:
            val = row.get(key)
        except Exception:
            val = None
        if val is None:
            continue
        text = str(val).strip()
        if text and text.lower() != 'nan':
            return text
    return ''


def _batch_norm_text(text: str) -> str:
    return re.sub(r'\s+', '', str(text or '').strip()).lower()


def _batch_has_column(df, aliases) -> bool:
    """判断 DataFrame 是否存在 aliases 中任一列（大小写/空格不敏感）。"""
    try:
        cols_norm = {_batch_norm_text(c) for c in list(df.columns) if _batch_norm_text(c)}
    except Exception:
        cols_norm = set()
    alias_norm = {_batch_norm_text(a) for a in (aliases or []) if _batch_norm_text(a)}
    return bool(cols_norm & alias_norm)


def _build_batch_subject_chapter_resolver(user_info):
    """构建 subject/chapter 识别器，返回 (resolver, lead_subject_ids_set)。"""
    role = (user_info or {}).get('role', 'teacher')
    try:
        uid = int((user_info or {}).get('id', 0))
    except (TypeError, ValueError):
        uid = 0

    subjects = query_helpers.list_subjects(active_only=True) or []
    chapters = query_helpers.list_chapters(active_only=True) or []

    subject_by_id = {}
    subject_by_key = {}
    for s in subjects:
        sid = s.get('id')
        if sid is None:
            continue
        sid = int(sid)
        subject_by_id[sid] = s
        keys = {
            _batch_norm_text(s.get('name')),
            _batch_norm_text(s.get('code')),
            _batch_norm_text(sid),
        }
        for k in keys:
            if k:
                subject_by_key[k] = sid

    chapter_by_id = {}
    chapter_by_subject_name = {}
    chapter_by_name = {}
    for c in chapters:
        cid = c.get('id')
        sid = c.get('subject_id')
        if cid is None or sid is None:
            continue
        cid = int(cid)
        sid = int(sid)
        chapter_by_id[cid] = c
        name_key = _batch_norm_text(c.get('name'))
        if name_key:
            chapter_by_subject_name.setdefault((sid, name_key), []).append(c)
            chapter_by_name.setdefault(name_key, []).append(c)
        chapter_by_name.setdefault(_batch_norm_text(cid), []).append(c)

    lead_subject_ids = set()
    if role == 'course_lead':
        try:
            lead_subject_ids = {int(x) for x in (query_helpers.get_user_lead_subject_ids(uid) or [])}
        except Exception:
            lead_subject_ids = set()

    def resolve(subject_raw: str, chapter_raw: str):
        subject_id = None
        chapter_id = None

        # 1) 学科识别（按 id / code / name）—— 最佳努力匹配，未找到时不绑定但不失败行（可在详情页手动设置）
        if subject_raw:
            sid = subject_by_key.get(_batch_norm_text(subject_raw))
            if sid is not None:
                subject_id = int(sid)
            # 否则 subject_id 保持 None，未识别的学科不会导致整行失败（name、language 等仍会保存）

        # 2) 章节识别（优先在已识别学科下匹配）
        if chapter_raw:
            chap_key = _batch_norm_text(chapter_raw)
            if subject_id is not None:
                direct = chapter_by_id.get(int(chapter_raw)) if str(chapter_raw).strip().isdigit() else None
                if direct is not None:
                    if int(direct.get('subject_id')) != subject_id:
                        return None, None, f"章节不属于学科: {chapter_raw}"
                    chapter_id = int(direct.get('id'))
                    return subject_id, chapter_id, None
                matches = chapter_by_subject_name.get((subject_id, chap_key), [])
                if not matches:
                    return None, None, f"章节无法识别或不属于学科: {chapter_raw}"
                chapter_id = int(matches[0].get('id'))
            else:
                global_matches = chapter_by_name.get(chap_key, [])
                if len(global_matches) == 0:
                    return None, None, f"章节无法识别: {chapter_raw}"
                if len(global_matches) > 1:
                    return None, None, f"章节匹配到多个学科，请同时提供 subject: {chapter_raw}"
                matched = global_matches[0]
                chapter_id = int(matched.get('id'))
                subject_id = int(matched.get('subject_id'))

        # 3) 课程负责人权限限制
        if role == 'course_lead' and subject_id is not None and subject_id not in lead_subject_ids:
            return None, None, f"无权写入该学科（subject_id={subject_id}）"

        return subject_id, chapter_id, None

    return resolve


@app.route('/api/analyze-batch', methods=['POST'])
@require_token
def analyze_problem_batch():
    """
    批量解析 Excel 中的题目描述并生成规则。

    Excel 表头约定（列名大小写/空格不敏感，支持中文别名）：
    - description: 题目完整描述（必填）
    - name/title/题目名称/题目名: 题目标题（可选，优先写入 problems.title 并显示在详情页）
    - subject/学科/subject_name: 学科（可选；支持 id/code/name 最佳努力匹配，未精确匹配时仍保存题目但不绑定学科，可在详情页手动设置）
    - chapter/章节/知识点/category: 章节（可选；建议配合 subject 使用）
    - language/solutionLanguage/语言: 语言（可选：c/cpp/java/python 等，存储到规则的 solutionLanguage 字段）
    - tags/标签: 逗号/分号分隔的标签（可选）
    """
    try:
        user_info = g.current_user if hasattr(g, 'current_user') else None
        if not user_info:
            return jsonify({'success': False, 'message': '未登录或会话已失效'}), 401
        resolver = _build_batch_subject_chapter_resolver(user_info)
        file = request.files.get('file')
        if not file:
            return jsonify({'success': False, 'message': '请上传包含题目的 Excel 文件（字段 description 必填）'}), 400

        try:
            df = pd.read_excel(file)
        except Exception as e:
            return jsonify({'success': False, 'message': f'读取 Excel 失败: {e}'}), 400

        if not _batch_has_column(df, ['description', '题目描述', '描述']):
            return jsonify({'success': False, 'message': 'Excel 必须包含表头列 description'}), 400

        created_by = user_info.get('username', 'teacher')
        try:
            created_by_user_id = int(user_info.get('id', 1))
        except (TypeError, ValueError):
            created_by_user_id = 1

        results = []
        for idx, row in df.iterrows():
            desc = _batch_pick_cell(row, ['description', '题目描述', '描述'])
            if not desc:
                continue
            excel_name = _batch_pick_cell(row, ['name', 'title', '题目名称', '题目名'])
            subject_raw = _batch_pick_cell(row, ['subject', '学科', 'subject_name'])
            chapter_raw = _batch_pick_cell(row, ['chapter', '章节', '知识点', 'category'])
            solution_language = _batch_pick_cell(row, ['language', 'solutionLanguage', '语言'])
            tags_str = _batch_pick_cell(row, ['tags', '标签'])

            row_started = time.time()
            desc_for_log = desc
            try:
                subject_id_in, chapter_id_in, classify_err = resolver(subject_raw, chapter_raw)
                if classify_err:
                    log_parsing(
                        problem_id=None,
                        user_info=user_info,
                        input_text=desc_for_log or '',
                        final_rule=None,
                        status='failed',
                        error_message=classify_err,
                        started_at=row_started,
                        llm_calls=0,
                    )
                    results.append({
                        'row': int(idx) + 2,
                        'status': 'error',
                        'message': classify_err,
                    })
                    continue

                # 与单题解析保持一致：若首行是「题目描述」，去掉这一行
                if desc.startswith("题目描述"):
                    # 删除前缀「题目描述」以及紧跟的冒号/空格/换行
                    desc_clean = desc[len("题目描述"):].lstrip(" ：:\n\r\t")
                else:
                    desc_clean = desc
                desc_for_log = desc_clean

                # 使用 NLP 解析器生成基础规则（格式无顶层 description；inputFormat.description 由 RuleGenerator 从全文提取「输入格式」段）
                nlp_result = parse_problem(
                    "题目",
                    desc_clean,
                    solution_language=solution_language,
                    save_dir=str(PATHS["rules_dir"]),
                )
                standard_rule = rule_generator.convert_to_standard_format(nlp_result)
                _llm_parse_info = _llm_parse_info_from_nlp(nlp_result)
                # 批量导入中 language / solutionLanguage 统一落到规则 JSON 的 solutionLanguage
                if solution_language:
                    standard_rule['solutionLanguage'] = solution_language
                elif 'solutionLanguage' not in standard_rule:
                    standard_rule['solutionLanguage'] = ''
                input_format = _as_dict(standard_rule.get('inputFormat'))

                # 保存为草稿题目（与 /api/analyze 中老师路径一致）
                db_id = rule_db.save_rule(
                    None,
                    standard_rule,
                    created_by=created_by,
                    created_by_user_id=created_by_user_id,
                    problem_full_description=desc_clean,
                    problem_title=excel_name or nlp_result.get('title', ''),
                    subject_id=subject_id_in,
                    chapter_id=chapter_id_in,
                )
                if not db_id:
                    log_parsing(
                        problem_id=None,
                        user_info=user_info,
                        input_text=desc_for_log or '',
                        final_rule=None,
                        status='failed',
                        error_message='保存规则到数据库失败',
                        started_at=row_started,
                        llm_calls=_llm_calls_from_parse_meta(_llm_parse_info),
                    )
                    results.append({
                        'row': int(idx) + 2,
                        'status': 'error',
                        'message': '保存规则到数据库失败',
                    })
                    continue

                standard_rule['problemId'] = str(db_id)
                rule_path = rule_generator.save_rule(standard_rule)

                # 与单题 /api/analyze 一致：写入 parsing_logs，供统计看板「解析次数趋势」统计
                log_parsing(
                    problem_id=db_id,
                    user_info=user_info,
                    input_text=desc_for_log or '',
                    final_rule=standard_rule,
                    status='success',
                    error_message=None,
                    started_at=row_started,
                    llm_calls=_llm_calls_from_parse_meta(_llm_parse_info),
                )

                # 自动写入 Excel 中用户指定的 tags（学科/章节由用户在题目编辑页选择）
                tag_names = set()
                if tags_str:
                    for name in re.split(r'[，,;/]+', tags_str):
                        name = name.strip()
                        if name:
                            tag_names.add(name)
                try:
                    if tag_names:
                        query_helpers.auto_tag_problem(int(db_id), tag_names)
                except Exception as e:
                    print(f'auto_tag_problem in batch failed (ignored): {e}')

                results.append({
                    'row': int(idx) + 2,  # Excel 实际行号（含表头）
                    'status': 'ok',
                    'problemId': str(db_id),
                    'title': excel_name or nlp_result.get('title', ''),
                    'subject_id': subject_id_in,
                    'chapter_id': chapter_id_in,
                })
            except Exception as e:
                log_parsing(
                    problem_id=None,
                    user_info=user_info,
                    input_text=desc_for_log or '',
                    final_rule=None,
                    status='failed',
                    error_message=str(e),
                    started_at=row_started,
                    llm_calls=0,
                )
                results.append({
                    'row': int(idx) + 2,
                    'status': 'error',
                    'message': str(e),
                })

        return jsonify({'success': True, 'data': results})
    except Exception as e:
        import traceback
        print(f'批量解析异常: {traceback.format_exc()}')
        return jsonify({'success': False, 'message': f'批量解析失败: {str(e)}'}), 500


@app.route('/api/analyze-batch/stream', methods=['POST'])
@require_token
def analyze_problem_batch_stream():
    """
    流式批量解析 Excel 中的题目描述并生成规则（NDJSON）。

    支持 name（题目标题）、subject（学科）、language（solutionLanguage）等列。
    学科匹配为最佳努力：未精确匹配时仍保存题目（title、solutionLanguage 正常存储），仅权限错误才硬失败。

    每行一条 JSON，可能的事件：
    - {"event": "start",   "total": N}
    - {"event": "row_start", "index": K, "total": N, "row": R, "preview": "..."}
    - {"event": "row_done",  "index": K, "total": N, "row": R, "status": "ok|error",
        "problemId": "...", "title": "...", "message": "..."}
    - {"event": "done",    "total": N, "ok": X, "failed": Y}
    - {"event": "error",   "message": "..."}  （整体失败）

    同步完成每行解析后立即 flush 给客户端，提供真实的解析进度。
    """
    from flask import Response, stream_with_context

    user_info = g.current_user if hasattr(g, 'current_user') else None
    if not user_info:
        return jsonify({'success': False, 'message': '未登录或会话已失效'}), 401
    resolver = _build_batch_subject_chapter_resolver(user_info)
    file = request.files.get('file')
    if not file:
        return jsonify({'success': False, 'message': '请上传包含题目的 Excel 文件（字段 description 必填）'}), 400

    try:
        df = pd.read_excel(file)
    except Exception as e:
        return jsonify({'success': False, 'message': f'读取 Excel 失败: {e}'}), 400

    if not _batch_has_column(df, ['description', '题目描述', '描述']):
        return jsonify({'success': False, 'message': 'Excel 必须包含表头列 description'}), 400

    created_by = user_info.get('username', 'teacher')
    try:
        created_by_user_id = int(user_info.get('id', 1))
    except (TypeError, ValueError):
        created_by_user_id = 1

    # 预先过滤掉空 description 行，便于给出准确的 total 和序号
    parseable_rows = []
    for idx, row in df.iterrows():
        desc = _batch_pick_cell(row, ['description', '题目描述', '描述'])
        if not desc:
            continue
        parseable_rows.append((int(idx), row, desc))

    total = len(parseable_rows)

    def _pack(event: dict) -> str:
        return json.dumps(event, ensure_ascii=False) + '\n'

    def generate():
        yield _pack({'event': 'start', 'total': total})

        ok_count = 0
        fail_count = 0
        for k, (idx, row, desc) in enumerate(parseable_rows, start=1):
            excel_row_no = int(idx) + 2  # 含表头
            excel_name = _batch_pick_cell(row, ['name', 'title', '题目名称', '题目名'])
            subject_raw = _batch_pick_cell(row, ['subject', '学科', 'subject_name'])
            chapter_raw = _batch_pick_cell(row, ['chapter', '章节', '知识点', 'category'])
            solution_language = _batch_pick_cell(row, ['language', 'solutionLanguage', '语言'])
            tags_str = _batch_pick_cell(row, ['tags', '标签'])

            row_started = time.time()
            desc_for_log = desc

            # 生成一段预览文本（用于 UI「正在解析…」提示）
            preview = desc.replace('\n', ' ').strip()
            if len(preview) > 60:
                preview = preview[:60] + '…'

            yield _pack({
                'event': 'row_start',
                'index': k,
                'total': total,
                'row': excel_row_no,
                'preview': preview,
            })

            try:
                subject_id_in, chapter_id_in, classify_err = resolver(subject_raw, chapter_raw)
                if classify_err:
                    fail_count += 1
                    log_parsing(
                        problem_id=None,
                        user_info=user_info,
                        input_text=desc_for_log or '',
                        final_rule=None,
                        status='failed',
                        error_message=classify_err,
                        started_at=row_started,
                        llm_calls=0,
                    )
                    yield _pack({
                        'event': 'row_done',
                        'index': k,
                        'total': total,
                        'row': excel_row_no,
                        'status': 'error',
                        'message': classify_err,
                    })
                    continue

                if desc.startswith('题目描述'):
                    desc_clean = desc[len('题目描述'):].lstrip(' ：:\n\r\t')
                else:
                    desc_clean = desc
                desc_for_log = desc_clean

                nlp_result = parse_problem(
                    '题目',
                    desc_clean,
                    solution_language=solution_language,
                    save_dir=str(PATHS['rules_dir']),
                )
                standard_rule = rule_generator.convert_to_standard_format(nlp_result)
                _llm_parse_info = _llm_parse_info_from_nlp(nlp_result)
                # 批量导入中 language / solutionLanguage 统一落到规则 JSON 的 solutionLanguage
                if solution_language:
                    standard_rule['solutionLanguage'] = solution_language
                elif 'solutionLanguage' not in standard_rule:
                    standard_rule['solutionLanguage'] = ''

                db_id = rule_db.save_rule(
                    None,
                    standard_rule,
                    created_by=created_by,
                    created_by_user_id=created_by_user_id,
                    problem_full_description=desc_clean,
                    problem_title=excel_name or nlp_result.get('title', ''),
                    subject_id=subject_id_in,
                    chapter_id=chapter_id_in,
                )
                if not db_id:
                    fail_count += 1
                    log_parsing(
                        problem_id=None,
                        user_info=user_info,
                        input_text=desc_for_log or '',
                        final_rule=None,
                        status='failed',
                        error_message='保存规则到数据库失败',
                        started_at=row_started,
                        llm_calls=_llm_calls_from_parse_meta(_llm_parse_info),
                    )
                    yield _pack({
                        'event': 'row_done',
                        'index': k,
                        'total': total,
                        'row': excel_row_no,
                        'status': 'error',
                        'message': '保存规则到数据库失败',
                    })
                    continue

                standard_rule['problemId'] = str(db_id)
                try:
                    rule_generator.save_rule(standard_rule)
                except Exception as _e:
                    pass

                log_parsing(
                    problem_id=db_id,
                    user_info=user_info,
                    input_text=desc_for_log or '',
                    final_rule=standard_rule,
                    status='success',
                    error_message=None,
                    started_at=row_started,
                    llm_calls=_llm_calls_from_parse_meta(_llm_parse_info),
                )

                tag_names = set()
                if tags_str:
                    for name in re.split(r'[，,;/]+', tags_str):
                        name = name.strip()
                        if name:
                            tag_names.add(name)
                try:
                    if tag_names:
                        query_helpers.auto_tag_problem(int(db_id), tag_names)
                except Exception as _e:
                    print(f'auto_tag_problem in batch stream failed (ignored): {_e}')

                ok_count += 1
                yield _pack({
                    'event': 'row_done',
                    'index': k,
                    'total': total,
                    'row': excel_row_no,
                    'status': 'ok',
                    'problemId': str(db_id),
                    'title': excel_name or nlp_result.get('title', ''),
                    'subject_id': subject_id_in,
                    'chapter_id': chapter_id_in,
                })
            except Exception as e:
                import traceback
                print(f'批量流式解析单题异常: {traceback.format_exc()}')
                fail_count += 1
                log_parsing(
                    problem_id=None,
                    user_info=user_info,
                    input_text=desc_for_log or '',
                    final_rule=None,
                    status='failed',
                    error_message=str(e),
                    started_at=row_started,
                    llm_calls=0,
                )
                yield _pack({
                    'event': 'row_done',
                    'index': k,
                    'total': total,
                    'row': excel_row_no,
                    'status': 'error',
                    'message': str(e),
                })

        yield _pack({
            'event': 'done',
            'total': total,
            'ok': ok_count,
            'failed': fail_count,
        })

    resp = Response(stream_with_context(generate()), mimetype='application/x-ndjson')
    resp.headers['Cache-Control'] = 'no-cache'
    resp.headers['X-Accel-Buffering'] = 'no'
    return resp


@app.route('/api/problems/<int:problem_id>/similarities')
@require_token
def list_problem_similarities(problem_id: int):
    """获取与当前题目相似的题目列表（来自 rule_similarities 表）。"""
    try:
        data = extra_queries.list_similarities_for_problem(problem_id, limit=50)
        return jsonify({'success': True, 'data': data})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500


@app.route('/api/problems/<int:problem_id>/publish', methods=['POST'])
@require_token
def publish_problem(problem_id: int):
    """
    将题目状态从草稿更新为已发布。
    权限：
    - admin：任意题目
    - course_lead：可管理该题目所属学科
    - teacher：仅可发布自己创建的题目
    """
    try:
        user_info = g.current_user if hasattr(g, 'current_user') else None
        if not user_info:
            return jsonify({'success': False, 'message': '未登录或会话已失效'}), 401
        try:
            user_id = int(user_info.get('id', 0))
        except (TypeError, ValueError):
            user_id = None
        role = user_info.get('role')

        # get_problem_meta 返回 (status, visibility, chapter, tags, subject)，不是 dict
        owner_id_int, sid_int = query_helpers.get_problem_owner_subject(int(problem_id))
        is_owner = owner_id_int is not None and user_id is not None and owner_id_int == user_id
        if role != 'admin' and not is_owner and not can_manage_subject(sid_int):
            return jsonify({'success': False, 'message': '没有发布该题目的权限'}), 403

        # 方案 C：发布前必须归类到学科，章节可选
        if sid_int is None:
            return jsonify({
                'success': False,
                'code': 'SUBJECT_REQUIRED',
                'message': '发布前请先在详情页将题目归类到学科',
            }), 400

        affected = query_helpers.publish_problem(problem_id, user_id)

        if affected == 0:
            return jsonify({'success': False, 'message': '题目不存在或已被删除'}), 404

        log_operation('publish_problem', 'problem', problem_id, 200, {'problem_id': problem_id})
        return jsonify({'success': True, 'message': '题目已发布'})
    except Exception as e:
        print(f"发布题目异常: {e}")
        return jsonify({'success': False, 'message': f'发布失败: {str(e)}'}), 500


@app.route('/api/problems/<int:problem_id>/unpublish', methods=['POST'])
@require_token
def unpublish_problem(problem_id: int):
    """
    将题目状态从已发布撤回为草稿。
    权限：
    - admin：任意题目
    - course_lead：可管理该题目所属学科
    - teacher：仅可撤回自己创建的题目
    """
    try:
        user_info = g.current_user if hasattr(g, 'current_user') else None
        if not user_info:
            return jsonify({'success': False, 'message': '未登录或会话已失效'}), 401
        try:
            user_id = int(user_info.get('id', 0))
        except (TypeError, ValueError):
            user_id = None
        role = user_info.get('role')

        owner_id_int, sid_int = query_helpers.get_problem_owner_subject(int(problem_id))
        is_owner = owner_id_int is not None and user_id is not None and owner_id_int == user_id
        if role != 'admin' and not is_owner and not can_manage_subject(sid_int):
            return jsonify({'success': False, 'message': '没有撤回该题目发布状态的权限'}), 403

        affected = query_helpers.unpublish_problem(problem_id)

        if affected == 0:
            return jsonify({'success': False, 'message': '题目不存在或已被删除'}), 404

        log_operation('unpublish_problem', 'problem', problem_id, 200, {'problem_id': problem_id})
        return jsonify({'success': True, 'message': '题目已撤销发布为草稿'})
    except Exception as e:
        print(f"撤销发布题目异常: {e}")
        return jsonify({'success': False, 'message': f'操作失败: {str(e)}'}), 500


@app.route('/api/rules')
def list_rule_ids():
    """
    供测试数据生成模块发现题目 id（无需 token）。
    下游可先调此接口拿到所有题目 id，再对每个 id 调 GET /api/rules/<problemId> 获取规则。
    返回格式：{ "success": true, "problemIds": ["1", "24", "26", "52", ...] }
    """
    try:
        limit = request.args.get('limit', type=int) or 5000
        problem_ids = query_helpers.get_public_problem_ids(limit=min(limit, 10000))
        return jsonify({
            'success': True,
            'problemIds': problem_ids,
        })
    except Exception as e:
        import traceback
        print(f"列出规则 id 异常: {traceback.format_exc()}")
        return jsonify({'success': False, 'message': f'获取题目列表失败: {str(e)}'}), 500


@app.route('/api/rules/<problem_id>')
def get_rule_for_generator(problem_id):
    """
    供测试数据生成模块调用的规则获取接口（无需token，供外部系统调用）
    
    下游的测试数据生成模块可以通过此接口获取标准格式的规则：
    GET /api/rules/<problemId>
    
    返回标准格式的JSON规则，可直接用于测试数据生成。
    """
    try:
        # 从数据库读取规则
        standard_rule = rule_db.get_rule(problem_id)
        
        # 如果数据库中没有，从文件读取
        if not standard_rule:
            rule_path = PATHS['rules_dir'] / f'{problem_id}.json'
            if rule_path.exists():
                with open(rule_path, 'r', encoding='utf-8') as f:
                    standard_rule = json.load(f)
        
        if not standard_rule:
            return jsonify({'success': False, 'message': '规则不存在'}), 404
        
        # 确保 problemId 是数字字符串
        if 'problemId' not in standard_rule or not str(standard_rule.get('problemId', '')).isdigit():
            # 尝试从 problem_id 提取数字
            import re
            numbers = re.findall(r'\d+', str(problem_id))
            if numbers:
                standard_rule['problemId'] = numbers[-1]
            else:
                standard_rule['problemId'] = str(problem_id)
        
        # 返回标准格式的规则（供测试数据生成模块使用）
        # description 为题目全文描述（来自题目表），便于下游识别「id 对应哪道题」；不放入 rule 体内，符合下游格式
        pid_int = None
        try:
            pid_int = int(standard_rule.get('problemId', problem_id))
        except (TypeError, ValueError):
            pass
        problem_description = query_helpers.get_problem_description(pid_int) if pid_int else None
        payload = {
            'success': True,
            'problemId': standard_rule.get('problemId', str(problem_id)),
            'rule': standard_rule,
        }
        if problem_description is not None:
            payload['description'] = problem_description
        return jsonify(payload)
    except Exception as e:
        import traceback
        print(f"获取规则异常: {traceback.format_exc()}")
        return jsonify({'success': False, 'message': f'获取规则失败: {str(e)}'}), 500


@app.route('/api/problems/<problem_id>', methods=['DELETE'])
@require_token
def delete_problem(problem_id):
    """
    删除题目（软删除）。

    权限策略：
    - admin：任意题目
    - course_lead：可管理该题目所属学科（subject_leads）的题目
    - teacher：仅可删除自己创建的题目
    """
    stage = "init"
    try:
        try:
            stage = "parse_problem_id"
            pid_int = int(problem_id)
        except (TypeError, ValueError):
            return jsonify({'success': False, 'message': '题目 ID 不合法'}), 400

        stage = "read_current_user"
        raw_user = getattr(g, 'current_user', None)
        user = raw_user if isinstance(raw_user, dict) else {}
        if not user:
            return jsonify({'success': False, 'message': '未登录或会话已失效'}), 401
        try:
            uid = int(user['id']) if 'id' in user else 0
        except (TypeError, ValueError):
            uid = 0
        role = user['role'] if 'role' in user else None
        stage = "open_db_session"
        db = SessionLocal()
        try:
            stage = "load_problem_row"
            row = db.execute(
                select(Problem.id, Problem.created_by, Problem.subject_id, Problem.is_active)
                .where(Problem.id == pid_int)
            ).first()
            if not row or not bool(row.is_active):
                return jsonify({'success': False, 'message': '题目不存在或已删除'}), 404

            stage = "check_permission"
            owner_id = row.created_by
            subject_id = row.subject_id
            try:
                owner_id_int = int(owner_id) if owner_id is not None else None
            except (TypeError, ValueError):
                owner_id_int = None
            try:
                subject_id_int = int(subject_id) if subject_id is not None else None
            except (TypeError, ValueError):
                subject_id_int = None

            is_owner = owner_id_int is not None and owner_id_int == uid
            can_manage = False
            if role == 'admin':
                can_manage = True
            elif is_owner:
                can_manage = True
            elif role == 'course_lead' and subject_id_int is not None:
                try:
                    stage = "load_lead_subjects"
                    lead_subject_ids = {int(x) for x in (query_helpers.get_user_lead_subject_ids(uid) or [])}
                    can_manage = subject_id_int in lead_subject_ids
                except Exception:
                    can_manage = False
            if not can_manage:
                return jsonify({'success': False, 'message': '没有删除该题目的权限'}), 403

            stage = "soft_delete_db"
            db.execute(
                update(Problem)
                .where(Problem.id == pid_int)
                .values(is_active=False, updated_at=datetime.utcnow())
            )
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            SessionLocal.remove()
        
        # 从文件系统删除（best-effort）：仅删除规则文件，不影响数据库删除结果
        try:
            stage = "delete_file"
            pid = str(pid_int)
            rule_path = PATHS['rules_dir'] / f'{pid}.json'
            if rule_path.exists():
                os.remove(rule_path)
        except Exception:
            pass
        
        try:
            stage = "log_operation"
            log_operation('delete_problem', 'problem', pid_int, 200, {'problem_id': pid_int})
        except Exception:
            pass
        stage = "done"
        return jsonify({'success': True, 'message': '问题删除成功'})
    except Exception as e:
        import traceback
        print(f"删除问题异常: {traceback.format_exc()}")
        return jsonify({
            'success': False,
            'message': f'删除失败(stage={stage}): {str(e)}'
        }), 500


# 注：原 /api/statistics 返回的是与「测试用例数据」相关的占位统计，
# 本系统不生成测试用例数据，统计接口现统一由 /api/dashboard/statistics
# 提供（仅围绕题目 / 规则 / 校验 / 学科 / 章节）。


@app.route('/api/my-drafts')
@require_token
def my_drafts():
    """
    我的草稿列表：查询当前用户创建、状态为 draft 的题目。
    依赖 MySQL 的 problems 表，若表不存在则返回空列表。
    """
    try:
        user_info = g.current_user if hasattr(g, 'current_user') else None
        if not user_info:
            return jsonify({'success': False, 'message': '未登录或会话已失效'}), 401
        try:
            user_id = int(user_info.get('id', 0))
        except (TypeError, ValueError):
            return jsonify({'success': False, 'message': '用户信息异常'}), 400

        subject_id_q = (request.args.get('subject_id') or '').strip()
        sid = None
        if subject_id_q:
            try:
                sid = int(subject_id_q)
            except ValueError:
                pass
        data = query_helpers.list_my_drafts(user_id, subject_id=sid)
        return jsonify({'success': True, 'data': data})
    except Exception as e:
        print(f"查询草稿失败（可忽略）: {e}")
        return jsonify({'success': True, 'data': []})


@app.route('/api/system-configs', methods=['GET'])
@require_token
def get_system_configs():
    """
    获取系统配置（仅 admin 可访问）。
    返回一小部分与当前系统相关的配置键及其当前值和默认值。
    """
    if not require_admin():
        return jsonify({'success': False, 'message': '仅管理员可以访问系统配置'}), 403
    try:
        result = []
        for key, meta in SYSTEM_CONFIG_DEFAULTS.items():
            value = query_helpers.get_config_effective(
                key,
                default=meta.get('default'),
                data_type=meta.get('data_type', 'string'),
            )
            result.append({
                'key': key,
                'value': value,
                'default': meta['default'],
                'data_type': meta['data_type'],
                'description': meta.get('description', ''),
            })
        return jsonify({'success': True, 'data': result})
    except Exception as e:
        print(f"获取系统配置失败: {e}")
        return jsonify({'success': False, 'message': f'获取系统配置失败: {str(e)}'}), 500


@app.route('/api/system-configs', methods=['POST'])
@require_token
def update_system_configs():
    """
    更新系统配置（仅 admin）。
    请求体为 { key: value } 形式，仅处理已在 SYSTEM_CONFIG_DEFAULTS 中声明的键。
    """
    if not require_admin():
        return jsonify({'success': False, 'message': '仅管理员可以修改系统配置'}), 403
    try:
        payload = request.get_json() or {}
        if not isinstance(payload, dict):
            return jsonify({'success': False, 'message': '请求体格式错误，应为 JSON 对象'}), 400

        import json as _json
        user_info = g.current_user if hasattr(g, 'current_user') else {}
        try:
            updated_by = int(user_info.get('id', 0)) or None
        except (TypeError, ValueError):
            updated_by = None

        errors = []
        for key, val in payload.items():
            meta = SYSTEM_CONFIG_DEFAULTS.get(key)
            if not meta:
                continue
            data_type = meta['data_type']
            try:
                if data_type == 'integer':
                    v = int(val)
                    if 'min' in meta and v < meta['min']:
                        raise ValueError(f'{key} 不能小于 {meta["min"]}')
                    if 'max' in meta and v > meta['max']:
                        raise ValueError(f'{key} 不能大于 {meta["max"]}')
                    store_val = str(v)
                elif data_type == 'float':
                    v = float(val)
                    store_val = str(v)
                elif data_type == 'boolean':
                    v = bool(val)
                    store_val = '1' if v else '0'
                elif data_type == 'json':
                    store_val = _json.dumps(val, ensure_ascii=False)
                else:
                    store_val = str(val)
                ok = query_helpers.upsert_system_config(
                    key=key,
                    config_value=store_val,
                    data_type=data_type,
                    description=meta.get('description', ''),
                    updated_by=updated_by,
                )
                if not ok:
                    errors.append(f'{key} 保存失败')
            except Exception as ve:
                errors.append(str(ve))
        if errors:
            return jsonify({'success': False, 'message': '; '.join(errors)}), 400

        log_operation('update_config', 'system', None, 200, payload)
        return jsonify({'success': True, 'message': '系统配置已保存'})
    except Exception as e:
        print(f"更新系统配置失败: {e}")
        return jsonify({'success': False, 'message': f'保存失败: {str(e)}'}), 500


@app.route('/api/operation-logs')
@require_token
def api_operation_logs():
    """操作日志列表"""
    try:
        limit = request.args.get('limit', 50, type=int)
        offset = request.args.get('offset', 0, type=int)
        action = request.args.get('action', '').strip() or None
        rows = operation_log_db.list_logs(
            limit=min(limit, 200),
            offset=offset,
            action=action,
        )
        return jsonify({'success': True, 'data': rows})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500


@app.route('/api/exports')
@require_token
def api_export_history():
    """导出记录列表：基于 operation_logs 中的导出行为。"""
    try:
        limit = request.args.get('limit', 100, type=int)
        rows = operation_log_db.list_exports(limit=min(limit, 500))
        return jsonify({'success': True, 'data': rows})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500


@app.route('/api/categories')
@require_token
def api_categories():
    """[已弃用] 旧的「分类」列表接口，现等价于章节列表（chapters）。
    新代码请优先使用 /api/chapters；本接口仅为兼容旧前端保留。"""
    try:
        rows = query_helpers.list_categories()
        return jsonify({'success': True, 'data': rows})
    except Exception as e:
        print(f"获取分类失败（可忽略）: {e}")
        return jsonify({'success': True, 'data': []})


# ---------------------------------------------------------------------------
# 学科 / 章节 / 学科负责人 管理 API
# ---------------------------------------------------------------------------


@app.route('/api/me/lead-subjects', methods=['GET'])
@require_token
def api_my_lead_subjects():
    """
    返回当前登录用户作为「课程负责人」可管理的学科 ID 列表。

    - admin：返回所有 active 学科 ID（视为全权限）
    - course_lead：返回 subject_leads 表里被授权的学科 ID
    - teacher：返回空数组

    响应：{ success: true, data: { subject_ids: [1,2,3], role: 'admin' } }
    """
    try:
        user = getattr(g, 'current_user', None) or {}
        role = user.get('role')
        try:
            uid = int(user.get('id', 0))
        except (TypeError, ValueError):
            uid = 0

        if role == 'admin':
            try:
                subjects = query_helpers.list_subjects(active_only=True) or []
            except Exception:
                subjects = []
            ids = [int(s.get('id')) for s in subjects if s.get('id') is not None]
            return jsonify({'success': True, 'data': {'role': role, 'subject_ids': ids}})

        if role == 'course_lead' and uid > 0:
            try:
                ids = list(query_helpers.get_user_lead_subject_ids(uid) or [])
            except Exception:
                ids = []
            return jsonify({'success': True, 'data': {'role': role, 'subject_ids': [int(i) for i in ids]}})

        return jsonify({'success': True, 'data': {'role': role or 'teacher', 'subject_ids': []}})
    except Exception as e:
        print(f"api_my_lead_subjects 异常: {e}")
        return jsonify({'success': True, 'data': {'role': 'teacher', 'subject_ids': []}})


@app.route('/api/subjects', methods=['GET'])
@require_token
def api_list_subjects():
    """学科列表。
    - active_only=1（默认）仅返回启用学科，admin 可传 active_only=0 查看全部。
    """
    try:
        active_only = request.args.get('active_only', '1') != '0'
        rows = query_helpers.list_subjects(active_only=active_only)
        return jsonify({'success': True, 'data': rows})
    except Exception as e:
        print(f"获取学科列表失败（可忽略）: {e}")
        return jsonify({'success': True, 'data': []})


@app.route('/api/subjects', methods=['POST'])
@require_token
def api_create_subject():
    """新建学科：仅 admin。body: { name, code?, description?, sort_order? }"""
    if not require_admin():
        return jsonify({'success': False, 'message': '仅管理员可以创建学科'}), 403
    data = request.get_json() or {}
    name = (data.get('name') or '').strip()
    if not name:
        return jsonify({'success': False, 'message': '学科名称不能为空'}), 400
    user = getattr(g, 'current_user', None)
    try:
        uid = int(user.get('id', 0)) if user else None
    except (TypeError, ValueError):
        uid = None
    sid = query_helpers.create_subject(
        name=name,
        code=(data.get('code') or '').strip() or None,
        description=(data.get('description') or '').strip() or None,
        sort_order=int(data.get('sort_order') or 0),
        created_by=uid,
    )
    if sid is None:
        return jsonify({'success': False, 'message': '创建学科失败'}), 500
    log_operation('create_subject', 'subject', sid, 200, {'name': name})
    return jsonify({'success': True, 'data': {'id': sid}, 'message': '学科已创建'})


@app.route('/api/subjects/<int:subject_id>', methods=['PUT'])
@require_token
def api_update_subject(subject_id: int):
    """更新学科：admin 或该学科的课程负责人均可。"""
    if not can_manage_subject(subject_id):
        return jsonify({'success': False, 'message': '无权限管理该学科'}), 403
    data = request.get_json() or {}
    ok = query_helpers.update_subject(
        subject_id,
        name=(data.get('name') or '').strip() or None,
        code=(data.get('code') if 'code' in data else None),
        description=(data.get('description') if 'description' in data else None),
        sort_order=data.get('sort_order'),
        is_active=data.get('is_active'),
    )
    if not ok:
        return jsonify({'success': False, 'message': '学科不存在或更新失败'}), 400
    log_operation('update_subject', 'subject', subject_id, 200, data)
    return jsonify({'success': True, 'message': '学科已更新'})


@app.route('/api/subjects/<int:subject_id>', methods=['DELETE'])
@require_token
def api_delete_subject(subject_id: int):
    """逻辑删除学科：仅 admin。"""
    if not require_admin():
        return jsonify({'success': False, 'message': '仅管理员可以停用学科'}), 403
    ok = query_helpers.delete_subject(subject_id)
    if not ok:
        return jsonify({'success': False, 'message': '学科不存在或操作失败'}), 400
    log_operation('delete_subject', 'subject', subject_id, 200, None)
    return jsonify({'success': True, 'message': '学科已停用'})


@app.route('/api/subjects/<int:subject_id>/leads', methods=['GET'])
@require_token
def api_list_subject_leads(subject_id: int):
    """查看某学科的课程负责人列表。"""
    rows = query_helpers.list_subject_leads(subject_id=subject_id)
    return jsonify({'success': True, 'data': rows})


@app.route('/api/subjects/<int:subject_id>/leads', methods=['POST'])
@require_token
def api_grant_subject_lead(subject_id: int):
    """授权某用户成为指定学科的课程负责人：仅 admin。body: { user_id }"""
    if not require_admin():
        return jsonify({'success': False, 'message': '仅管理员可授权课程负责人'}), 403
    data = request.get_json() or {}
    try:
        user_id = int(data.get('user_id'))
    except (TypeError, ValueError):
        return jsonify({'success': False, 'message': 'user_id 不合法'}), 400
    granter = getattr(g, 'current_user', None)
    try:
        granted_by = int(granter.get('id', 0)) if granter else None
    except (TypeError, ValueError):
        granted_by = None
    ok = query_helpers.grant_subject_lead(subject_id, user_id, granted_by=granted_by)
    if not ok:
        return jsonify({'success': False, 'message': '授权失败，请检查学科与用户是否存在'}), 400
    log_operation('grant_subject_lead', 'subject', subject_id, 200, {'user_id': user_id})
    return jsonify({'success': True, 'message': '已授权课程负责人'})


@app.route('/api/subjects/<int:subject_id>/leads/<int:user_id>', methods=['DELETE'])
@require_token
def api_revoke_subject_lead(subject_id: int, user_id: int):
    """撤销某用户对指定学科的课程负责人授权：仅 admin。"""
    if not require_admin():
        return jsonify({'success': False, 'message': '仅管理员可撤销授权'}), 403
    ok = query_helpers.revoke_subject_lead(subject_id, user_id)
    if not ok:
        return jsonify({'success': False, 'message': '撤销失败'}), 400
    log_operation('revoke_subject_lead', 'subject', subject_id, 200, {'user_id': user_id})
    return jsonify({'success': True, 'message': '已撤销负责人授权'})


@app.route('/api/chapters', methods=['GET'])
@require_token
def api_list_chapters():
    """章节/知识点列表，按学科过滤。query: subject_id?"""
    subject_id = request.args.get('subject_id', type=int)
    rows = query_helpers.list_chapters(subject_id=subject_id)
    return jsonify({'success': True, 'data': rows})


@app.route('/api/chapters', methods=['POST'])
@require_token
def api_create_chapter():
    """创建章节/知识点：admin 或对应学科的课程负责人。
    body: { subject_id, name, parent_id?, description?, sort_order? }
    """
    data = request.get_json() or {}
    try:
        subject_id = int(data.get('subject_id'))
    except (TypeError, ValueError):
        return jsonify({'success': False, 'message': 'subject_id 不合法'}), 400
    if not can_manage_subject(subject_id):
        return jsonify({'success': False, 'message': '无权限在该学科下创建章节'}), 403
    name = (data.get('name') or '').strip()
    if not name:
        return jsonify({'success': False, 'message': '章节名称不能为空'}), 400
    user = getattr(g, 'current_user', None)
    try:
        uid = int(user.get('id', 0)) if user else None
    except (TypeError, ValueError):
        uid = None
    parent_id = data.get('parent_id')
    try:
        parent_id_int = int(parent_id) if parent_id else None
    except (TypeError, ValueError):
        parent_id_int = None
    cid = query_helpers.create_chapter(
        subject_id=subject_id,
        name=name,
        parent_id=parent_id_int,
        description=(data.get('description') or '').strip() or None,
        sort_order=int(data.get('sort_order') or 0),
        created_by=uid,
    )
    if cid is None:
        return jsonify({'success': False, 'message': '创建章节失败'}), 500
    log_operation('create_chapter', 'chapter', cid, 200, {'subject_id': subject_id, 'name': name})
    return jsonify({'success': True, 'data': {'id': cid}, 'message': '章节已创建'})


@app.route('/api/chapters/<int:chapter_id>', methods=['PUT'])
@require_token
def api_update_chapter(chapter_id: int):
    """更新章节：admin 或对应学科的课程负责人。"""
    rows = query_helpers.list_chapters(subject_id=None, active_only=False)
    target = next((r for r in rows if r['id'] == chapter_id), None)
    if not target:
        return jsonify({'success': False, 'message': '章节不存在'}), 404
    if not can_manage_subject(target.get('subject_id')):
        return jsonify({'success': False, 'message': '无权限管理该章节所在学科'}), 403
    data = request.get_json() or {}
    ok = query_helpers.update_chapter(
        chapter_id,
        name=(data.get('name') or '').strip() or None,
        description=(data.get('description') if 'description' in data else None),
        sort_order=data.get('sort_order'),
        is_active=data.get('is_active'),
    )
    if not ok:
        return jsonify({'success': False, 'message': '章节不存在或更新失败'}), 400
    log_operation('update_chapter', 'chapter', chapter_id, 200, data)
    return jsonify({'success': True, 'message': '章节已更新'})


@app.route('/api/chapters/<int:chapter_id>', methods=['DELETE'])
@require_token
def api_delete_chapter(chapter_id: int):
    """逻辑删除章节：admin 或对应学科的课程负责人。"""
    rows = query_helpers.list_chapters(subject_id=None, active_only=False)
    target = next((r for r in rows if r['id'] == chapter_id), None)
    if not target:
        return jsonify({'success': False, 'message': '章节不存在'}), 404
    if not can_manage_subject(target.get('subject_id')):
        return jsonify({'success': False, 'message': '无权限管理该章节所在学科'}), 403
    ok = query_helpers.delete_chapter(chapter_id)
    if not ok:
        return jsonify({'success': False, 'message': '操作失败'}), 400
    log_operation('delete_chapter', 'chapter', chapter_id, 200, None)
    return jsonify({'success': True, 'message': '章节已停用'})


@app.route('/api/problems/<int:problem_id>/classification', methods=['PUT'])
@require_token
def api_update_problem_classification(problem_id: int):
    """更新题目所属学科与章节。
    body: { subject_id?: int|null, chapter_id?: int|null }
    权限：题目作者本人 / admin / 该题目当前学科或目标学科的课程负责人。
    """
    data = request.get_json() or {}
    new_subject_id = data.get('subject_id')
    new_chapter_id = data.get('chapter_id')
    if new_subject_id is not None and new_subject_id != '':
        try:
            new_subject_id = int(new_subject_id)
        except (TypeError, ValueError):
            return jsonify({'success': False, 'message': 'subject_id 不合法'}), 400
    else:
        new_subject_id = None
    if new_chapter_id is not None and new_chapter_id != '':
        try:
            new_chapter_id = int(new_chapter_id)
        except (TypeError, ValueError):
            return jsonify({'success': False, 'message': 'chapter_id 不合法'}), 400
    else:
        new_chapter_id = None

    user = getattr(g, 'current_user', None)
    if not user:
        return jsonify({'success': False, 'message': '未登录'}), 401
    role = user.get('role')
    try:
        uid = int(user.get('id', 0))
    except (TypeError, ValueError):
        uid = 0

    owner_id, current_subject_id = query_helpers.get_problem_owner_subject(problem_id)
    if owner_id is None:
        return jsonify({'success': False, 'message': '题目不存在'}), 404

    allowed = (role == 'admin' or owner_id == uid
               or can_manage_subject(current_subject_id)
               or (new_subject_id is not None and can_manage_subject(new_subject_id)))
    if not allowed:
        return jsonify({'success': False, 'message': '无权限修改该题目的学科/章节'}), 403

    ok = query_helpers.update_problem_subject_chapter(problem_id, new_subject_id, new_chapter_id)
    if not ok:
        return jsonify({'success': False, 'message': '更新失败'}), 400
    log_operation('update_problem_classification', 'problem', problem_id, 200, {
        'subject_id': new_subject_id,
        'chapter_id': new_chapter_id,
    })
    return jsonify({'success': True, 'message': '题目归属已更新'})


@app.route('/api/tags')
@require_token
def api_tags():
    """
    标签列表（用于前端筛选），返回 id + name + color。
    """
    try:
        rows = query_helpers.list_tags()
        return jsonify({'success': True, 'data': rows})
    except Exception as e:
        print(f"获取标签失败（可忽略）: {e}")
        return jsonify({'success': True, 'data': []})


@app.route('/api/tags', methods=['POST'])
@require_token
def api_create_tag():
    """
    创建标签。body: { "name": "标签名", "color": "#1890ff" }，color 可选。
    """
    try:
        data = request.get_json() or {}
        name = (data.get('name') or '').strip()
        color = (data.get('color') or '').strip() or None
        tag = query_helpers.create_tag(name, color)
        if tag is None:
            return jsonify({'success': False, 'message': '创建标签失败或名称为空'}), 400
        return jsonify({'success': True, 'data': tag})
    except Exception as e:
        print(f"创建标签失败: {e}")
        return jsonify({'success': False, 'message': str(e)}), 500


@app.route('/api/problems/<int:problem_id>/tags', methods=['PUT'])
@require_token
def api_set_problem_tags(problem_id):
    """
    设置题目标签（覆盖式）。body: { "tag_ids": [1, 2, 3] }。
    """
    try:
        data = request.get_json() or {}
        tag_ids = data.get('tag_ids')
        if tag_ids is None:
            tag_ids = []
        if not isinstance(tag_ids, list):
            return jsonify({'success': False, 'message': 'tag_ids 须为数组'}), 400
        ok = query_helpers.set_problem_tags(problem_id, tag_ids)
        if not ok:
            return jsonify({'success': False, 'message': '设置标签失败'}), 400
        return jsonify({'success': True})
    except Exception as e:
        print(f"设置题目标签失败: {e}")
        return jsonify({'success': False, 'message': str(e)}), 500


@app.route('/api/problems/<int:problem_id>/basic', methods=['PUT'])
@require_token
def api_update_problem_basic(problem_id: int):
    """
    修改题目的基本信息（目前仅支持标题，后续可扩展 description/difficulty）。
    body: { "title": "..." }
    - 仅 admin / course_lead / teacher 在登录后可调用
    - 标题最长 200，去首尾空白，空字符串视为无效
    """
    user = getattr(g, 'current_user', None) or {}
    try:
        uid = int(user.get('id', 0))
    except (TypeError, ValueError):
        uid = 0
    role = user.get('role')

    payload = request.get_json(silent=True) or {}
    title_raw = payload.get('title')
    if title_raw is None:
        return jsonify({'success': False, 'message': '没有需要修改的字段'}), 400

    title = str(title_raw).strip()
    if not title:
        return jsonify({'success': False, 'message': '题目标题不能为空'}), 400
    if len(title) > 200:
        title = title[:200]

    db = None
    try:
        from db.session import SessionLocal
        from db.models import Problem
        from sqlalchemy import select
        from datetime import datetime as _dt
        db = SessionLocal()
        prob = db.scalars(select(Problem).where(Problem.id == problem_id)).first()
        if not prob or not prob.is_active:
            return jsonify({'success': False, 'message': '题目不存在'}), 404

        try:
            owner_id_int = int(prob.created_by) if prob.created_by is not None else None
        except (TypeError, ValueError):
            owner_id_int = None
        try:
            sid_int = int(prob.subject_id) if getattr(prob, 'subject_id', None) is not None else None
        except (TypeError, ValueError):
            sid_int = None
        is_owner = owner_id_int is not None and owner_id_int == uid
        if role != 'admin' and not is_owner and not can_manage_subject(sid_int):
            return jsonify({'success': False, 'message': '没有修改该题目的权限'}), 403

        prob.title = title
        try:
            prob.updated_by = int(user.get('id')) if user and user.get('id') is not None else prob.updated_by
        except (TypeError, ValueError):
            pass
        prob.updated_at = _dt.utcnow()
        db.commit()
        return jsonify({
            'success': True,
            'data': {'problemId': problem_id, 'title': title},
            'message': '标题已更新',
        })
    except Exception as e:
        if db:
            try:
                db.rollback()
            except Exception:
                pass
        import traceback
        traceback.print_exc()
        return jsonify({'success': False, 'message': str(e)}), 500
    finally:
        if db:
            SessionLocal.remove()


@app.route('/api/dashboard/statistics')
@require_token
def dashboard_statistics():
    """
    仪表盘统计数据：
    - 题目总数
    - 按学科 / 章节的题目数量
    - 标签 TopN 使用次数
    - 规则校验按状态/类型分布、按日折线、按时间段饼图
    """
    try:
        data = query_helpers.dashboard_statistics()
        return jsonify({'success': True, 'data': data})
    except Exception as e:
        print(f"dashboard_statistics 失败（可忽略）: {e}")
        return jsonify({'success': True, 'data': {
            'total_problems': 0,
            'problems_by_subject': [],
            'problems_by_chapter': [],
            'problems_by_category': [],
            'top_tags': [],
            'validations_by_status': [],
            'validations_by_type': [],
            'validations_by_date': [],
            'validations_by_period': [],
            'pending_validations': 0,
        }})


# 扩展表 API（表存在则查库，否则返回空）
from db import extra_queries

@app.route('/api/templates')
@require_token
def api_list_templates():
    name = request.args.get('name', '').strip() or None
    category = request.args.get('category', '').strip() or None
    subject_id = request.args.get('subject_id', type=int)
    try:
        data = extra_queries.list_templates(name=name, category=category, subject_id=subject_id)
        return jsonify({'success': True, 'data': data})
    except Exception as e:
        print(f"获取模板列表失败（可忽略）: {e}")
        return jsonify({'success': True, 'data': []})


@app.route('/api/templates', methods=['POST'])
@require_token
def api_create_template():
    """新建规则模板"""
    try:
        data = request.get_json() or {}
        name = (data.get('name') or '').strip()
        if not name:
            return jsonify({'success': False, 'message': '模板名称不能为空'}), 400
        template_json = data.get('template_json')
        if template_json is None:
            return jsonify({'success': False, 'message': '规则 JSON 不能为空'}), 400
        category = (data.get('category') or '').strip() or None
        description = (data.get('description') or '').strip() or None
        parameters = data.get('parameters')
        usage_example = (data.get('usage_example') or '').strip() or None
        rating = data.get('rating')
        if rating is not None:
            try:
                rating = float(rating)
            except (TypeError, ValueError):
                rating = None
        is_builtin = data.get('is_builtin')
        if is_builtin is not None:
            is_builtin = bool(is_builtin)
        subject_id = data.get('subject_id')
        if subject_id is not None and subject_id != '':
            try:
                subject_id = int(subject_id)
            except (TypeError, ValueError):
                subject_id = None
        else:
            subject_id = None
        user_id = None
        if hasattr(g, 'current_user') and g.current_user:
            try:
                user_id = int(g.current_user.get('id', 0))
            except (TypeError, ValueError):
                pass
        tid = extra_queries.create_template(
            name, template_json, category=category, subject_id=subject_id, description=description,
            created_by_user_id=user_id, parameters=parameters, usage_example=usage_example,
            rating=rating, is_builtin=is_builtin,
        )
        if tid is None:
            return jsonify({'success': False, 'message': '创建失败，请检查 rule_templates 表是否存在'}), 500
        return jsonify({'success': True, 'data': {'id': tid}, 'message': '创建成功'})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500


@app.route('/api/templates/<int:tid>', methods=['GET', 'PUT', 'DELETE'])
@require_token
def api_template_detail(tid):
    """
    模板详情 / 修改 / 删除：
    - GET    /api/templates/<id>         获取模板详情
    - PUT    /api/templates/<id>         更新模板基本信息与 JSON
    - DELETE /api/templates/<id>         逻辑删除（is_active=false）
    """
    if request.method == 'GET':
        try:
            data = extra_queries.get_template(tid)
            if data is None:
                return jsonify({'success': False, 'message': '模板不存在'}), 404
            return jsonify({'success': True, 'data': data})
        except Exception as e:
            return jsonify({'success': False, 'message': str(e)}), 500

    # 模板的修改 / 删除允许任意已登录用户（admin / course_lead / teacher）
    if request.method == 'PUT':
        data = request.get_json() or {}
        name = (data.get('name') or '').strip() or None
        category = (data.get('category') or '').strip() if data.get('category') is not None else None
        description = (data.get('description') or '').strip() if data.get('description') is not None else None
        template_json = data.get('template_json', None)
        is_active = data.get('is_active', None)
        parameters = data.get('parameters', None)
        usage_example = (data.get('usage_example') or '').strip() if data.get('usage_example') is not None else None
        rating = data.get('rating', None)
        if rating is not None:
            try:
                rating = float(rating)
            except (TypeError, ValueError):
                rating = None
        is_builtin = data.get('is_builtin', None)
        if is_builtin is not None:
            is_builtin = bool(is_builtin)
        subject_id = None
        if 'subject_id' in data:
            sid_raw = data.get('subject_id')
            if sid_raw is None or sid_raw == '':
                subject_id = 0  # 0 用作"清空"标记，下面单独处理
            else:
                try:
                    subject_id = int(sid_raw)
                except (TypeError, ValueError):
                    return jsonify({'success': False, 'message': 'subject_id 不合法'}), 400
        if (name is None and template_json is None and category is None and description is None
                and is_active is None and parameters is None and usage_example is None and rating is None
                and is_builtin is None and subject_id is None):
            return jsonify({'success': False, 'message': '没有提供需要更新的字段'}), 400
        try:
            update_kwargs = dict(
                name=name,
                template_json=template_json,
                category=category,
                description=description,
                is_active=is_active,
                parameters=parameters,
                usage_example=usage_example,
                rating=rating,
                is_builtin=is_builtin,
            )
            if subject_id is not None:
                # 0 表示清空 subject_id（系统级），其它正整数表示绑定到该学科
                update_kwargs['subject_id'] = subject_id if subject_id > 0 else None
            ok = extra_queries.update_template(tid, **update_kwargs)
            if not ok:
                return jsonify({'success': False, 'message': '模板不存在或更新失败'}), 400
            return jsonify({'success': True, 'message': '模板已更新'})
        except Exception as e:
            return jsonify({'success': False, 'message': str(e)}), 500

    if request.method == 'DELETE':
        try:
            ok = extra_queries.soft_delete_template(tid)
            if not ok:
                return jsonify({'success': False, 'message': '模板不存在或删除失败'}), 400
            return jsonify({'success': True, 'message': '模板已删除（已停用）'})
        except Exception as e:
            return jsonify({'success': False, 'message': str(e)}), 500


@app.route('/api/templates/<int:tid>/apply', methods=['POST'])
@require_token
def api_template_apply(tid):
    """记录模板被应用一次，使用次数 +1。"""
    try:
        ok = extra_queries.increment_template_use_count(tid)
        if not ok:
            return jsonify({'success': False, 'message': '模板不存在'}), 404
        data = extra_queries.get_template(tid)
        return jsonify({'success': True, 'data': data, 'message': '已记录使用'})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500


@app.route('/api/templates/<int:tid>/apply-to-new', methods=['POST'])
@require_token
def api_template_apply_to_new(tid):
    """
    将模板应用到一个新创建的草稿题目：
    - 入参：{ description: str(必填), title?: str(可选，留空用默认) }
    - 逻辑：读模板 → 以 template_json 作为 rule_json → 通过 rule_db.save_rule
      创建新的 draft 题目 → 使用次数 +1 → 返回 { problemId }
    - 仅已登录用户（admin / course_lead / teacher）可使用
    """
    user = getattr(g, 'current_user', None)
    payload = request.get_json(silent=True) or {}
    description = (payload.get('description') or '').strip()
    title = (payload.get('title') or '').strip()
    if not description:
        return jsonify({'success': False, 'message': '请输入题目描述'}), 400

    try:
        tpl = extra_queries.get_template(tid)
        if not tpl:
            return jsonify({'success': False, 'message': '模板不存在'}), 404
        if not tpl.get('is_active', True):
            return jsonify({'success': False, 'message': '该模板已停用，无法应用'}), 400

        raw_tpl_json = tpl.get('template_json')
        if isinstance(raw_tpl_json, str):
            try:
                rule_json = json.loads(raw_tpl_json) if raw_tpl_json.strip() else {}
            except Exception:
                return jsonify({'success': False, 'message': '模板 JSON 解析失败，无法应用'}), 400
        elif isinstance(raw_tpl_json, dict):
            rule_json = dict(raw_tpl_json)
        else:
            rule_json = {}

        # 标题为空时给一个友好的默认值
        if not title:
            title = f"未命名题目 {datetime.now().strftime('%Y%m%d-%H%M%S')}"

        # 统一下游格式：problemId 会在 save_rule 内置为新 ID
        rule_json.pop('title', None)
        rule_json.pop('description', None)

        creator_name = (user.get('username') if user else 'teacher') or 'teacher'
        creator_id = (user.get('id') if user else None)

        new_id = rule_db.save_rule(
            None,
            rule_json,
            created_by=creator_name,
            created_by_user_id=creator_id,
            set_status_draft=True,
            problem_full_description=description,
            problem_title=title,
        )
        if not new_id:
            return jsonify({'success': False, 'message': '创建题目失败'}), 500

        try:
            extra_queries.increment_template_use_count(tid)
        except Exception:
            pass

        return jsonify({
            'success': True,
            'data': {'problemId': new_id, 'title': title},
            'message': '已基于模板创建新题目草稿',
        })
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({'success': False, 'message': str(e)}), 500


@app.route('/api/templates/<int:tid>/rate', methods=['PUT'])
@require_token
def api_template_rate(tid):
    """提交模板评分（0-5）。"""
    try:
        data = request.get_json() or {}
        rating = data.get('rating')
        if rating is None:
            return jsonify({'success': False, 'message': '请提供 rating（0-5）'}), 400
        try:
            r = float(rating)
        except (TypeError, ValueError):
            return jsonify({'success': False, 'message': 'rating 必须为数字'}), 400
        ok = extra_queries.update_template_rating(tid, r)
        if not ok:
            return jsonify({'success': False, 'message': '模板不存在'}), 404
        updated = extra_queries.get_template(tid)
        return jsonify({'success': True, 'data': updated, 'message': '评分已更新'})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500


@app.route('/api/problems/<int:pid>/recommended-templates')
@require_token
def api_recommend_templates_for_problem(pid: int):
    """
    根据题目所属学科推荐规则模板：
    - 若 problems.subject_id 与模板 subject_id 匹配（含系统级模板），则优先返回
    - 否则返回启用状态下使用次数最多的若干模板
    """
    try:
        limit = request.args.get('limit', '3').strip()
        try:
            limit_int = max(1, min(int(limit), 10))
        except ValueError:
            limit_int = 3
        from db import extra_queries as _extra_q
        data = _extra_q.recommend_templates_by_problem(pid, limit=limit_int)
        return jsonify({'success': True, 'data': data})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500


@app.route('/api/validations')
@require_token
def api_list_validations():
    vtype = request.args.get('validation_type', '').strip() or None
    status = request.args.get('status', '').strip() or None
    problem_id = request.args.get('problem_id', '').strip() or None
    try:
        data = extra_queries.list_validations(
            validation_type=vtype,
            status=status,
            problem_id=problem_id,
        )
        return jsonify({'success': True, 'data': data})
    except Exception as e:
        return jsonify({'success': True, 'data': []})


@app.route('/api/validations/<int:vid>')
@require_token
def api_get_validation(vid):
    try:
        data = extra_queries.get_validation(vid)
        if data is None:
            return jsonify({'success': False, 'message': '记录不存在'}), 404
        return jsonify({'success': True, 'data': data})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500


@app.route('/api/versions')
@require_token
def api_list_versions():
    """
    规则版本列表主接口：
    - GET /api/versions
    - 可选 query：problem_id（按题目筛选）
    """
    problem_id = request.args.get('problem_id', '').strip() or None
    try:
        data = extra_queries.list_versions(problem_id=problem_id)
        return jsonify({'success': True, 'data': data})
    except Exception as e:
        return jsonify({'success': True, 'data': []})


@app.route('/api/problems/<int:problem_id>/versions')
@require_token
def api_list_versions_by_problem(problem_id: int):
    """
    兼容 REST 风格版本列表接口：
    - GET /api/problems/<problem_id>/versions
    """
    try:
        data = extra_queries.list_versions(problem_id=str(problem_id))
        return jsonify({'success': True, 'data': data})
    except Exception:
        return jsonify({'success': True, 'data': []})


@app.route('/api/versions/<int:vid>')
@require_token
def api_get_version(vid: int):
    """获取单个规则版本详情（含 rule_json 快照）。"""
    try:
        data = extra_queries.get_version(vid)
        if not data:
            return jsonify({'success': False, 'message': '版本不存在'}), 404
        return jsonify({'success': True, 'data': data})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500


@app.route('/api/versions/<int:vid>/rollback', methods=['POST'])
@require_token
def api_rollback_version(vid: int):
    """
    将当前规则回滚到指定版本：
    - 读取 rule_versions 中指定版本的 rule_json 快照
    - 使用该快照覆盖当前题目的规则（problems.rule_json）
    - 在 rule_versions 中写入一条新的版本记录，标记为回滚产生的版本
    """
    import traceback

    try:
        version = extra_queries.get_version(vid)
        if not version:
            return jsonify({'success': False, 'message': '版本不存在'}), 404
        if not isinstance(version, dict):
            return jsonify({'success': False, 'message': f'版本数据格式异常: {type(version).__name__}'}), 500

        problem_id = version.get('problem_id')
        if problem_id is None:
            return jsonify({'success': False, 'message': '版本记录缺少 problem_id，无法回滚'}), 400

        snapshot = version.get('rule_json')
        if snapshot is None:
            return jsonify({'success': False, 'message': '该版本没有规则快照，无法回滚'}), 400
        if isinstance(snapshot, str):
            try:
                snapshot = json.loads(snapshot) if snapshot.strip() else {}
            except Exception:
                return jsonify({'success': False, 'message': '版本快照 JSON 无法解析'}), 400
        if not isinstance(snapshot, dict):
            return jsonify({'success': False, 'message': '版本快照必须是 JSON 对象（不能是纯数组）'}), 400

        user_info = g.current_user if hasattr(g, 'current_user') else {}
        if not isinstance(user_info, dict):
            user_info = {}
        try:
            user_id = int(user_info.get('id', 1))
        except (TypeError, ValueError):
            user_id = 1
        role = user_info.get('role')

        # get_problem_meta 返回的是元组，不是 dict；权限用专用接口取创建者与学科
        owner_id_int, sid_int = query_helpers.get_problem_owner_subject(int(problem_id))
        is_owner = owner_id_int is not None and owner_id_int == user_id
        if role != 'admin' and not is_owner and not can_manage_subject(sid_int):
            return jsonify({'success': False, 'message': '没有回滚该题目版本的权限'}), 403

        # 使用快照覆盖当前规则（raise_on_error 便于把数据库真实错误返回给前端）
        try:
            db_id = rule_db.save_rule(
                problem_id,
                snapshot,
                created_by=user_info.get('username', 'teacher'),
                created_by_user_id=user_id,
                raise_on_error=True,
            )
        except Exception as e:
            traceback.print_exc()
            return jsonify({'success': False, 'message': f'保存规则失败: {e}'}), 500

        if not db_id:
            return jsonify({'success': False, 'message': '回滚失败：保存规则未返回题目 ID'}), 500

        # 写入一条新的版本记录，标记为回滚产生
        try:
            pid_int = int(db_id)
        except (TypeError, ValueError):
            pid_int = None
        new_vid = None
        if pid_int:
            try:
                new_vid = extra_queries.create_version(
                    problem_id=pid_int,
                    rule_json=snapshot,
                    created_by_user_id=user_id,
                    change_type='patch',
                    change_summary=f"从版本 v{version.get('version_number')} (ID={vid}) 回滚生成",
                    version_name=None,
                )
            except Exception as e:
                print(f'create_version on rollback failed: {e}')
                traceback.print_exc()

        log_operation('rollback_version', 'rule', db_id, 200, {
            'from_version_id': vid,
            'new_version_id': new_vid,
        })

        return jsonify({
            'success': True,
            'message': '已回滚到指定版本，当前规则已更新',
            'problemId': str(db_id),
            'versionId': new_vid,
        })
    except Exception as e:
        traceback.print_exc()
        return jsonify({'success': False, 'message': str(e)}), 500


@app.route('/dashboard')
@require_token
def dashboard():
    """仪表板：重定向到前端（需登录）"""
    return redirect('/')


if __name__ == '__main__':
    # 确保必要目录存在
    for path in PATHS.values():
        path.mkdir(parents=True, exist_ok=True)
    
    # 启动应用
    app.run(
        host=SERVER_CONFIG['host'],
        port=SERVER_CONFIG['port'],
        debug=SERVER_CONFIG['debug']
    )