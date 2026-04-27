"""
规则 JSON 规范：规范模版与 JSON Schema

与 docs/JSON格式说明.md、docs/测试数据生成补充规则-表达式约束.md 对齐，
作为新建规则/模板的默认结构，并在保存、导出前做校验。
"""

from typing import Any, Dict, List, Optional, Tuple

# ---------------------------------------------------------------------------
# 规范最小合法结构（下游侧约定）
# variables / expressionConstraints 可为空，保证导出的 JSON 可被下游解析
# ---------------------------------------------------------------------------
CANONICAL_RULE_TEMPLATE = {
    "problemId": "",
    "solutionLanguage": "",
    "inputFormat": {
        "type": "structured",
        "description": "",
        "variables": [],
        "format": "",
        "expressionConstraints": [],
    },
    "testCaseRules": {
        "totalCount": 6,
        "strategies": [
            {"strategy": "random", "count": 3},
            {"strategy": "boundary", "count": 2},
            {"strategy": "error", "count": 1},
        ],
    },
}

# 带示例的完整模版（用于前端占位/帮助，来自《测试数据生成补充规则》）
CANONICAL_RULE_TEMPLATE_WITH_EXAMPLE = {
    "problemId": "10001",
    "solutionLanguage": "",
    "inputFormat": {
        "type": "structured",
        "description": "",
        "variables": [
            {"name": "n", "type": "integer", "range": {"min": 5, "max": 20}},
            {
                "name": "arr",
                "type": "array",
                "length": "n",
                "elementType": "integer",
                "elementRange": {"min": 1, "max": 1000},
            },
        ],
        "format": "{n}\\n{arr}",
        "expressionConstraints": [
            {"expression": "SUM(arr) >= 100", "description": "数组元素和必须大于等于100"},
            {"expression": "MAX(arr) - MIN(arr) <= 500", "description": "数组最大值和最小值差不超过500"},
        ],
    },
    "testCaseRules": {
        "totalCount": 10,
        "strategies": [{"strategy": "random", "count": 10}],
    },
}

# ---------------------------------------------------------------------------
# JSON Schema（用于保存/导出前校验）
# ---------------------------------------------------------------------------
RULE_JSON_SCHEMA = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "type": "object",
    "required": ["problemId", "solutionLanguage", "inputFormat", "testCaseRules"],
    "properties": {
        "problemId": {"type": ["string", "number"]},
        "solutionLanguage": {"type": "string"},  # 可为空，由后续测试用例生成环节填写
        "inputFormat": {
            "type": "object",
            "required": ["type", "variables", "format"],
            "properties": {
                "type": {"const": "structured"},
                "description": {"type": "string"},
                "variables": {"type": "array", "items": {"$ref": "#/$defs/variable"}},
                "format": {"type": "string"},
                "expressionConstraints": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "required": ["expression"],
                        "properties": {
                            "expression": {"type": "string"},
                            "description": {"type": "string"},
                        },
                    },
                },
            },
        },
        "testCaseRules": {
            "type": "object",
            "required": ["totalCount", "strategies"],
            "properties": {
                "totalCount": {"type": "integer", "minimum": 0},
                "strategies": {
                    "type": "array",
                    "minItems": 1,
                    "items": {
                        "type": "object",
                        "required": ["strategy", "count"],
                        "properties": {
                            "strategy": {"type": "string"},
                            "count": {"type": "integer", "minimum": 0},
                        },
                    },
                },
            },
        },
        "outputValidation": {"type": "object"},
        "executionConfig": {"type": "object"},
    },
    "$defs": {
        "variable": {
            "type": "object",
            "required": ["name", "type"],
            "properties": {
                "name": {"type": "string"},
                "type": {"type": "string", "enum": ["integer", "float", "string", "array", "array2d"]},
                "range": {"type": "object"},
                "elementType": {"type": "string"},
                "elementRange": {"type": "object"},
                "length": {},
                "rows": {},
                "cols": {},
                "description": {"type": "string"},
                "charset": {"type": "string"},
                "customChars": {"type": "string"},
                "precision": {"type": "number"},
            },
        },
    },
}


def get_canonical_template(include_example: bool = False) -> Dict[str, Any]:
    """返回规范模版（深拷贝，避免被修改）。"""
    import copy
    return copy.deepcopy(
        CANONICAL_RULE_TEMPLATE_WITH_EXAMPLE if include_example else CANONICAL_RULE_TEMPLATE
    )


def validate_rule_against_schema(rule: Dict[str, Any]) -> Tuple[bool, List[str]]:
    """
    使用 JSON Schema 校验规则。返回 (是否通过, 错误信息列表)。
    若未安装 jsonschema，则只做简单必填字段检查。
    """
    errors: List[str] = []
    # 简单必填检查（不依赖 jsonschema）
    if not rule.get("problemId") and rule.get("problemId") != 0:
        errors.append("缺少 problemId")
    # solutionLanguage 保留字段即可，可为空（由后续测试用例生成环节填写）
    if "solutionLanguage" not in rule:
        errors.append("缺少 solutionLanguage 字段")
    if not rule.get("inputFormat"):
        errors.append("缺少 inputFormat")
    else:
        inp = rule["inputFormat"]
        if inp.get("type") != "structured":
            errors.append("inputFormat.type 应为 'structured'")
        if "variables" not in inp:
            errors.append("inputFormat 缺少 variables")
        # format 可为空仅当 variables 为空
        if (inp.get("variables") or []) and not (inp.get("format") or "").strip():
            errors.append("inputFormat 缺少 format 或 format 为空")
    if not rule.get("testCaseRules"):
        errors.append("缺少 testCaseRules")
    else:
        tcr = rule["testCaseRules"]
        if "totalCount" not in tcr:
            errors.append("testCaseRules 缺少 totalCount")
        if not tcr.get("strategies"):
            errors.append("testCaseRules.strategies 不能为空")

    if not errors:
        try:
            import jsonschema
            jsonschema.validate(instance=rule, schema=RULE_JSON_SCHEMA)
        except ImportError:
            pass
        except jsonschema.ValidationError as e:
            errors.append(getattr(e, 'message', None) or str(e))

    return (len(errors) == 0, errors)
