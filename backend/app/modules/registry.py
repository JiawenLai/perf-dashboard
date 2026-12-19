from app.core.module import BackendModule, ModuleRegistry
from app.modules.analytics.module import analytics_module
from app.modules.focus.module import focus_module

# 所有平台业务模块的集中注册表：
# 新增功能模块时，在 `app/modules/<domain>/` 实现 BackendModule 并追加到此列表即可。
ALL_MODULES: tuple[BackendModule, ...] = (
    analytics_module,
    focus_module,
)


def build_module_registry(enabled_modules: set[str] | None = None) -> ModuleRegistry:
    registry = ModuleRegistry()
    for module in ALL_MODULES:
        if enabled_modules is not None and module.id not in enabled_modules:
            continue
        registry.register(module)
    return registry
