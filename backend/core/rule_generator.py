"""
规则文件生成模块（标准格式版本）

根据下游提供的JSON格式说明生成标准化的测试用例规则。
符合 docs/JSON格式说明.md 和 docs/测试数据生成补充规则-表达式约束.md 规范。
下游格式无顶层 description，题目全文描述存 problems 表；inputFormat.description 仅存「输入格式」段落。
"""

import json
import os
import re
from typing import Any, Dict, List, Optional

from core.parsing.text_sections import (
    extract_input_format_description,
    extract_input_format_section_text,
)

# 对外仍可从 rule_generator 导入小节抽取函数（兼容旧代码）
__all__ = [
    "RuleGenerator",
    "extract_input_format_description",
    "extract_input_format_section_text",
]


class RuleGenerator:
    """
    用于根据 NLP 解析结果构造、保存标准格式的规则文件。
    生成符合下游测试数据生成模块要求的JSON格式。
    """

    def __init__(self, save_dir: str = "rules"):
        self.save_dir = save_dir
        os.makedirs(save_dir, exist_ok=True)

    def is_already_standard_format(self, rule_data: Dict[str, Any]) -> bool:
        """判断是否已是下游标准格式（含 inputFormat.variables），避免被按旧格式 input_spec 再转一遍导致内容清空。"""
        if not rule_data or not isinstance(rule_data, dict):
            return False
        inp = rule_data.get("inputFormat")
        if not isinstance(inp, dict):
            return False
        # 标准格式有 variables 键；旧解析格式用 input_spec，没有 inputFormat.variables（或为空）
        has_standard = "variables" in inp
        has_old = "input_spec" in rule_data
        return has_standard and not has_old

    def save_rule(self, rule_data: Dict[str, Any]) -> str:
        """
        将解析后的 rule_data 转换为标准格式并保存为 JSON 文件。
        若 rule_data 已是标准格式（如重新解析后传入的 standard_rule），则直接使用，不再按 input_spec 转换，避免变量等被清空。
        
        参数:
            rule_data: 解析结果（旧格式）或已是标准格式的规则
            
        返回:
            str: 保存的文件路径
        """
        if self.is_already_standard_format(rule_data):
            import copy
            standard_rule = copy.deepcopy(rule_data)
            standard_rule.setdefault("problemId", standard_rule.get("problem_id", "unknown"))
            standard_rule.setdefault("solutionLanguage", "")
        else:
            standard_rule = self.convert_to_standard_format(rule_data)

        # 清理规则（移除可选空值）
        cleaned_rule = self.clean_rule(standard_rule)
        # 保证下游格式必填结构存在，避免文件内容不全（variables/format 为空时被 clean_rule 删掉）
        cleaned_rule.setdefault("solutionLanguage", "")
        inp = cleaned_rule.get("inputFormat")
        if isinstance(inp, dict):
            inp.setdefault("type", "structured")
            inp.setdefault("variables", [])
            inp.setdefault("format", "")
        elif inp is None:
            cleaned_rule["inputFormat"] = {"type": "structured", "variables": [], "format": ""}
        tc = cleaned_rule.get("testCaseRules")
        if not isinstance(tc, dict):
            cleaned_rule["testCaseRules"] = {"totalCount": 6, "strategies": [{"strategy": "random", "count": 6}]}
        else:
            tc.setdefault("totalCount", 6)
            tc.setdefault("strategies", [{"strategy": "random", "count": 6}])

        # 构建文件名
        problem_id = cleaned_rule.get('problemId', cleaned_rule.get('problem_id', 'unknown'))
        filename = f"{problem_id}.json"
        path = os.path.join(self.save_dir, filename)

        # 保存文件
        with open(path, "w", encoding="utf-8") as f:
            json.dump(cleaned_rule, f, ensure_ascii=False, indent=2)

        print(f"规则文件已保存: {path}")
        return path

    def convert_to_standard_format(self, rule_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        将旧格式的规则数据转换为标准格式。
        
        标准格式要求：
        - problemId (不是 problem_id)
        - solutionLanguage (保留字段，解析时留空，由后续测试用例生成环节填写)
        - inputFormat (包含 type, variables, format, expressionConstraints)
        - testCaseRules (包含 totalCount, strategies)
        """
        # 提取基本信息
        problem_id = rule_data.get('problemId') or rule_data.get('problem_id', 'unknown')
        solution_language = rule_data.get('solutionLanguage') or ""  # 解析阶段不假定语言，留空
        
        # 转换 inputFormat
        input_format = self.convert_input_format(rule_data)
        
        # 转换 testCaseRules
        test_case_rules = self.convert_test_case_rules(rule_data)
        
        # 构建标准格式
        standard_rule = {
            "problemId": str(problem_id),
            "solutionLanguage": solution_language,
            "inputFormat": input_format,
            "testCaseRules": test_case_rules
        }
        
        # 确保所有必填字段都存在，即使为空
        if not standard_rule.get('inputFormat', {}).get('variables'):
            standard_rule['inputFormat']['variables'] = []
        if not standard_rule.get('inputFormat', {}).get('format'):
            standard_rule['inputFormat']['format'] = ""
        
        # 可选字段
        if 'outputValidation' in rule_data:
            standard_rule['outputValidation'] = rule_data['outputValidation']
        if 'executionConfig' in rule_data:
            standard_rule['executionConfig'] = rule_data['executionConfig']
        
        return standard_rule

    def convert_input_format(self, rule_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        转换 inputFormat 部分。
        
        从旧格式的 input_spec (按行组织) 转换为新格式的 variables (扁平化) + format。
        """
        input_spec = rule_data.get('input_spec', [])
        constraints = rule_data.get('constraints', [])
        # 优先使用 rule_data 中的 expressionConstraints（如果 NLP 解析器已提取）
        expression_constraints = rule_data.get('expressionConstraints', [])
        
        # 收集所有变量
        all_variables = []
        format_parts = []
        multi_line = len(input_spec) > 1

        for spec in input_spec:
            line_num = spec.get('line', 1)
            variables = spec.get('variables', [])
            # 当前行是否只有这一个变量（用于决定数组是否用 :newline）
            only_var_on_line = multi_line and len(variables) == 1

            for var in variables:
                # 转换为标准格式的变量
                standard_var = self.convert_variable(var)
                all_variables.append(standard_var)

                # 构建 format 模板（下游侧支持 {arr:newline} 表示数组每行一个元素）
                var_name = standard_var['name']
                if standard_var['type'] == 'array' and only_var_on_line:
                    format_parts.append(f"{{{var_name}:newline}}")
                elif standard_var['type'] == 'array':
                    format_parts.append(f"{{{var_name}}}")
                elif standard_var['type'] == 'array2d':
                    format_parts.append(f"{{{var_name}}}")
                else:
                    format_parts.append(f"{{{var_name}}}")
        
        # 如果没有变量，创建默认结构
        if not all_variables:
            all_variables = []
            format_parts = []
        
        # 构建 format 字符串（用空格分隔，换行用 \n）
        format_str = " ".join(format_parts)
        if multi_line:
            format_str = "\\n".join(format_parts)
        
        input_format = {
            "type": "structured",
            "variables": all_variables if all_variables else [],  # 确保是数组而不是 null
            "format": format_str if format_str else ""  # 确保是字符串而不是 null
        }
        
        # inputFormat.description 仅存「输入格式」段落（下游格式），不存题目全文
        input_desc = extract_input_format_description(rule_data.get('description') or '')
        if input_desc:
            input_format['description'] = input_desc
        
        # 添加表达式约束（如果有）
        if expression_constraints:
            input_format['expressionConstraints'] = expression_constraints
        elif constraints:
            # 尝试将旧格式的约束转换为表达式约束
            expr_constraints = self.convert_constraints_to_expressions(constraints, all_variables)
            if expr_constraints:
                input_format['expressionConstraints'] = expr_constraints
        
        return input_format

    def convert_variable(self, var: Dict[str, Any]) -> Dict[str, Any]:
        """
        将旧格式的变量转换为标准格式。
        
        类型映射：
        - "int" → "integer"
        - "float" → "float"
        - "string" → "string"
        - "list[int]" → "array" (elementType: "integer")
        - "list[float]" → "array" (elementType: "float")
        - "list[list[int]]" → "array2d" (elementType: "integer")
        """
        var_type = var.get('type', 'int')
        var_name = var.get('name', 'var')
        
        standard_var = {
            "name": var_name
        }
        
        # 类型转换
        if var_type == 'int':
            standard_var['type'] = 'integer'
            # 范围转换
            range_val = var.get('range')
            if range_val:
                if isinstance(range_val, list) and len(range_val) == 2:
                    standard_var['range'] = {
                        "min": range_val[0],
                        "max": range_val[1]
                    }
                elif isinstance(range_val, dict):
                    standard_var['range'] = range_val
            else:
                # 默认范围
                standard_var['range'] = {
                    "min": -1000000000,
                    "max": 1000000000
                }
        
        elif var_type == 'float':
            standard_var['type'] = 'float'
            range_val = var.get('range')
            if range_val:
                if isinstance(range_val, list) and len(range_val) == 2:
                    standard_var['range'] = {
                        "min": float(range_val[0]),
                        "max": float(range_val[1])
                    }
                elif isinstance(range_val, dict):
                    standard_var['range'] = range_val
            else:
                standard_var['range'] = {
                    "min": 0.0,
                    "max": 100.0
                }
            # 精度
            if 'precision' in var:
                standard_var['precision'] = var['precision']
        
        elif var_type == 'string':
            standard_var['type'] = 'string'
            range_val = var.get('range') or var.get('length')
            if range_val:
                if isinstance(range_val, list) and len(range_val) == 2:
                    standard_var['range'] = {
                        "min": range_val[0],
                        "max": range_val[1]
                    }
                elif isinstance(range_val, dict):
                    standard_var['range'] = range_val
                elif isinstance(range_val, int):
                    standard_var['range'] = {
                        "min": 1,
                        "max": range_val
                    }
            else:
                standard_var['range'] = {
                    "min": 1,
                    "max": 1000
                }
            # 字符集
            if 'charset' in var:
                standard_var['charset'] = var['charset']
            if 'customChars' in var:
                standard_var['customChars'] = var['customChars']
        
        elif var_type.startswith('list['):
            # 数组类型
            if 'list[list[' in var_type:
                # 二维数组
                standard_var['type'] = 'array2d'
                element_type = 'integer'  # 默认
                if 'int' in var_type:
                    element_type = 'integer'
                elif 'float' in var_type:
                    element_type = 'float'
                
                standard_var['elementType'] = element_type
                
                # 行数和列数
                rows = var.get('length') or var.get('depends_on') or 'n'
                cols = var.get('sub_length') or 'm'
                standard_var['rows'] = str(rows)
                standard_var['cols'] = str(cols)
                
                # 元素范围
                element_range = var.get('element_range') or var.get('elementRange')
                if element_range:
                    if isinstance(element_range, list) and len(element_range) == 2:
                        standard_var['elementRange'] = {
                            "min": element_range[0],
                            "max": element_range[1]
                        }
                    elif isinstance(element_range, dict):
                        standard_var['elementRange'] = element_range
                else:
                    standard_var['elementRange'] = {
                        "min": 1,
                        "max": 1000
                    }
            else:
                # 一维数组
                standard_var['type'] = 'array'
                element_type = 'integer'  # 默认
                if 'int' in var_type:
                    element_type = 'integer'
                elif 'float' in var_type:
                    element_type = 'float'
                elif 'string' in var_type:
                    element_type = 'string'
                
                standard_var['elementType'] = element_type
                
                # 长度
                length = var.get('length') or var.get('depends_on')
                if length is not None:
                    standard_var['length'] = str(length)
                else:
                    standard_var['length'] = "10"  # 默认长度
                
                # 元素范围
                element_range = var.get('element_range') or var.get('elementRange')
                if element_range:
                    if isinstance(element_range, list) and len(element_range) == 2:
                        standard_var['elementRange'] = {
                            "min": element_range[0],
                            "max": element_range[1]
                        }
                    elif isinstance(element_range, dict):
                        standard_var['elementRange'] = element_range
                else:
                    standard_var['elementRange'] = {
                        "min": 1,
                        "max": 1000000
                    }
        else:
            # 未知类型，默认为 integer
            standard_var['type'] = 'integer'
            standard_var['range'] = {
                "min": -1000000000,
                "max": 1000000000
            }
        
        # 描述
        if var.get('description'):
            standard_var['description'] = var['description']
        
        return standard_var

    def convert_test_case_rules(self, rule_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        转换 testCaseRules 部分。
        
        从旧格式的 coverage_policy 和 generate_policy 转换为新格式的 testCaseRules。
        """
        coverage_policy = rule_data.get('coverage_policy', {})
        total_count = (
            coverage_policy.get('normal_cases', 0) +
            coverage_policy.get('boundary_cases', 0) +
            coverage_policy.get('exception_cases', 0)
        )
        
        if total_count == 0:
            total_count = 10  # 默认值
        
        strategies = []
        
        # 添加 normal 策略
        normal_count = coverage_policy.get('normal_cases', 0)
        if normal_count > 0:
            strategies.append({
                "strategy": "random",
                "count": normal_count
            })
        
        # 添加 boundary 策略
        boundary_count = coverage_policy.get('boundary_cases', 0)
        if boundary_count > 0:
            strategies.append({
                "strategy": "boundary",
                "count": boundary_count
            })
        
        # 添加 exception 策略
        exception_count = coverage_policy.get('exception_cases', 0)
        if exception_count > 0:
            strategies.append({
                "strategy": "error",
                "count": exception_count
            })
        
        # 如果没有策略，添加默认的 random 策略
        if not strategies:
            strategies.append({
                "strategy": "random",
                "count": total_count
            })
        
        return {
            "totalCount": total_count,
            "strategies": strategies
        }

    def convert_constraints_to_expressions(self, constraints: List[str], variables: List[Dict]) -> List[Dict[str, str]]:
        """
        尝试将旧格式的约束条件转换为表达式约束。
        
        这是一个简单的转换，复杂的约束可能需要手动编辑。
        """
        expression_constraints = []
        
        for constraint in constraints:
            if isinstance(constraint, str):
                # 简单的约束字符串，尝试转换为表达式
                # 例如: "1 ≤ n ≤ 100" → "n >= 1 && n <= 100"
                expr = self.parse_constraint_string(constraint)
                if expr:
                    expression_constraints.append({
                        "expression": expr,
                        "description": constraint
                    })
        
        return expression_constraints

    def parse_constraint_string(self, constraint: str) -> Optional[str]:
        """
        解析约束字符串，转换为表达式格式。
        
        示例：
        - "1 ≤ n ≤ 100" → "n >= 1 && n <= 100"
        - "1 ≤ 元素 ≤ 100" → 返回 None（无法确定变量名）
        """
        # 简单的模式匹配
        import re
        
        # 匹配 "min ≤ var ≤ max" 格式
        pattern = r'([+-]?\d+)\s*[≤<=]\s*([a-zA-Z_]\w*)\s*[≤<=]\s*([+-]?\d+)'
        match = re.search(pattern, constraint)
        if match:
            min_val, var_name, max_val = match.groups()
            return f"{var_name} >= {min_val} && {var_name} <= {max_val}"
        
        return None

    def clean_rule(self, data: Any) -> Any:
        """
        递归移除字典/列表中的 None、空字符串、空列表、空字典。
        """
        if isinstance(data, dict):
            new_dict = {}
            for k, v in data.items():
                if v is None or v == "" or v == [] or v == {}:
                    continue
                new_dict[k] = self.clean_rule(v)
            return new_dict
        elif isinstance(data, list):
            new_list = [self.clean_rule(v) for v in data if v not in (None, "", [], {})]
            return new_list
        else:
            return data

    def build_rule(
        self,
        problem_id: str,
        solution_language: str = "cpp",
        variables: List[Dict[str, Any]] = None,
        format_template: str = None,
        expression_constraints: List[Dict[str, str]] = None,
        total_count: int = 10,
        strategies: List[Dict[str, Any]] = None,
        description: str = None
    ) -> Dict[str, Any]:
        """
        直接构造标准格式的规则文件。
        
        参数:
            problem_id: 题目ID
            solution_language: 标准答案语言 (c/cpp/java/python)
            variables: 变量定义数组
            format_template: 格式化模板
            expression_constraints: 表达式约束列表
            total_count: 测试用例总数
            strategies: 生成策略列表
            description: 输入描述
        """
        if strategies is None:
            strategies = [{"strategy": "random", "count": total_count}]
        
        input_format = {
            "type": "structured",
            "variables": variables or [],
            "format": format_template or ""
        }
        
        if description:
            input_format['description'] = description
        
        if expression_constraints:
            input_format['expressionConstraints'] = expression_constraints
        
        return {
            "problemId": str(problem_id),
            "solutionLanguage": solution_language,
            "inputFormat": input_format,
            "testCaseRules": {
                "totalCount": total_count,
                "strategies": strategies
            }
        }


# ===================================================
# ✅ 示例测试（独立运行验证）
# ===================================================
if __name__ == "__main__":
    # 测试旧格式转换
    old_format_rule = {
        "problem_id": "prob_demo123",
        "title": "一行多个整数",
        "description": "输入多个整数并输出最大值",
        "input_spec": [
            {
                "line": 1,
                "variables": [
                    {
                        "name": "n",
                        "type": "int",
                        "range": [1, 100],
                        "description": "元素数量"
                    }
                ]
            },
            {
                "line": 2,
                "variables": [
                    {
                        "name": "arr",
                        "type": "list[int]",
                        "length": "n",
                        "element_range": [-1000, 1000],
                        "description": "n 个整数"
                    }
                ]
            }
        ],
        "constraints": ["1 ≤ n ≤ 100"],
        "coverage_policy": {
            "normal_cases": 5,
            "boundary_cases": 3,
            "exception_cases": 2
        }
    }

    gen = RuleGenerator(save_dir="rules")
    gen.save_rule(old_format_rule)
    print("测试完成！")
