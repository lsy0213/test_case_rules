# `core/` 说明

## 调用关系（题目解析 → 规则）

```
app.py
  parse_problem()                    # core.parsing
  RuleGenerator.convert_to_standard_format(nlp_result)
```

**`parse_problem`（`parsing/pipeline.py`）内部顺序：**

1. `create_rule_shell` → 空 `input_spec` / `constraints`
2. `stage_jieba_meta` → `nlp_backend.jieba_preprocess`
3. `stage_hanlp_triplets` → `nlp_backend.triplets_from_hanlp`（空则 `triplets_fallback_regex`）
4. `RegexRuleEngine.scan_input_spec` → 正则主通道（`parsing/text_sections.extract_input_format_section_text` 限定「输入格式」段）
5. `engine.extract_constraints` / `extract_expression_constraints`
6. `merge_hanlp_triplets_into_input_spec`
7. `stage_m3e_result` → `nlp_backend.m3e_match_constraints`
8. `append_m3e_constraint_lines`（默认关闭）
9. `build_parsing_steps`

**说明**：jieba 元数据与 `engine.preprocess_text` 用途不同，保留两处预处理。

| 路径 | 说明 |
|------|------|
| `parsing/pipeline.py` | 唯一编排入口 `parse_problem` |
| `parsing/nlp_backend.py` | jieba、HanLP、M3E |
| `parsing/regex_engine.py` | `RegexRuleEngine` |
| `parsing/regex_constraints.py` | 预编译正则 + 约束/表达式抽取 |
| `parsing/text_sections.py` | 「输入格式」段落切分 |
| `rule_generator.py` | `input_spec` → 下游 JSON |
| `rule_schema.py` | 规则 JSON 结构校验 |
| `captcha.py` | 验证码 |
| `llm_validator.py` | LLM 校验 |

详见 **`parsing/README.md`**。
