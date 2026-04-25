"""
启发式槽位填充 + 句法分支结果合并：变量级择优，再写回 input_spec 结构。
合并后由 pipeline 统一计算 confidence 并触发 LLM 路由。
"""
from __future__ import annotations

import copy
from typing import Any, Dict, List, Set, Tuple


def _type_rank(t: str) -> int:
    s = str(t or "")
    if "list[list[" in s:
        return 3
    if "list[" in s:
        return 2
    return 1


def _merge_variable_dict(syntax_var: Dict[str, Any], heuristic_var: Dict[str, Any]) -> Dict[str, Any]:
    """以启发式为骨架，用语义更强的句法结果升级类型与缺失字段。"""
    syn = syntax_var
    heu = heuristic_var
    out = dict(heu)
    name = heu.get("name") or syn.get("name")
    if name:
        out["name"] = name

    r_syn = _type_rank(syn.get("type", ""))
    r_heu = _type_rank(heu.get("type", ""))

    if r_syn > r_heu:
        out = {k: v for k, v in syn.items() if v is not None}
        out["name"] = name
        if not out.get("description") and heu.get("description"):
            out["description"] = heu["description"]
        return out

    if r_syn == r_heu:
        for k in ("range", "element_range", "length", "depends_on", "sub_length"):
            if syn.get(k) is None:
                continue
            if heu.get(k) is None:
                out[k] = syn[k]
            elif k == "range" and heu.get("type") in ("int", "integer", "float") and heu.get("range") == [1, 100]:
                out[k] = syn[k]
        return out

    for k in ("range", "element_range"):
        if heu.get(k) is None and syn.get(k) is not None:
            out[k] = syn[k]
    return out


def _flatten_specs_to_var_map(specs: List[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    m: Dict[str, Dict[str, Any]] = {}
    for spec in specs or []:
        for v in spec.get("variables") or []:
            n = v.get("name")
            if n:
                m[str(n)] = v
    return m


def _collect_variable_names(specs: List[Dict[str, Any]]) -> Set[str]:
    names: Set[str] = set()
    for spec in specs or []:
        for v in spec.get("variables") or []:
            if v.get("name"):
                names.add(str(v["name"]))
    return names


def merge_input_spec_branches(
    heuristic_spec: List[Dict[str, Any]],
    syntax_spec: List[Dict[str, Any]],
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """
    以启发式 input_spec 为主结构，按变量名合并句法分支；句法独有的变量追加为新行。
    """
    meta: Dict[str, Any] = {
        "heuristic_var_count": len(_collect_variable_names(heuristic_spec)),
        "syntax_var_count": len(_collect_variable_names(syntax_spec)),
    }

    if not syntax_spec:
        meta["mode"] = "heuristic_only"
        return copy.deepcopy(heuristic_spec), meta

    if not heuristic_spec:
        meta["mode"] = "syntax_only"
        return copy.deepcopy(syntax_spec), meta

    syn_map = _flatten_specs_to_var_map(syntax_spec)
    merged = copy.deepcopy(heuristic_spec)

    for spec in merged:
        vars_ = spec.get("variables") or []
        for i, var in enumerate(vars_):
            n = var.get("name")
            if not n or str(n) not in syn_map:
                continue
            vars_[i] = _merge_variable_dict(syn_map[str(n)], var)
        spec["variables"] = vars_

    heu_names = _collect_variable_names(heuristic_spec)
    only_syntax = _collect_variable_names(syntax_spec) - heu_names
    meta["syntax_only_var_names"] = sorted(only_syntax)

    if only_syntax:
        max_line = 0
        for spec in merged:
            try:
                max_line = max(max_line, int(spec.get("line") or 0))
            except (TypeError, ValueError):
                pass
        line_cursor = max_line + 1
        for name in sorted(only_syntax):
            merged.append(
                {
                    "line": line_cursor,
                    "variables": [copy.deepcopy(syn_map[name])],
                }
            )
            line_cursor += 1

    meta["mode"] = "merged_parallel"
    meta["merged_var_count"] = len(_collect_variable_names(merged))
    return merged, meta
