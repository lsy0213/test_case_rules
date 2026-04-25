from __future__ import annotations

import hashlib
import os
import re
from typing import Any, Dict, List, Optional, Set, Tuple

from core.parsing.constraint_extractor import (
    ConstraintExtractor,
    RE_RANGE,
    RE_STRING_LENGTH_POWER,
    parse_numeric_bound,
)
from core.parsing.preprocessor import (
    extract_input_clauses,
    extract_input_format_description,
    is_noise_clause,
)
from core.parsing.syntax_extractor import (
    extract_array_relation_with_syntax,
    extract_simple_scalar_via_dependency,
    extract_string_scalar_with_syntax,
)


class AttributeExtractor:
    RE_VAR_BACKTICK = re.compile(r"[`\$]([a-zA-Z_]\w*)[`\$]")
    RE_VAR_PLAIN = re.compile(r"\b([a-zA-Z_]\w*)\b")
    RE_LENGTH = re.compile(
        r"(?:长度为|大小为|共|含有|包含)\s*[`\$]?([a-zA-Z_]\w*|\d+)[`\$]?"
        r"|([a-zA-Z_]\w*|\d+)\s*个(?:元素|整数|浮点数|字符串|字符)?",
        re.I,
    )
    RE_DIM = re.compile(r"([a-zA-Z_]\w*|\d+)\s*(?:行|x|×)\s*([a-zA-Z_]\w*|\d+)\s*(?:列)?", re.I)
    RE_RANGE_LOCAL = RE_RANGE
    RE_SHARED_RANGE = re.compile(
        r"(?P<lo>[+-]?(?:\d+(?:\.\d+)?(?:[eE][+-]?\d+)?|\d+\s*(?:\^|\*\*)\s*\d+))\s*"
        r"(?P<lop>≤|>=|<=|<|>|\\le|\\lt|小于等于|小于)\s*"
        r"(?P<vars>[a-zA-Z_]\w*(?:\s*[,，、]\s*[a-zA-Z_]\w*)+)\s*"
        r"(?P<rop>≤|>=|<=|<|>|\\le|\\lt|小于等于|小于)\s*"
        r"(?P<hi>[+-]?(?:\d+(?:\.\d+)?(?:[eE][+-]?\d+)?|\d+\s*(?:\^|\*\*)\s*\d+))",
        re.I,
    )
    RE_SINGLE_RANGE_WITH_OP = re.compile(
        r"(?P<lo>[+-]?(?:\d+(?:\.\d+)?(?:[eE][+-]?\d+)?|\d+\s*(?:\^|\*\*)\s*\d+))\s*"
        r"(?P<lop>≤|>=|<=|<|>|\\le|\\lt|小于等于|小于)\s*"
        r"(?P<var>[a-zA-Z_]\w*)\s*"
        r"(?P<rop>≤|>=|<=|<|>|\\le|\\lt|小于等于|小于)\s*"
        r"(?P<hi>[+-]?(?:\d+(?:\.\d+)?(?:[eE][+-]?\d+)?|\d+\s*(?:\^|\*\*)\s*\d+))",
        re.I,
    )
    RE_VAR_INLINE_RANGE = re.compile(
        r"(?P<var>[a-zA-Z_]\w*)\s*\(\s*(?P<lo>[+-]?(?:\d+(?:\.\d+)?(?:[eE][+-]?\d+)?|\d+\s*(?:\^|\*\*)\s*\d+))\s*"
        r"(?P<lop>≤|>=|<=|<|>|\\le|\\lt|小于等于|小于)\s*(?P<mid>[a-zA-Z_]\w*)\s*"
        r"(?P<rop>≤|>=|<=|<|>|\\le|\\lt|小于等于|小于)\s*"
        r"(?P<hi>[+-]?(?:\d+(?:\.\d+)?(?:[eE][+-]?\d+)?|\d+\s*(?:\^|\*\*)\s*\d+))\s*\)",
        re.I,
    )
    # 如：正整数 N（≤10^5）、N（≤ $10^5$）规范化后的上界
    RE_VAR_PAREN_UPPER_BOUND = re.compile(
        r"(?P<var>[a-zA-Z_]\w*)\s*[（(]\s*(?:≤|<=|\\le)\s*(?P<hi>[+-]?(?:\d+(?:\.\d+)?(?:[eE][+-]?\d+)?|\d+\s*(?:\^|\*\*)\s*\d+))\s*[）)]",
        re.I,
    )

    RESERVED_WORDS = {"input", "output", "int", "integer", "float", "double", "string", "list", "array", "line", "row", "col", "x"}
    # LaTeX 不等号在分词后易被当成变量名（如 \\le → le）
    LATEX_TOKEN_FALSE_POSITIVE = frozenset({"le", "ge", "leq", "geq", "lt", "gt", "neq"})
    # 题面公式里常见的下标/循环变量，勿作为 stdin 变量从全局回填
    FORMULA_INDEX_HINT_SKIP = frozenset({"i", "j"})
    PLURAL_ARRAY_HINTS = ("多个", "若干", "一组", "若干个", "多个数", "一行多个")

    # 「IDENT 个 TYPE [IDENT]」形式的数组强信号：IDENT 必须是 ASCII 变量名，
    # 以避免 `一个整数`/`两个整数` 这类中文量词（singular/small）被误判为数组。
    RE_COUNT_OF_TYPE_ARRAY = re.compile(
        r"[`$]?(?P<len>[a-zA-Z_]\w*)[`$]?\s*个\s*"
        r"(?:整数|浮点数|小数|数字|数|字符串|字符|元素)"
        r"(?:\s*[`$]?(?P<arr>[a-zA-Z_]\w*)[`$]?)?",
        re.I,
    )
    # 「每行 IDENT 个 TYPE」—— 往往作为矩阵/二维结构的每行元素计数
    RE_PER_ROW_COUNT_OF_TYPE = re.compile(
        r"每行\s*[`$]?[a-zA-Z_]\w*[`$]?\s*个\s*(?:整数|浮点数|小数|数字|数|字符串|字符|元素)",
        re.I,
    )

    @classmethod
    def _has_array_count_phrase(cls, text: str) -> bool:
        """
        严格判定「IDENT 个 TYPE [IDENT]」：IDENT 是 ASCII 变量名，
        避开 `一个/两个/三个整数` 等中文小数量词被误判。
        """
        if not text:
            return False
        return bool(cls.RE_COUNT_OF_TYPE_ARRAY.search(text))

    def extract_types(self, text: str) -> Dict[str, str]:
        res = {"base_type": "int", "container": "scalar"}
        low = text.lower()
        if any(w in text for w in ["浮点", "小数"]) or any(w in low for w in ["float", "double"]):
            res["base_type"] = "float"
        elif any(w in text for w in ["字符", "字符串"]) or "string" in low or "char" in low:
            res["base_type"] = "string"

        # 矩阵/二维优先；注意：每行 k 个整数 通常搭配 "n 行" 或 "矩阵" 使用
        if (
            any(w in text for w in ["矩阵", "二维", "网格"])
            or bool(self.RE_DIM.search(text))
            or (bool(self.RE_PER_ROW_COUNT_OF_TYPE.search(text)) and re.search(r"[a-zA-Z_]\w*\s*行", text))
        ):
            res["container"] = "array2d"
            return res

        if any(w in text for w in ["数组", "列表", "序列", "数列"]):
            res["container"] = "array"
            return res

        if any(w in text for w in self.PLURAL_ARRAY_HINTS) and any(
            t in text for t in ("整数", "浮点", "小数", "字符串", "字符")
        ):
            # 例如：一行多个整数 / 若干个浮点数
            res["container"] = "array"
            return res

        # 「IDENT 个 TYPE [IDENT]」本身即为数组强信号，不再依赖「接下来/第二行」等上下文。
        # 在这一分支里，IDENT 被正则限定为 ASCII 变量名，`一个整数`/`两个整数`（中文量词）无法命中。
        if self._has_array_count_phrase(text):
            res["container"] = "array"
            return res

        return res

    def extract_variables(self, text: str) -> List[str]:
        candidates: List[str] = []
        for m in self.RE_VAR_BACKTICK.finditer(text):
            if m.group(1):
                candidates.append(m.group(1))
        for m in self.RE_VAR_PLAIN.finditer(text):
            name = m.group(1)
            if name and name.lower() not in self.RESERVED_WORDS:
                candidates.append(name)
        uniq: List[str] = []
        seen = set()
        for name in candidates:
            if name.lower() in self.LATEX_TOKEN_FALSE_POSITIVE:
                continue
            if name not in seen:
                seen.add(name)
                uniq.append(name)
        return uniq

    def extract_length(self, text: str) -> Optional[str]:
        m = self.RE_LENGTH.search(text)
        if m:
            return (m.group(1) or m.group(2)) if m else None
        # 「`n` 个整数」「n 个整数」等（反引号可能隔开标识符与「个」）
        m2 = re.search(r"`?([a-zA-Z_]\w*)`?\s*个(?:整数|浮点数|小数|字符串|字符)", text, re.I)
        if m2:
            return m2.group(1)
        m3 = re.search(r"`?([a-zA-Z_]\w*)`?\s*个\s*数", text, re.I)
        if m3:
            return m3.group(1)
        m4 = re.search(r"`?([a-zA-Z_]\w*)`?\s*个\s*数字", text, re.I)
        return m4.group(1) if m4 else None

    def extract_dim(self, text: str) -> Optional[Tuple[str, str]]:
        m = self.RE_DIM.search(text)
        return (m.group(1), m.group(2)) if m else None

    def extract_ranges(self, text: str) -> Dict[str, List[int]]:
        out: Dict[str, List[int]] = {}

        def _is_strict_less(op: str) -> bool:
            op_norm = (op or "").strip().lower()
            return op_norm in {"<", "\\lt", "小于"}

        for m in self.RE_RANGE_LOCAL.finditer(text):
            lo = parse_numeric_bound(m.group("lo"))
            hi = parse_numeric_bound(m.group("hi"))
            if lo is None or hi is None:
                continue
            try:
                out[m.group("var")] = [int(lo), int(hi)]
            except (ValueError, IndexError):
                continue

        # 兼容严格不等式边界：0 < n <= 1000
        for m in self.RE_SINGLE_RANGE_WITH_OP.finditer(text):
            lo = parse_numeric_bound(m.group("lo"))
            hi = parse_numeric_bound(m.group("hi"))
            if lo is None or hi is None:
                continue
            lo_i, hi_i = int(lo), int(hi)
            if _is_strict_less(m.group("lop")):
                lo_i += 1
            if _is_strict_less(m.group("rop")):
                hi_i -= 1
            if lo_i > hi_i:
                continue
            out[m.group("var")] = [lo_i, hi_i]

        # 兼容：1 < n1,n2 < 10000 / 0 <= x,y,z <= 1e9
        for m in self.RE_SHARED_RANGE.finditer(text):
            lo = parse_numeric_bound(m.group("lo"))
            hi = parse_numeric_bound(m.group("hi"))
            if lo is None or hi is None:
                continue
            lo_i, hi_i = int(lo), int(hi)
            if _is_strict_less(m.group("lop")):
                lo_i += 1
            if _is_strict_less(m.group("rop")):
                hi_i -= 1
            if lo_i > hi_i:
                continue
            var_names = [v.strip() for v in re.split(r"[,，、]", m.group("vars")) if v.strip()]
            for name in var_names:
                out[name] = [lo_i, hi_i]

        # 兼容内联写法：n(0<n<=1000)
        for m in self.RE_VAR_INLINE_RANGE.finditer(text):
            var = m.group("var")
            mid = m.group("mid")
            if var != mid:
                continue
            lo = parse_numeric_bound(m.group("lo"))
            hi = parse_numeric_bound(m.group("hi"))
            if lo is None or hi is None:
                continue
            lo_i, hi_i = int(lo), int(hi)
            if _is_strict_less(m.group("lop")):
                lo_i += 1
            if _is_strict_less(m.group("rop")):
                hi_i -= 1
            if lo_i > hi_i:
                continue
            out[var] = [lo_i, hi_i]

        # N（≤10^5）/ N（≤ 10 ^ 5）等上界括号写法（配合 normalize_math_symbols 去掉 $）
        for m in self.RE_VAR_PAREN_UPPER_BOUND.finditer(text):
            hi = parse_numeric_bound(m.group("hi"))
            if hi is None:
                continue
            var = m.group("var")
            prefix = text[max(0, m.start() - 20) : m.start()]
            lo_i = 1 if "正整数" in prefix else 0
            try:
                hi_i = int(hi)
            except (ValueError, TypeError):
                continue
            if lo_i > hi_i:
                continue
            out[var] = [lo_i, hi_i]
        return out


class SemanticAssembler:
    KEYWORDS = (
        "首先",
        "输入",
        "给定",
        "第一行",
        "第二行",
        "接下来",
        "随后",
        "最后一行",
        "每行",
        "包含",
        "整数",
        "浮点",
        "字符串",
        "数组",
        "矩阵",
        "列表",
        "行",
        "单词",
        "结束",
    )

    def __init__(self, extractor: Optional[AttributeExtractor] = None):
        self.extractor = extractor or AttributeExtractor()

    def extract_string_length_range(self, text: str) -> Optional[List[int]]:
        m = RE_STRING_LENGTH_POWER.search(text)
        if not m:
            return None
        try:
            base, exp = int(m.group(1)), int(m.group(2))
            cap = base ** exp
            if "小于" in text and "小于等于" not in text:
                return [1, max(1, cap - 1)]
            return [1, cap]
        except (ValueError, ZeroDivisionError):
            return None

    def assemble_clause(
        self,
        clause: str,
        default_line: int,
        context_vars: Set[str],
        fallback_var_names: Optional[List[str]] = None,
    ) -> Optional[Any]:
        s = (clause or "").strip()
        if is_noise_clause(s):
            return None
        if not any(kw in s for kw in self.KEYWORDS):
            return None

        types_info = self.extractor.extract_types(s)
        var_names = self.extractor.extract_variables(s)
        syntax_hit = extract_array_relation_with_syntax(s)
        str_scalar_hit = extract_string_scalar_with_syntax(s)
        # 过滤“由字符 a 和 b 组成的字符串 s”中的字面量字符，避免把 a/b 误识别为输入变量。
        if "字符" in s and "组成" in s and "字符串" in s:
            string_var_match = re.search(r"字符串\s*[`$]?([a-zA-Z_]\w*)[`$]?", s)
            explicit_string_var = string_var_match.group(1) if string_var_match else None
            cleaned_var_names: List[str] = []
            for name in var_names:
                if explicit_string_var and name == explicit_string_var:
                    cleaned_var_names.append(name)
                    continue
                if len(name) == 1:
                    # 单字符 token 在此语义下更可能是字符字面量（如 'a'/'b'）而非输入变量。
                    continue
                cleaned_var_names.append(name)
            var_names = cleaned_var_names
        range_map = self.extractor.extract_ranges(s)
        length_val = self.extractor.extract_length(s)
        dim_val = self.extractor.extract_dim(s)
        variables_created: List[Dict[str, Any]] = []

        # 句法增强优先：识别「N 个数字 arr」并映射为数组结构；失败则回退旧规则。
        if syntax_hit:
            length_name = syntax_hit.get("length")
            array_name = syntax_hit.get("array_name")
            base_type = syntax_hit.get("base_type") or "int"
            if (
                length_name
                and array_name
                and re.match(r"^[a-zA-Z_]\w*$", length_name)
                and re.match(r"^[a-zA-Z_]\w*$", array_name)
            ):
                if length_name not in context_vars:
                    variables_created.append(
                        {
                            "name": length_name,
                            "type": "int",
                            "range": range_map.get(length_name, [1, 100]),
                            "description": "数组长度",
                        }
                    )
                arr_obj = {
                    "name": array_name,
                    "type": f"list[{base_type}]",
                    "length": length_name,
                    "depends_on": length_name,
                    "element_range": range_map.get(array_name),
                    "description": f"{length_name}长度的数组",
                }
                # 「接下来/下一行」场景拆分为两行，其他保持同一行。
                if any(k in s for k in ("接下来", "随后", "然后", "下一行", "第二行")) and variables_created:
                    return [
                        {"line": default_line, "variables": variables_created},
                        {"line": default_line + 1, "variables": [arr_obj]},
                    ]
                variables_created.append(arr_obj)
                return {"line": default_line, "variables": variables_created}

        # 句法增强：单行「一个单词/字符串 + 长度约束」
        if str_scalar_hit and str_scalar_hit.get("name"):
            nm = str_scalar_hit["name"]
            if nm not in context_vars and re.match(r"^[a-zA-Z_]\w*$", nm):
                rng = str_scalar_hit.get("range") or [1, 1000000]
                return {
                    "line": default_line,
                    "variables": [
                        {
                            "name": nm,
                            "type": "string",
                            "range": rng,
                            "description": "单一变量",
                        }
                    ],
                }

        if types_info["container"] == "array2d":
            rows, cols = dim_val if dim_val else ("n", "m")
            matrix_name = "matrix"
            m_named = re.search(r"(?:矩阵|网格)\s*[`]?([a-zA-Z_]\w*)[`]?", s, re.I)
            if m_named:
                matrix_name = m_named.group(1)
            else:
                for cand in var_names:
                    if cand not in {rows, cols, "x"}:
                        matrix_name = cand
                        break
            dim_vars: List[Dict[str, Any]] = []
            for d in (rows, cols):
                if isinstance(d, str) and re.match(r"^[a-zA-Z_]\w*$", d) and d not in context_vars:
                    dim_vars.append(
                        {
                            "name": d,
                            "type": "int",
                            "range": [1, 100000],
                            "description": "矩阵维度",
                            "_dimension": True,
                        }
                    )
            matrix_var: Dict[str, Any] = {
                "name": matrix_name,
                "type": f"list[list[{types_info['base_type']}]]",
                "length": rows,
                "sub_length": cols,
                "element_range": None,
                "depends_on": rows,
                "description": f"{rows} 行 {cols} 列矩阵",
            }
            if dim_vars:
                return [
                    {"line": default_line, "variables": dim_vars},
                    {"line": default_line + 1, "variables": [matrix_var]},
                ]
            variables_created.append(matrix_var)
        elif types_info["container"] == "array":
            array_name = "arr"
            candidates = [v for v in var_names if v != length_val]
            if candidates:
                array_name = candidates[-1]
            length_var_obj: Optional[Dict[str, Any]] = None
            if length_val and re.match(r"^[a-zA-Z_]\w*$", str(length_val)) and length_val not in context_vars:
                length_var_obj = {"name": str(length_val), "type": "int", "range": range_map.get(str(length_val), [1, 100]), "description": "数组长度"}
                variables_created.append(length_var_obj)
            arr_obj: Dict[str, Any] = {"name": array_name, "type": f"list[{types_info['base_type']}]", "length": length_val, "element_range": range_map.get(array_name), "depends_on": length_val if isinstance(length_val, str) else None, "description": f"{length_val or '未知'}长度的数组"}
            if isinstance(length_val, str) and length_val.isdigit():
                arr_obj["length"] = int(length_val)
                arr_obj["depends_on"] = None
            m_br = re.search(r"元素[^。,；;，]*?范围在\s*\[\s*([+-]?\d+)\s*,\s*([+-]?\d+)\s*\]", s)
            if not m_br:
                m_br = re.search(r"范围在\s*\[\s*([+-]?\d+)\s*,\s*([+-]?\d+)\s*\]", s)
            if m_br:
                try:
                    lo_e, hi_e = int(m_br.group(1)), int(m_br.group(2))
                    if arr_obj.get("element_range") is None:
                        arr_obj["element_range"] = [lo_e, hi_e]
                except ValueError:
                    pass
            split_keys = ("接下来", "随后", "然后", "下一行", "第二行")
            if length_var_obj and any(k in s for k in split_keys):
                return [
                    {"line": default_line, "variables": [length_var_obj]},
                    {"line": default_line + 1, "variables": [arr_obj]},
                ]
            if (
                not length_var_obj
                and isinstance(length_val, str)
                and length_val in context_vars
                and any(k in s for k in split_keys)
            ):
                return [{"line": default_line, "variables": [arr_obj]}]
            variables_created.append(arr_obj)
        else:
            candidates = var_names
            if not candidates and fallback_var_names:
                candidates = [
                    name
                    for name in fallback_var_names
                    if name not in context_vars and name not in self.extractor.FORMULA_INDEX_HINT_SKIP
                ]
            # 单数输入描述（例如“一个整数”）最多回填 1 个变量名，避免把题面公式变量一并带入。
            is_singular_input = bool(re.search(r"(一个|1个)\s*(整数|浮点|小数|字符串|字符)", s))
            if is_singular_input and candidates:
                candidates = [candidates[0]]
            if not candidates and any(k in s for k in ("整数", "浮点", "字符串")):
                candidates = [f"input_{default_line}"]
            for name in candidates:
                if name in context_vars:
                    continue
                var_obj: Dict[str, Any] = {"name": name, "type": types_info["base_type"], "description": "单一变量"}
                if name in range_map:
                    var_obj["range"] = range_map[name]
                elif types_info["base_type"] == "string":
                    rng = self.extract_string_length_range(s)
                    if rng:
                        var_obj["range"] = rng
                variables_created.append(var_obj)

        if not variables_created:
            return None
        # 同一句抽取出的变量默认属于同一输入行；是否跨行由分句器负责。
        return {"line": default_line, "variables": variables_created}

    def assemble_syntax_only_clause(
        self,
        clause: str,
        default_line: int,
        context_vars: Set[str],
    ) -> Optional[Any]:
        """
        并行「句法/依存」通道：正则数组句式 + 字符串标量 + spaCy 依存标量（类型词后取变量名），
        不含矩阵与启发式数组/全局回填。与 scan_input_spec（全量启发式）合并见 hybrid_merge。
        """
        s = (clause or "").strip()
        if is_noise_clause(s):
            return None
        if not any(kw in s for kw in self.KEYWORDS):
            return None

        syntax_hit = extract_array_relation_with_syntax(s)
        str_scalar_hit = extract_string_scalar_with_syntax(s)
        range_map = self.extractor.extract_ranges(s)
        variables_created: List[Dict[str, Any]] = []

        if syntax_hit:
            length_name = syntax_hit.get("length")
            array_name = syntax_hit.get("array_name")
            base_type = syntax_hit.get("base_type") or "int"
            if (
                length_name
                and array_name
                and re.match(r"^[a-zA-Z_]\w*$", length_name)
                and re.match(r"^[a-zA-Z_]\w*$", array_name)
            ):
                if length_name not in context_vars:
                    variables_created.append(
                        {
                            "name": length_name,
                            "type": "int",
                            "range": range_map.get(length_name, [1, 100]),
                            "description": "数组长度",
                        }
                    )
                arr_obj = {
                    "name": array_name,
                    "type": f"list[{base_type}]",
                    "length": length_name,
                    "depends_on": length_name,
                    "element_range": range_map.get(array_name),
                    "description": f"{length_name}长度的数组",
                }
                if any(k in s for k in ("接下来", "随后", "然后", "下一行", "第二行")) and variables_created:
                    return [
                        {"line": default_line, "variables": variables_created},
                        {"line": default_line + 1, "variables": [arr_obj]},
                    ]
                variables_created.append(arr_obj)
                return {"line": default_line, "variables": variables_created}

        if str_scalar_hit and str_scalar_hit.get("name"):
            nm = str_scalar_hit["name"]
            if nm not in context_vars and re.match(r"^[a-zA-Z_]\w*$", nm):
                rng = str_scalar_hit.get("range") or [1, 1000000]
                return {
                    "line": default_line,
                    "variables": [
                        {
                            "name": nm,
                            "type": "string",
                            "range": rng,
                            "description": "单一变量",
                        }
                    ],
                }

        dep_hit = extract_simple_scalar_via_dependency(s)
        if dep_hit and dep_hit.get("name"):
            nm = dep_hit["name"]
            if nm not in context_vars and re.match(r"^[a-zA-Z_]\w*$", nm):
                bt = dep_hit.get("base_type") or "int"
                py_t = "string" if bt == "string" else ("float" if bt == "float" else "int")
                var_obj: Dict[str, Any] = {
                    "name": nm,
                    "type": py_t,
                    "description": "单一变量(依存)",
                }
                if nm in range_map:
                    var_obj["range"] = range_map[nm]
                return {"line": default_line, "variables": [var_obj]}

        return None


class SlotFillingEngine:
    def __init__(self, save_dir: str = "rules"):
        self.save_dir = save_dir
        os.makedirs(save_dir, exist_ok=True)
        self.extractor = AttributeExtractor()
        self.assembler = SemanticAssembler(self.extractor)
        self.constraint_extractor = ConstraintExtractor()

    def _extract_input_action_var_hints(self, text: str) -> List[str]:
        """优先从带输入动作词的句子提取变量，降低把公式符号误当输入变量的概率。"""
        hints: List[str] = []
        for seg in re.split(r"[。；;!\n\r]+", text or ""):
            s = seg.strip()
            if not s:
                continue
            if "样例" in s or "示例" in s:
                continue
            # 只在“输入动作 + 类型提示”同时出现时采纳，避免采到“输入: asdfghjkl”这类样例值。
            if any(k in s for k in ("输入", "给定", "读入")) and any(t in s for t in ("整数", "浮点", "小数", "字符串", "字符", "数组", "矩阵")):
                hints.extend(self.extractor.extract_variables(s))
        uniq: List[str] = []
        seen = set()
        for name in hints:
            if name not in seen:
                seen.add(name)
                uniq.append(name)
        return uniq

    def _is_likely_literal_token(self, name: str) -> bool:
        # 样例值常见特征：纯小写且很长（如 asdfghjkl），不太像变量名。
        return bool(re.fullmatch(r"[a-z]{8,}", name or ""))

    def _extract_statement_var_hints(self, text: str) -> List[str]:
        """仅从「输入格式」小节提取变量提示，避免题面公式（如 i<j、a[i]）污染 stdin 变量。"""
        src = extract_input_format_description(text or "")
        if not src or not src.strip():
            return []
        candidates = self.extractor.extract_variables(src)
        uniq: List[str] = []
        seen = set()
        for name in candidates:
            if self._is_likely_literal_token(name):
                continue
            if name in self.extractor.FORMULA_INDEX_HINT_SKIP:
                continue
            if name not in seen:
                seen.add(name)
                uniq.append(name)
        return uniq

    def _extract_count_array_hints(self, text: str) -> List[Tuple[str, str, bool]]:
        """
        从原始题面提取「n 个数字 y」类提示，避免分句/编码噪声导致数组误判为标量。
        返回: [(length_var, array_var, split_line_hint), ...]
        """
        hints: List[Tuple[str, str, bool]] = []
        src = text or ""
        # 兼容题面里常见的 `$$n$$` / $$n$$ 包裹变量写法
        src = re.sub(r"`\s*\$\$\s*([a-zA-Z_]\w*)\s*\$\$\s*`", r"`\1`", src)
        src = re.sub(r"\$\$\s*([a-zA-Z_]\w*)\s*\$\$", r"`\1`", src)
        pattern = re.compile(
            r"[`$]{1,2}(?P<len>[a-zA-Z_]\w*)[`$]{1,2}\s*个(?:数字|整数|数|元素)\s*[`$]{1,2}(?P<arr>[a-zA-Z_]\w*)[`$]{1,2}",
            re.I,
        )
        for m in pattern.finditer(src):
            length_var = m.group("len")
            array_var = m.group("arr")
            if not length_var or not array_var or length_var == array_var:
                continue
            ctx = src[max(0, m.start() - 20) : min(len(src), m.end() + 20)]
            split_hint = any(k in ctx for k in ("接下来", "随后", "然后", "下一行", "第二行"))
            hints.append((length_var, array_var, split_hint))
        return hints

    def scan_input_spec(self, text: str) -> List[Dict[str, Any]]:
        line_no = 1
        parsed_variables = set()
        input_spec: List[Dict[str, Any]] = []
        global_range_map = self.extractor.extract_ranges(text or "")
        # 回填变量名时，优先使用“输入/给定/读入”语义句中的变量，避免把公式符号误识别为输入变量。
        input_action_hints = self._extract_input_action_var_hints(text)
        global_var_hints = input_action_hints or self._extract_statement_var_hints(text)
        count_array_hints = self._extract_count_array_hints(text)
        for clause in extract_input_clauses(text):
            parsed = self.assembler.assemble_clause(
                clause=clause,
                default_line=line_no,
                context_vars=parsed_variables,
                fallback_var_names=global_var_hints,
            )
            if not parsed:
                continue
            if isinstance(parsed, list):
                new_specs = []
                for spec in parsed:
                    has_new_var = False
                    for var in spec.get("variables", []):
                        var_name = var.get("name")
                        if var_name and var_name not in parsed_variables:
                            parsed_variables.add(var_name)
                            has_new_var = True
                    if has_new_var:
                        new_specs.append(spec)
                if new_specs:
                    for spec in new_specs:
                        for var in spec.get("variables", []):
                            name = var.get("name")
                            if (
                                name
                                and (
                                    "range" not in var
                                    or (var.get("type") in {"int", "float"} and var.get("range") == [1, 100])
                                )
                                and var.get("type") in {"int", "float"}
                                and name in global_range_map
                            ):
                                var["range"] = global_range_map[name]
                    input_spec.extend(new_specs)
                    line_no += len(new_specs)
            else:
                variables = parsed.get("variables", [])
                new_vars = [v for v in variables if v.get("name") not in parsed_variables]
                if new_vars:
                    for var in new_vars:
                        name = var.get("name")
                        if (
                            name
                            and (
                                "range" not in var
                                or (var.get("type") in {"int", "float"} and var.get("range") == [1, 100])
                            )
                            and var.get("type") in {"int", "float"}
                            and name in global_range_map
                        ):
                            var["range"] = global_range_map[name]
                    for var in new_vars:
                        parsed_variables.add(var.get("name"))
                    parsed["variables"] = new_vars
                    input_spec.append(parsed)
                    line_no += 1

        if count_array_hints and input_spec:
            name_to_var: Dict[str, Dict[str, Any]] = {}
            name_to_line: Dict[str, int] = {}
            for idx, spec in enumerate(input_spec):
                for var in spec.get("variables", []):
                    n = var.get("name")
                    if n and n not in name_to_var:
                        name_to_var[n] = var
                        name_to_line[n] = idx
            for length_var, array_var, split_hint in count_array_hints:
                arr_obj = name_to_var.get(array_var)
                if not arr_obj:
                    continue
                # 仅修正被误判为标量的变量；已有数组/矩阵不改。
                if arr_obj.get("type") != "int":
                    continue
                arr_obj["type"] = "list[int]"
                arr_obj["length"] = length_var
                arr_obj["depends_on"] = length_var
                arr_obj["element_range"] = arr_obj.pop("range", None)
                arr_obj["description"] = f"{length_var}长度的数组"

                if split_hint:
                    li = name_to_line.get(length_var)
                    ai = name_to_line.get(array_var)
                    if li is not None and ai is not None and li == ai:
                        src_vars = input_spec[li].get("variables", [])
                        len_vars = [v for v in src_vars if v.get("name") == length_var]
                        arr_vars = [v for v in src_vars if v.get("name") == array_var]
                        if len_vars and arr_vars:
                            input_spec[li]["variables"] = len_vars
                            input_spec.insert(li + 1, {"line": input_spec[li].get("line", li + 1) + 1, "variables": arr_vars})
        return input_spec

    def scan_input_spec_syntax_branch(self, text: str) -> List[Dict[str, Any]]:
        """
        并行分支：assemble_syntax_only_clause（依存标量 + 正则数组/字符串），
        不含矩阵与启发式全局回填。与 scan_input_spec 合并见 pipeline + hybrid_merge。
        """
        line_no = 1
        parsed_variables: Set[str] = set()
        input_spec: List[Dict[str, Any]] = []
        global_range_map = self.extractor.extract_ranges(text or "")
        try:
            from config.settings import HYBRID_NLP_CONFIG

            max_clause = int(HYBRID_NLP_CONFIG.get("max_syntax_clauses", 64))
        except Exception:
            max_clause = 64
        clauses = extract_input_clauses(text)
        if len(clauses) > max_clause:
            clauses = clauses[:max_clause]
        for clause in clauses:
            parsed = self.assembler.assemble_syntax_only_clause(
                clause=clause,
                default_line=line_no,
                context_vars=parsed_variables,
            )
            if not parsed:
                continue
            if isinstance(parsed, list):
                new_specs = []
                for spec in parsed:
                    has_new_var = False
                    for var in spec.get("variables", []):
                        var_name = var.get("name")
                        if var_name and var_name not in parsed_variables:
                            parsed_variables.add(var_name)
                            has_new_var = True
                    if has_new_var:
                        new_specs.append(spec)
                if new_specs:
                    for spec in new_specs:
                        for var in spec.get("variables", []):
                            name = var.get("name")
                            if (
                                name
                                and (
                                    "range" not in var
                                    or (var.get("type") in {"int", "float"} and var.get("range") == [1, 100])
                                )
                                and var.get("type") in {"int", "float"}
                                and name in global_range_map
                            ):
                                var["range"] = global_range_map[name]
                    input_spec.extend(new_specs)
                    line_no += len(new_specs)
            else:
                variables = parsed.get("variables", [])
                new_vars = [v for v in variables if v.get("name") not in parsed_variables]
                if new_vars:
                    for var in new_vars:
                        name = var.get("name")
                        if (
                            name
                            and (
                                "range" not in var
                                or (var.get("type") in {"int", "float"} and var.get("range") == [1, 100])
                            )
                            and var.get("type") in {"int", "float"}
                            and name in global_range_map
                        ):
                            var["range"] = global_range_map[name]
                    for var in new_vars:
                        parsed_variables.add(var.get("name"))
                    parsed["variables"] = new_vars
                    input_spec.append(parsed)
                    line_no += 1
        return input_spec

    def extract_constraints(self, text: str) -> List[str]:
        return self.constraint_extractor.extract_constraints(text)

    def apply_expression_range_inference(self, rule: Dict[str, Any]) -> None:
        self.constraint_extractor.apply_expression_range_inference(rule)

    def extract_expression_constraints(self, text: str) -> List[Dict[str, str]]:
        return self.constraint_extractor.extract_expression_constraints(text)

    def make_problem_id(self, text: str) -> str:
        return "prob_" + hashlib.md5(text.encode("utf-8")).hexdigest()[:12]
