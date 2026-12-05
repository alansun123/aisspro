"""
FastAPI 应用：AI 评分服务。

对外接口（与协同看板「接口 2｜AI 评分服务」冻结契约逐字段对齐）::

    POST /api/v1/ai/score      候选点位批量评分
    GET  /health               健康检查（供 @DevOps 探活）
    GET  /api/v1/ai/dimensions 评分维度说明与默认权重（供前端渲染维度图）

启动方式::

    PYTHONPATH=src uvicorn aisspro_ai.app:app --host 0.0.0.0 --port 8000

或::

    python -m aisspro_ai            # 等价于 uvicorn aisspro_ai.app:app，默认端口 8000

**数据真实性声明**：当前模型使用 **SYNTHETIC DATA** 训练，指标不可对标真实业务准确率。
"""

import logging
import os
from contextlib import asynccontextmanager
from typing import Any, Dict, Optional

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from . import __version__
from .artifacts import bundle_exists, load_bundle, utc_now_iso
from .config import (
    ARTIFACT_DIR,
    HOST,
    LOG_LEVEL,
    MAX_CANDIDATES,
    MODEL_VERSION,
    PORT,
    TRAINING_DATA_SOURCE,
)
from .features import DEFAULT_WEIGHTS, DIMENSION_LABELS, dimension_spec_as_dicts
from .schemas import ErrorResponse, HealthResponse, ScoreRequest, ScoreResponse
from .scoring import ScoringError, ScoringService

logger = logging.getLogger("aisspro_ai")
logging.basicConfig(
    level=getattr(logging, LOG_LEVEL, logging.INFO),
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)

#: 应用状态：模型是否加载成功
_STATE: Dict[str, Any] = {"service": None, "error": None}


def get_service() -> Optional[ScoringService]:
    """获取已初始化的评分服务实例。

    Returns:
        评分服务；模型未加载时返回 None。
    """
    return _STATE.get("service")


@asynccontextmanager
async def lifespan(_: FastAPI):
    """应用生命周期：在启动时加载模型产物。

    Args:
        _: FastAPI 应用实例（未使用）。

    Yields:
        None，交还控制权给应用运行期。
    """
    if bundle_exists():
        try:
            bundle = load_bundle()
            _STATE["service"] = ScoringService(bundle)
            _STATE["error"] = None
            logger.info(
                "模型加载成功: version=%s algorithm=%s artifact_dir=%s",
                bundle.model_version,
                bundle.algorithm,
                ARTIFACT_DIR,
            )
            # 一致性提示：运行时的权威版本号是模型产物中的版本号（bundle.model_version），
            # 它由训练脚本从 config.MODEL_VERSION 写入。两者不一致说明产物与当前代码
            # 不同源（例如部署了旧产物），仅告警不阻断，但需重新训练以消除歧义。
            if bundle.model_version != MODEL_VERSION:
                logger.warning(
                    "模型产物版本号 %s 与当前 config.MODEL_VERSION %s 不一致；"
                    "响应返回产物中的版本号。请执行 models/train.py 重新生成产物。",
                    bundle.model_version,
                    MODEL_VERSION,
                )
        except Exception as exc:  # noqa: BLE001 - 启动期兜底，避免服务直接退出
            _STATE["service"] = None
            _STATE["error"] = str(exc)
            logger.error("模型加载失败: %s", exc)
    else:
        _STATE["service"] = None
        _STATE["error"] = f"未找到模型产物目录 {ARTIFACT_DIR}，请先运行 python models/train.py"
        logger.warning(_STATE["error"])

    yield

    _STATE["service"] = None


app = FastAPI(
    title="AISSPRO AI 评分服务",
    version=__version__,
    description=(
        "AISSPRO「AI智能选址系统」AI 评分服务。输出 0–100 综合分与 5 维分解。\n\n"
        "> **SYNTHETIC DATA**：当前模型使用可复现合成数据训练，"
        "评估指标仅用于验证方法学，不可对标真实业务准确率。"
    ),
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in os.environ.get("AI_CORS_ORIGINS", "*").split(",")],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


# --------------------------------------------------------------------------------------
# 异常处理：统一错误体（对齐开发规范 4.3）
# --------------------------------------------------------------------------------------


@app.exception_handler(RequestValidationError)
async def _validation_handler(_: Request, exc: RequestValidationError) -> JSONResponse:
    """把请求参数校验失败转换为 400 + 统一错误体。

    Args:
        _: 请求对象（未使用）。
        exc: Pydantic 校验异常。

    Returns:
        HTTP 400 的 JSON 响应。
    """
    details = "; ".join(
        f"{'.'.join(str(p) for p in err.get('loc', []))}: {err.get('msg')}" for err in exc.errors()
    )
    return JSONResponse(
        status_code=status.HTTP_400_BAD_REQUEST,
        content={
            "code": 4001,
            "message": "请求参数校验失败",
            "details": details,
        },
    )


@app.exception_handler(ScoringError)
async def _scoring_error_handler(_: Request, exc: ScoringError) -> JSONResponse:
    """把业务异常转换为 400 + 统一错误体。

    Args:
        _: 请求对象（未使用）。
        exc: 评分业务异常。

    Returns:
        HTTP 400 的 JSON 响应。
    """
    return JSONResponse(
        status_code=status.HTTP_400_BAD_REQUEST,
        content={"code": exc.code, "message": exc.message, "details": exc.details},
    )


@app.exception_handler(Exception)
async def _unhandled_handler(_: Request, exc: Exception) -> JSONResponse:
    """兜底异常处理，返回 500 + 统一错误体。

    Args:
        _: 请求对象（未使用）。
        exc: 未分类异常。

    Returns:
        HTTP 500 的 JSON 响应。
    """
    logger.exception("未处理异常: %s", exc)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"code": 5001, "message": "评分服务内部错误", "details": str(exc)},
    )


# --------------------------------------------------------------------------------------
# 路由
# --------------------------------------------------------------------------------------


@app.get("/health", response_model=HealthResponse, tags=["运维"], summary="健康检查")
async def health() -> HealthResponse:
    """健康检查，供 @DevOps 的探活与就绪检查使用。

    Returns:
        健康状态响应。模型未加载时 status=degraded，但 HTTP 状态码仍为 200，
        以便探针区分「进程存活」与「模型就绪」。
    """
    service = get_service()
    return HealthResponse(
        status="healthy" if service is not None else "degraded",
        service="aisspro-ai-scoring",
        model_version=service.model_version if service else None,
        model_loaded=service is not None,
        training_data_source=TRAINING_DATA_SOURCE,
        time=utc_now_iso(),
    )


@app.get(
    "/api/v1/ai/dimensions",
    tags=["评分服务"],
    summary="评分维度说明与默认权重",
)
async def dimensions() -> Dict[str, Any]:
    """返回评分维度注册表与默认权重。

    前端据此渲染雷达图/维度条，避免硬编码维度编码。

    Returns:
        含 dimensions / default_weights 的字典。
    """
    return {
        "dimensions": dimension_spec_as_dicts(),
        "labels": DIMENSION_LABELS,
        "default_weights": DEFAULT_WEIGHTS,
    }


@app.post(
    "/api/v1/ai/score",
    response_model=ScoreResponse,
    responses={
        400: {"model": ErrorResponse, "description": "参数或权重非法"},
        503: {"model": ErrorResponse, "description": "模型产物未就绪"},
    },
    tags=["评分服务"],
    summary="候选点位批量评分",
)
async def score(request: ScoreRequest) -> ScoreResponse:
    """对候选点位批量评分，输出综合分与 5 维分解。

    Args:
        request: 评分请求（候选点位 / 权重 / 业态）。

    Returns:
        评分响应。

    Raises:
        HTTPException: 模型未就绪时返回 503。
    """
    service = get_service()
    if service is None:
        return JSONResponse(  # type: ignore[return-value]
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={
                "code": 5031,
                "message": "模型产物未就绪，评分服务暂不可用",
                "details": _STATE.get("error"),
            },
        )

    if len(request.candidates) > MAX_CANDIDATES:
        raise ScoringError(
            f"候选点位数量超出上限（{MAX_CANDIDATES}）",
            details=f"本次收到 {len(request.candidates)} 条",
        )

    return service.score(request)


def main() -> None:
    """以 uvicorn 启动服务（默认端口 8000）。"""
    import uvicorn

    uvicorn.run(
        "aisspro_ai.app:app",
        host=HOST,
        port=PORT,
        log_level=LOG_LEVEL.lower(),
    )


if __name__ == "__main__":
    main()
