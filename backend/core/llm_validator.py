"""
本地大模型辅助校验

通过 HTTP 调用本地部署的大模型（如 Ollama、Open WebUI、llama.cpp 等 OpenAI 兼容接口），
对「题目描述 + 规则 JSON」做一致性、遗漏约束、格式合理性等辅助检查，返回简短建议与风险点。
"""

from __future__ import annotations

import json
import os
import re
from typing import Any, Dict, List, Optional, Tuple

from db.rule_db import _as_dict

# 优先使用 Ollama 官方 SDK（本地调用更稳定，支持 format='json'）
try:
    import ollama  # type: ignore
except Exception:
    ollama = None

# 使用标准库以不增加依赖；若需更好超时/重试可改为 requests
try:
    import urllib.request
    import urllib.error
    import ssl
except ImportError:
    urllib = None  # type: ignore


def get_config() -> Dict[str, Any]:
    """从 config 和环境变量读取 LLM 配置。"""
    try:
        from ..config.settings import LLM_CONFIG
        base = dict(LLM_CONFIG)
    except Exception:
        base = {}
    parse_def = str(base.get("parse_enabled", True)).lower() in ("1", "true", "yes")
    try:
        thr = float(base.get("parse_confidence_threshold", 0.45))
    except (TypeError, ValueError):
        thr = 0.45
    try:
        parse_to = int(base.get("parse_timeout_seconds", 180))
    except (TypeError, ValueError):
        parse_to = 180
    try:
        bypass_conf = float(base.get("parse_bypass_confidence", 0.76))
    except (TypeError, ValueError):
        bypass_conf = 0.76
    try:
        repair_np = int(base.get("parse_repair_num_predict", 512))
    except (TypeError, ValueError):
        repair_np = 512
    return {
        "base_url": os.environ.get("LLM_BASE_URL", base.get("base_url", "http://127.0.0.1:11434")),
        "model": os.environ.get("LLM_MODEL", base.get("model", "qwen2.5:1.5b")),
        "timeout_seconds": int(os.environ.get("LLM_TIMEOUT", base.get("timeout_seconds", 60))),
        "validation_timeout_seconds": int(
            os.environ.get("LLM_VALIDATION_TIMEOUT", base.get("validation_timeout_seconds", 20))
        ),
        "enabled": os.environ.get("LLM_VALIDATION_ENABLED", str(base.get("enabled", True))).lower() in ("1", "true", "yes"),
        "parse_enabled": os.environ.get("LLM_PARSE_ENABLED", str(parse_def)).lower() in ("1", "true", "yes"),
        "parse_confidence_threshold": float(
            os.environ.get("LLM_PARSE_CONFIDENCE_THRESHOLD", str(thr))
        ),
        "parse_timeout_seconds": int(
            os.environ.get("LLM_PARSE_TIMEOUT", str(parse_to))
        ),
        "parse_bypass_confidence": float(
            os.environ.get("LLM_PARSE_BYPASS_CONFIDENCE", str(bypass_conf))
        ),
        "parse_repair_num_predict": int(
            os.environ.get("LLM_PARSE_REPAIR_NUM_PREDICT", str(repair_np))
        ),
    }


def build_prompt(problem_description: str, rule_json: Dict[str, Any]) -> str:
    """构建发给大模型的提示：题目描述 + 规则摘要，要求模型做一致性/遗漏/格式检查。"""
    desc = (problem_description or "").strip()
    if len(desc) > 500:
        desc = desc[:500] + "\n...(题目描述已截断)"
    inp = _as_dict(rule_json.get("inputFormat"))
    variables = inp.get("variables", [])
    if not isinstance(variables, list):
        variables = []
    compact_vars = []
    for v in variables[:12]:
        if not isinstance(v, dict):
            continue
        compact_vars.append(
            {
                "name": v.get("name"),
                "type": v.get("type"),
                "range": v.get("range") or v.get("elementRange"),
                "length": v.get("length") or v.get("rows"),
            }
        )
    rule_str = json.dumps(
        {
            "variables": compact_vars,
            "format": inp.get("format", ""),
            "expressionConstraints": inp.get("expressionConstraints", [])[:5]
            if isinstance(inp.get("expressionConstraints"), list)
            else [],
        },
        ensure_ascii=False,
        separators=(",", ":"),
    )

    return f"""检查测试用例规则是否明显有问题。请只用中文回答 3 行，每行不超过 35 字。

题面片段：
{desc}

规则摘要：
{rule_str}

按格式输出：
1. 匹配情况：...
2. 格式合理性：...
3. 建议：..."""


def _ssl_context_for_url(url: str):
    ctx = ssl.create_default_context()
    if url.startswith("https"):
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
    return ctx


def _ollama_chat_http(
    base_url: str,
    model: str,
    prompt: str,
    timeout_seconds: int,
    *,
    with_options: bool = False,
    num_predict: Optional[int] = None,
    format_json: bool = False,
    temperature: Optional[float] = None,
) -> Tuple[bool, str, str]:
    """调用 Ollama /api/chat，返回 (是否成功, 文本或错误, 路径标签)。"""
    if urllib is None:
        return False, "当前 Python 环境缺少 urllib，无法调用 Ollama。", "http_chat_plain"
    path_name = "http_chat_options" if with_options else "http_chat_plain"
    try:
        url = f"{base_url.rstrip('/')}/api/chat"
        payload: Dict[str, Any] = {
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            "stream": False,
        }
        options: Dict[str, Any] = {}
        if with_options and num_predict is not None:
            options["num_predict"] = int(num_predict)
        if with_options and temperature is not None:
            options["temperature"] = float(temperature)
        if options:
            payload["options"] = options
        if format_json:
            payload["format"] = "json"
        body = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(url, data=body, method="POST")
        req.add_header("Content-Type", "application/json")
        with urllib.request.urlopen(req, timeout=timeout_seconds, context=_ssl_context_for_url(base_url)) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        text = (data.get("message", {}).get("content") or "").strip()
        return True, text, path_name
    except urllib.error.HTTPError as e:
        try:
            err_body = e.read().decode("utf-8")
        except Exception:
            err_body = str(e)
        return False, f"HTTP {e.code}: {err_body}", path_name
    except urllib.error.URLError as e:
        return False, f"连接失败: {e.reason}", path_name
    except Exception as e:
        return False, str(e), path_name


def _call_ollama_internal(
    base_url: str,
    model: str,
    prompt: str,
    timeout_seconds: int,
    *,
    num_predict: Optional[int] = None,
    format_json: bool = False,
    temperature: Optional[float] = None,
) -> Tuple[bool, str, str]:
    """
    调用 Ollama 风格 API：POST {base_url}/api/generate，body: {"model": "...", "prompt": "...", "stream": false}。
    返回 (成功与否, 模型回复文本)。
    num_predict: 最大生成 token 数（长 JSON 补全时可设 4096）。
    """
    # 首选与 test.py 一致的 /api/chat 调用（不带 options/format），稳定性最高
    ok0, text0, path0 = _ollama_chat_http(
        base_url,
        model,
        prompt,
        timeout_seconds,
        with_options=False,
        num_predict=num_predict,
        format_json=format_json,
        temperature=temperature,
    )
    if ok0 and text0:
        return True, text0, path0
    # 次选：带 options 的 /api/chat
    ok1, text1, path1 = _ollama_chat_http(
        base_url,
        model,
        prompt,
        timeout_seconds,
        with_options=True,
        num_predict=num_predict,
        format_json=format_json,
        temperature=temperature,
    )
    if ok1 and text1:
        return True, text1, path1
    # 最后再尝试 SDK
    if ollama is not None:
        try:
            options: Dict[str, Any] = {}
            if num_predict is not None:
                options["num_predict"] = int(num_predict)
            if temperature is not None:
                options["temperature"] = float(temperature)
            client = ollama.Client(host=base_url.rstrip("/"))
            kwargs: Dict[str, Any] = {
                "model": model,
                "messages": [{"role": "user", "content": prompt}],
                "stream": False,
            }
            if options:
                kwargs["options"] = options
            if format_json:
                kwargs["format"] = "json"
            data = client.chat(**kwargs)
            text = (data.get("message", {}).get("content") or "").strip()
            if text:
                return True, text, "sdk_chat"
        except Exception:
            pass

    # 原生 HTTP（兼容旧路径 /api/generate）
    try:
        url = f"{base_url.rstrip('/')}/api/generate"
        payload: Dict[str, Any] = {"model": model, "prompt": prompt, "stream": False}
        options: Dict[str, Any] = {}
        if num_predict is not None:
            options["num_predict"] = int(num_predict)
        if temperature is not None:
            options["temperature"] = float(temperature)
        if options:
            payload["options"] = options
        body = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(url, data=body, method="POST")
        req.add_header("Content-Type", "application/json")
        with urllib.request.urlopen(req, timeout=timeout_seconds, context=_ssl_context_for_url(base_url)) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            text = (data.get("response") or "").strip()
            return True, text, "http_generate"
    except urllib.error.HTTPError as e:
        try:
            err_body = e.read().decode("utf-8")
        except Exception:
            err_body = str(e)
        return False, f"HTTP {e.code}: {err_body}", "http_generate"
    except urllib.error.URLError as e:
        return False, f"连接失败: {e.reason}", "http_generate"
    except Exception as e:
        return False, str(e), "http_generate"

def call_ollama(
    base_url: str,
    model: str,
    prompt: str,
    timeout_seconds: int,
    *,
    num_predict: Optional[int] = None,
    format_json: bool = False,
    temperature: Optional[float] = None,
) -> Tuple[bool, str]:
    ok, text, _path = _call_ollama_internal(
        base_url,
        model,
        prompt,
        timeout_seconds,
        num_predict=num_predict,
        format_json=format_json,
        temperature=temperature,
    )
    return ok, text


def call_ollama_chat_once(
    base_url: str,
    model: str,
    prompt: str,
    timeout_seconds: int,
) -> Tuple[bool, str, str]:
    """大模型校验用的单次 Ollama chat 调用，避免多路径重试导致页面长时间等待。"""
    ok, text, path_name = _ollama_chat_http(
        base_url,
        model,
        prompt,
        timeout_seconds,
        with_options=False,
    )
    if ok and not text:
        return False, "模型返回空内容，请确认模型可正常响应。", path_name
    return ok, text, path_name


def call_openai_compatible(
    base_url: str,
    model: str,
    prompt: str,
    timeout_seconds: int,
    *,
    max_tokens: int = 1024,
) -> Tuple[bool, str]:
    """
    调用 OpenAI 兼容接口：POST {base_url}/v1/chat/completions，
    body: {"model": "...", "messages": [{"role": "user", "content": "..."}]}。
    """
    url = f"{base_url.rstrip('/')}/v1/chat/completions"
    body = json.dumps({
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": int(max_tokens),
    }).encode("utf-8")
    req = urllib.request.Request(url, data=body, method="POST")
    req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=timeout_seconds, context=_ssl_context_for_url(base_url)) as resp:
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
    timeout_seconds = timeout_seconds or cfg.get("validation_timeout_seconds") or cfg["timeout_seconds"]

    prompt = build_prompt(problem_description, rule_json)
    api_style = infer_api_style(base_url)
    if api_style == "ollama":
        ok, text, used_path = call_ollama_chat_once(base_url, model, prompt, int(timeout_seconds))
    else:
        ok, text = call_openai_compatible(base_url, model, prompt, timeout_seconds)
        used_path = "openai_chat"

    if not ok:
        return {
            "validation_type": "llm",
            "status": "failed",
            "score": 0.0,
            "result_summary": f"调用本地大模型失败：{text}（model={model}）",
            "result_details": {"error": text, "base_url": base_url, "model": model, "used_path": used_path},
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
        "result_details": {"raw_response": text, "model": model, "base_url": base_url, "used_path": used_path},
        "suggestions": suggestions[:5],
    }


# ---------------------------------------------------------------------------
# 解析补全：variables 为空或置信度低时，由 LLM 生成结构化 inputFormat
# ---------------------------------------------------------------------------


def _first_balanced_object_slice(s: str) -> Optional[str]:
    """从首个 `{` 起按字符串规则配对花括号，避免 JSON 字符串内的 `{` `}` 打断深度计数。"""
    start = s.find("{")
    if start < 0:
        return None
    depth = 0
    in_str = False
    esc = False
    for i in range(start, len(s)):
        ch = s[i]
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"':
            in_str = True
            continue
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return s[start : i + 1]
    return None


def _loads_json_dict_maybe_repair(raw: str) -> Optional[Dict[str, Any]]:
    raw = (raw or "").strip()
    if not raw:
        return None
    try:
        obj = json.loads(raw)
        return obj if isinstance(obj, dict) else None
    except json.JSONDecodeError:
        pass
    try:
        import json_repair  # type: ignore

        obj = json_repair.loads(raw)
        return obj if isinstance(obj, dict) else None
    except Exception:
        return None


def extract_json_object(text: str) -> Optional[Dict[str, Any]]:
    """从模型回复中提取单个 JSON 对象：优先 markdown 代码块，再全文；花括号配对时忽略字符串内括号。"""
    if not text or not text.strip():
        return None
    s = text.strip()
    # 自后向前尝试每个 ``` 代码块（通常最后一个最完整）
    for m in reversed(list(re.finditer(r"```(?:json)?\s*([\s\S]*?)```", s, re.I))):
        inner = m.group(1).strip()
        obj = _loads_json_dict_maybe_repair(inner)
        if obj is not None:
            return obj
        chunk = _first_balanced_object_slice(inner)
        if chunk:
            obj = _loads_json_dict_maybe_repair(chunk)
            if obj is not None:
                return obj
    obj = _loads_json_dict_maybe_repair(s)
    if obj is not None:
        return obj
    chunk = _first_balanced_object_slice(s)
    if chunk:
        return _loads_json_dict_maybe_repair(chunk)
    return None


