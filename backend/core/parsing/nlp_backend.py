# core/parsing/nlp_backend.py
"""
jieba / HanLP / M3E 底层实现（由 pipeline.parse_problem 间接使用）。

- jieba：分词 + TF-IDF 关键词（hybrid_meta）
- HanLP：依存三元组 + 正则 fallback
- M3E：约束句模板相似度

本地模型默认路径（相对 backend/）：
  models/hanlp/     HanLP 保存的完整模型目录
  models/m3e-base/  HuggingFace 格式的 M3E 目录

环境变量：DISABLE_HANLP=1  DISABLE_M3E=1 可关闭对应模块。
"""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

# ---------------------------------------------------------------------------
# 约束模板（M3E 匹配）
# ---------------------------------------------------------------------------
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


def resolved_local_model_dir(config_key: str, default_relative: str) -> Optional[Path]:
    """
    解析 HYBRID_NLP_CONFIG 中的本地目录。
    默认：backend/models/<default_relative>（如 hanlp、m3e-base）
    """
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


# ---------------------------------------------------------------------------
# jieba：分词 + 关键词
# ---------------------------------------------------------------------------
def jieba_preprocess(text: str) -> Dict[str, Any]:
    out: Dict[str, Any] = {"available": False, "tokens": [], "keywords": []}
    if not text or not text.strip():
        return out
    try:
        import jieba
        import jieba.analyse

        try:
            import logging

            jieba.setLogLevel(logging.ERROR)
        except Exception:
            pass
        s = text.strip()
        tokens = list(jieba.cut(s))
        keywords = jieba.analyse.extract_tags(s, topK=20, withWeight=False)
        out["available"] = True
        out["tokens"] = tokens
        out["keywords"] = keywords
    except Exception as e:
        out["error"] = str(e)
    return out


# ---------------------------------------------------------------------------
# 正则 fallback 三元组
# ---------------------------------------------------------------------------
_RE_TYPE_VAR = re.compile(
    r"(?:^|[\s，,、；;：])(整数|浮点数|字符串|小数|字符)\s+[`]?([a-zA-Z_]\w*)[`]?",
    re.I,
)
_RE_VAR_IS_TYPE = re.compile(
    r"[`]?([a-zA-Z_]\w*)[`]?\s*(?:为|是|表示)\s*(整数|浮点数|字符串|小数|字符)",
    re.I,
)
_RE_RANGE_INLINE = re.compile(
    r"([+-]?\d+)\s*(?:≤|<=|到|~|-)\s*[`]?([a-zA-Z_]\w*)[`]?\s*(?:≤|<=|到|~|-)\s*([+-]?\d+)",
    re.I,
)


def map_type_cn(cn: str) -> str:
    t = (cn or "").lower()
    if "浮" in t or "小" in t:
        return "float"
    if "字" in t or "串" in t or "符" in t:
        return "string"
    return "int"


def triplets_fallback_regex(text: str) -> List[Dict[str, Any]]:
    triplets: List[Dict[str, Any]] = []
    seen: set = set()
    for m in _RE_TYPE_VAR.finditer(text):
        typ, name = m.group(1), m.group(2)
        key = (name, typ)
        if key in seen:
            continue
        seen.add(key)
        triplets.append(
            {
                "variable": name,
                "type": map_type_cn(typ),
                "range_hint": None,
                "source": "regex_fallback",
                "confidence": 0.55,
            }
        )
    for m in _RE_VAR_IS_TYPE.finditer(text):
        name, typ = m.group(1), m.group(2)
        key = (name, typ)
        if key in seen:
            continue
        seen.add(key)
        triplets.append(
            {
                "variable": name,
                "type": map_type_cn(typ),
                "range_hint": None,
                "source": "regex_fallback",
                "confidence": 0.55,
            }
        )
    for m in _RE_RANGE_INLINE.finditer(text):
        lo, var, hi = m.group(1), m.group(2), m.group(3)
        key = ("range", var, lo, hi)
        if key in seen:
            continue
        seen.add(key)
        triplets.append(
            {
                "variable": var,
                "type": "int",
                "range_hint": f"{lo}..{hi}",
                "source": "regex_range",
                "confidence": 0.7,
            }
        )
    return triplets


# ---------------------------------------------------------------------------
# HanLP
# ---------------------------------------------------------------------------
_hanlp_nlp: Any = None
_HANLP_FAILED = False


def get_hanlp_nlp():
    global _hanlp_nlp, _HANLP_FAILED
    if os.environ.get("DISABLE_HANLP", "").lower() in ("1", "true", "yes"):
        return None
    if _HANLP_FAILED:
        return None
    if _hanlp_nlp is not None:
        return _hanlp_nlp
    try:
        import hanlp

        local = resolved_local_model_dir("hanlp_local_dir", "hanlp")
        if local is not None:
            _hanlp_nlp = hanlp.load(str(local.resolve()))
        else:
            _hanlp_nlp = hanlp.load(hanlp.pretrained.mtl.UD_TOK_POS_LEM_FEA_NER_SRL_DEP_SDP_CON_XLMR_BASE)
    except Exception:
        _HANLP_FAILED = True
        _hanlp_nlp = None
    return _hanlp_nlp


def flatten_hanlp_tokens(doc: Any) -> List[Tuple[str, str]]:
    pairs: List[Tuple[str, str]] = []
    try:
        if doc is None:
            return pairs
        if isinstance(doc, dict):
            toks = doc.get("tok/fine") or doc.get("tok/coarse") or []
            pos = doc.get("pos/ctb") or doc.get("pos/863") or doc.get("pos") or []
            if isinstance(toks, list) and isinstance(pos, list) and len(toks) == len(pos):
                return list(zip(toks, pos))
            sents = doc.get("sentences")
            if isinstance(sents, list):
                for s in sents:
                    if isinstance(s, dict):
                        pairs.extend(flatten_hanlp_tokens(s))
                return pairs
        if hasattr(doc, "tokens"):
            for t in doc.tokens:
                w = getattr(t, "word", None) or getattr(t, "form", None)
                p = getattr(t, "pos", None) or ""
                if w:
                    pairs.append((str(w), str(p)))
    except Exception:
        pass
    return pairs


def triplets_from_hanlp_dep(doc: Any, words: List[str]) -> List[Dict[str, Any]]:
    """尝试从依存弧中找「类型词 → 变量」关系（依赖 HanLP 输出结构）。"""
    out: List[Dict[str, Any]] = []
    type_words = {"整数", "浮点数", "小数", "字符串", "字符", "正整数", "非负整数"}
    try:
        if isinstance(doc, dict):
            dep = doc.get("dep") or doc.get("dep/head")
            if dep is None and "sentences" in doc:
                for s in doc.get("sentences") or []:
                    if isinstance(s, dict):
                        out.extend(triplets_from_hanlp_dep(s, words))
                return out
            # 部分版本：dep 为 (head_idx, rel) 列表
            heads = doc.get("dep/head") or doc.get("head")
            rels = doc.get("dep/rel") or doc.get("rel")
            toks = doc.get("tok/fine") or doc.get("tok/coarse") or words
            if isinstance(heads, list) and isinstance(toks, list) and len(heads) == len(toks):
                for i, w in enumerate(toks):
                    if w not in type_words:
                        continue
                    hi = heads[i]
                    if isinstance(hi, int) and 0 <= hi < len(toks):
                        child = toks[hi]
                        if re.match(r"^[a-zA-Z_]\w*$", str(child)):
                            out.append(
                                {
                                    "variable": str(child),
                                    "type": map_type_cn(str(w)),
                                    "range_hint": None,
                                    "source": "hanlp_dep",
                                    "confidence": 0.82,
                                }
                            )
    except Exception:
        pass
    return out


def merge_triplets(primary: List[Dict[str, Any]], fallback: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    by_var: Dict[str, Dict[str, Any]] = {}
    for t in fallback:
        by_var[t["variable"]] = dict(t)
    for t in primary:
        by_var[t["variable"]] = dict(t)
    return list(by_var.values())


def triplets_from_hanlp(text: str) -> Tuple[List[Dict[str, Any]], Optional[str]]:
    fb = triplets_fallback_regex(text)
    err: Optional[str] = None
    nlp = get_hanlp_nlp()
    if not nlp:
        return fb, "hanlp_unavailable"
    try:
        doc = nlp(text)
    except Exception as e:
        return fb, str(e)
    pairs = flatten_hanlp_tokens(doc)
    if not pairs:
        try:
            if hasattr(doc, "to_dict"):
                pairs = flatten_hanlp_tokens(doc.to_dict())  # type: ignore
        except Exception:
            pass
    triplets: List[Dict[str, Any]] = []
    seen = set()
    type_words = {"整数", "浮点数", "小数", "字符串", "字符", "正整数", "非负整数"}
    # 依存补充
    try:
        raw_doc = doc.to_dict() if hasattr(doc, "to_dict") else doc  # type: ignore
        if isinstance(raw_doc, dict):
            triplets.extend(triplets_from_hanlp_dep(raw_doc, [p[0] for p in pairs]))
    except Exception:
        pass
    # 词性窗口启发式
    i = 0
    while i < len(pairs):
        w, _p = pairs[i]
        if w in type_words:
            for j in range(i + 1, min(i + 6, len(pairs))):
                w2, _p2 = pairs[j]
                if re.match(r"^[a-zA-Z_]\w*$", w2) and w2 not in type_words:
                    key = (w2, w)
                    if key not in seen:
                        seen.add(key)
                        triplets.append(
                            {
                                "variable": w2,
                                "type": map_type_cn(w),
                                "range_hint": None,
                                "source": "hanlp_pos",
                                "confidence": 0.78,
                            }
                        )
                    break
        i += 1
    # 同一变量去重（依存与词性可能重复命中）
    uniq: Dict[str, Dict[str, Any]] = {}
    for t in triplets:
        uniq[t["variable"]] = t
    triplets = list(uniq.values())
    merged = merge_triplets(triplets, fb)
    return merged, err


# ---------------------------------------------------------------------------
# M3E
# ---------------------------------------------------------------------------
_m3e_model: Any = None
_M3E_FAILED = False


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
        if local is not None:
            name = str(local.resolve())
        else:
            name = remote_name
        _m3e_model = SentenceTransformer(name)
    except Exception:
        _M3E_FAILED = True
        _m3e_model = None
    return _m3e_model


def should_skip_sentence_for_m3e(s: str) -> bool:
    """
    过滤 Markdown 标题、样例行等，避免与「第一行输入」等模板误匹配。
    """
    s = s.strip()
    if not s:
        return True
    # Markdown ATX 标题（#### 输入格式 / ##### 输入 等）
    if re.match(r"^\s{0,3}#{1,6}(?:\s|$)", s):
        return True
    # 纯反引号包裹的样例行（如 `3 1`）
    if re.match(r"^`[^`\n]+`$", s):
        return True
    # 仅分隔线
    if re.match(r"^[\s\-_*`=·．。]{3,}$", s):
        return True
    # 过短片段多为小节标题或标签，语义不足
    if len(s) < 10:
        return True
    return False


def m3e_match_constraints(
    text: str,
    templates: Optional[List[str]] = None,
    threshold: float = 0.82,
) -> Dict[str, Any]:
    out: Dict[str, Any] = {
        "available": False,
        "matches": [],
        "threshold": threshold,
    }
    tpls = templates or DEFAULT_CONSTRAINT_TEMPLATES
    model = get_m3e_model()
    if not model or not text.strip():
        return out
    try:
        import numpy as np

        sentences = re.split(r"[。\n；;]+", text)
        sentences = [
            s.strip()
            for s in sentences
            if s.strip() and not should_skip_sentence_for_m3e(s.strip())
        ]
        if not sentences:
            return out
        # 限制句数，避免长文档编码过久
        try:
            from config.settings import HYBRID_NLP_CONFIG

            cap = int(HYBRID_NLP_CONFIG.get("m3e_max_sentences", 48))
        except Exception:
            cap = 48
        if len(sentences) > cap:
            sentences = sentences[:cap]
        emb_t = model.encode(tpls, normalize_embeddings=True)
        emb_s = model.encode(sentences, normalize_embeddings=True)
        sim = np.dot(emb_s, emb_t.T)
        try:
            from config.settings import HYBRID_NLP_CONFIG
            threshold = float(HYBRID_NLP_CONFIG.get("m3e_similarity_threshold", threshold))
        except Exception:
            pass
        matches = []
        for i, sent in enumerate(sentences):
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


