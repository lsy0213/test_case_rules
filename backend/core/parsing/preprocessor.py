from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Tuple

NOISE_PATTERNS = ("输出格式", "打印出")


def _truncate_before_output_and_samples(text: str) -> str:
    """
    无「输入格式」小标题时的回退扫描区：保留题目描述 + 可能的输入说明，
    截断到输出格式 / 样例 / 说明等段落之前，减少噪声。
    """
    if not text or not text.strip():
        return ""
    s = text.strip()
    m = re.search(r"(?mi)^\s*(?:\*\*|#{1,6}\s*)?输出格式(?:\*\*)?\s*[：:]?", s)
    if not m:
        m = re.search(
            r"(?mi)^\s*(?:\*\*|#{1,6}\s*)?(?:输入输出样例|输入样例|输出样例|输入输出示例|说明|提示|说明提示|数据范围|约束)(?:\*\*)?\s*[：:]?",
            s,
        )
    if m:
        s = s[: m.start()]
    s = re.sub(r"(?:输入输出样例|输入样例|输出样例|输入输出示例|示例).*", "", s, flags=re.IGNORECASE | re.S)
    return strip_trailing_markdown_headers(s.strip())


def normalize_math_symbols(text: str) -> str:
    """
    规范化题面数学写法：
    - `\\( ... \\)`、`\\[ ... \\]`、`$$...$$`、`$...$`：单变量/下标变量收成 `` `name` ``，其余展开为纯文本供约束正则匹配
    - `\\le` / `\\ge` 等转为 Unicode 不等号，避免误识别为变量 `le`，且保留 `1 \\le n \\le 10^5` 结构
    """
    if not text:
        return ""

    def _unwrap_inner(inner: str) -> str:
        t = (inner or "").strip()
        if not t:
            return ""
        if re.fullmatch(r"[a-zA-Z_]\w*", t):
            return f"`{t}`"
        if re.fullmatch(r"[a-zA-Z_]\w*(?:_[a-zA-Z0-9]+)*", t):
            return f"`{t}`"
        return t

    s = text
    s = re.sub(r"\\\((.*?)\\\)", lambda m: _unwrap_inner(m.group(1)), s, flags=re.DOTALL)
    s = re.sub(r"\\\[([\s\S]*?)\\\]", lambda m: _unwrap_inner(m.group(1)), s)

    s = re.sub(r"\\(?:le|leq)\b", "≤", s, flags=re.IGNORECASE)
    s = re.sub(r"\\(?:ge|geq)\b", "≥", s, flags=re.IGNORECASE)
    s = re.sub(r"\\lt\b", "<", s, flags=re.IGNORECASE)
    s = re.sub(r"\\(?:times|cdot|ldots|cdots)\b", " ", s, flags=re.IGNORECASE)

    def repl_display(m: re.Match[str]) -> str:
        inner = (m.group(1) or "").strip()
        if re.fullmatch(r"[a-zA-Z_]\w*", inner):
            return f"`{inner}`"
        if re.fullmatch(r"[a-zA-Z_]\w*(?:_[a-zA-Z0-9]+)*", inner):
            return f"`{inner}`"
        return inner

    s = re.sub(r"\$\$([^$]*)\$\$", repl_display, s)

    # `$10 ^ 5$`、`$10^5$` → `10^5`，便于上界解析（避免整段留在 $ 内）
    s = re.sub(r"\$\s*(\d+)\s*(?:\^|\*\*)\s*(\d+)\s*\$", r"\1^\2", s)

    def repl_inline(m: re.Match[str]) -> str:
        inner = (m.group(1) or "").strip()
        if re.fullmatch(r"[a-zA-Z_]\w*", inner):
            return f"`{inner}`"
        if re.fullmatch(r"[a-zA-Z_]\w*(?:_[a-zA-Z0-9]+)*", inner):
            return f"`{inner}`"
        return inner

    s = re.sub(r"\$([^$]+)\$", repl_inline, s)
    s = re.sub(r"\$([a-zA-Z_]\w*)\$", r"`\1`", s)
    return s


def strip_trailing_markdown_headers(s: str) -> str:
    if not s:
        return s
    s = s.rstrip()
    s = re.sub(r"(?:\n\s*#{1,6}\s*)+$", "", s)
    return s.strip()


def extract_input_format_description(full_description: str) -> str:
    if not full_description or not full_description.strip():
        return ""
    text = full_description.strip()
    section_markers = [
        "输出格式",
        "输入格式",
        "输入输出样例",
        "输入输出",
        "输入样例",
        "输出",
        "输出样例",
        "说明",
        "提示",
        "数据范围",
        "约束",
    ]
    input_fmt = None
    for pat in (
        r"\*\*输入格式\*\*\s*[：:\s\n]*",
        r"#{1,6}\s*输入格式\s*[：:\s\n]*",
        r"输入格式\s*[：:\s]*",
    ):
        input_fmt = re.search(pat, text, re.IGNORECASE | re.MULTILINE)
        if input_fmt:
            break
    if not input_fmt:
        # 无明确「输入格式」标题时：不返回空，避免下游槽位填充完全无文本可扫。
        return _truncate_before_output_and_samples(text)
    start = input_fmt.end()
    rest = text[start:]
    end_pos = len(rest)
    for marker in section_markers:
        candidates: List[int] = []
        if marker == "输出格式":
            for pat in (
                re.escape(marker) + r"\s*[：:\s]*",
                r"\n\s*#{1,6}\s*" + re.escape(marker) + r"\s*[：:\s]*",
                r"\n\s*" + re.escape(marker) + r"\s*[：:\s]*",
                r"\n\s*\*\*" + re.escape(marker) + r"\*\*\s*[：:\s\n]*",
            ):
                m = re.search(pat, rest, re.IGNORECASE)
                if m:
                    candidates.append(m.start())
        else:
            patterns = [r"\n\s*" + re.escape(marker) + r"\s*[：:\s]*"]
            if marker != "输入格式":
                patterns.append(r"\n\s*#{1,6}\s*" + re.escape(marker) + r"\s*[：:\s]*")
            if marker in ("输入样例", "输出样例", "输入输出样例", "说明", "提示"):
                patterns.append(r"\n\s*\*{0,2}\s*" + re.escape(marker) + r"\s*\*{0,2}\s*[：:\s]*")
            for pat in patterns:
                m = re.search(pat, rest, re.IGNORECASE)
                if m:
                    candidates.append(m.start())
        if candidates:
            end_pos = min(end_pos, min(candidates))
    for pat in (
        r"#{1,6}\s*输出\s*[：:\s]*",
        r"\*\*\s*输出\s*样例",
        r"```\s*\n\s*\*\*输入样例",
        r"#{1,6}\s*输入输出样例\d*\s*",
        r"\n\s*\*\*输出格式\*\*",
    ):
        m = re.search(pat, rest, re.IGNORECASE | re.MULTILINE)
        if m and m.start() < end_pos:
            end_pos = m.start()
    return strip_trailing_markdown_headers(rest[:end_pos].strip())


def extract_input_format_section_text(full_description: str) -> str:
    blk = extract_input_format_description(full_description)
    if blk and blk.strip():
        return blk.strip()
    # 与 extract_input_format_description 无标题分支一致：截断后再扫，而非整篇含样例的原文。
    return _truncate_before_output_and_samples(full_description or "")


def extract_input_clauses(text: str) -> List[str]:
    """Extract input-format section and split into short clauses."""
    scan_text = extract_input_format_section_text(text)
    scan_text = normalize_math_symbols(scan_text)
    lines = [ln.strip() for ln in scan_text.split("\n") if ln.strip()]
    clauses: List[str] = []
    for line in lines:
        parts = [p.strip() for p in re.split(r"[。；;]+", line) if p.strip()]
        expanded: List[str] = []
        for p in parts:
            # 「第一行…，第二行…」同一句内多行输入说明，按逗号再切分。
            sub = re.split(r"[，,]\s*(?=第[一二三四五六七八九十百千万0-9]+行)", p)
            if len(sub) == 1:
                # 「…人数，接下来一行…」「…间隔，最后一行…」
                sub = re.split(r"[，,]\s*(?=接下来|最后一行)", p)
            expanded.extend([x.strip() for x in sub if x.strip()])
        parts = expanded or parts
        clauses.extend(parts or [line])
    return clauses


def is_noise_clause(clause: str) -> bool:
    """Filter obvious output-only / formatting-only clauses."""
    if not clause:
        return True
    if any(p in clause for p in NOISE_PATTERNS):
        return True
    if clause.startswith("针对输入") and "输出" in clause:
        return True
    if "整数之间" in clause and "空格" in clause:
        return True
    return False


def preprocess_text_for_steps(text: str, tokens_hint: Optional[List[str]] = None) -> Tuple[str, List[str]]:
    """General text preprocess for parsing_steps display."""
    if not text:
        return "", []
    cleaned = re.sub(r"<[^>]+>", "", text)
    cleaned = re.sub(r"[　\s]+", " ", cleaned).strip()
    # 若上游已完成 jieba 分词（hybrid_meta.jieba.tokens），直接复用，避免重复 cut。
    if tokens_hint:
        return cleaned, [str(t) for t in tokens_hint if str(t).strip()]
    try:
        from config.settings import NLP_CONFIG

        if NLP_CONFIG.get("use_jieba", True):
            import jieba

            return cleaned, list(jieba.cut(cleaned))
    except Exception:
        pass
    plain = cleaned.replace("，", " ").replace("。", " ").replace("、", " ")
    tokens = re.findall(r"[a-zA-Z_]\w*|\d+|[^\s\w]+|[\u4e00-\u9fff]+", plain)
    return plain, tokens


def jieba_preprocess_meta(text: str) -> Dict[str, Any]:
    """Optional jieba metadata for UI/trace, not core parsing dependency."""
    out: Dict[str, Any] = {"available": False, "tokens": [], "keywords": []}
    if not text or not text.strip():
        return out
    try:
        import jieba
        import jieba.analyse

        tokens = list(jieba.cut(text.strip()))
        keywords = jieba.analyse.extract_tags(text.strip(), topK=20, withWeight=False)
        out["available"] = True
        out["tokens"] = tokens
        out["keywords"] = keywords
    except Exception as e:
        out["error"] = str(e)
    return out
