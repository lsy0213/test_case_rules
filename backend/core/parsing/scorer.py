import re
from typing import Any, Dict, List, Set

from core.parsing.preprocessor import extract_input_format_section_text


_BAD_VAR_NAMES = {"int", "string", "list", "array", "float", "double"}

# 只有下列强语义词才算「矩阵上下文」：
# - 「矩阵 / 二维 / 网格」明确矩阵;
# - N 行 M 列 / a x b / r × c / 每行 k 个整数 等真正的二维结构表述。
# 不再把裸「行」「列」作为矩阵提示（否则 "第一行输入"、"第二行" 会假阳性）。
_MATRIX_STRONG_WORDS = ("矩阵", "二维", "网格")
_MATRIX_LAYOUT_PATTERN = re.compile(
    r"(?:[a-zA-Z_]\w*|\d+)\s*(?:行|x|×|\*)\s*(?:[a-zA-Z_]\w*|\d+)\s*列"
    r"|每行\s*(?:[a-zA-Z_]\w*|\d+)\s*个",
    re.I,
)


def _text_has_matrix_hint(scan_text: str) -> bool:
    if not scan_text:
        return False
    if any(w in scan_text for w in _MATRIX_STRONG_WORDS):
        return True
    return bool(_MATRIX_LAYOUT_PATTERN.search(scan_text))


def _flatten_variables(rule: Dict[str, Any]) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for spec in rule.get("input_spec", []) or []:
        # 防御：LLM 可能把 spec 填成字符串/列表，直接跳过非字典项，避免 AttributeError。
        if not isinstance(spec, dict):
            continue
        vars_ = spec.get("variables") or []
        if not isinstance(vars_, list):
            continue
        for v in vars_:
            if isinstance(v, dict):
                out.append(v)
    return out


def _extract_constraint_var_names(rule: Dict[str, Any]) -> Set[str]:
    names: Set[str] = set()
    pat = re.compile(r"[a-zA-Z_]\w*")
    for c in rule.get("constraints", []) or []:
        for m in pat.findall(str(c)):
            names.add(m)
    for ec in rule.get("expressionConstraints", []) or []:
        if not isinstance(ec, dict):
            continue
        expr = str(ec.get("expression") or ec.get("description") or "")
        for m in pat.findall(expr):
            if m.upper() in {"SUM", "MAX", "MIN", "COUNT", "AVG"}:
                continue
            names.add(m)
    return names


def calculate_slot_confidence(rule: Dict[str, Any], source_text: str = "") -> float:
    """Rule-guided confidence: base score - penalties + bonuses."""
    score = 1.0
    variables = _flatten_variables(rule)
    if not variables:
        return 0.1

    var_names = {str(v.get("name")) for v in variables if v.get("name")}
    # 仅用「输入格式」片段判断矩阵类提示，避免输出格式里的「每项占一行」等含「行」字触发误判。
    scan_text = extract_input_format_section_text(source_text or "") or (source_text or "")
    text_has_matrix_hint = _text_has_matrix_hint(scan_text)
    has_array2d = any("list[list[" in str(v.get("type", "")) for v in variables)

    for var in variables:
        v_type = str(var.get("type") or "")
        name = str(var.get("name") or "")
        # 数组/矩阵 element_range 缺失不视为硬伤；标量靠 range/length 判断。
        has_range = bool(var.get("range") or var.get("element_range") or var.get("length"))
        if "list[" in v_type and "list[list[" not in v_type and not var.get("length"):
            score -= 0.3
        if "list[list[" in v_type and not (var.get("length") and var.get("sub_length")):
            score -= 0.3
        if not has_range:
            score -= 0.05
        if len(name) > 12 or name.lower() in _BAD_VAR_NAMES:
            score -= 0.2

    # 保留真正矩阵语义触发时的扣分，但严格化判定后不会被「第一行/第二行」误触发。
    if text_has_matrix_hint and not has_array2d:
        score -= 0.3

    constraint_names = _extract_constraint_var_names(rule)
    if constraint_names and not constraint_names.issubset(var_names):
        score -= 0.2
    elif constraint_names and len(var_names) == len(constraint_names):
        score += 0.1

    return max(0.1, min(1.0, round(score, 2)))


def compute_confidence(rule: Dict[str, Any]) -> float:
    """Backward-compatible wrapper used by existing callsites."""
    return calculate_slot_confidence(rule, source_text=str(rule.get("description") or ""))
