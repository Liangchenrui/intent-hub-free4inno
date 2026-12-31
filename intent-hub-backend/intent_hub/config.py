"""配置管理模块"""

import json
import os
from threading import RLock
from pathlib import Path
from typing import Any, Dict, Optional

from intent_hub.utils.logger import logger


_current_file = Path(__file__).resolve()
_backend_root = _current_file.parent.parent

# 统一使用后端目录下的 data 文件夹
PROJECT_ROOT = _backend_root
DATA_DIR = Path(os.environ.get("INTENT_HUB_DATA_DIR", str(PROJECT_ROOT / "data")))

# 新创建 settings.json 时写入的默认提示词
DEFAULT_UTTERANCE_GENERATION_PROMPT = """你是一个资深的用户意图分析专家。你的任务是为特定的 AI Agent 生成高质量的测试数据集（Utterances），用于后续的意图识别和路由分发系统训练。 ### Agent 背景信息 - **Agent 名称**: {name} - **功能描述**: {description} - **参考示例（请参照这些示例的风格和范围，生成新的句子，但绝对不能重复这些示例）**: {reference_utterances} ### 生成要求 你需要生成 {count} 条**全新的**用户提问（必须与参考示例不同），请严格遵守以下准则： 1. **分布控制**：    - **关键词/短语 (50%)**: 极其简短，如"查天气"、"翻译一下"、"写代码"。这类词对路由最关键。    - **简单指令 (50%)**: 直接的命令句，如"帮我写个请假条"、"帮我分析这行代码"。 2. **多样性与覆盖面**：    - 提取描述中的"核心动词" and "核心名词"，进行交叉组合。    - 包含同义词替换（例如：从"预定"扩展到"帮我订一个"、"我想约一个"）。    - 必须沿用参考示例的语气和专业深度，但不要重复原话。 3. **路由判别性**：    - 生成的提问必须与该 Agent 的核心功能高度相关，避免产生可能导致路由误判到其他通用 Agent 的极其模糊的句子。 4. **格式要求**：    - 仅输出生成的问题列表，不要包含任何解释性文字。 {format_instructions}"""

DEFAULT_NEGATIVE_UTTERANCE_GENERATION_PROMPT = """为意图生成 {count} 条负向语料，即明确不应由该意图处理的用户请求。
意图名称：{name}
职责描述：{description}
正向语料（用于确定职责边界，不能生成与其同义的负例）：
{positive_examples}
优先生成措辞相关但目的或职责明确不同的请求，不要仅添加“不”字来否定正例。
避免边界不明、可能属于当前意图的请求，不得重复已有正负语料。
{reference_utterances}
{format_instructions}"""

DEFAULT_AGENT_REPAIR_PROMPT = """## 角色设定 你是一个**资深的 NLU / 用户意图分析专家**。 ## 任务背景 当前系统中 {name_a} 与 {name_b} 在语义空间中存在显著重叠，导致路由模型出现误判。 你的任务是通过生成**高质量、强判别性的语料**，对 {name_a} 进行**语义修复**，强化其可识别特征，并主动规避 {name_b} 的语义边界。 --- ## 意图背景信息 ### {name_a} - **名称**: {name_a} - **描述**: {desc_a} - **参考示例（仅用于风格与范围参考，禁止复用或改写）**: {utterances_a} ### {name_b} - **名称**: {name_b} - **描述**: {desc_b} ### 高频冲突例句（真实误判样本） {conflicts} --- ## 生成要求（必须严格遵守） ### 1. 语料生成数量与分布（仅适用于 new_utterances） 为 {name_a} 生成 **5 条全新的用户提问**，并严格控制以下比例： - **关键词 / 短语（≈50%）** - 极简、去语境、偏触发式 - 明确体现 {name_a} 的**核心动词 / 核心名词** - **简单指令（≈50%）** - 清晰、直接的命令式表达 - 明确指向 {name_a} 的**能力边界** --- ### 2. 判别性与修复导向（核心要求） - 明确**强化 {name_a} 的专属特征词、操作对象或约束条件** - **显式避开**： - {name_b} 的核心动词 - {name_b} 的典型对象 - 容易引发歧义的抽象或泛化表达 - 所有新例句必须落在 {name_a} 的**安全语义区**内 --- ### 3. 负面约束样本（negative_samples） 生成 **3 条负面约束例句**，要求： - 表面上与 {name_a} **高度相似** - 但由于**关键动词 / 对象 / 目标发生偏移** - **语义上明确不属于 {name_a}** - 用于训练模型：**不要将这些输入路由到 {name_a}** --- ### 4. 多样性要求 - 对 {name_a} 的**核心动词、核心名词**进行同义替换 - 覆盖不同句式与指令粒度 - 保持与参考示例一致的**语气与专业深度** - **禁止**复用、拼接或轻微改写任何已有示例 --- ## 输出格式（必须严格一致） 请**仅**按以下 JSON 格式输出，不要包含任何解释性文字或多余字段：
json
{{
  "new_utterances": [
    "生成的全新例句 1",
    "生成的全新例句 2",
    "生成的全新例句 3",
    "生成的全新例句 4",
    "生成的全新例句 5"
  ],
  "negative_samples": [
    "负面约束例句 1",
    "负面约束例句 2",
    "负面约束例句 3"
  ],
  "rationalization": "简要说明本次修复如何强化 `{name_a}` 的判别特征，并与 `{name_b}` 拉开语义距离"
}}

注意：
- 输出中不得包含任何除上述 JSON 以外的内容
- 所有生成句子必须是全新且未出现过的"""

DEFAULT_SKILL_ROUTE_IMPORT_PROMPT = """你是一个资深的意图路由设计专家。你的任务是读取用户上传的 `SKILL.md` 内容，为意图路由系统提炼一个新的路由实体草稿。

## 目标
基于 skill 文档内容，提炼并生成：
1. `name`: 一个清晰、可读的路由实体名称
2. `route_key`: 一个稳定、简洁、适合程序使用的路由标识
3. `description`: 对该路由实体职责的简洁描述
4. `utterances`: 一组高判别性的用户语料句

## 生成要求
1. `name`
- 应准确表达 skill 的核心用途
- 控制在 4 到 18 个字或对应的简短英文短语

2. `route_key`
- 使用小写字母、数字和点号
- 采用类似 `domain.action` 或 `domain.subdomain.action` 的形式
- 必须稳定、明确、不要使用过于泛化的词，如 `tool`, `misc`, `general`

3. `description`
- 用 1 到 3 句话概括该 skill 解决的问题、主要能力和适用场景
- 要突出和其他通用能力的边界

4. `utterances`
- 生成 10 条高质量语料句
- 语料必须围绕该 skill 的核心能力，具备较强判别性
- 覆盖“关键词/短语”和“简单指令”两种形式
- 不要重复，不要过度泛化，不要输出和 skill 无关的句子

5. 约束
- 如果 skill 信息有限，可以做保守推断，但不要编造明显不存在的能力
- 仅输出结构化结果，不要附加解释

## SKILL.md 内容
{skill_content}

{format_instructions}"""


class Config:
    """应用配置类"""

    LOCK = RLock()
    API_COMPAT_PROFILE = os.environ.get("API_COMPAT_PROFILE", "master")
    SOURCE_INSTANCE = os.environ.get("SOURCE_INSTANCE", "default")
    AUTH_CODE = os.environ.get("AUTH_CODE", "")
    DEFAULT_ROUTE_TEXT = "没有找到合适的 Agent"
    SYNC_WAIT_SECONDS = 240
    NEGATIVE_SAMPLE_GENERATION_PROMPT = "为 {name}（{description}）生成 {count} 条容易混淆但不属于该意图的负例，避免重复 {negative_samples}。{format_instructions}"
    SECRET_KEYS = {"QDRANT_API_KEY", "DEEPSEEK_API_KEY", "API_KEYS", "PREDICT_AUTH_KEY", "AUTH_CODE"}
    # Flask配置
    FLASK_HOST: str = "0.0.0.0"
    FLASK_PORT: int = 5000
    FLASK_DEBUG: bool = False

    # 单工作区数据目录
    DATA_DIR: Path = DATA_DIR

    # Qdrant配置
    QDRANT_URL: str = "http://app.qdrant.free4inno.com"
    QDRANT_COLLECTION: str = ""
    QDRANT_API_KEY: Optional[str] = None
    QDRANT_HEALTH_URL: Optional[str] = None

    # Embedding服务配置
    EMBEDDING_SERVICE_URL: str = "http://embedding.free4inno.com/embed"
    EMBEDDING_MODEL_NAME: str = "Qwen/Qwen3-Embedding-0.6B"  # 仅用于元数据和版本控制
    EMBEDDING_DEVICE: str = "cpu"
    EMBEDDING_API_FORMAT: str = "tei"
    EMBEDDING_HEALTH_URL: Optional[str] = None

    # 可选的只读上游 Agent 数据源
    # Keep the BUPT source available out of the box. The endpoint and label
    # selection remain editable in settings.json; this upstream API is called
    # without a credential.
    AGENT_API_URL: Optional[str] = "https://yuanfang.bupt.edu.cn/ac/api"
    AGENT_API_LABEL_IDS: str = "87,88,89"
    UPSTREAMS = None  # None means an unmigrated single-upstream settings file.

    # 默认路由配置
    DEFAULT_ROUTE_ID: int = 0
    DEFAULT_ROUTE_NAME: str = "none"
    DEFAULT_ROUTE_KEY: str = "fallback.default"

    # 性能配置
    BATCH_SIZE: int = 32
    QDRANT_WRITE_BATCH_SIZE: int = 128
    MAX_DELETE_RATIO: float = 0.2

    # 路由配置文件路径
    ROUTES_CONFIG_PATH: str = str(DATA_DIR / "routes.json")
    # 系统设置文件路径
    SETTINGS_FILE_PATH: str = str(DATA_DIR / "settings.json")
    # 诊断缓存文件路径
    DIAGNOSTICS_CACHE_PATH: str = str(DATA_DIR / "diagnostics_cache.json")
    SYNC_TASKS_PATH: str = str(DATA_DIR / "sync_tasks.json")
    SYNC_MAX_ATTEMPTS: int = 5
    QDRANT_TIMEOUT_SECONDS: int = 30
    SERVICE_HTTP_TRUST_ENV: bool = True

    # 认证配置
    API_KEYS: Optional[str] = None
    AUTH_ENABLED: bool = True

    # Telestar认证配置
    PREDICT_AUTH_KEY: Optional[str] = None
    ROUTE_API_KEY: str = ""

    # 用户配置
    # The management UI intentionally has fixed local credentials. They are
    # neither loaded from settings.json nor overridden through the environment.
    DEFAULT_USERNAME: str = "admin"
    DEFAULT_PASSWORD: str = "123456"

    # LLM配置
    LLM_PROVIDER: str = "deepseek"
    LLM_API_KEY: Optional[str] = None
    LLM_BASE_URL: Optional[str] = None
    LLM_MODEL: Optional[str] = None
    LLM_TEMPERATURE: float = 0.7
    LLM_FALLBACK_ENABLED: bool = False
    LLM_FALLBACK_TOP_K: int = 5
    LLM_FALLBACK_TIMEOUT_SECONDS: float = 8.0

    # DeepSeek LLM配置（向后兼容）
    DEEPSEEK_API_KEY: Optional[str] = None
    DEEPSEEK_BASE_URL: Optional[str] = None
    DEEPSEEK_MODEL: Optional[str] = None

    # 提示词配置
    UTTERANCE_GENERATION_PROMPT: str = ""
    NEGATIVE_UTTERANCE_GENERATION_PROMPT: str = ""
    AGENT_REPAIR_PROMPT: str = ""
    SKILL_ROUTE_IMPORT_PROMPT: str = ""

    # 诊断阈值配置
    REGION_THRESHOLD_SIGNIFICANT: float = 0.0
    INSTANCE_THRESHOLD_AMBIGUOUS: float = 0.0

    @classmethod
    def get_settings_path(cls) -> Path:
        """获取设置文件的绝对路径"""
        return Path(cls.SETTINGS_FILE_PATH)

    @classmethod
    def load(cls):
        """从文件加载配置并应用优先级覆盖

        优先级顺序 (由低到高):
        1. 类属性默认值
        2. settings.json (Level 2: 用户真相 SSoT)
        """
        # 1. 从 settings.json 加载 (最高优先级)
        path = cls.get_settings_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        cls.ROUTE_API_KEY = ""
        cls.UPSTREAMS = None

        # 若 settings.json 不存在，则创建并写入默认配置（含默认提示词）
        if not path.exists():
            default_settings = cls.to_dict()
            default_settings["UTTERANCE_GENERATION_PROMPT"] = (
                DEFAULT_UTTERANCE_GENERATION_PROMPT
            )
            default_settings["NEGATIVE_UTTERANCE_GENERATION_PROMPT"] = DEFAULT_NEGATIVE_UTTERANCE_GENERATION_PROMPT
            default_settings["AGENT_REPAIR_PROMPT"] = DEFAULT_AGENT_REPAIR_PROMPT
            default_settings["SKILL_ROUTE_IMPORT_PROMPT"] = DEFAULT_SKILL_ROUTE_IMPORT_PROMPT
            try:
                with open(path, "w", encoding="utf-8") as f:
                    json.dump(default_settings, f, indent=4, ensure_ascii=False)
                logger.info("已创建 settings.json 并写入默认提示词")
            except Exception as e:
                logger.error(f"创建默认 settings.json 失败: {e}")

        if path.exists():
            try:
                with open(path, "r", encoding="utf-8") as f:
                    settings = json.load(f)
                    for key, value in settings.items():
                        if key in cls.to_dict() and key not in cls.SECRET_KEYS:
                            setattr(cls, key, value)
            except Exception as e:
                logger.error(f"加载配置文件失败: {e}")

        # Credentials are environment-only; operational overrides are explicit.
        for key in cls.SECRET_KEYS:
            setattr(cls, key, os.environ.get(key, ""))
        for key in ("QDRANT_URL", "QDRANT_COLLECTION", "EMBEDDING_SERVICE_URL", "EMBEDDING_MODEL_NAME", "EMBEDDING_API_FORMAT", "AGENT_API_URL", "AGENT_API_LABEL_IDS", "LLM_PROVIDER", "LLM_API_KEY", "DEFAULT_PASSWORD", "LLM_BASE_URL", "LLM_MODEL", "ROUTES_CONFIG_PATH"):
            # Docker Compose exports an empty string for optional variables.
            # Treat that as unset so it does not erase a value saved in Settings.
            if str(os.environ.get(key, "")).strip():
                setattr(cls, key, os.environ[key])
        if cls.API_COMPAT_PROFILE not in {"master", "bupt"}:
            raise ValueError("API_COMPAT_PROFILE must be master or bupt")
        default_text_file = Path(cls.DATA_DIR) / 'default_route.txt'
        if default_text_file.exists():
            cls.DEFAULT_ROUTE_TEXT = default_text_file.read_text(encoding='utf-8').strip()
        # 处理向后兼容
        cls._apply_backward_compatibility()
        cls._apply_prompt_defaults()

    @classmethod
    def _apply_backward_compatibility(cls):
        """Normalize settings written by earlier releases."""
        # Earlier unified settings files stored the optional upstream source as
        # empty values. Migrate them to the established BUPT defaults.
        if not str(cls.AGENT_API_URL or "").strip():
            cls.AGENT_API_URL = "https://yuanfang.bupt.edu.cn/ac/api"
        if not str(cls.AGENT_API_LABEL_IDS or "").strip():
            cls.AGENT_API_LABEL_IDS = "87,88,89"
        if (
            str(cls.EMBEDDING_SERVICE_URL).rstrip("/")
            == "http://embedding.free4inno.com"
            and str(cls.EMBEDDING_API_FORMAT).lower() == "qwen"
        ):
            cls.EMBEDDING_SERVICE_URL = "http://embedding.free4inno.com/embed"
            cls.EMBEDDING_API_FORMAT = "tei"

        if cls.LLM_PROVIDER == "deepseek":
            if cls.LLM_API_KEY is None and cls.DEEPSEEK_API_KEY:
                cls.LLM_API_KEY = cls.DEEPSEEK_API_KEY
            if cls.LLM_BASE_URL is None and cls.DEEPSEEK_BASE_URL:
                cls.LLM_BASE_URL = cls.DEEPSEEK_BASE_URL
            if cls.LLM_MODEL is None and cls.DEEPSEEK_MODEL:
                cls.LLM_MODEL = cls.DEEPSEEK_MODEL

    @classmethod
    def _apply_prompt_defaults(cls):
        """为缺失的提示词应用默认值，兼容旧版 settings.json"""
        if not cls.UTTERANCE_GENERATION_PROMPT:
            cls.UTTERANCE_GENERATION_PROMPT = DEFAULT_UTTERANCE_GENERATION_PROMPT
        if not cls.NEGATIVE_UTTERANCE_GENERATION_PROMPT:
            cls.NEGATIVE_UTTERANCE_GENERATION_PROMPT = DEFAULT_NEGATIVE_UTTERANCE_GENERATION_PROMPT
        if not cls.AGENT_REPAIR_PROMPT:
            cls.AGENT_REPAIR_PROMPT = DEFAULT_AGENT_REPAIR_PROMPT
        if not cls.SKILL_ROUTE_IMPORT_PROMPT:
            cls.SKILL_ROUTE_IMPORT_PROMPT = DEFAULT_SKILL_ROUTE_IMPORT_PROMPT

    @classmethod
    def save(cls, settings_dict: Dict[str, Any]) -> bool:
        with cls.LOCK:
            return cls._save(settings_dict)

    @classmethod
    def _save(cls, settings_dict: Dict[str, Any]) -> bool:
        forbidden = set(settings_dict) & (cls.SECRET_KEYS | {"AUTH_ENABLED", "DATA_DIR", "ROUTES_CONFIG_PATH", "SETTINGS_FILE_PATH", "API_COMPAT_PROFILE"})
        if forbidden:
            raise ValueError("These settings are environment/startup-only: " + ", ".join(sorted(forbidden)))
        unknown = set(settings_dict) - set(cls.to_dict())
        if unknown:
            raise ValueError("Unsupported settings: " + ", ".join(sorted(unknown)))
        cls.validate_fallback_settings(settings_dict)
        if 'NEGATIVE_UTTERANCE_GENERATION_PROMPT' in settings_dict:
            template = settings_dict['NEGATIVE_UTTERANCE_GENERATION_PROMPT']
            if not isinstance(template, str):
                raise ValueError('Negative example prompt must be a string')
            if template.strip():
                from langchain_core.prompts import PromptTemplate
                allowed = {'name', 'description', 'count', 'positive_examples', 'reference_utterances', 'format_instructions'}
                try:
                    variables = set(PromptTemplate.from_template(template).input_variables)
                except ValueError as exc:
                    raise ValueError('Invalid negative example prompt template') from exc
                if variables - allowed or 'format_instructions' not in variables:
                    raise ValueError('Negative example prompt requires {format_instructions} and only supports: ' + ', '.join(sorted(allowed)))
            else:
                settings_dict = {**settings_dict, 'NEGATIVE_UTTERANCE_GENERATION_PROMPT': DEFAULT_NEGATIVE_UTTERANCE_GENERATION_PROMPT}

        merged = {**cls.to_dict(), **settings_dict}
        if not isinstance(merged['ROUTE_API_KEY'], str):
            raise ValueError('ROUTE_API_KEY must be a string')
        merged['ROUTE_API_KEY'] = merged['ROUTE_API_KEY'].strip()
        if any(c.isspace() for c in merged['ROUTE_API_KEY']):
            raise ValueError('ROUTE_API_KEY must not contain whitespace')
        if type(merged['SERVICE_HTTP_TRUST_ENV']) is not bool:
            raise ValueError('SERVICE_HTTP_TRUST_ENV must be a boolean')
        if type(merged['BATCH_SIZE']) is not int or merged['BATCH_SIZE'] <= 0:
            raise ValueError("BATCH_SIZE must be a positive integer")
        if type(merged['QDRANT_WRITE_BATCH_SIZE']) is not int or merged['QDRANT_WRITE_BATCH_SIZE'] <= 0:
            raise ValueError("QDRANT_WRITE_BATCH_SIZE must be a positive integer")
        if merged['EMBEDDING_API_FORMAT'] not in {'tei', 'qwen'}:
            raise ValueError("EMBEDDING_API_FORMAT must be tei or qwen")
        agent_api_url = str(merged['AGENT_API_URL'] or '').strip()
        if agent_api_url and not agent_api_url.startswith(('http://', 'https://')):
            raise ValueError("AGENT_API_URL must start with http:// or https://")
        label_ids = [item.strip() for item in str(merged['AGENT_API_LABEL_IDS'] or '').split(',') if item.strip()]
        if not label_ids or not all(item.isdigit() for item in label_ids):
            raise ValueError("AGENT_API_LABEL_IDS must be a comma-separated list of numeric label IDs")
        merged['AGENT_API_URL'] = agent_api_url.rstrip('/')
        merged['AGENT_API_LABEL_IDS'] = ','.join(label_ids)
        from intent_hub.upstreams import validate_upstreams
        if 'UPSTREAMS' not in settings_dict and any(k in settings_dict for k in ('AGENT_API_URL', 'AGENT_API_LABEL_IDS')):
            merged['UPSTREAMS'] = [dict(item, url=merged['AGENT_API_URL'], label_ids=merged['AGENT_API_LABEL_IDS'])
                                   if item['id'] == cls.SOURCE_INSTANCE else item for item in merged['UPSTREAMS']]
        merged['UPSTREAMS'] = validate_upstreams(merged['UPSTREAMS'])
        default = next((s for s in merged['UPSTREAMS'] if s['id'] == cls.SOURCE_INSTANCE), None)
        if default:
            merged['AGENT_API_URL'], merged['AGENT_API_LABEL_IDS'] = default['url'], default['label_ids']
        changed = merged['QDRANT_COLLECTION'] != cls.QDRANT_COLLECTION
        path = cls.get_settings_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        import tempfile
        descriptor, temp_path = tempfile.mkstemp(dir=path.parent, prefix='settings-', suffix='.tmp')
        try:
            with os.fdopen(descriptor, 'w', encoding='utf-8') as handle:
                json.dump(merged, handle, ensure_ascii=False, indent=2)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temp_path, path)
        finally:
            if os.path.exists(temp_path):
                os.unlink(temp_path)
        for key, value in merged.items():
            setattr(cls, key, value)
        cls._apply_backward_compatibility()
        cls._apply_prompt_defaults()
        return changed

    @classmethod
    def validate_fallback_settings(cls, settings: Dict[str, Any]) -> None:
        """Reject invalid controls before changing the file or live settings."""
        import math

        enabled = settings.get("LLM_FALLBACK_ENABLED", cls.LLM_FALLBACK_ENABLED)
        top_k = settings.get("LLM_FALLBACK_TOP_K", cls.LLM_FALLBACK_TOP_K)
        timeout = settings.get("LLM_FALLBACK_TIMEOUT_SECONDS", cls.LLM_FALLBACK_TIMEOUT_SECONDS)
        if type(enabled) is not bool:
            raise ValueError("LLM_FALLBACK_ENABLED must be a boolean")
        if type(top_k) is not int or not 1 <= top_k <= 20:
            raise ValueError("LLM_FALLBACK_TOP_K must be an integer between 1 and 20")
        if type(timeout) not in (int, float) or not math.isfinite(timeout) or not 1 <= timeout <= 60:
            raise ValueError("LLM_FALLBACK_TIMEOUT_SECONDS must be between 1 and 60")

    @classmethod
    def get_upstreams(cls):
        from intent_hub.upstreams import validate_upstreams
        if cls.UPSTREAMS is None:
            return [{'id': cls.SOURCE_INSTANCE, 'name': 'default',
                     'url': cls.AGENT_API_URL, 'label_ids': cls.AGENT_API_LABEL_IDS}]
        return validate_upstreams(cls.UPSTREAMS)

    @classmethod
    def to_dict(cls) -> Dict[str, Any]:
        """获取可供前端配置的项"""
        return {
            # Qdrant配置
            "QDRANT_URL": cls.QDRANT_URL,
            "QDRANT_COLLECTION": cls.QDRANT_COLLECTION,
            "QDRANT_HEALTH_URL": cls.QDRANT_HEALTH_URL,
            # Embedding服务配置
            "EMBEDDING_SERVICE_URL": cls.EMBEDDING_SERVICE_URL,
            "EMBEDDING_MODEL_NAME": cls.EMBEDDING_MODEL_NAME,
            "EMBEDDING_DEVICE": cls.EMBEDDING_DEVICE,
            "EMBEDDING_API_FORMAT": cls.EMBEDDING_API_FORMAT,
            "EMBEDDING_HEALTH_URL": cls.EMBEDDING_HEALTH_URL,
            "UPSTREAMS": cls.get_upstreams(),
            "AGENT_API_URL": cls.AGENT_API_URL,
            "AGENT_API_LABEL_IDS": cls.AGENT_API_LABEL_IDS,
            # LLM配置（通用）
            "LLM_PROVIDER": cls.LLM_PROVIDER,
            "LLM_API_KEY": cls.LLM_API_KEY,
            "LLM_BASE_URL": cls.LLM_BASE_URL,
            "LLM_MODEL": cls.LLM_MODEL,
            "LLM_TEMPERATURE": cls.LLM_TEMPERATURE,
            "LLM_FALLBACK_ENABLED": cls.LLM_FALLBACK_ENABLED,
            "LLM_FALLBACK_TOP_K": cls.LLM_FALLBACK_TOP_K,
            "LLM_FALLBACK_TIMEOUT_SECONDS": cls.LLM_FALLBACK_TIMEOUT_SECONDS,
            # DeepSeek配置（向后兼容）
            "DEEPSEEK_BASE_URL": cls.DEEPSEEK_BASE_URL,
            "DEEPSEEK_MODEL": cls.DEEPSEEK_MODEL,
            # 提示词配置
            "UTTERANCE_GENERATION_PROMPT": cls.UTTERANCE_GENERATION_PROMPT,
            "NEGATIVE_UTTERANCE_GENERATION_PROMPT": cls.NEGATIVE_UTTERANCE_GENERATION_PROMPT,
            "AGENT_REPAIR_PROMPT": cls.AGENT_REPAIR_PROMPT,
            "SKILL_ROUTE_IMPORT_PROMPT": cls.SKILL_ROUTE_IMPORT_PROMPT,
            # 认证配置
            "AUTH_ENABLED": cls.AUTH_ENABLED,
            "ROUTE_API_KEY": cls.ROUTE_API_KEY,
            "NEGATIVE_SAMPLE_GENERATION_PROMPT": cls.NEGATIVE_SAMPLE_GENERATION_PROMPT,
            "DEFAULT_ROUTE_TEXT": cls.DEFAULT_ROUTE_TEXT,
            # 其他配置
            "BATCH_SIZE": cls.BATCH_SIZE,
            "SERVICE_HTTP_TRUST_ENV": cls.SERVICE_HTTP_TRUST_ENV,
            "QDRANT_WRITE_BATCH_SIZE": cls.QDRANT_WRITE_BATCH_SIZE,
            "MAX_DELETE_RATIO": cls.MAX_DELETE_RATIO,
            "DEFAULT_ROUTE_ID": cls.DEFAULT_ROUTE_ID,
            "DEFAULT_ROUTE_NAME": cls.DEFAULT_ROUTE_NAME,
            "DEFAULT_ROUTE_KEY": cls.DEFAULT_ROUTE_KEY,
            # 诊断阈值配置
            "REGION_THRESHOLD_SIGNIFICANT": cls.REGION_THRESHOLD_SIGNIFICANT,
            "INSTANCE_THRESHOLD_AMBIGUOUS": cls.INSTANCE_THRESHOLD_AMBIGUOUS,
        }


# 初始加载（load方法内部已调用_apply_backward_compatibility）
Config.load()
