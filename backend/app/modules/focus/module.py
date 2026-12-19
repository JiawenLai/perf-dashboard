from app.core.module import BackendModule
from app.modules.focus.router import router

focus_module = BackendModule(
    id="focus",
    name="报告重点关注",
    description="团队共享的压测档位关注标记",
    router=router,
    api_prefix="/focus",
    capabilities=("shared_benchmark_focus",),
)
