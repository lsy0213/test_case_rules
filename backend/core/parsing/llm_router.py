from __future__ import annotations

import json
import re
from typing import Any, Dict, Optional, Tuple

from db.rule_db import _as_dict

from core.llm_validator import (
    call_ollama,
    call_ollama_with_meta,
    call_openai_compatible,
    extract_json_object,
    get_config,
    infer_api_style,
)
from core.parsing.preprocessor import extract_input_format_section_text


ALLOWED_INPUT_TYPES = {"integer", "float", "string", "array", "array2d"}


def _infer_format_from_input_spec(input_spec: Any) -> str:
    """从 input_spec 推导占位符 format，用于 LLM bypass 结构完整性判断。"""
    if not isinstance(input_spec, list) or not input_spec:
        return ""
    lines: list[str] = []
    for spec in input_spec:
        if not isinstance(spec, dict):
            continue
        vars_ = spec.get("variables") or []
        if not isinstance(vars_, list) or not vars_:
            continue
        names: list[str] = []
        for v in vars_:
            if not isinstance(v, dict):
                continue
            name = v.get("name")
            if isinstance(name, str) and name.strip():
                names.append(name.strip())
        if names:
            lines.append(" ".join(f"{{{n}}}" for n in names))
    return "\\n".join(lines).strip()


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
    return f"""你是算法题输入结构解析助手。请修复并补全下面的草稿 JSON。
只允许补全缺失字段，不要随意改动已合理字段。

【题目文本】
{_truncate_problem_for_llm(problem_text)}

【草稿 JSON】
{draft}

请只输出 JSON 对象，字段保持：
input_spec(每行 variables)、constraints、expressionConstraints。
"""


def _build_generate_prompt(problem_text: str) -> str:
    return f"""你是一个算法题输入格式解析器。请严格根据题目文本，提取变量名、类型和范围，并以固定 JSON 输出。

输出要求：
1) 仅输出一个 JSON 对象，不要解释，不要 markdown。
2) 字段必须包含：input_spec、constraints、expressionConstraints。
3) input_spec 是按行描述的数组：每项包含 line、variables。
4) variables 中每个变量至少包含 name、type，type 只能是：integer、float、string、array、array2d。
5) range / elementRange 使用对象格式：{{"min": x, "max": y}}，不要使用数组格式。
6) expressionConstraints 仅包含输入约束表达式，若无则输出 []。

【示例 1】
题目文本：第一行包含一个整数 n (1 <= n <= 100)。第二行包含 n 个浮点数，表示数组 arr，元素大小在 0 到 1 之间。
输出：
{{
  "input_spec": [
    {{"line": 1, "variables": [{{"name": "n", "type": "integer", "range": {{"min": 1, "max": 100}}}}]}},
    {{"line": 2, "variables": [{{"name": "arr", "type": "array", "length": "n", "elementType": "float", "elementRange": {{"min": 0, "max": 1}}}}]}}
  ],
  "constraints": [],
  "expressionConstraints": []
}}

【示例 2】
题目文本：第一行输入两个整数 n,m (1<=n,m<=200)。接下来 n 行，每行 m 个整数，构成矩阵 a，元素范围 -10^9 到 10^9。
输出：
{{
  "input_spec": [
    {{"line": 1, "variables": [{{"name": "n", "type": "integer", "range": {{"min": 1, "max": 200}}}}, {{"name": "m", "type": "integer", "range": {{"min": 1, "max": 200}}}}]}},
    {{"line": 2, "variables": [{{"name": "a", "type": "array2d", "rows": "n", "cols": "m", "elementType": "integer", "elementRange": {{"min": -1000000000, "max": 1000000000}}}}]}}
  ],
  "constraints": [],
  "expressionConstraints": [
    {{"expression": "1 <= n <= 200 && 1 <= m <= 200"}}
  ]
}}

【当前任务】
题目文本：
{_truncate_problem_for_llm(problem_text)}

请仅输出 JSON，不要任何解释。
输出：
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
    Three-level routing（阈值来自 LLM_CONFIG parse_bypass_confidence，默认 ~0.76）:
      >= bypass: 跳过 Ollama
      [0.4, bypass): repair
      <0.4: full generation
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

    mode = "repair" if confidence >= 0.4 else "generate"
    prompt = _build_repair_prompt(problem_text, draft_rule) if mode == "repair" else _build_generate_prompt(problem_text)
    if mode == "repair":
        num_predict = int(cfg.get("parse_repair_num_predict", 512))
    else:
        num_predict = int(cfg.get("parse_generate_num_predict", 512))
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
    return _apply_patch(draft_rule, parsed), ("llm_repaired" if mode == "repair" else "llm_generated")


def build_prompt_payload(mode: str, context: Dict[str, Any]) -> Dict[str, Any]:
    """Deprecated compatibility helper."""
    if mode == "fix_draft":
        return {"mode": mode, "system_hint": "修复并补全现有规则草稿，优先保持字段稳定。", "context": context}
    return {
        "mode": "full_generate",
        "system_hint": "根据题目描述完整生成规则 JSON。",
        "context": context,
    }


def build_parse_enrichment_prompt(problem_text: str, base_rule: Dict[str, Any]) -> str:
    """Prompt for enriching standard_rule['inputFormat']."""
    input_section = extract_input_format_section_text(problem_text or "") or (problem_text or "")
    input_section = input_section.strip()
    # 小模型对超长上下文更易空回复；仅保留输入相关片段并限制长度
    if len(input_section) > 1200:
        input_section = input_section[:1200]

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


def build_parse_enrichment_prompt_minimal(problem_text: str) -> str:
    input_section = extract_input_format_section_text(problem_text or "") or (problem_text or "")
    input_section = input_section.strip()
    if len(input_section) > 800:
        input_section = input_section[:800]
    return f"""你是算法题输入格式抽取器。
只输出一个 JSON 对象，不要解释，不要 markdown。
字段必须是：variables, format, expressionConstraints。
variables 必须是数组且至少 1 个变量；每个变量至少包含 name 和 type；
type 只能是 integer|float|string|array|array2d（禁止 number）；
format 必须是占位符模板，且占位符集合与 variables.name 完全一致；
expressionConstraints 仅可为输入约束（可为空 []），禁止包含输出约束字段；
“输出格式”不是输入，不要把输出行里的词当作输入变量。

题目输入格式片段：
{input_section}
"""


def _validate_llm_payload_schema(parsed: Dict[str, Any]) -> Tuple[bool, str]:
    if not isinstance(parsed, dict):
        return False, "not_json_object"

    variables = parsed.get("variables")
    if not isinstance(variables, list) or len(variables) == 0:
        return False, "variables_empty_or_invalid"

    names = []
    for item in variables:
        if not isinstance(item, dict):
            return False, "variable_item_not_object"
        name = item.get("name")
        vtype = item.get("type")
        if not isinstance(name, str) or not name.strip():
            return False, "variable_name_invalid"
        if not isinstance(vtype, str) or vtype not in ALLOWED_INPUT_TYPES:
            return False, f"variable_type_invalid:{vtype}"
        names.append(name.strip())

    if len(set(names)) != len(names):
        return False, "duplicate_variable_names"

    fmt = parsed.get("format")
    if not isinstance(fmt, str) or not fmt.strip():
        return False, "format_empty_or_invalid"
    fmt_names = set(re.findall(r"\{([a-zA-Z_]\w*)(?::[^}]*)?\}", fmt))
    var_names = set(names)
    if fmt_names != var_names:
        return False, "format_placeholders_not_match_variables"

    expr = parsed.get("expressionConstraints")
    if expr is None:
        return True, "ok"
    if not isinstance(expr, list):
        return False, "expression_constraints_not_list"
    var_names = set(names)
    for item in expr:
        if isinstance(item, str):
            exp = item
        elif isinstance(item, dict):
            # 拒绝明显的输出约束结构
            if any(k in item for k in ("first_line_type", "second_line_type", "first_line_value", "second_line_value", "output")):
                return False, "expression_constraints_contains_output_fields"
            exp = item.get("expression")
            if not isinstance(exp, str):
                return False, "expression_constraint_missing_expression"
        else:
            return False, "expression_constraint_item_invalid"
        # 必须引用至少一个输入变量，避免输出约束混入
        ref_names = set(re.findall(r"\b([a-zA-Z_]\w*)\b", exp))
        if not (ref_names & var_names):
            return False, "expression_constraint_not_related_to_input_vars"

    return True, "ok"


def _coerce_variable_item(v: Any) -> Optional[Dict[str, Any]]:
    if not isinstance(v, dict):
        return None
    name = v.get("name")
    if not name or not isinstance(name, str):
        return None
    t = v.get("type") or "integer"
    if not isinstance(t, str):
        t = "integer"
    out: Dict[str, Any] = {"name": name.strip(), "type": t}
    for key in ("description", "range", "length", "elementType", "elementRange", "rows", "cols", "charset", "precision"):
        if key in v and v[key] is not None:
            out[key] = v[key]
    return out


def apply_llm_parse_patch(standard_rule: Dict[str, Any], parsed: Dict[str, Any]) -> bool:
    vars_in = parsed.get("variables")
    if not isinstance(vars_in, list):
        return False
    cleaned = []
    for item in vars_in:
        c = _coerce_variable_item(item)
        if c:
            cleaned.append(c)
    if not cleaned:
        return False
    inp = standard_rule.setdefault("inputFormat", {})
    existing_vars = inp.get("variables") if isinstance(inp.get("variables"), list) else []

    def _is_array_type(t: Any) -> bool:
        tt = str(t or "").lower()
        return tt in {"array", "array2d"} or tt.startswith("list[")

    # 防降级：如果已有结构中某变量是数组/矩阵，LLM 不允许把它降成标量。
    if existing_vars:
        existing_by_name = {
            str(v.get("name")): v for v in existing_vars if isinstance(v, dict) and v.get("name")
        }
        cleaned_by_name = {
            str(v.get("name")): v for v in cleaned if isinstance(v, dict) and v.get("name")
        }
        for name, old_v in existing_by_name.items():
            new_v = cleaned_by_name.get(name)
            if not new_v:
                continue
            if _is_array_type(old_v.get("type")) and not _is_array_type(new_v.get("type")):
                return False

    inp["type"] = "structured"
    inp["variables"] = cleaned
    fmt = parsed.get("format")
    if isinstance(fmt, str) and fmt.strip():
        inp["format"] = fmt.strip()
    expr = parsed.get("expressionConstraints")
    if isinstance(expr, list):
        # 仅保留标准 expression 约束，避免输出约束结构混入
        cleaned_expr = []
        for item in expr:
            if isinstance(item, str):
                cleaned_expr.append({"expression": item, "description": item})
            elif isinstance(item, dict) and isinstance(item.get("expression"), str):
                cleaned_expr.append(item)
        if cleaned_expr:
            inp["expressionConstraints"] = cleaned_expr
    return True


def maybe_enrich_rule_with_llm(problem_text: str, standard_rule: Dict[str, Any], nlp_result: Dict[str, Any]) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """
    Compatibility entry used by app.py for standard_rule enrichment.
    """
    cfg = get_config()
    info: Dict[str, Any] = {"called": False, "reason": "not_needed", "confidence_before": None, "error": None}
    inp = standard_rule.get("inputFormat") or {}
    variables = inp.get("variables") or []
    if not isinstance(variables, list):
        variables = []
    try:
        conf = float(nlp_result.get("confidence")) if nlp_result.get("confidence") is not None else None
    except (TypeError, ValueError):
        conf = None
    info["confidence_before"] = conf
    thr = float(cfg.get("parse_confidence_threshold", 0.45))
    empty_vars = len(variables) == 0
    low_conf = conf is not None and conf < thr
    if not (empty_vars or low_conf):
        return standard_rule, info
    trigger = "empty_variables" if empty_vars else "low_confidence"
    if not cfg.get("enabled") or not cfg.get("parse_enabled", True):
        info["reason"] = "disabled"
        return standard_rule, info
    info["called"] = True
    info["reason"] = trigger
    base_url, model = cfg["base_url"], cfg["model"]
    timeout_seconds = int(cfg.get("parse_timeout_seconds") or cfg.get("timeout_seconds") or 180)
    api_style = infer_api_style(base_url)
    prompt = build_parse_enrichment_prompt(problem_text, standard_rule)
    if api_style == "ollama":
        ok, text, used_path = call_ollama_with_meta(
            base_url,
            model,
            prompt,
            timeout_seconds,
            num_predict=512,
            format_json=False,
            temperature=0.0,
        )
        info["used_path"] = used_path
    else:
        ok, text = call_openai_compatible(base_url, model, prompt, timeout_seconds, max_tokens=512)
        info["used_path"] = "openai_chat"
    if not ok:
        info["reason"] = "failed"
        info["error"] = text
        return standard_rule, info
    parsed = extract_json_object(text)
    valid, reason = _validate_llm_payload_schema(parsed or {})
    if not parsed or not valid or not apply_llm_parse_patch(standard_rule, parsed):
        # 回退策略：对小模型使用更短 prompt + plain 输出再试一次
        retry_prompt = build_parse_enrichment_prompt_minimal(problem_text)
        if api_style == "ollama":
            # 为便于前端展示，记录重试实际路径（若失败也可见）。
            ok2, text2, retry_path = call_ollama_with_meta(
                base_url,
                model,
                retry_prompt,
                timeout_seconds,
                num_predict=512,
                format_json=False,
                temperature=0.0,
            )
            info["used_path"] = f"{info.get('used_path', 'ollama')} -> {retry_path}"
        else:
            ok2, text2 = call_openai_compatible(base_url, model, retry_prompt, timeout_seconds, max_tokens=512)
            info["used_path"] = "openai_chat -> openai_chat_retry"
        parsed2 = extract_json_object(text2) if ok2 else None
        valid2, reason2 = _validate_llm_payload_schema(parsed2 or {})
        if not parsed2 or not valid2 or not apply_llm_parse_patch(standard_rule, parsed2):
            info["reason"] = "failed"
            info["error"] = f"invalid_json_or_patch:{reason2 if parsed2 else reason}"
            return standard_rule, info
    info["reason"] = "applied"
    return standard_rule, info
