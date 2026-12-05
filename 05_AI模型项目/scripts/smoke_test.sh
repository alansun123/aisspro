#!/usr/bin/env bash
# ======================================================================================
# AI 评分服务冒烟测试（curl 版）
#
# 用法：
#   cd 05_AI模型项目
#   .venv/bin/python -m aisspro_ai &          # 先启动服务
#   bash scripts/smoke_test.sh                # 再执行本脚本
#
# 可用 BASE_URL 覆盖默认地址：
#   BASE_URL=http://127.0.0.1:8010 bash scripts/smoke_test.sh
# ======================================================================================
set -euo pipefail

BASE_URL="${BASE_URL:-http://127.0.0.1:8000}"

echo "======================================================================"
echo "AISSPRO AI 评分服务冒烟测试  →  ${BASE_URL}"
echo "======================================================================"

echo ""
echo "--- [1/4] GET /health ---"
curl -sS "${BASE_URL}/health" | python3 -m json.tool

echo ""
echo "--- [2/4] POST /api/v1/ai/score（默认权重） ---"
DEFAULT_RESP=$(curl -sS -X POST "${BASE_URL}/api/v1/ai/score" \
  -H 'Content-Type: application/json' \
  -d '{
    "candidates": [
      {"location_id": 1, "longitude": 121.4737, "latitude": 31.2304,
       "poi_count": 42, "rent_per_sqm": 760, "population_density": 18300}
    ],
    "brand_type": "餐饮"
  }')
echo "${DEFAULT_RESP}" | python3 -m json.tool

echo ""
echo "--- [3/4] POST /api/v1/ai/score（traffic 权重 0.8） ---"
TRAFFIC_RESP=$(curl -sS -X POST "${BASE_URL}/api/v1/ai/score" \
  -H 'Content-Type: application/json' \
  -d '{
    "candidates": [
      {"location_id": 1, "longitude": 121.4737, "latitude": 31.2304,
       "poi_count": 42, "rent_per_sqm": 760, "population_density": 18300}
    ],
    "weights": {"traffic": 0.8},
    "brand_type": "餐饮"
  }')
echo "${TRAFFIC_RESP}" | python3 -m json.tool

echo ""
echo "--- [4/4] 断言校验 ---"
python3 - "$DEFAULT_RESP" "$TRAFFIC_RESP" <<'PY'
import json
import sys

default = json.loads(sys.argv[1])
traffic = json.loads(sys.argv[2])

assert set(default.keys()) == {"model_version", "scored_at", "results"}, "响应顶层字段与契约不符"
d_result = default["results"][0]
t_result = traffic["results"][0]

dims = d_result["dimensions"]
assert len(dims) == 5, "维度数量应为 5"
assert {d["code"] for d in dims} == {"traffic", "population", "rent", "competition", "visibility"}

weight_sum = round(sum(d["weight"] for d in dims), 6)
assert abs(weight_sum - 1.0) < 1e-6, f"权重之和应为 1.0，实际 {weight_sum}"

contribution_sum = round(sum(d["contribution"] for d in dims), 2)
assert abs(contribution_sum - d_result["total_score"]) < 0.01, (
    f"contribution 之和 {contribution_sum} 与 total_score {d_result['total_score']} 不自洽"
)

assert d_result["total_score"] != t_result["total_score"], "不同权重下 total_score 应发生变化"

scores = {d["score"] for d in dims}
assert len(scores) > 1, f"5 个维度分数完全相同，疑似退化模型: {sorted(scores)}"

print(f"  ✅ 响应字段与冻结契约一致：{sorted(default.keys())}")
print(f"  ✅ 权重之和 = {weight_sum}")
print(f"  ✅ contribution 之和 {contribution_sum} ≈ total_score {d_result['total_score']}")
print(f"  ✅ 默认权重 total_score = {d_result['total_score']}")
print(f"  ✅ traffic=0.8 时 total_score = {t_result['total_score']}（分数随权重变化）")
print(f"  ✅ 5 个维度分数互不相同：{sorted(scores)}")
print(f"  ✅ model_version = {default['model_version']}")
PY

echo ""
echo "======================================================================"
echo "冒烟测试全部通过 ✅"
echo "======================================================================"
