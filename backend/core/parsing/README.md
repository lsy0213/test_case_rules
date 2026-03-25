# `core.parsing` 题目解析

```python
from core.parsing import parse_problem
```

## 流程（单一路径）

`jieba` 元数据 → `HanLP` 三元组（或正则 fallback）→ **正则** `input_spec` / 约束 / 表达式 → **合并**三元组 → **M3E** → `parsing_steps` + `confidence`。

`parse_problem` 为唯一对外入口；`app.py` 再调用 `RuleGenerator.convert_to_standard_format` 得到标准规则 JSON。

## 文件（均在 `parsing/` 下，无单独 `regex/` 子目录）

| 文件 | 职责 |
|------|------|
| `pipeline.py` | `parse_problem`、阶段函数、`merge_*`、`build_parsing_steps` |
| `nlp_backend.py` | jieba / HanLP / M3E |
| `regex_engine.py` | `RegexRuleEngine`：扫描输入、调用约束抽取 |
| `regex_constraints.py` | 预编译正则 + 范围/表达式约束抽取 |
| `text_sections.py` | 「输入格式」段落切分（与 `rule_generator` 共用） |

## 性能（不改变流程）

- 服务启动时后台预热 HanLP / M3E（`app.py`）。
- `HYBRID_NLP_CONFIG['m3e_max_sentences']` 限制 M3E 编码句数。

模型目录见 `backend/models/README.md`。

## 测试

```bash
cd backend
pytest tests/test_pipeline.py
```
