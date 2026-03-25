# 本地模型目录 `backend/models/`

程序**优先**从下列目录加载；目录**存在且非空**则不再联网下载。

| 目录 | 用途 |
|------|------|
| **`hanlp/`** | HanLP 多任务模型（与代码中 `hanlp.load(...)` 兼容的完整目录） |
| **`m3e-base/`** | M3E 句向量（HuggingFace / sentence-transformers 格式，含 `config.json` 与权重） |

配置见 `backend/config/settings.py` 的 `HYBRID_NLP_CONFIG`：`hanlp_local_dir` / `m3e_local_dir` 留空即使用上表默认路径。

---

## M3E

推荐使用 `huggingface_hub` 或 `git clone` 下载到 `m3e-base/`。若使用 **Git LFS**，请确保已 `git lfs pull` 拉取权重文件（如 `pytorch_model.bin` 或 `*.safetensors`），否则 `SentenceTransformer` 会报错。

---

## HanLP

将 HanLP 首次在线下载后的**整包模型目录**（或 `hanlp.load` 可识别的目录）复制到 **`hanlp/`**。

---

## 验证

```bash
cd backend
python -c "from core.parsing.nlp_backend import get_hanlp_nlp, get_m3e_model; print(get_hanlp_nlp()); print(get_m3e_model())"
# 端到端解析（jieba → HanLP → 正则 → M3E）
python -c "from core.parsing import parse_problem; print(parse_problem('t','输入一个整数 n')['confidence'])"
```

大文件勿提交 Git；见仓库根目录 `.gitignore`。
