# core/parsing/regex_engine.py
"""正则规则引擎：从题目行扫描输入规格（input_spec），并抽取约束/表达式。"""

import hashlib
import json
import os
import re
from typing import Any, Dict, List, Optional

from core.parsing.text_sections import extract_input_format_section_text

from core.parsing import regex_constraints as rx
from core.parsing.regex_constraints import (
    apply_expression_range_inference,
    extract_constraints,
    extract_expression_constraints,
)


class RegexRuleEngine:
    """
    正则主通道：解析单行输入描述、范围/约束/表达式。
    由 core.parsing.pipeline.parse_problem 按序调用。
    """

    RE_MATRIX = rx.RE_MATRIX
    RE_N_LIST = rx.RE_N_LIST
    RE_SINGLE_INTEGER = rx.RE_SINGLE_INTEGER
    RE_ONE_INTEGER_LINE = rx.RE_ONE_INTEGER_LINE
    RE_ONE_INTEGER_ALT = rx.RE_ONE_INTEGER_ALT
    RE_MULTI_LIST = rx.RE_MULTI_LIST
    RE_DEPEND = rx.RE_DEPEND
    RE_ARRAY_WITH_LENGTH = rx.RE_ARRAY_WITH_LENGTH
    RE_SINGLE_STRING = rx.RE_SINGLE_STRING
    RE_STRING_VAR_NAME = rx.RE_STRING_VAR_NAME
    RE_STRING_LENGTH_POWER = rx.RE_STRING_LENGTH_POWER
    RE_MULTI_VARS = rx.RE_MULTI_VARS
    RE_TWO_INTEGERS_REPRESENT = rx.RE_TWO_INTEGERS_REPRESENT
    RE_SINGLE_VAR = rx.RE_SINGLE_VAR
    RE_VAR_NAMES = rx.RE_VAR_NAMES
    RE_EXPRESSION_CONSTRAINT = rx.RE_EXPRESSION_CONSTRAINT
    RE_FUNC_EXPRESSION = rx.RE_FUNC_EXPRESSION
    RE_COMPOUND_EXPRESSION = rx.RE_COMPOUND_EXPRESSION
    RE_RANGE = rx.RE_RANGE
    RE_CONSTRAINT_ELEM = rx.RE_CONSTRAINT_ELEM

    def __init__(self, save_dir: str = "rules"):
        self.save_dir = save_dir
        os.makedirs(save_dir, exist_ok=True)

    # ===================================================
    # 主入口：按行扫描 input_spec（正则阶段）
    # ===================================================
    def scan_input_spec(self, text: str) -> List[Dict[str, Any]]:
        """
        从题目文本逐行解析输入变量（正则主通道），返回 input_spec 列表。
        仅扫描「输入格式」小节（与 inputFormat.description 同源），避免输出段落的「一个整数」被误识别。
        """
        scan_text = extract_input_format_section_text(text)
        lines = [ln.strip() for ln in scan_text.split("\n") if ln.strip()]
        line_no = 1
        parsed_variables = set()
        input_spec: List[Dict[str, Any]] = []

        for s in lines:
            parsed = self.parse_sentence(s, line_no, full_text=text)
            if parsed:
                if isinstance(parsed, list):
                    new_specs = []
                    for spec in parsed:
                        spec_vars = spec.get("variables", [])
                        has_new_var = False
                        for var in spec_vars:
                            var_name = var.get("name")
                            if var_name and var_name not in parsed_variables:
                                parsed_variables.add(var_name)
                                has_new_var = True
                        if has_new_var:
                            new_specs.append(spec)

                    if new_specs:
                        input_spec.extend(new_specs)
                        line_no += len(new_specs)
                else:
                    variables = parsed.get("variables", [])
                    new_vars = [v for v in variables if v.get("name") not in parsed_variables]
                    if new_vars:
                        for var in new_vars:
                            parsed_variables.add(var.get("name"))
                        parsed["variables"] = new_vars
                        input_spec.append(parsed)
                        line_no += 1

        return input_spec

    # ===================================================
    # 解析单句
    # ===================================================
    def parse_sentence(self, s: str, default_line: int = 1, full_text: Optional[str] = None) -> Optional[Any]:
        s = s.strip()
        # 扩展关键词：支持"生成"、"要求"等
        if not s or not ("输入" in s or "生成" in s or "行" in s or "整数" in s or "浮点数" in s or "字符串" in s):
            return None

        # 预过滤：一些只描述「分隔方式」的句子不应作为输入变量（如「整数之间以空格间隔。」）
        if "整数之间" in s and "空格" in s:
            return None

        # 矩阵输入: n 行 m 列
        m_mat = self.RE_MATRIX.search(s)
        if m_mat:
            n, m = m_mat.group(1), m_mat.group(2)
            return {
                "line": default_line,
                "variables": [
                    {"name": "matrix", "type": "list[list[int]]", "length": n, "sub_length": m,
                     "element_range": None, "depends_on": n, "description": f"{n} 行 {m} 列整数矩阵"}
                ]
            }

        # 长度为 n 的数组 arr（新增：支持"生成一个长度为 n 的数组 arr"）
        m_array_length = self.RE_ARRAY_WITH_LENGTH.search(s)
        if m_array_length:
            n_var = m_array_length.group(1)
            arr_var = m_array_length.group(2)
            # 判断数组元素类型（默认整数）
            element_type = "int"
            if "浮点数" in s or "小数" in s:
                element_type = "float"
            elif "字符串" in s or "字符" in s:
                element_type = "string"
            
            # 返回两个变量：n 和 arr
            return [
                {
                    "line": default_line,
                    "variables": [
                        {
                            "name": n_var,
                            "type": "int",
                            "range": [1, 100],  # 默认范围
                            "description": f"数组长度"
                        }
                    ]
                },
                {
                    "line": default_line + 1,
                    "variables": [
                        {
                            "name": arr_var,
                            "type": f"list[{element_type}]",
                            "length": n_var,
                            "element_range": None,
                            "depends_on": n_var,
                            "description": f"长度为 {n_var} 的数组"
                        }
                    ]
                }
            ]
        
        # 一个...的字符串（单个字符串变量，在「n 个 字符串」之前匹配）
        m_single_str = self.RE_SINGLE_STRING.search(s)
        if m_single_str:
            var_name = "str"
            if full_text:
                m_var = self.RE_STRING_VAR_NAME.search(full_text)
                if m_var:
                    var_name = (m_var.group(1) or m_var.group(2)) or var_name
            length_range = self.extract_string_length(s)
            if not length_range:
                length_range = [1, 10000]
            modifier = (m_single_str.group("modifier") or "") if m_single_str.group("modifier") else ""
            desc = "一个字符串" + (f"（{modifier}）" if modifier else "")
            var_entry = {
                "name": var_name,
                "type": "string",
                "range": length_range,
                "description": desc,
            }
            # 「只包含大小写字母」→ charset: letters（a-zA-Z）
            if modifier and ("大小写字母" in modifier or ("只包含" in modifier and "字母" in modifier)):
                var_entry["charset"] = "letters"
            # 「仅由字符 a 和 b 组成」→ charset: ab（本题：字符串 s 只包含 a/b）
            elif modifier and ("字符 a" in modifier and "b" in modifier):
                var_entry["charset"] = "ab"
            return {
                "line": default_line,
                "variables": [var_entry],
            }

        # 2. 输入一个整数 m 或 一个整数 / 一个整数 m（单个整数，须在「n 个整数」之前匹配）
        m_single_int = self.RE_SINGLE_INTEGER.search(s) or self.RE_ONE_INTEGER_LINE.match(s) or self.RE_ONE_INTEGER_ALT.search(s)
        if m_single_int:
            # 单独一行「一个整数。」常见于输出格式说明（即使未切小节也会被误扫到），不作为输入变量
            if self.RE_ONE_INTEGER_LINE.match(s) and not any(
                k in s for k in ("输入", "生成", "第", "行", "每行", "各行")
            ):
                return None
            # 跳过输出格式描述（如「一个整数，代表顶点数量」），不当作输入变量
            if "顶点" not in s and "代表顶点" not in s:
                var_name = m_single_int.group(1)
                if not var_name and full_text:
                    m_from_text = re.search(r'整数\s+([a-zA-Z_]\w*)', full_text)
                    if m_from_text:
                        var_name = m_from_text.group(1)
                var_name = var_name or 'n'
                rng = self.extract_range(s, var_name)
                if not rng:
                    rng = [0, 100]  # 默认含 0，便于阶乘等 0 边界
                return {
                    "line": default_line,
                    "variables": [
                        {
                            "name": var_name,
                            "type": "int",
                            "range": rng,
                            "description": "一个整数",
                        }
                    ],
                }

        # 2. n 个整数（n 为「一」或「1」时视为单个整数，不生成数组，避免阶乘等题误解析）
        m_nlist = self.RE_N_LIST.search(s)
        if m_nlist:
            n, t = m_nlist.group(1), m_nlist.group(2)
            if n in ("一", "1", "１"):
                # 跳过输出格式描述（如「一个整数，代表顶点数量」），既不返回单整数也不返回数组
                if "顶点" in s or "代表顶点" in s:
                    pass  # 不 return，继续后续规则
                else:
                    var_name = None
                    if full_text:
                        m_from_text = re.search(r'整数\s+([a-zA-Z_]\w*)', full_text)
                        if m_from_text:
                            var_name = m_from_text.group(1)
                    var_name = var_name or 'n'
                    rng = self.extract_range(s, var_name)
                    if not rng:
                        rng = [0, 100]
                    return {
                        "line": default_line,
                        "variables": [{
                            "name": var_name,
                            "type": "int",
                            "range": rng,
                            "description": "一个整数",
                        }],
                    }
            else:
                element_type = self.type_of_word(t)
                return {
                    "line": default_line,
                    "variables": [
                        {"name": "arr", "type": f"list[{element_type}]",
                         "length": n, "element_range": None, "depends_on": n,
                         "description": f"{n} 个{t}"}
                    ]
                }

        # 一行多个整数 / 若干整数
        m_multi_list = self.RE_MULTI_LIST.search(s)
        if m_multi_list:
            count_word, t = m_multi_list.group(1), m_multi_list.group(2)
            element_type = self.type_of_word(t)
            return {
                "line": default_line,
                "variables": [
                    {"name": "arr", "type": f"list[{element_type}]",
                     "length": None, "element_range": None,
                     "description": f"一行{count_word}{t}"}
                ]
            }

        # 3.「两个整数，用空格隔开，分别代表 a，b」等（输入格式说明中无“输入/生成”前缀）
        m_two_rep = self.RE_TWO_INTEGERS_REPRESENT.search(s)
        if m_two_rep:
            v1, v2 = m_two_rep.group(1), m_two_rep.group(2)
            rng = self.extract_range(s, None)
            if not rng:
                rng = [0, 100]
            return {
                "line": default_line,
                "variables": [
                    {"name": v1, "type": "int", "range": rng, "description": "一个整数"},
                    {"name": v2, "type": "int", "range": rng, "description": "一个整数"},
                ],
            }

        # 4️多变量输入（增强：支持"生成两个整数 x, y"格式）
        m_multi = self.RE_MULTI_VARS.search(s)
        if m_multi:
            t = m_multi.group(1)
            names_str = m_multi.group(2)
            # 提取变量名（支持反引号、逗号、顿号分隔）
            names = []
            for match in self.RE_VAR_NAMES.finditer(names_str):
                var_name = match.group(1)
                if var_name and var_name not in names:
                    names.append(var_name)
            
            if names:
                vtype = self.type_of_word(t)
                # 提取范围（如果有）
                range_val = self.extract_range(s, None)
                variables = []
                for name in names:
                    var_entry = {
                        "name": name,
                        "type": vtype,
                        "range": range_val if range_val else None
                    }
                    if not range_val:
                        # 默认范围
                        if vtype == "int":
                            var_entry["range"] = [1, 100]
                        elif vtype == "float":
                            var_entry["range"] = [0.0, 100.0]
                    variables.append(var_entry)
                return {"line": default_line, "variables": variables}
        
        # 4. 特殊处理：直接匹配"生成两个整数 `x`、`y`"这种格式（如果上面的没匹配到）
        # 尝试在整个句子中查找变量名模式
        var_matches = list(self.RE_VAR_NAMES.finditer(s))
        if len(var_matches) >= 2 and ("生成" in s or "输入" in s) and ("整数" in s or "浮点数" in s):
            # 提取类型
            if "整数" in s:
                vtype = "int"
            elif "浮点数" in s or "小数" in s:
                vtype = "float"
            else:
                vtype = "int"
            
            # 提取前两个变量名
            names = [m.group(1) for m in var_matches[:2]]
            variables = []
            for name in names:
                var_entry = {
                    "name": name,
                    "type": vtype,
                    "range": [1, 100] if vtype == "int" else [0.0, 100.0]
                }
                variables.append(var_entry)
            return {"line": default_line, "variables": variables}

        # 5️ 单变量输入
        # 特殊情况：描述字符串由哪些字符组成（如「输入字符 a 和 b 组成的字符串 s」）不应当作独立变量
        if "字符" in s and "组成的字符串" in s:
            return None
        # 输出说明（如「针对输入，打印出...」「输出格式」等）不应解析为输入变量
        if "输出格式" in s or "打印出" in s or (s.startswith("针对输入") and "输出" in s):
            return None
        m_single = self.RE_SINGLE_VAR.search(s)
        if m_single:
            vtype = self.type_of_word(m_single.group(1))
            name = m_single.group(2) or f"input_{default_line}"
            rng = self.extract_range(s, name)
            var_entry = {"name": name, "type": vtype, "range": rng, "description": ""}
            if not rng:
                var_entry["range"] = None
            return {"line": default_line, "variables": [var_entry]}

        # 6️⃣ 依赖关系：输入一个整数 n 和 n 个整数
        m_dep = self.RE_DEPEND.search(s)
        if m_dep:
            nvar, t = m_dep.group(1), m_dep.group(2)
            element_type = self.type_of_word(t)
            return [
                {"line": default_line, "variables": [{"name": nvar, "type": "int", "range": None}]},
                {"line": default_line + 1, "variables": [
                    {"name": f"arr_{default_line}", "type": f"list[{element_type}]",
                     "length": nvar, "element_range": None, "depends_on": nvar,
                     "description": f"{nvar} 个{t}"}]}
            ]

        return None

    # ===================================================
    # 提取约束条件（实现见 regex_constraints 模块）
    # ===================================================
    def extract_constraints(self, text: str) -> List[str]:
        return extract_constraints(text)

    def apply_expression_range_inference(self, rule: Dict[str, Any]) -> None:
        apply_expression_range_inference(rule)

    def extract_expression_constraints(self, text: str) -> List[Dict[str, str]]:
        return extract_expression_constraints(text)

    # ===================================================
    # 工具函数
    # ===================================================
    def extract_range(self, s: str, varname: Optional[str]) -> Optional[List[int]]:
        m = self.RE_RANGE.search(s)
        if m:
            try:
                return [int(m.group(1)), int(m.group(3))]
            except:
                return None
        return None

    def extract_string_length(self, s: str) -> Optional[List[int]]:
        """从句子中解析字符串长度约束。
        「长度小于 10 的4次方」→ [1, 9999]（小于即不包含 10000）；
        「长度不超过 10 的4次方」等 → [1, 10000]。
        """
        m = self.RE_STRING_LENGTH_POWER.search(s)
        if m:
            try:
                base, exp = int(m.group(1)), int(m.group(2))
                cap = base ** exp
                # "小于" 表示严格小于，故上界为 cap - 1
                if "小于" in s and "小于等于" not in s:
                    return [1, max(1, cap - 1)]
                return [1, cap]
            except (ValueError, ZeroDivisionError):
                pass
        return None

    def type_of_word(self, w: str) -> str:
        if not w:
            return "int"
        w = w.lower()
        if "浮" in w or "小数" in w:
            return "float"
        if "字" in w or "串" in w or "char" in w:
            return "string"
        return "int"

    def make_problem_id(self, s: str) -> str:
        return "prob_" + hashlib.md5(s.encode("utf-8")).hexdigest()[:12]

    def preprocess_text(self, text: str):
        """文本预处理：去 HTML；优先 jieba 分词，否则正则切分。"""
        if not text:
            return "", []
        s = re.sub(r"<[^>]+>", "", text)
        s = re.sub(r"[　\s]+", " ", s)
        s = s.strip()
        try:
            from config.settings import NLP_CONFIG
            if NLP_CONFIG.get("use_jieba", True):
                import jieba
                return s, list(jieba.cut(s))
        except Exception:
            pass
        s2 = s.replace("，", " ").replace("。", " ").replace("、", " ")
        tokens = re.findall(r"[a-zA-Z_]\w*|\d+|[^\s\w]+|[\u4e00-\u9fff]+", s2)
        return s2, tokens

    def compute_confidence(self, rule: Dict[str, Any]) -> float:
        """根据解析结果计算置信度（0~1）。"""
        score = 0.0
        if rule.get("input_spec"):
            score += 0.5
        if rule.get("constraints") or rule.get("expressionConstraints"):
            score += 0.2
        variables = []
        for spec in rule.get("input_spec", []):
            variables.extend(spec.get("variables", []))
        if variables:
            with_range = sum(1 for v in variables if v.get("range") or v.get("element_range") or v.get("length"))
            if with_range > 0:
                score += 0.2 * min(1.0, with_range / max(1, len(variables)))
            score += 0.1
        return round(min(1.0, score + 0.1), 2)

    def save_rule(self, rule: Dict[str, Any]):
        path = os.path.join(self.save_dir, f"{rule['problem_id']}.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(rule, f, ensure_ascii=False, indent=2)
        print(f"规则文件已保存: {path}")
