// MongoDB 初始化脚本：创建 perf_runs、perf_benchmarks 两张核心集合及 5 个索引（幂等可执行）
// 用法：
//   1. 自动执行：Docker Compose 启用 local-mongo profile 时挂载至 /docker-entrypoint-initdb.d/
//   2. 手动执行：mongosh "<MONGO_URI>" deploy/mongo-init.js

const targetDb = db.getSiblingDB("perf_db");

const existingNames = new Set(targetDb.getCollectionNames());

if (!existingNames.has("perf_runs")) {
  targetDb.createCollection("perf_runs");
}

if (!existingNames.has("perf_benchmarks")) {
  targetDb.createCollection("perf_benchmarks");
}

// perf_runs 索引（3 个）
targetDb.perf_runs.createIndex(
  { run_id: 1 },
  { name: "uniq_run_id", unique: true }
);
targetDb.perf_runs.createIndex(
  { "build_info.version": 1, deploy_mode: 1, is_baseline: 1 },
  { name: "idx_run_version_mode_baseline" }
);
targetDb.perf_runs.createIndex(
  { started_at: -1 },
  { name: "idx_run_started_at" }
);

// perf_benchmarks 索引（3 个）
targetDb.perf_benchmarks.createIndex(
  { benchmark_id: 1 },
  { name: "uniq_benchmark_id", unique: true }
);
targetDb.perf_benchmarks.createIndex(
  { run_id: 1, testcase_id: 1, "workload.concurrency": 1 },
  { name: "uniq_run_case_conc", unique: true }
);
targetDb.perf_benchmarks.createIndex(
  {
    run_id: 1,
    "routing.router_type": 1,
    "routing.algorithm": 1,
    "workload.input_tokens": 1,
    "workload.concurrency": 1,
  },
  { name: "idx_run_matrix" }
);

print("perf_db initialized: perf_runs + perf_benchmarks + 6 indexes ready.");
