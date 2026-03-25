# core/parsing/regex_constraints.py
"""
预编译正则+ 从全文抽取范围约束与表达式约束。
RegexRuleEngine 行扫描使用下方 RE_*；约束函数与 input_spec 扫描配合。
"""
import re
from typing import Any, Dict, List, Tuple

# ---------------------------------------------------------------------------
# 预编译正则（供 RegexRuleEngine 与约束抽取共用）
# ---------------------------------------------------------------------------

RE_MATRIX = re.compile(
    r"([a-zA-Z_]\w*|\d+)\s*(?:行|x|×)\s*([a-zA-Z_]\w*|\d+)\s*(?:列| )", re.I
)
RE_N_LIST = re.compile(
    r"([a-zA-Z_]\w*|\d+|[一二三四五六七八九十]+)\s*个\s*(整数|浮点数|小数|字符串|字符|元素)",
    re.I,
)
RE_SINGLE_INTEGER = re.compile(
    r"(?:输入|生成)\s*一个\s*整数\s*([a-zA-Z_]\w*)?", re.I
)
RE_ONE_INTEGER_LINE = re.compile(
    r"^\s*一个\s*整数\s*([a-zA-Z_]\w*)?\.?\s*$", re.I
)
RE_ONE_INTEGER_ALT = re.compile(r"一\s*个\s*整数\s*([a-zA-Z_]\w*)?", re.I)
RE_MULTI_LIST = re.compile(
    r"(?:一行)?(多个|若干|若干个)\s*(整数|浮点数|小数|字符串|字符|元素)", re.I
)
RE_DEPEND = re.compile(
    r"输入.*?(?:一个|一)?\s*整数\s*([a-zA-Z_]\w*).*?和.*?\1\s*个\s*(整数|浮点数|小数)",
    re.I,
)
RE_ARRAY_WITH_LENGTH = re.compile(
    r"(?:生成|输入|长度为|长度)\s*(?:一个|一)?\s*(?:长度为|长度)\s*[`]?([a-zA-Z_]\w*)[`]?\s*的\s*(?:数组|列表)\s*[`]?([a-zA-Z_]\w*)[`]?",
    re.I,
)
RE_SINGLE_STRING = re.compile(r"一个(?:(?P<modifier>.+?)\s*的)?\s*字符串", re.I)
RE_STRING_VAR_NAME = re.compile(
    r"字符串\s+([a-zA-Z_]\w*)|有一个字符串\s+([a-zA-Z_]\w*)", re.I
)
RE_STRING_LENGTH_POWER = re.compile(
    r"长度\s*小于\s*(\d+)\s*的\s*(\d+)\s*次方", re.I
)
RE_MULTI_VARS = re.compile(
    r"(?:输入|生成).*?(?:两个|多个)\s*(整数|浮点数|字符串|数)\s*([^\n。；;：]+)",
    re.I,
)
RE_TWO_INTEGERS_REPRESENT = re.compile(
    r"两个\s*整数.*?(?:分别)?\s*代表\s*[`]?([a-zA-Z_]\w*)[`]?\s*[，,、]\s*[`]?([a-zA-Z_]\w*)",
    re.I,
)
RE_SINGLE_VAR = re.compile(
    r"(?:输入|生成).*?(?:一个|一)?\s*(整数|浮点数|字符串|字符|数)\s*([a-zA-Z_]\w*)?",
    re.I,
)
RE_VAR_NAMES = re.compile(r"[`]?([a-zA-Z_]\w*)[`]?", re.I)
RE_EXPRESSION_CONSTRAINT = re.compile(
    r"(?:要求|需要|约束).*?[`]?([a-zA-Z_]\w*)[`]?\s*([+\-*/])\s*[`]?([a-zA-Z_]\w*)[`]?\s*[=＝=]\s*(\d+)",
    re.I,
)
RE_FUNC_EXPRESSION = re.compile(
    r"[`]?(SUM|MAX|MIN|COUNT|AVG)\s*\([`]?([a-zA-Z_]\w*)[`]?\s*\)[`]?\s*(>=|<=|>|<|==|!=)\s*(\d+)",
    re.I,
)
RE_COMPOUND_EXPRESSION = re.compile(
    r"[`]?MAX\s*\([`]?([a-zA-Z_]\w*)[`]?\s*\)\s*-\s*MIN\s*\([`]?([a-zA-Z_]\w*)[`]?\s*\)[`]?\s*(>=|<=|>|<|==|!=)\s*(\d+)",
    re.I,
)
RE_RANGE = re.compile(
    r"([+-]?\d+)\s*(?:≤|<=|小于等于|<)\s*([a-zA-Z_]\w*)\s*(?:≤|<=|小于等于|<)\s*([+-]?\d+)",
    re.I,
)
RE_CONSTRAINT_ELEM = re.compile(
    r"([+-]?\d+)[\s,到至\-]+([+-]?\d+).*?(元素|arr|a\[i\]|a_i)", re.I
)


# ---------------------------------------------------------------------------
# 约束抽取
# ---------------------------------------------------------------------------


def extract_constraints(text: str) -> List[str]:
    cons: List[str] = []
    for m in RE_RANGE.finditer(text):
        cons.append(f"{m.group(1)} ≤ {m.group(2)} ≤ {m.group(3)}")
    for m in RE_CONSTRAINT_ELEM.finditer(text):
        cons.append(f"{m.group(1)} ≤ 元素 ≤ {m.group(2)}")
    return cons


def apply_expression_range_inference(rule: Dict[str, Any]) -> None:
    """
    若存在「var1 + var2 == K」类表达式约束，将参与约束的整数变量范围设为 [0, K]，
    以便生成边界 (0,K)、(K,0) 等用例。
    """
    expr_list = rule.get("expressionConstraints") or []
    for ec in expr_list:
        expr = ec.get("expression") or ""
        m = re.match(
            r"^([a-zA-Z_]\w*)\s*\+\s*([a-zA-Z_]\w*)\s*==\s*(\d+)$", expr.strip()
        )
        if not m:
            continue
        var1, var2, k_str = m.group(1), m.group(2), m.group(3)
        try:
            k = int(k_str)
        except ValueError:
            continue
        target_range = [0, k]
        for spec in rule.get("input_spec", []):
            for v in spec.get("variables", []):
                if v.get("name") in (var1, var2) and (
                    v.get("type") == "int" or v.get("type") == "integer"
                ):
                    v["range"] = target_range


def expression_to_chinese_description(expression: str) -> str:
    """将常见表达式约束转为中文描述，与文档示例一致。"""
    e = expression.strip()
    m = re.match(
        r"MAX\s*\(\s*([a-zA-Z_]\w*)\s*\)\s*-\s*MIN\s*\(\s*([a-zA-Z_]\w*)\s*\)\s*(>=|<=|>|<|==|!=)\s*(\d+)",
        e,
        re.I,
    )
    if m:
        op, val = m.group(3), m.group(4)
        op_desc = {
            "<=": "不超过",
            "<": "小于",
            ">=": "不少于",
            ">": "大于",
            "==": "等于",
            "!=": "不等于",
        }
        return f"数组最大值和最小值差{op_desc.get(op, op)}{val}"

    m = re.match(
        r"SUM\s*\(\s*([a-zA-Z_]\w*)\s*\)\s*(>=|<=|>|<|==|!=)\s*(\d+)", e, re.I
    )
    if m:
        op, val = m.group(2), m.group(3)
        if op in (">=", ">"):
            return f"数组元素和必须{'大于等于' if op == '>=' else '大于'}{val}"
        if op in ("<=", "<"):
            return f"数组元素和{'不超过' if op == '<=' else '小于'}{val}"
        return f"数组元素和{op}{val}"

    m = re.match(
        r"COUNT\s*\(\s*([a-zA-Z_]\w*)\s*\)\s*(>=|<=|>|<|==|!=)\s*(\d+)", e, re.I
    )
    if m:
        op, val = m.group(2), m.group(3)
        op_desc = {
            ">=": "不少于",
            ">": "大于",
            "<=": "不超过",
            "<": "小于",
            "==": "等于",
            "!=": "不等于",
        }
        return f"元素个数{op_desc.get(op, op)}{val}"

    m = re.match(
        r"AVG\s*\(\s*([a-zA-Z_]\w*)\s*\)\s*(>=|<=|>|<|==|!=)\s*(\d+)", e, re.I
    )
    if m:
        op, val = m.group(2), m.group(3)
        op_desc = {">=": "不少于", ">": "大于", "<=": "不超过", "<": "小于"}
        return f"数组平均值{op_desc.get(op, op)}{val}"

    m = re.match(
        r"(MIN|MAX)\s*\(\s*([a-zA-Z_]\w*)\s*\)\s*(>=|<=|>|<|==|!=)\s*(\d+)", e, re.I
    )
    if m:
        fn, op, val = m.group(1), m.group(3), m.group(4)
        name = "最小值" if fn.upper() == "MIN" else "最大值"
        op_desc = {">=": "不少于", ">": "大于", "<=": "不超过", "<": "小于"}
        return f"数组{name}{op_desc.get(op, op)}{val}"

    m = re.match(r"([a-zA-Z_]\w*)\s*\+\s*([a-zA-Z_]\w*)\s*==\s*(\d+)", e)
    if m:
        return f"{m.group(1)} 与 {m.group(2)} 之和为 {m.group(3)}"

    return e


def extract_expression_constraints(text: str) -> List[Dict[str, str]]:
    """从文本中提取表达式约束（如 x + y = 50, SUM(arr) >= 100）。"""
    expression_constraints: List[Dict[str, str]] = []
    compound_spans: List[Tuple[int, int]] = []

    for m in RE_EXPRESSION_CONSTRAINT.finditer(text):
        var1 = m.group(1)
        op = m.group(2)
        var2 = m.group(3)
        value = m.group(4)
        expression = f"{var1} {op} {var2} == {value}"
        description = expression_to_chinese_description(expression)
        expression_constraints.append(
            {"expression": expression, "description": description}
        )

    for m in RE_COMPOUND_EXPRESSION.finditer(text):
        compound_spans.append((m.start(), m.end()))
        var1 = m.group(1)
        var2 = m.group(2)
        op = m.group(3)
        value = m.group(4)
        expression = f"MAX({var1}) - MIN({var2}) {op} {value}"
        description = expression_to_chinese_description(expression)
        expression_constraints.append(
            {"expression": expression, "description": description}
        )

    def inside_compound(start: int, end: int) -> bool:
        for s, e in compound_spans:
            if start >= s and end <= e:
                return True
            if not (end <= s or start >= e):
                return True
        return False

    for m in RE_FUNC_EXPRESSION.finditer(text):
        if inside_compound(m.start(), m.end()):
            continue
        func_name = m.group(1)
        var_name = m.group(2)
        op = m.group(3)
        value = m.group(4)
        expression = f"{func_name}({var_name}) {op} {value}"
        description = expression_to_chinese_description(expression)
        expression_constraints.append(
            {"expression": expression, "description": description}
        )

    return expression_constraints
