# 新功能模块扩展指南

本平台采用 **后端模块化单体（FastAPI `core + modules`）+ 前端微内核 Shell（Vue 3 `core + shared + modules`）** 架构。新增业务能力（如测试资产管理、压测任务编排、数据入库网关、质量门禁、监控联动等）时，无需修改平台骨架代码，按以下约定接入即可。

---

## 1. 后端扩展：新增一个垂直业务模块

### 步骤 1：创建模块目录
在 `backend/app/modules/<domain>/` 下建立高内聚目录（推荐结构）：

```text
backend/app/modules/<domain>/
├── __init__.py
├── schemas.py        # Pydantic v2 请求/响应契约
├── repository.py     # 数据访问层（仅访问本模块集合/表）
├── service.py        # 核心业务逻辑
├── deps.py           # FastAPI 依赖注入
├── events.py         # 本模块发布的 DomainEvent 定义（可选）
├── router.py         # APIRouter 接口路由
└── module.py         # 导出 BackendModule 实例
```

### 步骤 2：声明 `BackendModule` 并注册
在 `module.py` 中声明模块契约：

```python
from app.core.module import BackendModule
from app.modules.execution.router import router

execution_module = BackendModule(
    id="execution",
    name="压测任务编排",
    description="任务创建、队列调度与实时日志流",
    version="0.1.0",
    router=router,
    api_prefix="/execution",
    capabilities=("task_dispatch", "live_logs"),
    on_startup=None,      # 可选：FastAPI lifespan 启动钩子
    on_shutdown=None,     # 可选：FastAPI lifespan 清理钩子
    health_probe=None,    # 可选：接入 /api/v1/health 检查
)
```

然后在 `backend/app/modules/registry.py` 的 `ALL_MODULES` 中追加该模块即可自动挂载路由、生命周期钩子并暴露到 `GET /api/v1/platform/info`。

### 步骤 3：跨模块解耦与插件扩展点
- **禁止跨模块直连对方 Repository / 集合**：跨模块协作优先通过对方暴露的 `service` 接口或 `EventBus`（`app/core/events.py`）。
- **订阅领域事件**：在模块的 `on_startup` 中通过 `app.state.event_bus.subscribe(event_name, handler)` 监听事件（例如监听 `analytics.baseline_updated` 触发飞书/企微通知或审计落库）。
- **新增指标体系（`MetricProfile`）**：在 `app/core/metrics.py` 或模块 `on_startup` 中向 `app.state.metric_registry.register(...)` 注册新场景（如 HTTP API / 多模态 / Embedding）的指标定义及优劣方向。
- **新增压测执行器插件（`RunnerAdapter`）**：实现 `app/core/runner.py` 中的 `RunnerAdapter` 协议并注册到 `app.state.runner_registry`。

---

## 2. 前端扩展：新增一个业务功能模块

### 步骤 1：创建模块目录
在 `frontend/src/modules/<domain>/` 下创建垂直切片目录（基础交互控件统一按需引入 `naive-ui` 组件，严禁使用外部 CDN 链接加载库或字体，确保内网纯离线构建）：

```text
frontend/src/modules/<domain>/
├── module.ts         # 导出 PlatformModule 描述对象（导航 + 路由）
├── api/              # 基于 @/core/api/httpClient.ts 的接口请求
├── types/            # 与后端 schemas.py 对齐的 TS 类型
├── components/       # 本模块私有组件
└── views/            # 页面组件（建议路由按需懒加载）
```

### 步骤 2：实现 `PlatformModule` 并注册
在 `module.ts` 中声明模块元信息、左侧导航分组和懒加载路由：

```ts
import { Play } from 'lucide-vue-next'
import type { PlatformModule } from '@/core/registry/types'

export const executionModule: PlatformModule = {
  id: 'execution',
  name: '压测执行',
  description: '发起压测任务并实时追踪日志与进度',
  order: 30,
  status: 'active',
  navGroup: {
    id: 'execution',
    label: '压测执行',
    items: [
      {
        id: 'tasks',
        label: '任务列表',
        to: '/execution/tasks',
        icon: Play,
        matchRouteNames: ['execution-tasks'],
      },
    ],
  },
  routes: [
    {
      path: '/execution/tasks',
      name: 'execution-tasks',
      component: () => import('@/modules/execution/views/TasksView.vue'),
      meta: {
        moduleId: 'execution',
        title: '任务列表',
        subtitle: '压测任务调度与实时日志监控',
      },
    },
  ],
}
```

然后在 `frontend/src/core/registry/index.ts` 的 `MODULE_LIST` 中加入该模块，左侧导航、路由表和平台工作台（`/platform`）都会自动装配，无需修改 `AppShell.vue` 或 `router/index.ts`。

### 步骤 3：复用平台底座与依赖方向红线
- **单向依赖原则**：`modules/*` → `shared/*` → `core/*`；严禁 `shared/` 或 `core/` 反向 import 任何具体业务模块。
- **统一 HTTP 客户端**：使用 `@/core/api/httpClient.ts` 的 `requestJson`；全局鉴权或项目上下文头通过 `registerHeaderProvider()` 注入。
- **实时流能力**：压测实时日志或进度推送直接复用 `@/core/realtime/useEventStream.ts`。
- **公共组件**：通用图表与 UI 控件放在 `frontend/src/shared/charts/` 与 `frontend/src/shared/ui/`。

---

## 3. 演进路线参考

- **Phase 1（已完成）**：前后端骨架模块化（`core + modules`）、模块注册中心、异步事件总线、指标注册表、Runner 插件协议、平台工作台与零破坏迁移现有看板。
- **Phase 2（规划中）**：接入关系型控制面数据库（PostgreSQL + Alembic）、多项目隔离与 RBAC、用例/环境/SLO 模板管理与标准数据入库 API（`POST /api/v1/ingest/runs`）。
- **Phase 3（规划中）**：引入队列与独立 Runner Worker，支持页面发起压测、SSE 实时日志流与自动入库分析闭环。
- **Phase 4（规划中）**：多压测类型指标扩展、CI/CD 质量门禁、定时巡检、报告导出与监控时序联动。
