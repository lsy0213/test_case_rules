# core/parsing/text_sections.py
"""题目 Markdown/小节切分：供解析正则与规则生成共用。"""
from __future__ import annotations

import re


def strip_trailing_markdown_headers(s: str) -> str:
    """去掉末尾误并入的 Markdown ATX 标题（如 #### 输出格式 前的 ####）。"""
    if not s:
        return s
    s = s.rstrip()
    s = re.sub(r"(?:\n\s*#{1,6}\s*)+$", "", s)
    return s.strip()


def extract_input_format_description(full_description: str) -> str:
    """
    从题目全文描述中提取「输入格式」与「输出格式」之间的文字，作为 inputFormat.description。
    若没有「输出格式」，则取「输入格式」之后到下一个常见小节标题（如 输入输出样例、说明、提示）或结尾。
    """
    if not full_description or not full_description.strip():
        return ""
    text = full_description.strip()
    section_markers = [
        "输出格式",
        "输入输出样例",
        "输入输出",
        "样例",
        "说明",
        "提示",
        "数据范围",
        "约束",
    ]
    input_fmt = re.search(r"输入格式\s*[：:\s]*", text, re.IGNORECASE)
    if not input_fmt:
        return ""
    start = input_fmt.end()
    rest = text[start:]
    end_pos = len(rest)
    for marker in section_markers:
        if marker == "输出格式":
            m = re.search(re.escape(marker) + r"\s*[：:\s]*", rest, re.IGNORECASE)
        else:
            m = re.search(r"\n\s*" + re.escape(marker) + r"\s*[：:\s]*", rest, re.IGNORECASE)
        if m and m.start() < end_pos:
            end_pos = m.start()
    desc = rest[:end_pos].strip()
    return strip_trailing_markdown_headers(desc)


def extract_input_format_section_text(full_description: str) -> str:
    """
    与 inputFormat.description 同源范围：仅「输入格式」小节内的正文，供正则引擎扫描 input_spec。
    有小节时避免把「输出格式」下的「一个整数。」等误当作输入变量。
    无「输入格式」标题时退回全文（兼容旧题）。
    """
    blk = extract_input_format_description(full_description)
    if blk and blk.strip():
        return blk.strip()
    return (full_description or "").strip()
