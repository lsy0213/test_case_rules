from __future__ import annotations

import json
import re
from typing import Any, Dict, Tuple

from db.rule_db import _as_dict

from core.llm_validator import (
    call_ollama,
    call_openai_compatible,
    extract_json_object,
    get_config,
    infer_api_style,
)
from core.parsing.preprocessor import extract_input_format_section_text

def _input_section_for_llm(problem_text: str, max_chars: int) -> str:
    """优先截取「输入格式」片段，限制长度后交给 LLM。"""
    input_section = extract_input_format_section_text(problem_text or "") or (problem_text or "")
    input_section = input_section.strip()
    if len(input_section) > max_chars:
        input_section = input_section[:max_chars]
    return input_section


def _is_structure_complete_for_bypass(draft_rule: Dict[str, Any]) -> bool:
    """
    规则结构完整时可直接跳过 LLM。放宽条件：只要变量都有 name+type，
    且数组/矩阵关键字段齐全（length / sub_length），就视为可用草稿。
    过去要求必须存在 expressionConstraints，容易在简单题面上反复调用 LLM 反而损坏正确结果。
    """
    input_spec = draft_rule.get("input_spec")
    if not isinstance(input_spec, list) or not input_spec:
        return False

    names: list[str] = []
    for spec in input_spec:
        if not isinstance(spec, dict):
            continue
        vars_ = spec.get("variables") or []
        if not isinstance(vars_, list):
            continue
        for v in vars_:
            if not isinstance(v, dict):
                continue
            name = v.get("name")
            vtype = str(v.get("type") or "")
            if not (isinstance(name, str) and name.strip() and vtype):
                return False
            # 数组必须有 length（或 depends_on）才算结构完整；二维矩阵需额外 sub_length。
            if "list[list[" in vtype:
                if not (v.get("length") and v.get("sub_length")):
                    return False
            elif "list[" in vtype:
                if not (v.get("length") or v.get("depends_on")):
                    return False
            names.append(name.strip())
    if not names:
        return False

    # 若已有 format，则要求占位符集合与 variables.name 一致；
    # 无 format 也允许 bypass（pipeline 会在 convert_to_standard_format 时自动推导）。
    fmt = str((draft_rule.get("format") or "")).strip()
    if fmt:
        fmt_names = set(re.findall(r"\{([a-zA-Z_]\w*)(?::[^}]*)?\}", fmt))
        if fmt_names and fmt_names != set(names):
            return False
    return True


def _truncate_problem_for_llm(problem_text: str, max_chars: int = 12000) -> str:
    """解析路由用题面：优先「输入格式」段，避免把整篇 Markdown/样例塞进 LLM。"""
    block = extract_input_format_section_text(problem_text or "") or (problem_text or "")
    block = block.strip()
    if len(block) > max_chars:
        return block[:max_chars] + "\n…(题面已截断以加速解析)"
    return block


def _build_repair_prompt(problem_text: str, draft_rule: Dict[str, Any]) -> str:
    draft = json.dumps(
        {
            "input_spec": draft_rule.get("input_spec", []),
            "constraints": draft_rule.get("constraints", []),
            "expressionConstraints": draft_rule.get("expressionConstraints", []),
        },
        ensure_ascii=False,
        indent=2,
    )
    return f"""你是算法题输入结构解析助手。请基于题目文本修复并补全下面的草稿 JSON。
只允许根据题面明确出现的信息补全缺失字段，不要随意改动已合理字段。
严禁编造题面未给出的变量名、取值范围、数组长度、矩阵行列数或表达式约束。
如果题面没有明确说明某个字段，请保持原值、留空，或不要新增该字段。

【题目文本】
{_truncate_problem_for_llm(problem_text)}

【草稿 JSON】
{draft}

请只输出 JSON 对象，字段保持：
input_spec(每行 variables)、constraints、expressionConstraints。
"""


_VALID_LLM_VAR_TYPES = {
    "int", "integer", "float", "double", "string", "char",
    "array", "array2d", "list", "list[int]", "list[float]",
    "list[string]", "list[list[int]]", "list[list[float]]",
}


def _sanitize_llm_input_spec(raw: Any) -> list:
    """
    对 LLM 返回的 input_spec 做形状校验和轻度归一化：
      - 只保留形如 {"line": int, "variables": [ {name, type, ...}, ... ]} 的项；
      - 丢弃字符串 / 非 dict 项，避免 scorer 等下游崩溃。
    """
    if not isinstance(raw, list):
        return []
    cleaned: list = []
    for idx, spec in enumerate(raw):
        if not isinstance(spec, dict):
            continue
        vars_ = spec.get("variables")
        if not isinstance(vars_, list):
            continue
        kept_vars: list = []
        for v in vars_:
            if not isinstance(v, dict):
                continue
            name = v.get("name")
            vtype = v.get("type")
            if not isinstance(name, str) or not name.strip():
                continue
            if not isinstance(vtype, str) or not vtype.strip():
                continue
            vt_norm = vtype.strip().lower()
            if (
                vt_norm not in _VALID_LLM_VAR_TYPES
                and not vt_norm.startswith("list[")
            ):
                continue
            kept_vars.append(v)
        if not kept_vars:
            continue
        try:
            line_no = int(spec.get("line") or (idx + 1))
        except (TypeError, ValueError):
            line_no = idx + 1
        cleaned.append({"line": line_no, "variables": kept_vars})
    return cleaned


def _count_vars(input_spec: Any) -> int:
    if not isinstance(input_spec, list):
        return 0
    total = 0
    for spec in input_spec:
        if not isinstance(spec, dict):
            continue
        vars_ = spec.get("variables") or []
        if isinstance(vars_, list):
            total += sum(1 for v in vars_ if isinstance(v, dict) and v.get("name"))
    return total


def _has_array_typed_var(input_spec: Any) -> bool:
    if not isinstance(input_spec, list):
        return False
    for spec in input_spec:
        if not isinstance(spec, dict):
            continue
        for v in spec.get("variables") or []:
            if not isinstance(v, dict):
                continue
            t = str(v.get("type") or "").lower()
            if "list[" in t or t in {"array", "array2d"}:
                return True
    return False


def _apply_patch(draft_rule: Dict[str, Any], parsed: Dict[str, Any]) -> Dict[str, Any]:
    """
    LLM 输出合入草稿时采取「防降级」策略：
      - input_spec 必须形状合法且不丢失原有变量；
      - 原草稿已识别出的数组/矩阵变量不能被 LLM 降级成标量；
      - constraints / expressionConstraints 只追加不丢失已有内容。
    """
    out = dict(draft_rule)
    cleaned_spec = _sanitize_llm_input_spec(parsed.get("input_spec"))
    if cleaned_spec:
        draft_spec = draft_rule.get("input_spec") or []
        # 防降级 1：变量数量不得显著下降（容忍 1 个名字差异，避免 LLM 精简别名）
        if _count_vars(cleaned_spec) + 1 < _count_vars(draft_spec):
            pass  # 保留草稿 input_spec
        # 防降级 2：原有数组/矩阵识别不能被 LLM 还原为纯标量
        elif _has_array_typed_var(draft_spec) and not _has_array_typed_var(cleaned_spec):
            pass
        else:
            out["input_spec"] = cleaned_spec

    if isinstance(parsed.get("constraints"), list):
        merged_cons = list(draft_rule.get("constraints") or [])
        for c in parsed["constraints"]:
            if isinstance(c, str) and c.strip() and c not in merged_cons:
                merged_cons.append(c)
        out["constraints"] = merged_cons

    if isinstance(parsed.get("expressionConstraints"), list):
        merged_expr = list(draft_rule.get("expressionConstraints") or [])
        seen_keys = {
            (e.get("expression") if isinstance(e, dict) else str(e))
            for e in merged_expr
        }
        for ec in parsed["expressionConstraints"]:
            if isinstance(ec, dict) and isinstance(ec.get("expression"), str):
                key = ec["expression"]
                if key not in seen_keys:
                    merged_expr.append(ec)
                    seen_keys.add(key)
            elif isinstance(ec, str) and ec.strip() and ec not in seen_keys:
                merged_expr.append({"expression": ec, "description": ec})
                seen_keys.add(ec)
        out["expressionConstraints"] = merged_expr
    return out


def execute_llm_strategy(problem_text: str, draft_rule: Dict[str, Any], confidence: float) -> Tuple[Dict[str, Any], str]:
    """
    Two-level routing（阈值来自 LLM_CONFIG parse_bypass_confidence，默认 ~0.76）:
      >= bypass: 跳过 Ollama
      < bypass: repair / supplement only
    """
    cfg = get_config()
    if not cfg.get("enabled") or not cfg.get("parse_enabled", True):
        return draft_rule, "llm_disabled"
    if _is_structure_complete_for_bypass(draft_rule):
        return draft_rule, "bypass_llm_structured"
    bypass_thr = float(cfg.get("parse_bypass_confidence", 0.76))
    if confidence >= bypass_thr:
        return draft_rule, "bypass_llm"

    base_url = cfg["base_url"]
    model = cfg["model"]
    timeout_seconds = int(cfg.get("parse_timeout_seconds") or cfg.get("timeout_seconds") or 180)
    api_style = infer_api_style(base_url)

    mode = "repair"
    prompt = _build_repair_prompt(problem_text, draft_rule)
    num_predict = int(cfg.get("parse_repair_num_predict", 512))
    max_tokens = max(256, min(num_predict, 4096))
    if api_style == "ollama":
        ok, text = call_ollama(
            base_url,
            model,
            prompt,
            timeout_seconds,
            num_predict=num_predict,
            format_json=True,
            temperature=0.0,
        )
    else:
        ok, text = call_openai_compatible(base_url, model, prompt, timeout_seconds, max_tokens=max_tokens)
    if not ok:
        return draft_rule, f"llm_{mode}_failed"

    parsed = extract_json_object(text)
    if not parsed:
        return draft_rule, f"llm_{mode}_failed"
    return _apply_patch(draft_rule, parsed), "llm_repaired"

def build_parse_enrichment_prompt(problem_text: str, base_rule: Dict[str, Any]) -> str:
    """Prompt for enriching standard_rule['inputFormat']."""
    # 小模型对超长上下文更易空回复；仅保留输入相关片段并限制长度。
    input_section = _input_section_for_llm(problem_text, 1200)

    _inp = _as_dict(base_rule.get("inputFormat"))
    summary: Dict[str, Any] = {
        "inputFormat": {
            "variables": _inp.get("variables", []),
            "format": _inp.get("format", ""),
            "expressionConstraints": _inp.get("expressionConstraints", []),
        },
        "confidence_hint": "当前规则可能不完整，请根据题目重新推断。",
    }
    rule_str = json.dumps(summary, ensure_ascii=False, indent=2)
    return f"""你是算法题输入格式抽取器。只输出一个 JSON 对象，不要解释，不要 Markdown。
输出字段必须且仅可包含：variables, format, expressionConstraints。

要求：
1) variables 必须是数组，且至少 1 个变量。
2) 每个变量至少包含 name 与 type，且 type 只能是：integer|float|string|array|array2d（禁止 number）。
3) format 必须为占位符模板，如 {{n}}\\n{{arr}} 或 {{s}}。
4) format 中出现的占位符集合必须与 variables.name 集合完全一致。
5) expressionConstraints 仅可填写“输入约束”（例如 n>=1 && n<=100），禁止输出约束。
6) “输出格式”是输出描述，不是输入变量来源，禁止把输出字段当作输入变量。

【输入格式片段】
{input_section}

【当前解析结果（仅供参考）】
{rule_str}
"""

