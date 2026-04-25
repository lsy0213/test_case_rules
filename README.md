# 测试用例规则生成系统

基于最新的输入格式规则结构，支持多行输入、复杂约束条件和数据依赖关系。自动分析程序设计问题，生成高质量的测试用例规则（JSON），提高编程教学效率。

## 🚀 快速开始

### 1. 环境要求

- 后端：Python 3.8+、Flask 2.0+（依赖见 `backend/requirements.txt`）
- **混合 NLP（可选）**：`jieba` 在主依赖中；**spaCy** 中文模型置于 `backend/models/zh_core_web_sm`；**M3E** 句向量见 `backend/models/README.md`（`m3e-base`）。解析管线：`preprocessor` → **并行**「启发式正则槽位」与「句法/依存 + 正则增强分支」→ `hybrid_merge` → 约束/M3E → 置信度与 LLM。
- 前端：Node.js 18+、npm / pnpm / yarn（用于运行 Vue3 + Vite 开发环境）

### 2. 数据库配置

系统使用 MySQL 数据库 `test_case_db`。请确保：

1. **安装 MySQL** 并创建数据库：
   ```sql
   CREATE DATABASE test_case_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
   ```

2. **导入数据库结构**（执行完整建表脚本，含 users、roles、user_roles、problems、operation_logs、rule_templates 等）：
   ```bash
   mysql -u root -p test_case_db < backend/db/schema/test_case_db_schema.sql
   ```
   若项目中有 `docs/test_case_db.sql` 也可按需使用。

3. **配置数据库连接**：编辑 `backend/config/settings.py`，修改 `DATABASE_CONFIG['mysql_config']`：
   ```python
   'mysql_config': {
       'host': 'localhost',
       'port': 3306,
       'user': 'root',           
       'password': 'password',    
       'database': 'test_case_db'
   }
   ```

4. **添加规则存储字段**（首次运行会自动添加，或手动执行）：
   ```bash
   mysql -u root -p test_case_db < docs/add_rule_json_column.sql
   ```

5. **初始化用户与角色**（推荐首次部署后执行，会创建默认角色并插入管理员/教师账号，或将明文密码更新为哈希）：
   ```bash
   cd backend && python scripts/init_users.py
   ```
   默认账号：`admin`/`admin123`，`teacher1`/`teacher123` 等（见脚本内 `DEFAULT_USERS`）。

### 3. 安装和启动（开发模式：前后端分离）

项目采用**前后端分离**目录结构：

- 后端代码和相关资源集中在 `backend/` 目录下（`backend/app.py`、`backend/config/`、`backend/core/`、`backend/db/`、`backend/rules/`、`backend/cases/` 等）
- 前端代码在 `frontend/` 目录下（Vue3 + Vite）

请在**项目根目录**下执行：

```bash
# 克隆项目
git clone <repository-url>
cd TestCaseProject

# 1）安装并启动后端（Flask API）
pip install -r backend/requirements.txt
python backend/app.py

# 如需使用管理脚本：
python backend/scripts/manage_system.py --help

# 2）安装并启动前端（Vue3 + Vite）
cd frontend
npm install
npm run dev
```

### 4. 访问系统（开发）

前端开发地址：`http://localhost:5173`  
后端 API：`http://localhost:5000/api/...`（通过 Vite 代理转发）  
探活：`GET http://localhost:5000/api/health`（无需登录，返回 `status: ok`）

**解析较慢时排查**：`/api/analyze` 返回的 `data.parse_timings_ms` 会列出各阶段耗时（毫秒）。若 **`llm_strategy_ms` 占绝大部分**，说明卡在「解析路由」里的 Ollama 调用（置信度低于 `parse_bypass_confidence` 时会 repair/generate）。处理方式：① 将 `LLM_CONFIG` 里 **`parse_bypass_confidence`** 略调高（如 `0.78`～`0.82`）以更多跳过 LLM；② 调低 **`parse_repair_num_predict` / `parse_generate_num_predict`** 缩短单次生成；③ 开发阶段设 **`LLM_PARSE_ENABLED=false`** 完全关闭解析路由里的 LLM。其它项：首次加载 M3E/spaCy/jieba；可设 `DISABLE_M3E=1` 对比。M3E 模型建议放在 `backend/models/m3e-base`。

**当前能力概览**：题目解析（jieba + 并行槽位/句法分支 + M3E + LLM 路由）、规则 JSON 与用例生成、题库与草稿、规则模板与校验记录 API、仪表盘统计；需配置 MySQL 与（可选）本地 LLM / M3E 模型。

**演示账户**：
- 管理员：`admin` / `admin123`
- 教师：`teacher1` / `teacher123`

### 5. 题目描述：原样存储 + 展示端渲染（推荐）

若题目来自爬虫或外站，描述里常带 **Markdown**（`####`、反引号等）和 **LaTeX**（`$$...$$`、`$...$`）。专业做法是：

| 环节 | 建议 |
|------|------|
| **入库 / Excel** | **原封不动保留整段字符串**，不要为「去乱码」而删掉 `$`、`$$` 或转成图片。 |
| **理由** | LaTeX 是通用的数学公式表示；自建题库、导出文档、用 Typora / Obsidian 等打开时都能复用同一份文本。 |
| **本系统** | 数据库 `problems.description` 存 **原始文本**；前端（`frontend`）在展示时用 **Markdown + MathJax 3**（CDN）排版公式。**不在服务端改写**题目正文。若源站用反引号包裹公式（`` `$$N$$` ``），展示前会解包为 `$$N$$`，否则会变成 `<code>` 导致 MathJax 跳过。 |


## 🎯 核心功能

- **智能问题分析**：自动识别问题类型和输入格式
- **多行输入支持**：支持数组、矩阵、图等复杂数据结构
- **约束条件系统**：完善的约束条件识别和验证
- **标准格式规则生成**：生成符合下游测试数据生成模块要求的JSON格式规则
- **表达式约束支持**：支持 SUM、MAX、MIN 等函数约束表达式
- **现代化界面**：响应式Web界面，支持多种设备

## 📋 规则格式说明

本系统生成的规则文件符合标准JSON格式，详见：
- [JSON格式说明](docs/JSON格式说明.md) - 标准规则格式定义
- [表达式约束补充规则](docs/测试数据生成补充规则-表达式约束.md) - 表达式约束语法

规则文件结构：
```json
{
  "problemId": "题目ID",
  "solutionLanguage": "cpp",
  "inputFormat": {
    "type": "structured",
    "variables": [...],
    "format": "{n}\\n{arr}",
    "expressionConstraints": [...]  // 可选
  },
  "testCaseRules": {
    "totalCount": 10,
    "strategies": [...]
  }
}
```

**注意**：本系统负责生成测试用例规则，实际测试数据生成由下游的模块完成。

## 🔄 规则存储与调用

### 存储方式

规则采用**双重存储**策略，**统一使用数字ID**：

1. **文件存储**：保存在项目根目录下的 `rules/` 目录，文件名格式为 `{数字ID}.json`（如 `20.json`）
2. **数据库存储**：保存在 MySQL 的 `problems` 表的 `rule_json` 字段（JSON类型）
   - `problems.id`（自增数字）作为 `problemId`
   - `rule_json` 字段存储完整的标准格式规则JSON

### 关键设计

- **problemId = problems.id**：标准JSON规则中的 `problemId` 字段直接使用数据库的 `id` 字段（数字）
- **统一存储**：所有规则都使用数字ID，不再使用字符串格式（如 "prob_xxx"）

### 测试数据生成模块调用

下游的测试数据生成模块可以通过以下方式获取规则：

**方式1：通过API接口（推荐）**
```http
GET /api/rules/<problemId>
```
其中 `problemId` 可以是数字（如 `20`）或数字字符串（如 `"20"`）

**方式2：直接读取数据库**
```sql
SELECT rule_json FROM problems WHERE id = 20 AND is_active = 1;
```

**方式3：读取文件**
```
rules/20.json
```

### 前端规则管理

- **查看规则**：通过 `/api/problems/<problemId>` 获取完整规则（`problemId` 为数字）
- **修改规则**：通过 `/api/save_rule` 保存修改后的规则（会自动同步到文件和数据库，并更新 `problemId` 为数字ID）
- **规则列表**：通过 `/api/problems` 查看所有规则（返回数字格式的 `problemId`）

### 版本记录接口（前后端约定）

- **主接口（推荐）**：`GET /api/versions`，可选 `problem_id` 查询参数（例如 `/api/versions?problem_id=20`）
- **兼容接口**：`GET /api/problems/<problemId>/versions`（与主接口返回结构一致，便于兼容旧前端调用）
- **版本详情**：`GET /api/versions/<id>`
- **版本回滚**：`POST /api/versions/<id>/rollback`

### 数据库迁移

首次运行会自动添加 `rule_json` 字段，或手动执行：
```bash
mysql -u root -p test_case_db < docs/add_rule_json_column.sql
```

## 🏗️ 项目结构（前后端分离）

根目录仅保留**前端目录**、**后端目录**和**文档**：

```
TestCaseProject/
├── README.md
├── backend/                         # 后端（Flask API、规则生成与用例管理）
│   ├── app.py                       # Flask 主程序（REST API）
│   ├── requirements.txt             # Python 依赖
│   ├── config/
│   │   └── settings.py              # 配置（数据库、路径、端口等）
│   ├── core/
│   │   ├── parsing/                 # 题目解析（jieba、并行槽位、M3E、LLM 路由）
│   │   ├── rule_generator.py        # 规则文件生成（标准 JSON）
│   │   ├── rule_schema.py           # 规则结构校验
│   │   └── …                        # captcha、llm_validator 等
│   ├── db/
│   │   ├── user_db.py               # 用户库（MySQL）
│   │   ├── rule_db.py               # 规则库（MySQL）
│   │   └── models.py
│   ├── src/                         # 问题分析、用例生成、程序执行等模块
│   ├── rules/                       # 规则文件（JSON）
│   ├── cases/                       # 生成的测试用例
│   ├── scripts/
│   │   ├── init_users.py            # 初始化用户脚本
│   │   └── manage_system.py        # 系统管理脚本
│   └── tests/
│       └── test_system.py           # 系统测试
│
├── frontend/                        # 前端（Vue3 + Vite + Element Plus）
│   ├── package.json
│   ├── vite.config.js               # 含 /api 代理到 Flask
│   └── src/
│       ├── main.js
│       ├── App.vue
│       ├── api/http.js
│       ├── assets/styles/           # 全局样式（variables、index.scss）
│       ├── components/               # 公共组件（Hamburger、Breadcrumb）
│       ├── layout/                   # 布局（侧栏 + 顶栏 + 主内容，与 eladmin 一致）
│       ├── router/
│       └── views/
│
└── docs/                            # 文档
    ├── JSON格式说明.md
    ├── test_case_db.sql
    └── ...
```

