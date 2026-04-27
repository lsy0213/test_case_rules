import argparse
import json
import sys
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Tuple

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from core.llm_validator import call_ollama, extract_json_object, get_config
from core.parsing.llm_router import build_parse_enrichment_prompt


SAMPLE_TEXT = """#### 题目描述
大头的词汇量很小，所以每次做英语选择题的时候都很头疼。但是他找到了一种方法，经试验证明，用这种方法去选择选项的时候选对的几率非常大！
这种方法的具体描述如下：假设 maxn 是单词中出现次数最多的字母的出现次数，minn 是单词中出现次数最少的字母的出现次数，如果 maxn-minn 是一个质数，那么大头就认为这是个 Lucky，这样的单词很可能就是正确的答案。
#### 输入格式
一个单词，其中只可能出现小写字母，并且长度小于 100。
"""


def prompt_minimal(problem_text: str) -> str:
    return f"""你是算法题输入格式抽取器。
只输出一个 JSON 对象，不要解释，不要 markdown。
字段必须是：variables, format, expressionConstraints。

要求：
1) variables 必须是数组，且至少 1 个元素。
2) 每个变量必须包含 name 和 type。
3) 字符串输入用 type=string，长度范围写到 range，如 {{\"min\":1,\"max\":99}}。
4) format 必须是占位符形式，例如 {{s}}、{{n}}\\n{{arr}}。

题目：
{problem_text}
"""


def prompt_with_schema(problem_text: str) -> str:
    return f"""请严格输出以下结构（仅 JSON）：
{{
  "variables": [
    {{
      "name": "s",
      "type": "string",
      "range": {{"min": 1, "max": 99}},
      "description": "输入单词"
    }}
  ],
  "format": "{{s}}",
  "expressionConstraints": []
}}

题目：
{problem_text}
"""


def evaluate_parsed(parsed: Dict[str, Any]) -> Tuple[bool, str]:
    if not isinstance(parsed, dict):
        return False, "not_json_object"
    variables = parsed.get("variables")
    if not isinstance(variables, list) or len(variables) == 0:
        return False, "variables_empty_or_invalid"
    has_basic_fields = all(isinstance(v, dict) and v.get("name") and v.get("type") for v in variables)
    if not has_basic_fields:
        return False, "variable_missing_name_or_type"
    fmt = parsed.get("format")
    if not isinstance(fmt, str):
        return False, "format_not_string"
    return True, "ok"


def run_case(
    *,
    title: str,
    base_url: str,
    model: str,
    prompt: str,
    timeout: int,
    format_json: bool,
    temperature: float,
) -> Dict[str, Any]:
    ok, raw = call_ollama(
        base_url,
        model,
        prompt,
        timeout,
        num_predict=2048,
        format_json=format_json,
        temperature=temperature,
    )
    parsed = extract_json_object(raw) if ok and raw else None
    valid, reason = evaluate_parsed(parsed if isinstance(parsed, dict) else {})
    return {
        "title": title,
        "ok": ok,
        "format_json": format_json,
        "raw_len": len(raw or ""),
        "raw_preview": (raw or "")[:240],
        "parsed": parsed,
        "valid": valid,
        "reason": reason,
    }


def main() -> int:
    cfg = get_config()
    parser = argparse.ArgumentParser(description="Probe prompt/call strategies for parse-enrichment LLM.")
    parser.add_argument("--model", default=cfg.get("model", "qwen2.5:1.5b"))
    parser.add_argument("--base-url", default=cfg.get("base_url", "http://127.0.0.1:11434"))
    parser.add_argument("--timeout", type=int, default=int(cfg.get("parse_timeout_seconds", 180)))
    parser.add_argument("--text", default=SAMPLE_TEXT, help="Problem text to probe.")
    parser.add_argument("--all-models", action="store_true", help="Probe all local Ollama models from /api/tags.")
    parser.add_argument("--quick", action="store_true", help="Only run minimal_prompt + plain for faster screening.")
    args = parser.parse_args()

    base_rule = {"inputFormat": {"variables": [], "format": "", "expressionConstraints": []}}
    if args.quick:
        cases: List[Dict[str, Any]] = [
            {
                "title": "minimal_prompt + plain",
                "prompt": prompt_minimal(args.text),
                "format_json": False,
                "temperature": 0.1,
            },
        ]
    else:
        cases = [
            {
                "title": "router_prompt + format=json",
                "prompt": build_parse_enrichment_prompt(args.text, base_rule),
                "format_json": True,
                "temperature": 0.1,
            },
            {
                "title": "router_prompt + plain",
                "prompt": build_parse_enrichment_prompt(args.text, base_rule),
                "format_json": False,
                "temperature": 0.1,
            },
            {
                "title": "minimal_prompt + plain",
                "prompt": prompt_minimal(args.text),
                "format_json": False,
                "temperature": 0.1,
            },
            {
                "title": "schema_prompt + plain",
                "prompt": prompt_with_schema(args.text),
                "format_json": False,
                "temperature": 0.0,
            },
            {
                "title": "schema_prompt + format=json",
                "prompt": prompt_with_schema(args.text),
                "format_json": True,
                "temperature": 0.0,
            },
        ]

    def run_for_model(model_name: str) -> Dict[str, Any]:
        results = []
        for c in cases:
            r = run_case(
                title=c["title"],
                base_url=args.base_url,
                model=model_name,
                prompt=c["prompt"],
                timeout=args.timeout,
                format_json=c["format_json"],
                temperature=c["temperature"],
            )
            results.append(r)
        return {
            "model": model_name,
            "results": [
                {
                    "title": r["title"],
                    "ok": r["ok"],
                    "format_json": r["format_json"],
                    "raw_len": r["raw_len"],
                    "valid": r["valid"],
                    "reason": r["reason"],
                    "raw_preview": r["raw_preview"],
                }
                for r in results
            ],
            "best_case": next((r["title"] for r in results if r["valid"]), None),
            "valid_count": sum(1 for r in results if r["valid"]),
        }

    if args.all_models:
        try:
            with urllib.request.urlopen(f"{args.base_url.rstrip('/')}/api/tags", timeout=min(args.timeout, 30)) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            model_names = [m.get("name") for m in (data.get("models") or []) if m.get("name")]
        except Exception as e:
            print(json.dumps({"error": f"failed_to_list_models: {e}"}, ensure_ascii=False, indent=2))
            return 1
        reports = [run_for_model(name) for name in model_names]
        # 优先 valid_count 多，其次第一个可用 case 的 raw_len 更大（粗略）
        reports.sort(key=lambda x: x.get("valid_count", 0), reverse=True)
        summary = {
            "base_url": args.base_url,
            "timeout": args.timeout,
            "quick": args.quick,
            "model_count": len(model_names),
            "reports": reports,
            "best_model": reports[0]["model"] if reports else None,
        }
    else:
        report = run_for_model(args.model)
        summary = {
            "model": args.model,
            "base_url": args.base_url,
            "timeout": args.timeout,
            "quick": args.quick,
            "results": report["results"],
            "best_case": report["best_case"],
        }

    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
