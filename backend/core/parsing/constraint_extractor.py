import math
import os
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

RE_STRING_LENGTH_POWER = re.compile(r"长度\s*小于\s*(\d+)\s*的\s*(\d+)\s*次方", re.I)
RE_EXPRESSION_CONSTRAINT = re.compile(
    r"(?:要求|需要|约束).*?[`]?([a-zA-Z_]\w*)[`]?\s*([+\-*/])\s*[`]?([a-zA-Z_]\w*)[`]?\s*[=＝=]\s*(\d+)",
    re.I,
)
RE_FUNC_EXPRESSION = re.compile(
    r"[`]?(SUM|MAX|MIN|COUNT|AVG)\s*\([`]?([a-zA-Z_]\w*)[`]?\s*\)[`]?\s*(>=|<=|>|<|==|!=)\s*(\d+)",
    re.I,
)
RE_COMPOUND_EXPRESSION = re.compile(
    r"[`]?MAX\s*\([`]?([a-zA-Z_]\w*)[`]?\s*\)\s*-\s*MIN\s*\([`]?([a-zA-Z_]\w*)[`]?\s*\)[`]?\s*(>=|<=|>|<|==|!=)\s*(\d+)",
    re.I,
)
RE_STRING_CHARSET_CONSTRAINT = re.compile(
    r"[`]?([a-zA-Z_]\w*)[`]?\s*\[\s*[a-zA-Z_]\w*\s*\]\s*(?:为|是)\s*[\"'`]?([a-zA-Z0-9])[\"'`]?\s*(?:或|\||/|,|，)\s*[\"'`]?([a-zA-Z0-9])[\"'`]?",
    re.I,
)
# 边界：必须先匹配 10^5 / 2*10^5 等，再匹配裸整数，否则 10^5 会被截成 10。
_BOUND_NUM = (
    r"(?:"
    r"\d+\s*\*\s*10\s*(?:\^|\*\*)\s*\d+"  # 2*10^5
    r"|\d+\s*\\times\s*10\s*(?:\^|\*\*)\s*\d+"  # 2 \times 10^5
    r"|\d+\s*(?:\^|\*\*)\s*\d+"  # 10^5, 2^20
    r"|[+-]?(?:\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)"  # 1e9、42
    r")"
)
RE_RANGE = re.compile(
    rf"(?P<lo>{_BOUND_NUM})\s*(?:≤|<=|小于等于|<|\\le)\s*(?P<var>[a-zA-Z_]\w*)\s*(?:≤|<=|小于等于|<|\\le)\s*(?P<hi>{_BOUND_NUM})",
    re.I,
)
RE_CHAINED_RANGE = re.compile(
    rf"(?P<lo>{_BOUND_NUM})\s*(?:≤|<=|小于等于|<|\\le)\s*(?P<v1>[a-zA-Z_]\w*)\s*(?:≤|<=|小于等于|<|\\le)\s*(?P<v2>[a-zA-Z_]\w*)\s*(?:≤|<=|小于等于|<|\\le)\s*(?P<hi>{_BOUND_NUM})",
    re.I,
)


def parse_numeric_bound(raw: str) -> Optional[int]:
    """
    将题面边界串转为 int：支持 1e9、10^5、10**5、2\\times10^5 等。
    失败时返回 None（避免 eval 任意代码）。
    """
    if not raw:
        return None
    s = raw.strip()
    s = re.sub(r"\s+", "", s)
    s = s.replace("×", "*")
    s = re.sub(r"\\times", "*", s, flags=re.I)

    m = re.fullmatch(r"(\d+)\*10(?:\^|\*\*)(\d+)", s, re.I)
    if m:
        try:
            return int(m.group(1)) * (10 ** int(m.group(2)))
        except (ValueError, OverflowError):
            return None

    m = re.fullmatch(r"10(?:\^|\*\*)(\d+)", s, re.I)
    if m:
        try:
            return 10 ** int(m.group(1))
        except (ValueError, OverflowError):
            return None

    m = re.fullmatch(r"(\d+)(?:\^|\*\*)(\d+)", s, re.I)
    if m:
        try:
            b, e = int(m.group(1)), int(m.group(2))
            if e > 64:
                return None
            return b**e
        except (ValueError, OverflowError):
            return None

    try:
        v = float(s)
        if not math.isfinite(v):
            return None
        return int(v) if abs(v - int(v)) < 1e-9 else int(v)
    except ValueError:
        return None
RE_CONSTRAINT_ELEM = re.compile(r"([+-]?\d+)[\s,到至\-]+([+-]?\d+).*?(元素|arr|a\[i\]|a_i)", re.I)

DEFAULT_CONSTRAINT_TEMPLATES: List[str] = [
    "1≤X≤1000",
    "X的取值范围在1到N之间",
    "不超过100",
    "不小于0",
    "正整数",
    "非负整数",
    "多组数据",
    "每组数据",
    "第一行输入",
    "数据范围",
    "保证数据随机",
    "所有数互不相同",
    "模1000000007",
    "答案对998244353取模",
]

_m3e_model: Any = None
_M3E_FAILED = False


def extract_constraints(text: str) -> List[str]:
    cons: List[str] = []
    seen: set[str] = set()

    def add_cons(line: str) -> None:
        key = (line or "").strip()
        if not key or key in seen:
            return
        seen.add(key)
        cons.append(key)

    for m in RE_CHAINED_RANGE.finditer(text):
        lo = parse_numeric_bound(m.group("lo"))
        hi = parse_numeric_bound(m.group("hi"))
        v1 = m.group("v1")
        v2 = m.group("v2")
        if lo is not None and hi is not None:
            add_cons(f"{lo} ≤ {v1} ≤ {hi}")
            add_cons(f"{lo} ≤ {v2} ≤ {hi}")
        else:
            add_cons(f"{m.group('lo')} ≤ {v1} ≤ {m.group('hi')}")
            add_cons(f"{m.group('lo')} ≤ {v2} ≤ {m.group('hi')}")
        add_cons(f"{v1} ≤ {v2}")

    for m in RE_RANGE.finditer(text):
        lo = parse_numeric_bound(m.group("lo"))
        hi = parse_numeric_bound(m.group("hi"))
        var = m.group("var")
        if lo is not None and hi is not None:
            add_cons(f"{lo} ≤ {var} ≤ {hi}")
        else:
            add_cons(f"{m.group('lo')} ≤ {var} ≤ {m.group('hi')}")
    for m in RE_CONSTRAINT_ELEM.finditer(text):
        add_cons(f"{m.group(1)} ≤ 元素 ≤ {m.group(2)}")
    return cons


def apply_expression_range_inference(rule: Dict[str, Any]) -> None:
    expr_list = rule.get("expressionConstraints") or []
    for ec in expr_list:
        expr = ec.get("expression") or ""
        m = re.match(
            r"^([a-zA-Z_]\w*)\s*(>=|>)\s*([+-]?\d+)\s*&&\s*\1\s*(<=|<)\s*([+-]?\d+)$",
            expr.strip(),
        )
        if m:
            var_name = m.group(1)
            lo_op, lo_raw = m.group(2), m.group(3)
            hi_op, hi_raw = m.group(4), m.group(5)
            try:
                lo = int(lo_raw)
                hi = int(hi_raw)
            except ValueError:
                continue
            if lo_op == ">":
                lo += 1
            if hi_op == "<":
                hi -= 1
            if lo > hi:
                continue
            target_range = [lo, hi]
            for spec in rule.get("input_spec", []):
                for var in spec.get("variables", []):
                    if var.get("name") == var_name and var.get("type") in ("int", "integer"):
                        var["range"] = target_range
            continue

        m = re.match(
            r"^([a-zA-Z_]\w*)\s*(<=|<)\s*([+-]?\d+)\s*&&\s*\1\s*(>=|>)\s*([+-]?\d+)$",
            expr.strip(),
        )
        if m:
            var_name = m.group(1)
            hi_op, hi_raw = m.group(2), m.group(3)
            lo_op, lo_raw = m.group(4), m.group(5)
            try:
                lo = int(lo_raw)
                hi = int(hi_raw)
            except ValueError:
                continue
            if lo_op == ">":
                lo += 1
            if hi_op == "<":
                hi -= 1
            if lo > hi:
                continue
            target_range = [lo, hi]
            for spec in rule.get("input_spec", []):
                for var in spec.get("variables", []):
                    if var.get("name") == var_name and var.get("type") in ("int", "integer"):
                        var["range"] = target_range
            continue

        m = re.match(r"^([a-zA-Z_]\w*)\s*\+\s*([a-zA-Z_]\w*)\s*==\s*(\d+)$", expr.strip())
        if not m:
            continue
        var1, var2, k_str = m.group(1), m.group(2), m.group(3)
        try:
            k = int(k_str)
        except ValueError:
            continue
        target_range = [0, k]
        for spec in rule.get("input_spec", []):
            for var in spec.get("variables", []):
                if var.get("name") in (var1, var2) and var.get("type") in ("int", "integer"):
                    var["range"] = target_range


def expression_to_chinese_description(expression: str) -> str:
    e = expression.strip()
    m = re.match(
        r"MAX\s*\(\s*([a-zA-Z_]\w*)\s*\)\s*-\s*MIN\s*\(\s*([a-zA-Z_]\w*)\s*\)\s*(>=|<=|>|<|==|!=)\s*(\d+)",
        e,
        re.I,
    )
    if m:
        op, val = m.group(3), m.group(4)
        op_desc = {"<=": "不超过", "<": "小于", ">=": "不少于", ">": "大于", "==": "等于", "!=": "不等于"}
        return f"数组最大值和最小值差{op_desc.get(op, op)}{val}"

    m = re.match(r"SUM\s*\(\s*([a-zA-Z_]\w*)\s*\)\s*(>=|<=|>|<|==|!=)\s*(\d+)", e, re.I)
    if m:
        op, val = m.group(2), m.group(3)
        if op in (">=", ">"):
            return f"数组元素和必须{'大于等于' if op == '>=' else '大于'}{val}"
        if op in ("<=", "<"):
            return f"数组元素和{'不超过' if op == '<=' else '小于'}{val}"
        return f"数组元素和{op}{val}"

    m = re.match(r"COUNT\s*\(\s*([a-zA-Z_]\w*)\s*\)\s*(>=|<=|>|<|==|!=)\s*(\d+)", e, re.I)
    if m:
        op, val = m.group(2), m.group(3)
        op_desc = {"<=": "不超过", "<": "小于", ">=": "不少于", ">": "大于", "==": "等于", "!=": "不等于"}
        return f"元素个数{op_desc.get(op, op)}{val}"

    m = re.match(r"AVG\s*\(\s*([a-zA-Z_]\w*)\s*\)\s*(>=|<=|>|<|==|!=)\s*(\d+)", e, re.I)
    if m:
        op, val = m.group(2), m.group(3)
        op_desc = {">=": "不少于", ">": "大于", "<=": "不超过", "<": "小于"}
        return f"数组平均值{op_desc.get(op, op)}{val}"

    m = re.match(r"(MIN|MAX)\s*\(\s*([a-zA-Z_]\w*)\s*\)\s*(>=|<=|>|<|==|!=)\s*(\d+)", e, re.I)
    if m:
        fn, op, val = m.group(1), m.group(3), m.group(4)
        name = "最小值" if fn.upper() == "MIN" else "最大值"
        op_desc = {">=": "不少于", ">": "大于", "<=": "不超过", "<": "小于"}
        return f"数组{name}{op_desc.get(op, op)}{val}"

    m = re.match(r"([a-zA-Z_]\w*)\s*\+\s*([a-zA-Z_]\w*)\s*==\s*(\d+)", e)
    if m:
        return f"{m.group(1)} 与 {m.group(2)} 之和为 {m.group(3)}"
    return e


def extract_expression_constraints(text: str) -> List[Dict[str, str]]:
    expression_constraints: List[Dict[str, str]] = []
    compound_spans: List[Tuple[int, int]] = []
    seen: set[str] = set()

    def add_expr(expression: str, description: str) -> None:
        key = expression.strip()
        if not key or key in seen:
            return
        seen.add(key)
        expression_constraints.append({"expression": expression, "description": description})

    for m in RE_CHAINED_RANGE.finditer(text):
        lo_raw = m.group("lo")
        hi_raw = m.group("hi")
        lo = parse_numeric_bound(lo_raw)
        hi = parse_numeric_bound(hi_raw)
        v1 = m.group("v1")
        v2 = m.group("v2")
        lo_s = str(lo) if lo is not None else lo_raw.strip()
        hi_s = str(hi) if hi is not None else hi_raw.strip()
        add_expr(f"{v1} >= {lo_s} && {v1} <= {hi_s}", f"{v1} 的取值范围为 [{lo_s}, {hi_s}]")
        add_expr(f"{v2} >= {lo_s} && {v2} <= {hi_s}", f"{v2} 的取值范围为 [{lo_s}, {hi_s}]")
        add_expr(f"{v1} <= {v2}", f"{v1} 不大于 {v2}")

    for m in RE_EXPRESSION_CONSTRAINT.finditer(text):
        expression = f"{m.group(1)} {m.group(2)} {m.group(3)} == {m.group(4)}"
        add_expr(expression, expression_to_chinese_description(expression))

    for m in RE_COMPOUND_EXPRESSION.finditer(text):
        compound_spans.append((m.start(), m.end()))
        expression = f"MAX({m.group(1)}) - MIN({m.group(2)}) {m.group(3)} {m.group(4)}"
        add_expr(expression, expression_to_chinese_description(expression))

    def inside_compound(start: int, end: int) -> bool:
        for s, e in compound_spans:
            if (start >= s and end <= e) or not (end <= s or start >= e):
                return True
        return False

    for m in RE_FUNC_EXPRESSION.finditer(text):
        if inside_compound(m.start(), m.end()):
            continue
        expression = f"{m.group(1)}({m.group(2)}) {m.group(3)} {m.group(4)}"
        add_expr(expression, expression_to_chinese_description(expression))

    # 字符集约束：如 s[i] 为 'a' 或 'b'
    for m in RE_STRING_CHARSET_CONSTRAINT.finditer(text):
        var_name = m.group(1)
        c1, c2 = m.group(2), m.group(3)
        charset = sorted({c1, c2})
        expression = f"ALL_CHARS_IN_SET({var_name}, {charset})"
        add_expr(expression, f"{var_name} 仅包含字符 {charset[0]} 和 {charset[1]}")
    return expression_constraints


def resolved_local_model_dir(config_key: str, default_relative: str) -> Optional[Path]:
    try:
        from config.settings import BACKEND_ROOT, HYBRID_NLP_CONFIG
    except Exception:
        return None
    raw = HYBRID_NLP_CONFIG.get(config_key)
    if raw is None or raw == "":
        candidate = BACKEND_ROOT / "models" / default_relative
    else:
        candidate = Path(raw)
        if not candidate.is_absolute():
            candidate = BACKEND_ROOT / candidate
    try:
        if candidate.is_dir() and any(candidate.iterdir()):
            return candidate
    except OSError:
        pass
    return None


def get_m3e_model():
    global _m3e_model, _M3E_FAILED
    if os.environ.get("DISABLE_M3E", "").lower() in ("1", "true", "yes"):
        return None
    if _M3E_FAILED:
        return None
    if _m3e_model is not None:
        return _m3e_model
    try:
        from sentence_transformers import SentenceTransformer

        try:
            from config.settings import HYBRID_NLP_CONFIG

            remote_name = HYBRID_NLP_CONFIG.get("m3e_model", "moka-ai/m3e-base")
        except Exception:
            remote_name = "moka-ai/m3e-base"
        local = resolved_local_model_dir("m3e_local_dir", "m3e-base")
        name = str(local.resolve()) if local is not None else remote_name
        _m3e_model = SentenceTransformer(name)
    except Exception:
        _M3E_FAILED = True
        _m3e_model = None
    return _m3e_model


def _should_skip_sentence_for_m3e(s: str) -> bool:
    s = s.strip()
    if not s:
        return True
    if re.match(r"^\s{0,3}#{1,6}(?:\s|$)", s):
        return True
    if re.match(r"^`[^`\n]+`$", s):
        return True
    if re.match(r"^[\s\-_*`=·．。]{3,}$", s):
        return True
    return len(s) < 10


def m3e_match_constraints(
    text: str,
    templates: Optional[List[str]] = None,
    threshold: float = 0.82,
    max_sentences_cap: Optional[int] = None,
) -> Dict[str, Any]:
    out: Dict[str, Any] = {"available": False, "matches": [], "threshold": threshold}
    tpls = templates or DEFAULT_CONSTRAINT_TEMPLATES
    model = get_m3e_model()
    if not model or not text.strip():
        return out
    try:
        import numpy as np

        sents = re.split(r"[。\n；;]+", text)
        sents = [s.strip() for s in sents if s.strip() and not _should_skip_sentence_for_m3e(s.strip())]
        if not sents:
            return out
        try:
            from config.settings import HYBRID_NLP_CONFIG

            cap = int(HYBRID_NLP_CONFIG.get("m3e_max_sentences", 20))
            threshold = float(HYBRID_NLP_CONFIG.get("m3e_similarity_threshold", threshold))
        except Exception:
            cap = 20
        if max_sentences_cap is not None:
            cap = min(cap, int(max_sentences_cap))
        if len(sents) > cap:
            sents = sents[:cap]
        emb_t = model.encode(tpls, normalize_embeddings=True)
        emb_s = model.encode(sents, normalize_embeddings=True)
        sim = np.dot(emb_s, emb_t.T)
        matches = []
        for i, sent in enumerate(sents):
            row = sim[i]
            j = int(np.argmax(row))
            score = float(row[j])
            if score >= threshold:
                matches.append(
                    {
                        "sentence": sent[:200],
                        "template": tpls[j],
                        "similarity": round(score, 4),
                        "source": "m3e",
                    }
                )
        out["available"] = True
        out["matches"] = matches
    except Exception as e:
        out["error"] = str(e)
    return out


class ConstraintExtractor:
    def extract_constraints(self, text: str) -> List[str]:
        return extract_constraints(text)

    def extract_expression_constraints(self, text: str) -> List[Dict[str, str]]:
        return extract_expression_constraints(text)

    def apply_expression_range_inference(self, rule: Dict[str, Any]) -> None:
        apply_expression_range_inference(rule)

    def m3e_match_constraints(
        self,
        text: str,
        templates: Optional[List[str]] = None,
        threshold: float = 0.82,
        max_sentences_cap: Optional[int] = None,
    ) -> Dict[str, Any]:
        return m3e_match_constraints(
            text,
            templates=templates,
            threshold=threshold,
            max_sentences_cap=max_sentences_cap,
        )
