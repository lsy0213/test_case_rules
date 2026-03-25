"""
本地大模型辅助校验

通过 HTTP 调用本地部署的大模型（如 Ollama、Open WebUI、llama.cpp 等 OpenAI 兼容接口），
对「题目描述 + 规则 JSON」做一致性、遗漏约束、格式合理性等辅助检查，返回简短建议与风险点。
"""

from __future__ import annotations

import json
import os
from typing import Any, Dict, List, Optional, Tuple

# 使用标准库以不增加依赖；若需更好超时/重试可改为 requests
try:
    import urllib.request
    import urllib.error
    import ssl
except ImportError:
    urllib = None  # type: ignore


def get_config() -> Dict[str, Any]:
    """从 config 读取 LLM 配置，支持环境变量覆盖。"""
    try:
        from config.settings import LLM_CONFIG
        base = dict(LLM_CONFIG)
    except Exception:
        base = {}
    return {
        "base_url": os.environ.get("LLM_BASE_URL", base.get("base_url", "http://127.0.0.1:11434")),
        "model": os.environ.get("LLM_MODEL", base.get("model", "llama3.2")),
        "timeout_seconds": int(os.environ.get("LLM_TIMEOUT", base.get("timeout_seconds", 60))),
        "enabled": os.environ.get("LLM_VALIDATION_ENABLED", str(base.get("enabled", True))).lower() in ("1", "true", "yes"),
    }


def build_prompt(problem_description: str, rule_json: Dict[str, Any]) -> str:
    """构建发给大模型的提示：题目描述 + 规则摘要，要求模型做一致性/遗漏/格式检查。"""
    # 规则摘要：只取关键字段，避免 token 过长
    summary: Dict[str, Any] = {
        "problemId": rule_json.get("problemId"),
        "inputFormat": {
            "type": rule_json.get("inputFormat", {}).get("type"),
            "variables": rule_json.get("inputFormat", {}).get("variables", []),
            "format": rule_json.get("inputFormat", {}).get("format"),
            "expressionConstraints": rule_json.get("inputFormat", {}).get("expressionConstraints", []),
        },
        "testCaseRules": rule_json.get("testCaseRules"),
    }
    rule_str = json.dumps(summary, ensure_ascii=False, indent=2)

    return f"""你是一个测试用例规则校验助手。请根据下面的「题目描述」和「规则 JSON」做辅助校验，并给出简短结论与建议。

【题目描述】
{problem_description}

【规则 JSON（摘要）】
{rule_str}

请按以下格式回答（用中文，简洁）：
1. 一致性：规则中的变量、范围、约束是否与题目描述一致？若有遗漏或矛盾请指出。
2. 格式与合理性：输入格式、表达式约束是否合理、是否可能无法生成有效数据？
3. 建议：列出 1～3 条具体修改建议（若无问题可写“无明显问题”）。

直接输出上述三点内容，不要输出多余前缀或代码块标记。"""


def call_ollama(base_url: str, model: str, prompt: str, timeout_seconds: int) -> Tuple[bool, str]:
    """
    调用 Ollama 风格 API：POST {base_url}/api/generate，body: {"model": "...", "prompt": "...", "stream": false}。
    返回 (成功与否, 模型回复文本)。
    """
    url = f"{base_url.rstrip('/')}/api/generate"
    body = json.dumps({"model": model, "prompt": prompt, "stream": False}).encode("utf-8")
    req = urllib.request.Request(url, data=body, method="POST")
    req.add_header("Content-Type", "application/json")
    ctx = ssl.create_default_context()
    if base_url.startswith("https"):
        # 本地自签名可忽略证书（仅开发环境建议）
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
    try:
        with urllib.request.urlopen(req, timeout=timeout_seconds, context=ctx) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            text = (data.get("response") or "").strip()
            return True, text
    except urllib.error.HTTPError as e:
        try:
            err_body = e.read().decode("utf-8")
        except Exception:
            err_body = str(e)
        return False, f"HTTP {e.code}: {err_body}"
    except urllib.error.URLError as e:
        return False, f"连接失败: {e.reason}"
    except Exception as e:
        return False, str(e)


def call_openai_compatible(base_url: str, model: str, prompt: str, timeout_seconds: int) -> Tuple[bool, str]:
    """
    调用 OpenAI 兼容接口：POST {base_url}/v1/chat/completions，
    body: {"model": "...", "messages": [{"role": "user", "content": "..."}]}。
    """
    url = f"{base_url.rstrip('/')}/v1/chat/completions"
    body = json.dumps({
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": 1024,
    }).encode("utf-8")
    req = urllib.request.Request(url, data=body, method="POST")
    req.add_header("Content-Type", "application/json")
    ctx = ssl.create_default_context()
    if base_url.startswith("https"):
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
    try:
        with urllib.request.urlopen(req, timeout=timeout_seconds, context=ctx) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            choices = data.get("choices") or []
            if not choices:
                return False, "API 返回无 choices"
            text = (choices[0].get("message", {}).get("content") or "").strip()
            return True, text
    except urllib.error.HTTPError as e:
        try:
            err_body = e.read().decode("utf-8")
        except Exception:
            err_body = str(e)
        return False, f"HTTP {e.code}: {err_body}"
    except urllib.error.URLError as e:
        return False, f"连接失败: {e.reason}"
    except Exception as e:
        return False, str(e)


def infer_api_style(base_url: str) -> str:
    """根据 base_url 或约定推断使用 Ollama 还是 OpenAI 兼容。可通过环境变量 LLM_API_STYLE 强制指定。"""
    style = os.environ.get("LLM_API_STYLE", "").lower()
    if style in ("ollama", "openai"):
        return style
    # 默认 11434 端口视为 Ollama
    if ":11434" in base_url or "11434" in base_url:
        return "ollama"
    return "openai"


def validate_with_llm(
    problem_description: str,
    rule_json: Dict[str, Any],
    *,
    base_url: Optional[str] = None,
    model: Optional[str] = None,
    timeout_seconds: Optional[int] = None,
) -> Dict[str, Any]:
    """
    使用本地大模型对「题目描述 + 规则」做辅助校验。

    返回结构（与现有校验接口对齐）：
    {
        "validation_type": "llm",
        "status": "passed" | "warning" | "failed",
        "score": 0.0~1.0,
        "result_summary": str,
        "result_details": { "raw_response": str, ... },
        "suggestions": [str],
    }
    若未启用或调用失败，status 为 "failed"，result_summary/suggestions 中带错误信息。
    """
    cfg = get_config()
    if not cfg.get("enabled"):
        return {
            "validation_type": "llm",
            "status": "failed",
            "score": 0.0,
            "result_summary": "本地大模型辅助校验未启用（LLM_VALIDATION_ENABLED=false 或 config 中 enabled=False）。",
            "result_details": {"enabled": False},
            "suggestions": ["在 config/settings.py 或环境变量中启用 LLM 校验并配置 base_url、model。"],
        }

    base_url = base_url or cfg["base_url"]
    model = model or cfg["model"]
    timeout_seconds = timeout_seconds or cfg["timeout_seconds"]

    prompt = build_prompt(problem_description, rule_json)
    api_style = infer_api_style(base_url)
    if api_style == "ollama":
        ok, text = call_ollama(base_url, model, prompt, timeout_seconds)
    else:
        ok, text = call_openai_compatible(base_url, model, prompt, timeout_seconds)

    if not ok:
        return {
            "validation_type": "llm",
            "status": "failed",
            "score": 0.0,
            "result_summary": f"调用本地大模型失败：{text}",
            "result_details": {"error": text, "base_url": base_url, "model": model},
            "suggestions": ["请确认本地模型服务已启动（如 Ollama）、base_url 与 model 配置正确，且网络可达。"],
        }

    # 简单启发式：从回复中判断通过/警告/失败
    text_lower = text.lower()
    if "无明显问题" in text or "无问题" in text or "一致" in text and "不" not in text[:50]:
        status = "passed"
        score = 0.85
    elif "建议" in text or "注意" in text or "请检查" in text or "遗漏" in text:
        status = "warning"
        score = 0.6
    else:
        status = "warning"
        score = 0.5

    # 提取简短摘要（取首段或前 200 字）
    summary = text.strip()
    if len(summary) > 300:
        summary = summary[:300].rstrip() + "…"
    # 尝试拆成列表作为 suggestions
    suggestions: List[str] = []
    for line in summary.replace("。", "。\n").split("\n"):
        line = line.strip()
        if line and len(line) > 5 and line not in ("1.", "2.", "3."):
            suggestions.append(line[:200])
    if not suggestions:
        suggestions = [summary[:200] if summary else "已收到模型回复，请查看详情。"]

    return {
        "validation_type": "llm",
        "status": status,
        "score": round(score, 2),
        "result_summary": summary[:500],
        "result_details": {"raw_response": text, "model": model, "base_url": base_url},
        "suggestions": suggestions[:5],
    }
