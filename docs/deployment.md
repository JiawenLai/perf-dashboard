# 部署与运维指南

本项目推荐在**内网单台 Linux 服务器**上采用 **Docker Compose（Nginx + FastAPI）** 方式部署，支持**复用内网已有 MongoDB** 或**同机启动 MongoDB 容器**两种形态，并兼容完全离线交付。

## 1. 部署文件清单

| 文件 | 作用 |
| :--- | :--- |
| `docker-compose.yml` | 编排 `backend`、`frontend`（Nginx），以及可选的 `mongo`（`local-mongo` profile） |
| `deploy/backend.Dockerfile` | 基于 `python:3.13-slim` + `uv` 构建 FastAPI 后端镜像（内置健康检查与 `--workers 2`） |
| `deploy/frontend.Dockerfile` | 多阶段构建 Vue 3（Naive UI + Tailwind + ECharts 全量本地打包，无外网 CDN 依赖）静态产物并打包进 `nginx:1.27-alpine` |
| `deploy/nginx.conf` | 托管前端静态文件、反代 `/api/` 到 `backend:8000`、处理 Vue Router History 回退 |
| `deploy/mongo-init.js` | 幂等初始化脚本：创建 `perf_runs`、`perf_benchmarks` 两张表及 6 个索引 |
| `deploy/mongo-seed.js` | 幂等演示种子脚本：导入 28 轮 / 523 个压测点（覆盖 6 个版本、5 种测试方式与 L1/L2/L3 过 ACG 消耗 P90 SLO） |
| `deploy/generate_demo_traces.py` | 生成与演示数据匹配的 Zstd 压缩 `.parquet` 全量单请求持久化文件（写入 `data/traces/`） |
| `.env.example` | 环境变量模板（部署时复制为 `.env` 并修改，切勿提交真实密码到 Git） |

---

## 2. 内网 Linux 生产部署（Docker Compose）

### 场景 A：目标机可访问内网镜像源 / 包源（现场构建）

```bash
# 1. 准备环境变量文件（按需修改 MONGO_URI、WEB_PORT、内网镜像/包源地址）
cp .env.example .env
chmod 600 .env
vim .env

# 2a. 复用内网已有 MongoDB（推荐）：确保 .env 中 MONGO_URI 指向目标 MongoDB
docker compose up -d --build

# 2b. 若需同机启动 MongoDB 容器：
#     先将 .env 中 MONGO_URI 改为 mongodb://admin:<你的密码>@mongo:27017/perf_db?authSource=admin
#     并设置 MONGO_DATA_DIR=/data/perf-platform/mongo
docker compose --profile local-mongo up -d --build
```

> **提示**：
> - 若 MongoDB 运行在**同一台 Linux 宿主机（非容器）**上，可将 `.env` 中 `MONGO_URI` 的主机写为 `host.docker.internal`（已在 `docker-compose.yml` 中配置 `host-gateway`）。
> - 若启用 `--profile local-mongo`，默认使用 Docker 命名卷 `mongo_data`（避免 macOS / Windows Docker Desktop VirtioFS 重启 WiredTiger 权限异常）；Linux 生产服务器建议在 `.env` 中将 `MONGO_DATA_DIR` 改为宿主机持久化路径（如 `/data/perf-platform/mongo`）。首次启动空数据目录时会自动执行 `deploy/mongo-init.js` 创建 `perf_runs` / `perf_benchmarks` 两表与 6 个索引；如使用外部 MongoDB，请手动执行一次：`mongosh "<MONGO_URI>" deploy/mongo-init.js`。
> - **单请求轨迹文件卷（`TRACE_STORAGE_DIR`）**：后端容器将宿主机 `${TRACE_STORAGE_DIR:-./data/traces}` 挂载到容器内 `/app/data/traces`，用于持久化每个压测点的 Zstd `.parquet`（兼容 `.jsonl.gz`）单请求轨迹文件。生产部署时请确保压测落库流程将该文件同步至宿主机对应目录（相对路径与 `perf_benchmarks.trace_file.path` 一致），容器只读/按需通过 DuckDB 实时分页检索。
> - **内网离线零外链说明**：前端构建期已通过 `pnpm` 将 Naive UI、ECharts、Lucide 图标与 Tailwind 样式全量本地打包，字体仅使用系统本地字体栈，运行时 **0 外部 CDN / 字体请求**，完全适配纯断网内网环境。

### 场景 B：目标机完全断网（离线镜像包交付）

**步骤 1：在有网环境（开发机 / CI）构建并导出镜像**
```bash
# 指定本次发布版本号，便于后续回滚
export APP_TAG=v1.0.0

docker compose build
docker save -o perf-platform-${APP_TAG}.tar \
  perf-platform-backend:${APP_TAG} \
  perf-platform-frontend:${APP_TAG}

# 如目标机也要同机起 MongoDB，额外导出 mongo 镜像：
# docker pull mongo:8
# docker save -o mongo-8.tar mongo:8
```

**步骤 2：将文件拷贝至内网 Linux 服务器（如 `/opt/perf-platform`）**
至少需要拷贝：`perf-platform-${APP_TAG}.tar`、`docker-compose.yml`、`.env.example`、`deploy/mongo-init.js`（如需同机起 Mongo）。

**步骤 3：在内网 Linux 服务器导入并启动**
```bash
cd /opt/perf-platform
docker load -i perf-platform-v1.0.0.tar

cp .env.example .env
chmod 600 .env
# 编辑 .env，设置 APP_TAG=v1.0.0、WEB_PORT、MONGO_URI 等
vim .env

# 使用 --no-build 直接用已导入的本地镜像启动
docker compose up -d --no-build
```

---

## 3. 升级、回滚与日常运维

```bash
# 查看运行状态与健康检查
docker compose ps
curl -s http://127.0.0.1:${WEB_PORT:-80}/api/v1/health

# 查看后端 / 前端日志
docker compose logs -f --tail=100 backend
docker compose logs -f --tail=100 frontend

# 版本回滚（离线/镜像仓库模式）：将 .env 中 APP_TAG 改回上一版本后执行
docker compose up -d --no-build

# 若同机运行了 MongoDB，定期备份数据库与服务端单请求 Parquet 文件目录
docker compose --profile local-mongo exec -T mongo \
  mongodump --uri="mongodb://admin:<密码>@127.0.0.1:27017/perf_db?authSource=admin" --archive \
  > perf_db_$(date +%Y%m%d).archive
tar -czf traces_$(date +%Y%m%d).tar.gz -C "${TRACE_STORAGE_DIR:-./data/traces}" .
```

### 基线写接口安全加固（可选）
`PATCH /api/v1/runs/{run_id}/baseline` 目前无应用层鉴权。若希望限制内网只有管理员可标注基线，可在 `deploy/nginx.conf` 中取消 `auth_basic` 注释并挂载 `.htpasswd` 文件，或在前置内网统一网关（SSO）中拦截该路径。

---

## 4. 环境变量说明

`backend/app/core/config.py` 本地开发时会按顺序加载根目录 `.env` 与 `backend/.env`；容器运行时通过 `docker-compose.yml` 注入环境变量。

| 变量名 | 使用方 | 默认值 | 说明 |
| :--- | :--- | :--- | :--- |
| `MONGO_URI` | 后端 / Compose | `mongodb://admin:change_me_123@localhost:27017/perf_db?authSource=admin` | MongoDB 连接串；使用 root/admin 鉴权时必须包含 `authSource` |
| `MONGO_DB` | 后端 / Compose | `perf_db` | 目标数据库名 |
| `TRACE_STORAGE_DIR` | 后端 / Compose | 宿主机 `./data/traces`（映射容器内 `/app/data/traces`） | 服务端持久化 Parquet（`.parquet` / `.jsonl.gz`）单请求轨迹文件的宿主机挂载目录；可通过 `TRACE_STORAGE_CONTAINER_DIR` 调整容器内路径 |
| `CORS_ORIGINS` | 后端 / Compose | `http://localhost:5173,http://127.0.0.1:5173` | 跨域白名单（逗号分隔）；经内置 Nginx 同源反代 `/api/` 时一般无需额外配置 |
| `ENABLED_MODULES` | 后端 / Compose | 空（启用全部已注册模块） | 按逗号分隔指定启用的后端模块 ID（如 `analytics`），留空则加载 `ALL_MODULES` 全部模块 |
| `WEB_PORT` | Compose (`frontend`) | `80` | 宿主机对外暴露的 HTTP 端口 |
| `APP_TAG` | Compose | `latest` | 前后端镜像标签，用于版本发布与快速回滚 |
| `PYTHON_IMAGE` / `UV_IMAGE` / `NODE_IMAGE` / `NGINX_IMAGE` | Docker 构建参数 | 见 `docker-compose.yml` | 内网基础镜像源覆盖地址 |
| `UV_INDEX_URL` / `NPM_REGISTRY` | Docker 构建参数 | 空（官方源） | 内网 PyPI / npm 镜像源地址 |
| `MONGO_BIND_ADDR` / `MONGO_PORT` / `MONGO_DATA_DIR` | Compose (`local-mongo`) | `127.0.0.1` / `27017` / `mongo_data`（Docker 命名卷） | 同机 MongoDB 的绑定地址、端口与数据存储（Linux 生产可改为宿主机绝对路径如 `/data/perf-platform/mongo`） |
| `VITE_API_TARGET` | 前端本地开发 (`vite.config.ts`) | `http://127.0.0.1:8000` | **仅 `pnpm dev` 生效**，生产 Nginx 镜像不使用 |

---

## 5. 本地开发联调

### 启动依赖与服务
```powershell
Copy-Item .env.example .env

# 如本地无 MongoDB，可仅拉起 MongoDB 容器（自动初始化 perf_runs / perf_benchmarks 与 6 个索引）
docker compose --profile local-mongo up -d mongo
# 可选：导入 28 轮次 / 523 工况点演示数据（同时满足 tests/test_api.py 集成测试）
# Linux / macOS:
docker compose --profile local-mongo exec -T mongo mongosh "mongodb://admin:change_me_123@127.0.0.1:27017/perf_db?authSource=admin" < deploy/mongo-seed.js
# Windows PowerShell:
# Get-Content -Raw deploy/mongo-seed.js | docker compose --profile local-mongo exec -T mongo mongosh "mongodb://admin:change_me_123@127.0.0.1:27017/perf_db?authSource=admin"
# 生成演示用 Zstd Parquet 单请求轨迹文件（写入 ./data/traces）
cd backend && uv run python ../deploy/generate_demo_traces.py --mongo-uri "mongodb://admin:change_me_123@127.0.0.1:27017/perf_db?authSource=admin" --out ../data/traces --per-point 400

# 终端 1 — 后端开发服务（http://127.0.0.1:8000，Swagger 位于 /docs）
cd backend; uv sync; uv run uvicorn app.main:app --reload --port 8000

# 终端 2 — 前端开发服务（http://localhost:5173，代理 /api -> VITE_API_TARGET）
cd frontend; pnpm install; pnpm dev
```

### 质量校验与测试
```powershell
# 后端检查与测试
cd backend
uv run ruff check .
# 纯离线单测（不依赖 MongoDB）：
uv run pytest tests/test_perf_service.py tests/test_baseline_marking.py tests/test_platform_framework.py -v
# 全量测试（tests/test_api.py 会实时查询 .env 指向的 MongoDB perf_db）：
uv run pytest -v

# 前端类型检查与构建
cd frontend; pnpm typecheck; pnpm build

# （可选）若宿主机未安装 uv / pnpm，可直接在 Docker 中跑全量后端检查与前端构建：
docker compose --profile local-mongo run --rm --no-deps \
  -e UV_PROJECT_ENVIRONMENT=/tmp/venv \
  -e TRACE_STORAGE_DIR=/app/data/traces \
  -v "$(pwd)/backend:/work" \
  -v "$(pwd)/data/traces:/app/data/traces" \
  -w /work \
  backend sh -c "uv run --with ruff ruff check . && uv run --with pytest --with pytest-asyncio --with httpx pytest -v"
docker compose --profile local-mongo up -d --build frontend
```

---

## 6. 团队实际环境信息（`TODO`）

> 请补充实际内网部署后的环境信息（**切勿写入明文密码**）：

- **服务器部署路径与访问地址**：`<!-- TODO: 如 http://perf.internal.example.com，部署目录 /opt/perf-platform -->`
- **MongoDB 接入方式**：`<!-- TODO: 复用独立 MongoDB（主机说明）或同机 local-mongo -->`
- **内网镜像/包源地址**：`<!-- TODO: 私有 Harbor / PyPI / npm 源说明 -->`

---

## 7. 健康检查与常见排障

- **健康检查接口**：`GET /api/v1/health`
  - 正常：`status: "ok"`、`mongodb_connected: true`，且 `counts` 中列出 `perf_runs` 与 `perf_benchmarks` 的文档数。
  - 异常：`status: "degraded"`、`mongodb_connected: false` → 检查 `MONGO_URI`、容器网络/防火墙、`authSource` 参数；若 MongoDB 在宿主机上运行，确认 `MONGO_URI` 使用 `host.docker.internal` 且宿主机 MongoDB 监听地址允许容器网段访问。
- **刷新子路由报 404**（如 `/baselines`、`/runs/<id>`、`/runs/<id>/benchmarks/<bm_id>`）：检查外层反向代理是否保留了 `try_files $uri $uri/ /index.html`。
- **单请求轨迹提示“持久化追踪文件尚未同步”**：检查宿主机 `TRACE_STORAGE_DIR`（默认 `./data/traces`）是否已正确挂载到容器 `/app/data/traces`，且目录内存在 `perf_benchmarks.trace_file.path` 对应的 `.parquet` / `.jsonl.gz` 文件。
- **浏览器报 CORS 错误**：若未通过同源 `/api/` 转发，请将前端实际访问的 `http(s)://<host>:<port>` 加入 `.env` 的 `CORS_ORIGINS`。
- **`tests/test_api.py` 本地运行失败**：该用例直接校验演示数据集（`3.1.0_P`、`3.2.0_P`、`perf_runs == 28`、`perf_benchmarks >= 500` 及 `./data/traces` Parquet 文件）；无测试库时请改跑离线单测。
