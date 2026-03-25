"""
项目配置文件

包含数据库配置、路径设置、服务器端口等配置信息。
"""

import os
from pathlib import Path

# 后端代码所在目录（backend/）
BACKEND_ROOT = Path(__file__).parent.parent
# 项目根目录（仓库根，与 frontend/、backend/ 同级）
REPO_ROOT = BACKEND_ROOT.parent

# 服务与 Flask
SERVER_CONFIG = {
    'secret_key': os.environ.get('FLASK_SECRET_KEY', 'change-me-in-production'),
    'host': os.environ.get('FLASK_HOST', '0.0.0.0'),
    'port': int(os.environ.get('FLASK_PORT', '5000')),
    'debug': os.environ.get('FLASK_DEBUG', '').lower() in ('1', 'true', 'yes'),
}

# 数据库配置
DATABASE_CONFIG = {
    'mysql_config': {
        'host': 'localhost',
        'port': 3306,
        'user': 'root',
        'password': '123456',  
        'database': 'test_case_db'  
    }
}

# 文件路径配置（规则、用例、静态文件等集中放在 backend/ 目录下）
PATHS = {
    'rules_dir': BACKEND_ROOT / 'rules',
    'cases_dir': BACKEND_ROOT / 'cases',
    'logs_dir': BACKEND_ROOT / 'logs',
    'uploads_dir': BACKEND_ROOT / 'uploads',
    'models_dir': BACKEND_ROOT / 'models',
}



# JWT 配置
JWT_CONFIG = {
    'secret_key': SERVER_CONFIG['secret_key'],  # 生产环境应使用独立密钥
    'algorithm': 'HS256',
    'expire_days': 1
}

# 验证码配置
CAPTCHA_CONFIG = {
    'expire_seconds': 300,  # 5 分钟有效
    'length': 4
}

# 测试用例生成配置
GENERATION_CONFIG = {
    'default_normal_cases': 5,
    'default_boundary_cases': 3,
    'default_exception_cases': 2,
    'max_cases_per_problem': 20,
    'timeout_seconds': 30,
    'max_memory_mb': 512
}

# NLP配置
NLP_CONFIG = {
    'use_jieba': True,
    'use_nltk': False,
    'confidence_threshold': 0.7,
    'max_retry_attempts': 3
}

# 混合解析：jieba + HanLP + M3E，见 core/parsing/nlp_backend.py
# 默认本地目录：backend/models/hanlp 与 backend/models/m3e-base（存在且非空则优先加载）
HYBRID_NLP_CONFIG = {
    'enable_hanlp': True,
    'enable_m3e': True,
    'm3e_model': 'moka-ai/m3e-base',
    'm3e_similarity_threshold': 0.82,
    # M3E 参与编码的最大句数（控制耗时）
    'm3e_max_sentences': 48,
    # 是否把 M3E 命中写入 rule['constraints']（易与 Markdown 标题误匹配，默认关闭）
    'm3e_append_to_constraints': False,
    'm3e_templates': None,
    'hanlp_local_dir': None,
    'm3e_local_dir': None,
}

# 本地大模型辅助校验（Ollama / OpenAI 兼容接口）
LLM_CONFIG = {
    'enabled': True,
    'base_url': 'http://127.0.0.1:11434',  # Ollama 默认；Open WebUI / 其他兼容接口请改此处
    'model': 'llama3.2',
    'timeout_seconds': 60,
}
# 环境变量可覆盖：LLM_BASE_URL, LLM_MODEL, LLM_TIMEOUT, LLM_VALIDATION_ENABLED, LLM_API_STYLE(ollama|openai)

# 规则文件配置
RULE_CONFIG = {
    'auto_generate': True,
    'validate_schema': True,
    'backup_existing': True,
    'version_control': True
}

# 日志配置
LOG_CONFIG = {
    'level': 'INFO',
    'format': '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    'file': PATHS['logs_dir'] / 'app.log',
    'max_size': 10 * 1024 * 1024,  # 10MB
    'backup_count': 5
}

# 确保必要目录存在
def ensure_directories():
    """确保所有必要的目录存在"""
    for path in PATHS.values():
        path.mkdir(parents=True, exist_ok=True)
    
    # 创建日志目录
    PATHS['logs_dir'].mkdir(parents=True, exist_ok=True)

# 初始化配置
ensure_directories()
