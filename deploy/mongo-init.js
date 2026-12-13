// MongoDB 初始化脚本：创建 perf_latency 集合、4 个内置视图及 6 个索引（幂等可执行）
// 用法：
//   1. 自动执行：Docker Compose 启用 local-mongo profile 时挂载至 /docker-entrypoint-initdb.d/
//   2. 手动执行：mongosh "<MONGO_URI>" deploy/mongo-init.js

const targetDb = db.getSiblingDB("perf_db");

const existingNames = new Set(targetDb.getCollectionNames());

if (!existingNames.has("perf_latency")) {
  targetDb.createCollection("perf_latency");
}

const views = [
  {
    name: "table_acg_single_instance_latency",
    pipeline: [{ $match: { node_count: 1 } }],
  },
  {
    name: "table_acg_cluster_instance_latency",
    pipeline: [{ $match: { node_count: { $gt: 1 } } }],
  },
  {
    name: "table_acg_single_instance_latency_baseline",
    pipeline: [{ $match: { node_count: 1, baseline: true } }],
  },
  {
    name: "table_acg_cluster_instance_latency_baseline",
    pipeline: [{ $match: { node_count: { $gt: 1 }, baseline: true } }],
  },
];

for (const v of views) {
  if (!existingNames.has(v.name)) {
    targetDb.createView(v.name, "perf_latency", v.pipeline);
  }
}

targetDb.perf_latency.createIndex(
  { execution_id: 1, testcaseID: 1, concurrency: 1 },
  { name: "uniq_exec_case_conc", unique: true }
);
targetDb.perf_latency.createIndex(
  { run_id: 1, concurrency: 1 },
  { name: "idx_run_conc" }
);
targetDb.perf_latency.createIndex(
  { hw_info_id: 1, testcaseID: 1, node_count: 1, concurrency: 1, run_started_at: -1 },
  { name: "idx_baseline", partialFilterExpression: { baseline: true } }
);
targetDb.perf_latency.createIndex(
  { testcaseID: 1, node_count: 1, P90_TTFT: 1 },
  { name: "idx_slo_ttft" }
);
targetDb.perf_latency.createIndex(
  { hw_info_id: 1, testcaseID: 1, run_started_at: -1 },
  { name: "idx_env_trend" }
);
targetDb.perf_latency.createIndex(
  { run_started_at: -1 },
  { name: "idx_run_started_at" }
);

print("perf_db initialized: perf_latency + 4 views + 6 indexes ready.");
