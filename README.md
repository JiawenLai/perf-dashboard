# perf-dashboard

ACG / LLM 压测性能可视化与基线对比平台（Vue 3 + TypeScript + ECharts + FastAPI + MongoDB）。

## 核心能力

1. **多维度过滤与探索（Explorer）**
   - 直接切换 MongoDB 原始明细集合与 4 个内置视图（全部 / 单机 / 集群 / 单机基线 / 集群基线）
   - 支持按版本、基线标记、接入路径（`gateway`/`direct`）、路由类型（`semantic`/`aggregate`/`direct`）、Token 配比、模型、用例 ID、硬件配置、并发度区间、SLO 达标状态、错误状态、时间范围及关键字组合过滤
   - ECharts 并发扩展曲线（含实时 SLO 阈值红线）、吞吐-延迟帕累托前沿散点图、资源与错误分布图，以及可点击下钻的明细记录抽屉
2. **多基线对比分析（Baseline Compare）**
   - 支持任意基准组与对比组（最多 4 组）叠加对比，内置单机版本对比、集群版本对比、Gateway vs Direct 开销对比、跨拓扑基线对比等快捷预设
   - 自动按并发度对齐计算绝对差值与变化百分比，标注改善/退化方向及 SLO 状态迁移（如 `FAIL → PASS`）

## 快速启动

### 1. 环境变量

```powershell
Copy-Item .env.example .env
```

默认指向本地 Docker MongoDB：`mongodb://admin:change_me_123@localhost:27017/perf_db?authSource=admin`。

### 2. 启动后端（FastAPI）

```powershell
cd backend
uv sync
uv run uvicorn app.main:app --reload --port 8000
```

API 文档：`http://127.0.0.1:8000/docs`

### 3. 启动前端（Vue 3 + Vite）

```powershell
cd frontend
pnpm install
pnpm dev
```

访问：`http://localhost:5173`

## 质量校验

```powershell
# 后端检查与单测
cd backend; uv run ruff check .; uv run pytest -v

# 前端类型检查与构建
cd frontend; pnpm typecheck; pnpm build
```
