# core/parsing/pipeline.py
"""
题目解析单入口：jieba → HanLP → 正则 → 合并三元组 → M3E → parsing_steps。

重型实现拆在 nlp_backend（模型）与 regex/（规则引擎）。
"""
from __future__ import annotations

from typing import Any, Dict, List, Tuple

from core.parsing.nlp_backend import (
    jieba_preprocess,
    m3e_match_constraints,
    triplets_fallback_regex,
    triplets_from_hanlp,
)
from core.parsing.regex_engine import RegexRuleEngine

# ---------------------------------------------------------------------------
# 规则骨架
# ---------------------------------------------------------------------------


def normalize_description(text: str) -> str:
    """去掉仅含「题目描述」的首行。"""
    raw_desc = text.strip() if text else ""
    if raw_desc:
        lines = raw_desc.split("\n")
        if lines and lines[0].strip() == "题目描述":
            rest = "\n".join(lines[1:]).strip()
            raw_desc = rest if rest else raw_desc
    return raw_desc


def create_rule_shell(
    title: str,
    text: str,
    solution_language: str,
    engine: RegexRuleEngine,
) -> Dict[str, Any]:
    """构建除 input_spec / constraints / hybrid_meta / parsing_steps 外的规则字典。"""
    problem_id = engine.make_problem_id(title + text)
    raw_desc = normalize_description(text)
    return {
        "problemId": problem_id,
        "problem_id": problem_id,
        "solutionLanguage": solution_language or "",
        "title": title.strip(),
        "description": raw_desc,
        "input_spec": [],
        "constraints": [],
        "coverage_policy": {
            "normal_cases": 3,
            "boundary_cases": 2,
            "exception_cases": 1,
        },
        "generate_policy": {
            "random_distribution": "uniform",
            "allow_duplicate": False,
            "float_precision": 2,
            "default_int_range": [-1000, 1000],
            "default_float_range": [0.0, 100.0],
        },
    }


def load_nlp_settings() -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """返回 (NLP_CONFIG, HYBRID_NLP_CONFIG)，导入失败时使用默认值。"""
    try:
        from config.settings import HYBRID_NLP_CONFIG, NLP_CONFIG

        return NLP_CONFIG, HYBRID_NLP_CONFIG
    except Exception:
        return {"use_jieba": True}, {
            "enable_hanlp": True,
            "enable_m3e": True,
        }


# ---------------------------------------------------------------------------
# jieba / HanLP / M3E 阶段
# ---------------------------------------------------------------------------


def stage_jieba_meta(text: str, use_jieba: bool) -> Dict[str, Any]:
    if not use_jieba:
        return {}
    return jieba_preprocess(text)


def stage_hanlp_triplets(
    text: str, enable_hanlp: bool
) -> Tuple[List[Dict[str, Any]], str]:
    """返回 (triplets, hanlp_note)。"""
    if enable_hanlp:
        triplets, hanlp_err = triplets_from_hanlp(text)
        note = hanlp_err or ""
        if not triplets:
            triplets = triplets_fallback_regex(text)
            note = (note or "") + ";fallback_regex"
        return triplets, note
    return triplets_fallback_regex(text), "hanlp_disabled_config"


def stage_m3e_result(
    text: str,
    enable_m3e: bool,
    templates: Any,
    threshold: float,
) -> Dict[str, Any]:
    if not enable_m3e:
        return {"available": False, "skipped": True}
    return m3e_match_constraints(
        text,
        templates=templates,
        threshold=float(threshold),
    )


# ---------------------------------------------------------------------------
# 三元组与 M3E 写入 rule
# ---------------------------------------------------------------------------


def merge_hanlp_triplets_into_input_spec(
    rule: Dict[str, Any], triplets: List[Dict[str, Any]]
) -> None:
    """将 HanLP/正则 fallback 三元组合并进 rule['input_spec']（不覆盖已有变量名）。"""
    parsed_names = set()
    for spec in rule.get("input_spec", []) or []:
        for v in spec.get("variables", []) or []:
            n = v.get("name")
            if n:
                parsed_names.add(n)

    line_base = len(rule.get("input_spec", []) or []) + 1
    added = 0
    for t in triplets or []:
        name = t.get("variable")
        if not name or name in parsed_names:
            continue
        typ = t.get("type") or "int"
        rh = t.get("range_hint")
        var_obj: Dict[str, Any] = {
            "name": name,
            "type": typ if typ in ("int", "float", "string") else "int",
            "description": f"混合解析({t.get('source', 'hybrid')})",
        }
        if rh and ".." in str(rh):
            try:
                lo, hi = str(rh).split("..", 1)
                var_obj["range"] = [int(float(lo)), int(float(hi))]
            except Exception:
                pass
        rule.setdefault("input_spec", []).append(
            {
                "line": line_base + added,
                "variables": [var_obj],
            }
        )
        parsed_names.add(name)
        added += 1


def append_m3e_constraint_lines(rule: Dict[str, Any], m3e_out: Dict[str, Any]) -> None:
    """
    将 M3E 命中追加到 rule['constraints']（默认关闭，见 HYBRID_NLP_CONFIG['m3e_append_to_constraints']）。
    命中详情始终在 hybrid_meta['m3e']['matches']。
    """
    try:
        from config.settings import HYBRID_NLP_CONFIG

        if not HYBRID_NLP_CONFIG.get("m3e_append_to_constraints", False):
            return
    except Exception:
        return
    for m in (m3e_out or {}).get("matches") or []:
        line = f"[M3E≈{m['similarity']}] {m['template']} ← 句: {m['sentence'][:80]}"
        cons = rule.get("constraints") or []
        if isinstance(cons, list) and line not in cons:
            cons.append(line)
            rule["constraints"] = cons


# ---------------------------------------------------------------------------
# parsing_steps / 置信度展示
# ---------------------------------------------------------------------------


def summarize_variables_from_rule(rule: Dict[str, Any]) -> Tuple[
    List[str],
    List[Dict[str, Any]],
    List[Dict[str, Any]],
]:
    """从 rule['input_spec'] 提取变量名、类型映射、范围映射。"""
    variable_list: List[str] = []
    type_mapping: List[Dict[str, Any]] = []
    range_mapping: List[Dict[str, Any]] = []
    for spec in rule.get("input_spec", []):
        for v in spec.get("variables", []):
            name = v.get("name")
            if name:
                variable_list.append(name)
                type_mapping.append({"name": name, "type": v.get("type", "—")})
                r = v.get("range") or v.get("element_range")
                if r is not None:
                    range_mapping.append({"name": name, "range": r})
                elif v.get("length") or v.get("depends_on"):
                    range_mapping.append(
                        {
                            "name": name,
                            "range": f"依赖{v.get('length') or v.get('depends_on')}",
                        }
                    )
    return variable_list, type_mapping, range_mapping


def build_parsing_steps(
    rule: Dict[str, Any],
    engine: RegexRuleEngine,
    expression_constraints: List[Dict[str, Any]],
    cleaned_text: str,
    tokens: List[str],
) -> Tuple[List[Dict[str, Any]], float]:
    """填充 rule['parsing_steps'] 与 rule['confidence']。"""
    variable_list, type_mapping, range_mapping = summarize_variables_from_rule(rule)
    constraints_flat = list(rule.get("constraints", []))
    if expression_constraints:
        constraints_flat.extend(
            [
                ec.get("description") or ec.get("expression", "")
                for ec in expression_constraints
            ]
        )
    confidence = engine.compute_confidence(rule)
    hybrid = rule.get("hybrid_meta") or {}
    steps: List[Dict[str, Any]] = [
        {
            "step": "文本预处理",
            "description": "jieba 快速分词与关键词（见 hybrid_meta.jieba）",
            "data": {
                "cleaned_text": cleaned_text[:500]
                + ("..." if len(cleaned_text) > 500 else ""),
                "tokens_sample": tokens[:80] if len(tokens) > 80 else tokens,
                "jieba_keywords": (hybrid.get("jieba") or {}).get("keywords", [])[
                    :20
                ],
            },
        },
        {
            "step": "变量识别",
            "description": "正则主通道 + HanLP/正则补充三元组",
            "data": {"variables": variable_list},
        },
        {
            "step": "数据类型识别",
            "description": "关键词与 HanLP 词性/依存启发式",
            "data": {"type_mapping": type_mapping},
        },
        {
            "step": "取值范围提取",
            "description": "显式范围解析与隐式描述转标准范围",
            "data": {"ranges": range_mapping},
        },
        {
            "step": "约束关系识别",
            "description": "正则约束 + M3E 模板相似度补充",
            "data": {"constraints": constraints_flat},
        },
        {
            "step": "混合解析摘要",
            "description": "HanLP 三元组与 M3E 命中",
            "data": {
                "hanlp_triplets": (hybrid.get("hanlp") or {}).get("triplets", [])[
                    :20
                ],
                "m3e": hybrid.get("m3e"),
            },
        },
        {
            "step": "置信度评估",
            "description": "综合各步骤结果计算解析置信度",
            "data": {"confidence": confidence},
        },
    ]
    rule["parsing_steps"] = steps
    rule["confidence"] = confidence
    return steps, confidence


# ---------------------------------------------------------------------------
# 对外 API
# ---------------------------------------------------------------------------


def parse_problem(
    title: str,
    text: str,
    solution_language: str = "",
    save_dir: str = "rules",
) -> Dict[str, Any]:
    """解析题目文本，生成规则字典（jieba → HanLP → 正则 → 合并 → M3E）。"""
    NLP_CONFIG, HYBRID_NLP_CONFIG = load_nlp_settings()

    engine = RegexRuleEngine(save_dir=save_dir)
    rule = create_rule_shell(title, text, solution_language, engine)

    hybrid_meta: Dict[str, Any] = {
        "jieba": {},
        "hanlp": {"triplets": [], "note": ""},
        "m3e": {},
    }

    hybrid_meta["jieba"] = stage_jieba_meta(
        text, NLP_CONFIG.get("use_jieba", True)
    )

    triplets: List[Dict[str, Any]]
    triplets, han_note = stage_hanlp_triplets(
        text, HYBRID_NLP_CONFIG.get("enable_hanlp", True)
    )
    hybrid_meta["hanlp"]["note"] = han_note
    hybrid_meta["hanlp"]["triplets"] = triplets

    try:
        rule["input_spec"] = engine.scan_input_spec(text)
    except Exception as e:
        rule["input_spec"] = []
        hybrid_meta["error"] = str(e)

    rule["constraints"] = engine.extract_constraints(text)
    expression_constraints = engine.extract_expression_constraints(text)
    if expression_constraints:
        rule["expressionConstraints"] = expression_constraints
        engine.apply_expression_range_inference(rule)

    try:
        merge_hanlp_triplets_into_input_spec(rule, triplets)
    except Exception as e:
        hybrid_meta.setdefault("merge_error", str(e))

    hybrid_meta["m3e"] = stage_m3e_result(
        text,
        HYBRID_NLP_CONFIG.get("enable_m3e", True),
        HYBRID_NLP_CONFIG.get("m3e_templates"),
        float(HYBRID_NLP_CONFIG.get("m3e_similarity_threshold", 0.82)),
    )

    try:
        append_m3e_constraint_lines(rule, hybrid_meta["m3e"])
    except Exception as e:
        hybrid_meta.setdefault("m3e_append_error", str(e))

    rule["hybrid_meta"] = hybrid_meta

    cleaned_text, tokens = engine.preprocess_text(text)
    build_parsing_steps(rule, engine, expression_constraints, cleaned_text, tokens)

    return rule
