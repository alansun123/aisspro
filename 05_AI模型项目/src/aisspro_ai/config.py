"""
全局配置。

配置与密钥一律通过环境变量注入（见 `.env.example`），代码中不得出现硬编码密钥。
"""

import os
from pathlib import Path
from typing import Dict

# --------------------------------------------------------------------------------------
# 路径常量
# --------------------------------------------------------------------------------------

#: 本文件所在包目录（…/05_AI模型项目/src/aisspro_ai）
PACKAGE_DIR = Path(__file__).resolve().parent

#: 项目工作目录（…/05_AI模型项目）
PROJECT_DIR = PACKAGE_DIR.parent.parent

#: 模型产物目录（模型二进制已被 .gitignore 排除，可由训练脚本一键再生）
DEFAULT_ARTIFACT_DIR = PROJECT_DIR / "models" / "artifacts"

#: 报告资源目录（混淆矩阵等图片）
REPORT_ASSET_DIR = PROJECT_DIR / "reports" / "assets"


def _env_path(name: str, default: Path) -> Path:
    """读取环境变量中的路径，非法值回退到默认值。"""
    raw = os.environ.get(name)
    if not raw:
        return default
    return Path(raw).expanduser()


# --------------------------------------------------------------------------------------
# 运行时配置
# --------------------------------------------------------------------------------------

#: 服务监听端口（契约：FastAPI 默认端口 8000）
PORT = int(os.environ.get("AI_SERVICE_PORT", "8000"))

#: 服务监听地址
HOST = os.environ.get("AI_SERVICE_HOST", "0.0.0.0")

#: 全局随机种子（训练与合成数据生成共用，保证可复现）
RANDOM_SEED = int(os.environ.get("AI_RANDOM_SEED", "42"))

#: 模型产物目录（可用环境变量 AI_ARTIFACT_DIR 覆盖）
ARTIFACT_DIR = _env_path("AI_ARTIFACT_DIR", DEFAULT_ARTIFACT_DIR)

#: 模型版本号 —— **版本号的唯一来源**。
#:
#: 取值 ``xgb-loc-v1`` 由看板「契约冻结 · 接口 2｜AI 评分服务」的响应示例钉死，
#: 且与 @Backend 的 ``aisspro.ai.expected-model-version`` 默认值保持一致。
#: 训练脚本（``models/train.py``）必须从本常量读取版本号，**不得**在训练脚本里
#: 用算法名自行拼装，否则会出现「产物版本号」与「运行时版本号」两个来源互相漂移
#: （缺陷 D-001）。运行时服务同样以模型产物中的版本号为准（``bundle.model_version``），
#: 因此本常量是贯穿训练产物、/health 与 /api/v1/ai/score 的单一事实来源。
#: 如需覆盖（灰度、联调），可用环境变量 ``AI_MODEL_VERSION``。
MODEL_VERSION = os.environ.get("AI_MODEL_VERSION", "xgb-loc-v1")

#: 版本号 → 训练产物的算法标识。用于校验「胜出算法」与「冻结版本号」是否自洽：
#: 若将来 LightGBM 胜出而版本号仍是 xgb-loc-v1，训练脚本会直接报错，
#: 强制走契约变更流程（报 Chief 批准并登记看板）后再改版本号。
MODEL_VERSION_ALGORITHM: Dict[str, str] = {
    "xgb-loc-v1": "xgboost",
    "lgbm-loc-v1": "lightgbm",
}

#: 训练数据来源标记。本迭代恒为 SYNTHETIC（合成数据），甲方真实数据到位后由
#: 训练脚本改写为 LIVE，并在报告中同步更新。
TRAINING_DATA_SOURCE = os.environ.get("AI_TRAINING_DATA_SOURCE", "SYNTHETIC")

#: 单次请求允许的最大候选点位数（防御性上限，避免超大 body 拖垮服务）
MAX_CANDIDATES = int(os.environ.get("AI_MAX_CANDIDATES", "500"))

#: 评分服务日志级别
LOG_LEVEL = os.environ.get("AI_LOG_LEVEL", "INFO").upper()
