"""
题目解析单入口：预处理(jieba 元数据) → 槽位填充 → 约束/表达式 → M3E → 评分与 LLM 路由。
"""
from __future__ import annotations

import time
from typing import Any, Dict, List, Tuple

from core.parsing.constraint_extractor import ConstraintExtractor
from core.parsing.hybrid_merge import merge_input_spec_branches
from core.parsing.preprocessor import preprocess_text_for_steps
from core.parsing.llm_router import execute_llm_strategy
from core.parsing.scorer import calculate_slot_confidence
from core.parsing.slot_filling import SlotFillingEngine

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


# 创建基础规则框架
def create_rule_shell(
    title: str,
    text: str,
    solution_language: str,
    engine: SlotFillingEngine,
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
            "enable_m3e": True,
            "enable_hybrid_parallel_input_spec": True,
        }


# ---------------------------------------------------------------------------
# jieba / M3E 阶段
# ---------------------------------------------------------------------------


def stage_jieba_meta(text: str, use_jieba: bool) -> Dict[str, Any]:
    if not use_jieba:
        return {}
    from core.parsing.preprocessor import jieba_preprocess_meta

    return jieba_preprocess_meta(text)


# ---------------------------------------------------------------------------
# M3E 匹配
# ---------------------------------------------------------------------------
def stage_m3e_result(
    text: str,
    enable_m3e: bool,
    templates: Any,
    threshold: float,
) -> Dict[str, Any]:
    if not enable_m3e: # 如果未启用 M3E
        return {"available": False, "skipped": True} # 返回不可用和跳过
    return ConstraintExtractor().m3e_match_constraints(
        text,
        templates=templates, # M3E 模板
        threshold=float(threshold), # M3E 相似度阈值
    )


def _m3e_text_scope(full_text: str, hybrid_cfg: Dict[str, Any]) -> str:
    """M3E 编码用文本：默认可仅为「输入格式」段，避免整篇 Markdown/样例拖慢。"""
    src = full_text or ""
    if not hybrid_cfg.get("m3e_use_input_section_only", True):
        return src
    try:
        from core.parsing.preprocessor import extract_input_format_section_text

        scoped = extract_input_format_section_text(src) or ""
        if scoped.strip():
            return scoped.strip()
    except Exception:
        pass
    return src


def _cap_m3e_chars(s: str, max_chars: int = 8000) -> str:
    if len(s) <= max_chars:
        return s
    return s[:max_chars]


# ---------------------------------------------------------------------------
# M3E 写入 rule
# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# 将 M3E 命中追加到约束列表
# ---------------------------------------------------------------------------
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


# ---------------------------------------------------------------------------
# 构建解析步骤
# ---------------------------------------------------------------------------
def build_parsing_steps(
    rule: Dict[str, Any],
    expression_constraints: List[Dict[str, Any]],
    cleaned_text: str,
    tokens: List[str],
    confidence: float,
    llm_strategy: str = "",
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
            "description": "启发式槽位填充 + 句法/正则增强分支合并（见 hybrid_meta.input_spec_merge）",
            "data": {"variables": variable_list},
        },
        {
            "step": "数据类型识别",
            "description": "关键词与槽位填充启发式",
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
            "description": "M3E 模板相似度命中（可选）",
            "data": {
                "m3e": hybrid.get("m3e"),
            },
        },
        {
            "step": "置信度评估",
            "description": "综合各步骤结果计算解析置信度",
            "data": {"confidence": confidence},
        },
    ]
    if llm_strategy:
        llm_desc = {
            "bypass_llm": "置信度高，跳过 LLM。",
            "bypass_llm_structured": "结构完整（变量/format/表达式约束齐全），跳过 LLM。",
            "llm_repaired": "中等置信度，LLM 已修复草稿。",
            "llm_generated": "低置信度，LLM 已全量生成。",
            "llm_disabled": "LLM 未启用，返回规则解析结果。",
        }.get(llm_strategy, f"LLM策略: {llm_strategy}")
        steps.append(
            {
                "step": "LLM调度",
                "description": llm_desc,
                "data": {"strategy": llm_strategy},
            }
        )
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
    """解析题目文本：jieba 元数据 → 并行（启发式正则槽位 ∥ 句法/依存+正则增强）→ 合并 → 约束/M3E → 置信度与 LLM。"""
    t_parse0 = time.perf_counter()
    timings: Dict[str, float] = {}

    NLP_CONFIG, HYBRID_NLP_CONFIG = load_nlp_settings() # 加载 NLP 配置

    engine = SlotFillingEngine(save_dir=save_dir) # 创建槽位填充引擎
    rule = create_rule_shell(title, text, solution_language, engine) # 创建基础规则框架

    hybrid_meta: Dict[str, Any] = {
        "jieba": {},
        "m3e": {},
        "parsing_channels": {
            "heuristic": "regex_slot_filling_and_clauses",
            "syntax_parallel": "spacy_dep_simple_scalar_plus_regex_array_string",
        },
    }

    t0 = time.perf_counter()
    hybrid_meta["jieba"] = stage_jieba_meta( # 执行 jieba 预处理
        text, NLP_CONFIG.get("use_jieba", True)
    )
    timings["jieba_meta_ms"] = (time.perf_counter() - t0) * 1000

    use_hybrid = bool(HYBRID_NLP_CONFIG.get("enable_hybrid_parallel_input_spec", True))
    heuristic_spec: List[Dict[str, Any]] = []
    syntax_spec: List[Dict[str, Any]] = []

    t0 = time.perf_counter()
    try:
        heuristic_spec = engine.scan_input_spec(text)
    except Exception as e:
        heuristic_spec = []
        hybrid_meta["error"] = str(e)
    timings["heuristic_spec_ms"] = (time.perf_counter() - t0) * 1000

    if use_hybrid:
        t0 = time.perf_counter()
        try:
            syntax_spec = engine.scan_input_spec_syntax_branch(text)
        except Exception as e:
            syntax_spec = []
            hybrid_meta["syntax_branch_error"] = str(e)
        timings["syntax_branch_ms"] = (time.perf_counter() - t0) * 1000
        t0 = time.perf_counter()
        try:
            rule["input_spec"], merge_info = merge_input_spec_branches(heuristic_spec, syntax_spec)
            hybrid_meta["input_spec_merge"] = {
                **merge_info,
                "heuristic_line_count": len(heuristic_spec),
                "syntax_line_count": len(syntax_spec),
            }
        except Exception as e:
            rule["input_spec"] = heuristic_spec
            hybrid_meta["input_spec_merge"] = {"mode": "merge_failed", "error": str(e)}
        timings["merge_input_spec_ms"] = (time.perf_counter() - t0) * 1000
    else:
        rule["input_spec"] = heuristic_spec
        hybrid_meta["input_spec_merge"] = {"mode": "disabled", "heuristic_line_count": len(heuristic_spec)}

    t0 = time.perf_counter()
    rule["constraints"] = engine.extract_constraints(text) # 执行约束提取
    expression_constraints = engine.extract_expression_constraints(text) # 执行表达式约束提取
    if expression_constraints: # 如果表达式约束不为空
        rule["expressionConstraints"] = expression_constraints # 记录表达式约束
        engine.apply_expression_range_inference(rule) # 执行表达式范围推理
    timings["constraints_ms"] = (time.perf_counter() - t0) * 1000

    m3e_in = _cap_m3e_chars(_m3e_text_scope(text, HYBRID_NLP_CONFIG))
    hybrid_meta["m3e_scope"] = {
        "chars": len(m3e_in),
        "input_section_only": bool(HYBRID_NLP_CONFIG.get("m3e_use_input_section_only", True)),
    }
    t0 = time.perf_counter()
    hybrid_meta["m3e"] = stage_m3e_result( # 执行 M3E 匹配（短文本）
        m3e_in,
        HYBRID_NLP_CONFIG.get("enable_m3e", True), # 是否启用 M3E
        HYBRID_NLP_CONFIG.get("m3e_templates"), # M3E 模板
        float(HYBRID_NLP_CONFIG.get("m3e_similarity_threshold", 0.82)), # M3E 相似度阈值
    )
    timings["m3e_ms"] = (time.perf_counter() - t0) * 1000

    try:
        append_m3e_constraint_lines(rule, hybrid_meta["m3e"]) # 将 M3E 命中追加到约束列表
    except Exception as e:
        hybrid_meta.setdefault("m3e_append_error", str(e)) # 记录 M3E 追加错误信息

    t0 = time.perf_counter()
    cleaned_text, tokens = preprocess_text_for_steps(
        text,
        (hybrid_meta.get("jieba") or {}).get("tokens"),
    ) # 执行文本预处理（优先复用 jieba tokens，避免重复 cut）
    timings["preprocess_steps_ms"] = (time.perf_counter() - t0) * 1000

    # 构建解析步骤 并更新 rule['parsing_steps'] 与 rule['confidence']
    confidence = calculate_slot_confidence(rule, text)
    rule["confidence"] = confidence

    t0 = time.perf_counter()
    try:
        routed_rule, llm_strategy = execute_llm_strategy(text, rule, confidence)
    except Exception as e:
        routed_rule, llm_strategy = rule, "llm_error"
        hybrid_meta["llm_router_error"] = str(e)
    timings["llm_strategy_ms"] = (time.perf_counter() - t0) * 1000
    if routed_rule is not rule:
        # 仅在重算置信度不会异常时采纳 LLM 结果，避免形状错误冲掉原本可用的草稿。
        try:
            new_conf = calculate_slot_confidence(routed_rule, text)
        except Exception as e:
            hybrid_meta.setdefault("llm_router_error", str(e))
            llm_strategy = f"{llm_strategy}_rejected_invalid_shape"
        else:
            # LLM 置信度显著低于原草稿时保留原草稿，避免被弱模型带偏。
            if new_conf + 0.1 < confidence:
                llm_strategy = f"{llm_strategy}_rejected_low_conf"
            else:
                rule = routed_rule
                confidence = new_conf
                rule["confidence"] = confidence
                expression_constraints = rule.get("expressionConstraints") or expression_constraints

    timings["total_ms"] = (time.perf_counter() - t_parse0) * 1000
    hybrid_meta["llm_strategy"] = llm_strategy
    hybrid_meta["llm_called"] = llm_strategy.startswith(
        ("llm_repaired", "llm_generated", "llm_repair_failed", "llm_generate_failed")
    )
    hybrid_meta["stage_timings_ms"] = {k: round(v, 2) for k, v in timings.items()}
    rule["hybrid_meta"] = hybrid_meta # build_parsing_steps 需读取 hybrid_meta

    build_parsing_steps(rule, expression_constraints, cleaned_text, tokens, confidence, llm_strategy) # 构建解析步骤

    return rule # 返回解析结果  
