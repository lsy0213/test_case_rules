import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from core.parsing.pipeline import parse_problem


CASES = [
    {
        "name": "scalar_and_array",
        "text": "输入格式\n第一行输入一个整数 n。\n第二行输入长度为 n 的整数数组 arr。\n",
        "expect_vars": {"n", "arr"},
    },
    {
        "name": "matrix_case",
        "text": "输入格式\n给定 n 行 m 列的整数矩阵 matrix。\n",
        "expect_vars": {"matrix"},
    },
    {
        "name": "two_scalars",
        "text": "输入格式\n第一行给定两个整数 a 和 b。\n",
        "expect_vars": {"a", "b"},
    },
    {
        "name": "array_synonym_list",
        "text": "输入格式\n给定长度为 n 的整数列表 nums。\n",
        "expect_vars": {"n", "nums"},
    },
    {
        "name": "array_synonym_sequence",
        "text": "输入格式\n输入一个长度为 m 的浮点数序列 values。\n",
        "expect_vars": {"m", "values"},
    },
    {
        "name": "array_by_count_phrase",
        "text": "输入格式\n第二行包含 k 个整数 arr。\n",
        "expect_vars": {"k", "arr"},
    },
    {
        "name": "backtick_var_names",
        "text": "输入格式\n第一行输入一个整数 `n`；第二行输入长度为 `n` 的数组 `a`。\n",
        "expect_vars": {"n", "a"},
    },
    {
        "name": "matrix_x_notation",
        "text": "输入格式\n给定 r x c 矩阵 mat。\n",
        "expect_vars": {"mat"},
    },
    {
        "name": "matrix_chinese_notation",
        "text": "输入格式\n接下来是 n 行 m 列的网格 grid。\n",
        "expect_vars": {"grid"},
    },
    {
        "name": "string_scalar",
        "text": "输入格式\n输入一个字符串 s，长度小于 10 的 4 次方。\n",
        "expect_vars": {"s"},
    },
    {
        "name": "float_scalar",
        "text": "输入格式\n给定浮点数 score。\n",
        "expect_vars": {"score"},
    },
    {
        "name": "symbol_n_math_form",
        "text": "输入格式\n第一行输入整数 $N$。第二行输入长度为 $N$ 的数组 arr。\n",
        "expect_vars": {"N", "arr"},
    },
    {
        "name": "line_keyword_without_input_verb",
        "text": "输入格式\n第一行一个整数 n，第二行 n 个整数 nums。\n",
        "expect_vars": {"n", "nums"},
    },
    {
        "name": "next_input_n_nums_plain_数",
        "text": "输入格式\n接下来输入 n 个数。\n",
        "expect_vars": {"n", "arr"},
    },
    {
        "name": "first_scalar_then_next_n_nums",
        "text": "输入格式\n首先输入 n，代表有 n 个数。\n接下来输入 n 个数。\n",
        "expect_vars": {"n", "arr"},
    },
    {
        "name": "shared_range_multiple_vars",
        "text": "输入格式\n输入两个正整数 n1 和 n2。\n说明提示\n1 < n1,n2 < 10000\n",
        "expect_vars": {"n1", "n2"},
        "expect_ranges": {
            "n1": [2, 9999],
            "n2": [2, 9999],
        },
    },
    {
        "name": "word_scalar_syntax_length",
        "text": "输入格式\n第一行输入一个单词 w，长度小于 100。\n",
        "expect_vars": {"w"},
        "expect_ranges": {"w": [1, 99]},
    },
    # 回归：避免「一个整数 n」被误判为数组（"一行输入"⊂"第一行输入"、"个整数"⊂"一个整数"）
    {
        "name": "singular_scalar_not_array",
        "text": "输入格式\n第一行输入一个整数 n (1 <= n <= 100)。\n第二行输入长度为 n 的整数数组 arr。\n",
        "expect_vars": {"n", "arr"},
        "expect_types": {"n": "int", "arr": "list[int]"},
        "expect_ranges": {"n": [1, 100]},
    },
    # 回归：多变量 + 矩阵，第一行两个整数不应被数组化
    {
        "name": "two_ints_then_matrix",
        "text": "输入格式\n第一行输入两个整数 n,m (1<=n,m<=200)。接下来 n 行，每行 m 个整数，构成矩阵 a。\n",
        "expect_vars": {"n", "m", "a"},
        "expect_types": {"n": "int", "m": "int", "a": "list[list[int]]"},
    },
    # 回归：scorer 不应因「第一行/第二行」把简单题拖到低置信度
    {
        "name": "confidence_not_degraded_by_line_words",
        "text": "输入格式\n第一行输入两个整数 a 和 b，满足 1<=a,b<=1000。\n",
        "expect_vars": {"a", "b"},
        "expect_min_confidence": 0.6,
    },
]


def run() -> int:
    failed = []
    for case in CASES:
        out = parse_problem("smoke", case["text"])
        names = set()
        ranges = {}
        types = {}
        for spec in out.get("input_spec", []):
            for var in spec.get("variables", []):
                if var.get("name"):
                    names.add(var["name"])
                    if var.get("type"):
                        types[var["name"]] = var["type"]
                    if "range" in var:
                        ranges[var["name"]] = var.get("range")
        if not case["expect_vars"].issubset(names):
            failed.append(
                {
                    "name": case["name"],
                    "expect": sorted(case["expect_vars"]),
                    "got": sorted(names),
                    "input_spec": out.get("input_spec", []),
                }
            )
            continue
        expect_ranges = case.get("expect_ranges") or {}
        if expect_ranges:
            mismatch = {
                name: {"expect": expect_ranges[name], "got": ranges.get(name)}
                for name in expect_ranges
                if ranges.get(name) != expect_ranges[name]
            }
            if mismatch:
                failed.append(
                    {
                        "name": case["name"],
                        "range_mismatch": mismatch,
                        "input_spec": out.get("input_spec", []),
                    }
                )
                continue
        expect_types = case.get("expect_types") or {}
        if expect_types:
            type_mismatch = {
                name: {"expect": expect_types[name], "got": types.get(name)}
                for name in expect_types
                if types.get(name) != expect_types[name]
            }
            if type_mismatch:
                failed.append(
                    {
                        "name": case["name"],
                        "type_mismatch": type_mismatch,
                        "input_spec": out.get("input_spec", []),
                    }
                )
                continue
        min_conf = case.get("expect_min_confidence")
        if min_conf is not None:
            conf = float(out.get("confidence") or 0.0)
            if conf < min_conf:
                failed.append(
                    {
                        "name": case["name"],
                        "confidence_too_low": {"expect_min": min_conf, "got": conf},
                        "input_spec": out.get("input_spec", []),
                    }
                )
                continue

    if failed:
        print(json.dumps({"status": "failed", "cases": failed}, ensure_ascii=False, indent=2))
        return 1

    print(json.dumps({"status": "ok", "case_count": len(CASES)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(run())
