from __future__ import annotations

import os
import re
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

from core.parsing.constraint_extractor import RE_STRING_LENGTH_POWER

_NLP = None
_NLP_FAILED = False

_ARRAY_NOUNS = {"整数", "数字", "数", "浮点数"}
_STRING_NOUNS = {"字符串", "单词", "字符"}

# 与槽位填充一致的假阳性过滤
_DEP_FALSE_NAMES = frozenset(
    {"le", "ge", "leq", "geq", "lt", "gt", "neq", "input", "output", "int", "float", "string"}
)
_TYPE_TOKEN_TO_PY = {
    "整数": "int",
    "浮点数": "float",
    "小数": "float",
    "字符串": "string",
    "字符": "string",
    "单词": "string",
}

# 快速匹配「整数 `n`」「一个整数 n」等，避免长题面每句都跑 spaCy
_RE_TYPED_VAR_ASCII = re.compile(
    r"(整数|浮点数|小数|字符串|字符|单词)\s*[`'\"]*\s*([a-zA-Z_][a-zA-Z0-9_]*)",
)


def _normalize_math_vars(text: str) -> str:
    s = text or ""
    s = re.sub(r"`\s*\$\$\s*([a-zA-Z_]\w*)\s*\$\$\s*`", r"`\1`", s)
    s = re.sub(r"\$\$\s*([a-zA-Z_]\w*)\s*\$\$", r"`\1`", s)
    return s


def _load_local_spacy() -> Optional[Any]:
    global _NLP, _NLP_FAILED
    if _NLP_FAILED:
        return None
    if _NLP is not None:
        return _NLP
    try:
        import spacy  # type: ignore

        backend_root = Path(__file__).resolve().parents[2]
        model_dir = backend_root / "models" / "zh_core_web_sm"
        if not model_dir.exists():
            _NLP_FAILED = True
            return None
        _NLP = spacy.load(str(model_dir))
        return _NLP
    except Exception:
        _NLP_FAILED = True
        return None


def extract_array_relation_with_syntax(text: str) -> Optional[Dict[str, str]]:
    """
    句法增强提取：
    - 识别「N 个整数 arr」「N 个数字 A」这类数组关系
    - 返回 {"length": "N", "array_name": "arr", "base_type": "int|float|string"}
    """
    s = _normalize_math_vars(text)
    # 结构兜底：N 个(若干修饰词)整数 arr / N 个数字 A
    m_quick = re.search(
        r"([a-zA-Z_]\w*)\s*个(?:[\u4e00-\u9fa5]{0,8})?(整数|数字|数|浮点数|字符串|字符)\s*([a-zA-Z_]\w*)",
        s,
        re.I,
    )
    if m_quick:
        length_var, core, array_name = m_quick.group(1), m_quick.group(2), m_quick.group(3)
        base_type = "int"
        if core == "浮点数":
            base_type = "float"
        if core in _STRING_NOUNS:
            base_type = "string"
        if length_var != array_name:
            return {"length": length_var, "array_name": array_name, "base_type": base_type}

    nlp = _load_local_spacy()
    if nlp is None:
        return None

    try:
        doc = nlp(s)
    except Exception:
        return None

    tokens = list(doc)
    for i, token in enumerate(tokens):
        core = token.text.strip()
        if core not in (_ARRAY_NOUNS | _STRING_NOUNS):
            continue

        base_type = "int"
        if core == "浮点数":
            base_type = "float"
        if core in _STRING_NOUNS:
            base_type = "string"

        # 在核心名词左侧找长度变量，在右侧找变量名，允许夹杂修饰词。
        length_var = None
        array_name = None

        left_window = "".join(t.text for t in tokens[max(0, i - 8) : i])
        m_len = re.search(r"([a-zA-Z_]\w*)\s*个\s*$", left_window)
        if m_len:
            length_var = m_len.group(1)

        right_window = "".join(t.text for t in tokens[i + 1 : i + 8])
        m_arr = re.search(r"([a-zA-Z_]\w*)", right_window)
        if m_arr:
            array_name = m_arr.group(1)

        if length_var and array_name and length_var != array_name:
            return {"length": length_var, "array_name": array_name, "base_type": base_type}

    return None


def extract_string_scalar_with_syntax(text: str) -> Optional[Dict[str, Any]]:
    """
    识别「一个单词/字符串 … 长度小于 100」类单行标量输入（非数组）。
    返回 {"name": str, "base_type": "string", "range": [min, max]}；失败返回 None。
    """
    s = _normalize_math_vars(text)
    if not re.search(r"(?:一个|1个)\s*(单词|字符串)", s):
        return None
    # 「长度小于 10 的 4 次方」等幂次语义交给 extract_string_length_range
    if RE_STRING_LENGTH_POWER.search(s):
        return None
    # 与「N 个整数 arr」数组句式互斥，避免误伤
    if re.search(
        r"([a-zA-Z_]\w*)\s*个(?:[\u4e00-\u9fa5]{0,8})?(整数|数字|数|浮点数|字符串|字符)\s*([a-zA-Z_]\w*)",
        s,
        re.I,
    ):
        return None

    # 变量名：单词/字符串 后的反引号名，或句中独立 `name`
    var_name: Optional[str] = None
    m_var = re.search(r"(?:单词|字符串)\s*[`$]?([a-zA-Z_]\w*)[`$]?", s)
    if m_var:
        var_name = m_var.group(1)
    if not var_name:
        for tok in re.findall(r"`([a-zA-Z_]\w*)`", s):
            if len(tok) > 1:
                var_name = tok
                break
    if not var_name:
        var_name = "s"

    # 长度上界：优先「小于等于/≤」，再「小于」
    rng: list[int]
    m_le = re.search(r"(?:长度\s*)?(?:小于等于|≤|<=)\s*`?(\d+)`?", s)
    if m_le:
        hi = int(m_le.group(1))
        rng = [1, max(1, hi)]
    else:
        m_lt = re.search(r"(?:长度\s*)?小于\s*`?(\d+)`?", s)
        if m_lt:
            cap = int(m_lt.group(1))
            rng = [1, max(1, cap - 1)]
        else:
            rng = [1, 1000000]

    return {"name": var_name, "base_type": "string", "range": rng}


@lru_cache(maxsize=1024)
def _spacy_scalar_after_type(norm_s: str) -> Tuple[str, str]:
    """
    spaCy 慢路径结果缓存；返回 ('', '') 表示未命中，否则 (name, base_type)。
    norm_s 须为 strip 后的子句。
    """
    nlp = _load_local_spacy()
    if nlp is None:
        return ("", "")
    try:
        doc = nlp(norm_s)
    except Exception:
        return ("", "")
    tokens = list(doc)
    for i, token in enumerate(tokens):
        if token.text not in _TYPE_TOKEN_TO_PY:
            continue
        base = _TYPE_TOKEN_TO_PY[token.text]
        for j in range(i + 1, len(tokens)):
            t2 = tokens[j]
            if t2.is_punct or t2.is_space:
                continue
            w = t2.text.strip()
            if not re.fullmatch(r"[a-zA-Z_]\w*", w):
                continue
            if w.lower() in _DEP_FALSE_NAMES:
                continue
            if len(w) == 1 and w in "ij":
                continue
            return (w, base)
    return ("", "")


def extract_simple_scalar_via_dependency(text: str) -> Optional[Dict[str, Any]]:
    """
    依存句法补充通道：优先正则「类型词 + ASCII 变量名」，未命中再 spaCy（带 LRU 缓存）。
    """
    s = _normalize_math_vars(text or "").strip()
    if not s.strip():
        return None

    m = _RE_TYPED_VAR_ASCII.search(s)
    if m:
        tw, name = m.group(1), m.group(2)
        if name.lower() not in _DEP_FALSE_NAMES and not (len(name) == 1 and name in "ij"):
            base = _TYPE_TOKEN_TO_PY.get(tw, "int")
            return {"name": name, "base_type": base}

    name, base_key = _spacy_scalar_after_type(s)
    if name and base_key:
        return {"name": name, "base_type": base_key}
    return None
