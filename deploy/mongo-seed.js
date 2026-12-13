// 本地演示与集成测试种子数据脚本（共 16 条记录，4 个压测轮次，v1.0.0 基线 + v1.1.0 候选版本）
// 幂等执行：按唯一键 (execution_id, testcaseID, concurrency) 使用 $setOnInsert，不会覆盖已有数据。
// 用法（请先执行 deploy/mongo-init.js 创建视图与索引）：
//   mongosh "<MONGO_URI>" deploy/mongo-seed.js
//   或通过 Docker：
//   docker compose --profile local-mongo exec -T mongo mongosh "mongodb://admin:change_me_123@127.0.0.1:27017/perf_db?authSource=admin" < deploy/mongo-seed.js

const targetDb = db.getSiblingDB("perf_db");

const seedDocs = [
  {
    "execution_id": "exec-20261201-single-base",
    "concurrency": 1,
    "testcaseID": "acg_gw_semantic_1024_512",
    "P90_E2EL": 11450,
    "P90_TTFT": 230,
    "access_path": "gateway",
    "baseline": true,
    "cpu_type": "x86_64",
    "custom": {
      "sample_count": 150,
      "duration_s": 300,
      "run_finished_at": new Date("2026-12-01T10:05:00Z"),
      "resource_metrics": {
        "cpu_avg_pct": 22.5,
        "mem_peak_mb": 18200
      },
      "errors": {
        "dist": {},
        "details": []
      }
    },
    "date_version": "20261201",
    "env_key_hardware_config": {
      "gpu": "8x H100 80GB",
      "cpu": "Intel Xeon Platinum 8480+",
      "mem_gb": 1024,
      "nic": "200GbE"
    },
    "env_key_software_config": {
      "engine": "vLLM 0.6.4",
      "model": "Qwen2.5-72B-Instruct",
      "cuda": "12.4",
      "gateway": "acg-router",
      "gateway_ver": "v1.0.0"
    },
    "hw_info_id": "hw-single-h100-01",
    "mean_E2EL": 10820,
    "mean_TTFT": 185,
    "mean_throughput": 48.2,
    "node_count": 1,
    "product_type": "ACG-Standard",
    "router_type": "semantic",
    "run_id": "run-20261201-v1.0-baseline",
    "run_started_at": new Date("2026-12-01T10:00:00Z"),
    "slo": {
      "tier": "L1",
      "p90_ttft_ms": 2000,
      "success_rate_min": 0.99
    },
    "success_rate": 1,
    "throughput": 48.2,
    "token_ratio": "1024:512",
    "version": "v1.0.0"
  },
  {
    "execution_id": "exec-20261201-single-base",
    "concurrency": 8,
    "testcaseID": "acg_gw_semantic_1024_512",
    "P90_E2EL": 13800,
    "P90_TTFT": 580,
    "access_path": "gateway",
    "baseline": true,
    "cpu_type": "x86_64",
    "custom": {
      "sample_count": 150,
      "duration_s": 300,
      "run_finished_at": new Date("2026-12-01T10:05:00Z"),
      "resource_metrics": {
        "cpu_avg_pct": 48,
        "mem_peak_mb": 24500
      },
      "errors": {
        "dist": {},
        "details": []
      }
    },
    "date_version": "20261201",
    "env_key_hardware_config": {
      "gpu": "8x H100 80GB",
      "cpu": "Intel Xeon Platinum 8480+",
      "mem_gb": 1024,
      "nic": "200GbE"
    },
    "env_key_software_config": {
      "engine": "vLLM 0.6.4",
      "model": "Qwen2.5-72B-Instruct",
      "cuda": "12.4",
      "gateway": "acg-router",
      "gateway_ver": "v1.0.0"
    },
    "hw_info_id": "hw-single-h100-01",
    "mean_E2EL": 12580,
    "mean_TTFT": 420,
    "mean_throughput": 42.1,
    "node_count": 1,
    "product_type": "ACG-Standard",
    "router_type": "semantic",
    "run_id": "run-20261201-v1.0-baseline",
    "run_started_at": new Date("2026-12-01T10:00:00Z"),
    "slo": {
      "tier": "L1",
      "p90_ttft_ms": 2000,
      "success_rate_min": 0.99
    },
    "success_rate": 1,
    "throughput": 336.8,
    "token_ratio": "1024:512",
    "version": "v1.0.0"
  },
  {
    "testcaseID": "acg_gw_semantic_1024_512",
    "concurrency": 16,
    "execution_id": "exec-20261201-single-base",
    "P90_E2EL": 17900,
    "P90_TTFT": 1320,
    "access_path": "gateway",
    "baseline": true,
    "cpu_type": "x86_64",
    "custom": {
      "sample_count": 150,
      "duration_s": 300,
      "run_finished_at": new Date("2026-12-01T10:05:00Z"),
      "resource_metrics": {
        "cpu_avg_pct": 71.2,
        "mem_peak_mb": 31200
      },
      "errors": {
        "dist": {},
        "details": []
      }
    },
    "date_version": "20261201",
    "env_key_hardware_config": {
      "gpu": "8x H100 80GB",
      "cpu": "Intel Xeon Platinum 8480+",
      "mem_gb": 1024,
      "nic": "200GbE"
    },
    "env_key_software_config": {
      "engine": "vLLM 0.6.4",
      "model": "Qwen2.5-72B-Instruct",
      "cuda": "12.4",
      "gateway": "acg-router",
      "gateway_ver": "v1.0.0"
    },
    "hw_info_id": "hw-single-h100-01",
    "mean_E2EL": 15730,
    "mean_TTFT": 890,
    "mean_throughput": 34.5,
    "node_count": 1,
    "product_type": "ACG-Standard",
    "router_type": "semantic",
    "run_id": "run-20261201-v1.0-baseline",
    "run_started_at": new Date("2026-12-01T10:00:00Z"),
    "slo": {
      "tier": "L1",
      "p90_ttft_ms": 2000,
      "success_rate_min": 0.99
    },
    "success_rate": 1,
    "throughput": 552,
    "token_ratio": "1024:512",
    "version": "v1.0.0"
  },
  {
    "execution_id": "exec-20261201-single-base",
    "concurrency": 32,
    "testcaseID": "acg_gw_semantic_1024_512",
    "P90_E2EL": 29800,
    "P90_TTFT": 2680,
    "access_path": "gateway",
    "baseline": true,
    "cpu_type": "x86_64",
    "custom": {
      "sample_count": 150,
      "duration_s": 300,
      "run_finished_at": new Date("2026-12-01T10:05:00Z"),
      "resource_metrics": {
        "cpu_avg_pct": 91.5,
        "mem_peak_mb": 38900
      },
      "errors": {
        "dist": {
          "504_timeout": 3
        },
        "details": []
      }
    },
    "date_version": "20261201",
    "env_key_hardware_config": {
      "gpu": "8x H100 80GB",
      "cpu": "Intel Xeon Platinum 8480+",
      "mem_gb": 1024,
      "nic": "200GbE"
    },
    "env_key_software_config": {
      "engine": "vLLM 0.6.4",
      "model": "Qwen2.5-72B-Instruct",
      "cuda": "12.4",
      "gateway": "acg-router",
      "gateway_ver": "v1.0.0"
    },
    "hw_info_id": "hw-single-h100-01",
    "mean_E2EL": 25430,
    "mean_TTFT": 1950,
    "mean_throughput": 21.8,
    "node_count": 1,
    "product_type": "ACG-Standard",
    "router_type": "semantic",
    "run_id": "run-20261201-v1.0-baseline",
    "run_started_at": new Date("2026-12-01T10:00:00Z"),
    "slo": {
      "tier": "L1",
      "p90_ttft_ms": 2000,
      "success_rate_min": 0.99
    },
    "success_rate": 0.98,
    "throughput": 697.6,
    "token_ratio": "1024:512",
    "version": "v1.0.0"
  },
  {
    "testcaseID": "acg_gw_aggregate_2048_512",
    "concurrency": 16,
    "execution_id": "exec-20261202-cluster-base",
    "P90_E2EL": 14600,
    "P90_TTFT": 720,
    "access_path": "gateway",
    "baseline": true,
    "cpu_type": "x86_64",
    "custom": {
      "sample_count": 200,
      "duration_s": 600,
      "run_finished_at": new Date("2026-12-02T09:10:00Z"),
      "resource_metrics": {
        "cpu_avg_pct": 35,
        "mem_peak_mb": 42000
      },
      "errors": {
        "dist": {},
        "details": []
      }
    },
    "date_version": "20261202",
    "env_key_hardware_config": {
      "nodes": 4,
      "gpu_per_node": "8x H100 80GB",
      "cpu": "Intel Xeon Platinum 8480+",
      "mem_gb_per_node": 1024,
      "interconnect": "InfiniBand 400G"
    },
    "env_key_software_config": {
      "engine": "vLLM 0.6.4",
      "model": "DeepSeek-V3",
      "cuda": "12.4",
      "gateway": "acg-router",
      "gateway_ver": "v1.0.0"
    },
    "hw_info_id": "hw-cluster-4x-h100-01",
    "mean_E2EL": 13150,
    "mean_TTFT": 510,
    "mean_throughput": 40.5,
    "node_count": 4,
    "product_type": "ACG-Cluster",
    "router_type": "aggregate",
    "run_id": "run-20261202-v1.0-cluster-baseline",
    "run_started_at": new Date("2026-12-02T09:00:00Z"),
    "slo": {
      "tier": "L2",
      "p90_ttft_ms": 2500,
      "success_rate_min": 0.99
    },
    "success_rate": 1,
    "throughput": 648,
    "token_ratio": "2048:512",
    "version": "v1.0.0"
  },
  {
    "execution_id": "exec-20261202-cluster-base",
    "concurrency": 64,
    "testcaseID": "acg_gw_aggregate_2048_512",
    "P90_E2EL": 20100,
    "P90_TTFT": 1690,
    "access_path": "gateway",
    "baseline": true,
    "cpu_type": "x86_64",
    "custom": {
      "sample_count": 200,
      "duration_s": 600,
      "run_finished_at": new Date("2026-12-02T09:10:00Z"),
      "resource_metrics": {
        "cpu_avg_pct": 72.4,
        "mem_peak_mb": 68500
      },
      "errors": {
        "dist": {
          "429_rate_limit": 1
        },
        "details": []
      }
    },
    "date_version": "20261202",
    "env_key_hardware_config": {
      "nodes": 4,
      "gpu_per_node": "8x H100 80GB",
      "cpu": "Intel Xeon Platinum 8480+",
      "mem_gb_per_node": 1024,
      "interconnect": "InfiniBand 400G"
    },
    "env_key_software_config": {
      "engine": "vLLM 0.6.4",
      "model": "DeepSeek-V3",
      "cuda": "12.4",
      "gateway": "acg-router",
      "gateway_ver": "v1.0.0"
    },
    "hw_info_id": "hw-cluster-4x-h100-01",
    "mean_E2EL": 17590,
    "mean_TTFT": 1180,
    "mean_throughput": 31.2,
    "node_count": 4,
    "product_type": "ACG-Cluster",
    "router_type": "aggregate",
    "run_id": "run-20261202-v1.0-cluster-baseline",
    "run_started_at": new Date("2026-12-02T09:00:00Z"),
    "slo": {
      "tier": "L2",
      "p90_ttft_ms": 2500,
      "success_rate_min": 0.99
    },
    "success_rate": 0.995,
    "throughput": 1996.8,
    "token_ratio": "2048:512",
    "version": "v1.0.0"
  },
  {
    "testcaseID": "acg_gw_aggregate_2048_512",
    "concurrency": 128,
    "execution_id": "exec-20261202-cluster-base",
    "P90_E2EL": 36500,
    "P90_TTFT": 3380,
    "access_path": "gateway",
    "baseline": true,
    "cpu_type": "x86_64",
    "custom": {
      "sample_count": 200,
      "duration_s": 600,
      "run_finished_at": new Date("2026-12-02T09:10:00Z"),
      "resource_metrics": {
        "cpu_avg_pct": 94.1,
        "mem_peak_mb": 91200
      },
      "errors": {
        "dist": {
          "504_timeout": 9,
          "429_rate_limit": 3
        },
        "details": []
      }
    },
    "date_version": "20261202",
    "env_key_hardware_config": {
      "nodes": 4,
      "gpu_per_node": "8x H100 80GB",
      "cpu": "Intel Xeon Platinum 8480+",
      "mem_gb_per_node": 1024,
      "interconnect": "InfiniBand 400G"
    },
    "env_key_software_config": {
      "engine": "vLLM 0.6.4",
      "model": "DeepSeek-V3",
      "cuda": "12.4",
      "gateway": "acg-router",
      "gateway_ver": "v1.0.0"
    },
    "hw_info_id": "hw-cluster-4x-h100-01",
    "mean_E2EL": 30280,
    "mean_TTFT": 2450,
    "mean_throughput": 18.4,
    "node_count": 4,
    "product_type": "ACG-Cluster",
    "router_type": "aggregate",
    "run_id": "run-20261202-v1.0-cluster-baseline",
    "run_started_at": new Date("2026-12-02T09:00:00Z"),
    "slo": {
      "tier": "L2",
      "p90_ttft_ms": 2500,
      "success_rate_min": 0.99
    },
    "success_rate": 0.94,
    "throughput": 2355.2,
    "token_ratio": "2048:512",
    "version": "v1.0.0"
  },
  {
    "testcaseID": "acg_gw_semantic_1024_512",
    "concurrency": 1,
    "execution_id": "exec-20261210-single-v11",
    "P90_E2EL": 10520,
    "P90_TTFT": 195,
    "access_path": "gateway",
    "baseline": false,
    "cpu_type": "x86_64",
    "custom": {
      "sample_count": 180,
      "duration_s": 300,
      "run_finished_at": new Date("2026-12-10T14:05:00Z"),
      "resource_metrics": {
        "cpu_avg_pct": 20.1,
        "mem_peak_mb": 17900
      },
      "errors": {
        "dist": {},
        "details": []
      }
    },
    "date_version": "20261210",
    "env_key_hardware_config": {
      "gpu": "8x H100 80GB",
      "cpu": "Intel Xeon Platinum 8480+",
      "mem_gb": 1024,
      "nic": "200GbE"
    },
    "env_key_software_config": {
      "engine": "vLLM 0.6.4",
      "model": "Qwen2.5-72B-Instruct",
      "cuda": "12.4",
      "gateway": "acg-router",
      "gateway_ver": "v1.1.0"
    },
    "hw_info_id": "hw-single-h100-01",
    "mean_E2EL": 10000,
    "mean_TTFT": 155,
    "mean_throughput": 52,
    "node_count": 1,
    "product_type": "ACG-Standard",
    "router_type": "semantic",
    "run_id": "run-20261210-v1.1",
    "run_started_at": new Date("2026-12-10T14:00:00Z"),
    "slo": {
      "tier": "L1",
      "p90_ttft_ms": 2000,
      "success_rate_min": 0.99
    },
    "success_rate": 1,
    "throughput": 52,
    "token_ratio": "1024:512",
    "version": "v1.1.0"
  },
  {
    "execution_id": "exec-20261210-single-v11",
    "concurrency": 8,
    "testcaseID": "acg_gw_semantic_1024_512",
    "P90_E2EL": 12100,
    "P90_TTFT": 465,
    "access_path": "gateway",
    "baseline": false,
    "cpu_type": "x86_64",
    "custom": {
      "sample_count": 180,
      "duration_s": 300,
      "run_finished_at": new Date("2026-12-10T14:05:00Z"),
      "resource_metrics": {
        "cpu_avg_pct": 43.4,
        "mem_peak_mb": 23800
      },
      "errors": {
        "dist": {},
        "details": []
      }
    },
    "date_version": "20261210",
    "env_key_hardware_config": {
      "gpu": "8x H100 80GB",
      "cpu": "Intel Xeon Platinum 8480+",
      "mem_gb": 1024,
      "nic": "200GbE"
    },
    "env_key_software_config": {
      "engine": "vLLM 0.6.4",
      "model": "Qwen2.5-72B-Instruct",
      "cuda": "12.4",
      "gateway": "acg-router",
      "gateway_ver": "v1.1.0"
    },
    "hw_info_id": "hw-single-h100-01",
    "mean_E2EL": 11280,
    "mean_TTFT": 340,
    "mean_throughput": 46.8,
    "node_count": 1,
    "product_type": "ACG-Standard",
    "router_type": "semantic",
    "run_id": "run-20261210-v1.1",
    "run_started_at": new Date("2026-12-10T14:00:00Z"),
    "slo": {
      "tier": "L1",
      "p90_ttft_ms": 2000,
      "success_rate_min": 0.99
    },
    "success_rate": 1,
    "throughput": 374.4,
    "token_ratio": "1024:512",
    "version": "v1.1.0"
  },
  {
    "testcaseID": "acg_gw_semantic_1024_512",
    "concurrency": 16,
    "execution_id": "exec-20261210-single-v11",
    "P90_E2EL": 15200,
    "P90_TTFT": 1040,
    "access_path": "gateway",
    "baseline": false,
    "cpu_type": "x86_64",
    "custom": {
      "sample_count": 180,
      "duration_s": 300,
      "run_finished_at": new Date("2026-12-10T14:05:00Z"),
      "resource_metrics": {
        "cpu_avg_pct": 65.8,
        "mem_peak_mb": 29800
      },
      "errors": {
        "dist": {},
        "details": []
      }
    },
    "date_version": "20261210",
    "env_key_hardware_config": {
      "gpu": "8x H100 80GB",
      "cpu": "Intel Xeon Platinum 8480+",
      "mem_gb": 1024,
      "nic": "200GbE"
    },
    "env_key_software_config": {
      "engine": "vLLM 0.6.4",
      "model": "Qwen2.5-72B-Instruct",
      "cuda": "12.4",
      "gateway": "acg-router",
      "gateway_ver": "v1.1.0"
    },
    "hw_info_id": "hw-single-h100-01",
    "mean_E2EL": 13770,
    "mean_TTFT": 710,
    "mean_throughput": 39.2,
    "node_count": 1,
    "product_type": "ACG-Standard",
    "router_type": "semantic",
    "run_id": "run-20261210-v1.1",
    "run_started_at": new Date("2026-12-10T14:00:00Z"),
    "slo": {
      "tier": "L1",
      "p90_ttft_ms": 2000,
      "success_rate_min": 0.99
    },
    "success_rate": 1,
    "throughput": 627.2,
    "token_ratio": "1024:512",
    "version": "v1.1.0"
  },
  {
    "execution_id": "exec-20261210-single-v11",
    "concurrency": 32,
    "testcaseID": "acg_gw_semantic_1024_512",
    "P90_E2EL": 23600,
    "P90_TTFT": 1920,
    "access_path": "gateway",
    "baseline": false,
    "cpu_type": "x86_64",
    "custom": {
      "sample_count": 180,
      "duration_s": 300,
      "run_finished_at": new Date("2026-12-10T14:05:00Z"),
      "resource_metrics": {
        "cpu_avg_pct": 86.2,
        "mem_peak_mb": 36400
      },
      "errors": {
        "dist": {
          "504_timeout": 1
        },
        "details": []
      }
    },
    "date_version": "20261210",
    "env_key_hardware_config": {
      "gpu": "8x H100 80GB",
      "cpu": "Intel Xeon Platinum 8480+",
      "mem_gb": 1024,
      "nic": "200GbE"
    },
    "env_key_software_config": {
      "engine": "vLLM 0.6.4",
      "model": "Qwen2.5-72B-Instruct",
      "cuda": "12.4",
      "gateway": "acg-router",
      "gateway_ver": "v1.1.0"
    },
    "hw_info_id": "hw-single-h100-01",
    "mean_E2EL": 20800,
    "mean_TTFT": 1480,
    "mean_throughput": 26.5,
    "node_count": 1,
    "product_type": "ACG-Standard",
    "router_type": "semantic",
    "run_id": "run-20261210-v1.1",
    "run_started_at": new Date("2026-12-10T14:00:00Z"),
    "slo": {
      "tier": "L1",
      "p90_ttft_ms": 2000,
      "success_rate_min": 0.99
    },
    "success_rate": 0.995,
    "throughput": 848,
    "token_ratio": "1024:512",
    "version": "v1.1.0"
  },
  {
    "testcaseID": "acg_direct_1024_512",
    "concurrency": 8,
    "execution_id": "exec-20261210-single-v11",
    "P90_E2EL": 11600,
    "P90_TTFT": 410,
    "access_path": "direct",
    "baseline": false,
    "cpu_type": "x86_64",
    "custom": {
      "sample_count": 160,
      "duration_s": 300,
      "run_finished_at": new Date("2026-12-10T14:25:00Z"),
      "resource_metrics": {
        "cpu_avg_pct": 39.2,
        "mem_peak_mb": 22100
      },
      "errors": {
        "dist": {},
        "details": []
      }
    },
    "date_version": "20261210",
    "env_key_hardware_config": {
      "gpu": "8x H100 80GB",
      "cpu": "Intel Xeon Platinum 8480+",
      "mem_gb": 1024,
      "nic": "200GbE"
    },
    "env_key_software_config": {
      "engine": "vLLM 0.6.4",
      "model": "Qwen2.5-72B-Instruct",
      "cuda": "12.4",
      "gateway": "acg-router",
      "gateway_ver": "none"
    },
    "hw_info_id": "hw-single-h100-01",
    "mean_E2EL": 10850,
    "mean_TTFT": 295,
    "mean_throughput": 48.5,
    "node_count": 1,
    "product_type": "ACG-Standard",
    "router_type": "direct",
    "run_id": "run-20261210-v1.1",
    "run_started_at": new Date("2026-12-10T14:20:00Z"),
    "slo": {
      "tier": "L1",
      "p90_ttft_ms": 2000,
      "success_rate_min": 0.99
    },
    "success_rate": 1,
    "throughput": 388,
    "token_ratio": "1024:512",
    "version": "v1.1.0"
  },
  {
    "execution_id": "exec-20261210-single-v11",
    "concurrency": 16,
    "testcaseID": "acg_direct_1024_512",
    "P90_E2EL": 14350,
    "P90_TTFT": 910,
    "access_path": "direct",
    "baseline": false,
    "cpu_type": "x86_64",
    "custom": {
      "sample_count": 160,
      "duration_s": 300,
      "run_finished_at": new Date("2026-12-10T14:25:00Z"),
      "resource_metrics": {
        "cpu_avg_pct": 61,
        "mem_peak_mb": 28400
      },
      "errors": {
        "dist": {},
        "details": []
      }
    },
    "date_version": "20261210",
    "env_key_hardware_config": {
      "gpu": "8x H100 80GB",
      "cpu": "Intel Xeon Platinum 8480+",
      "mem_gb": 1024,
      "nic": "200GbE"
    },
    "env_key_software_config": {
      "engine": "vLLM 0.6.4",
      "model": "Qwen2.5-72B-Instruct",
      "cuda": "12.4",
      "gateway": "acg-router",
      "gateway_ver": "none"
    },
    "hw_info_id": "hw-single-h100-01",
    "mean_E2EL": 13110,
    "mean_TTFT": 620,
    "mean_throughput": 41,
    "node_count": 1,
    "product_type": "ACG-Standard",
    "router_type": "direct",
    "run_id": "run-20261210-v1.1",
    "run_started_at": new Date("2026-12-10T14:20:00Z"),
    "slo": {
      "tier": "L1",
      "p90_ttft_ms": 2000,
      "success_rate_min": 0.99
    },
    "success_rate": 1,
    "throughput": 656,
    "token_ratio": "1024:512",
    "version": "v1.1.0"
  },
  {
    "execution_id": "exec-20261212-cluster-v11",
    "concurrency": 16,
    "testcaseID": "acg_gw_aggregate_2048_512",
    "P90_E2EL": 13200,
    "P90_TTFT": 610,
    "access_path": "gateway",
    "baseline": false,
    "cpu_type": "x86_64",
    "custom": {
      "sample_count": 200,
      "duration_s": 600,
      "run_finished_at": new Date("2026-12-12T10:10:00Z"),
      "resource_metrics": {
        "cpu_avg_pct": 31.8,
        "mem_peak_mb": 40500
      },
      "errors": {
        "dist": {},
        "details": []
      }
    },
    "date_version": "20261212",
    "env_key_hardware_config": {
      "nodes": 4,
      "gpu_per_node": "8x H100 80GB",
      "cpu": "Intel Xeon Platinum 8480+",
      "mem_gb_per_node": 1024,
      "interconnect": "InfiniBand 400G"
    },
    "env_key_software_config": {
      "engine": "vLLM 0.6.4",
      "model": "DeepSeek-V3",
      "cuda": "12.4",
      "gateway": "acg-router",
      "gateway_ver": "v1.1.0"
    },
    "hw_info_id": "hw-cluster-4x-h100-01",
    "mean_E2EL": 12010,
    "mean_TTFT": 430,
    "mean_throughput": 44.2,
    "node_count": 4,
    "product_type": "ACG-Cluster",
    "router_type": "aggregate",
    "run_id": "run-20261212-v1.1-cluster",
    "run_started_at": new Date("2026-12-12T10:00:00Z"),
    "slo": {
      "tier": "L2",
      "p90_ttft_ms": 2500,
      "success_rate_min": 0.99
    },
    "success_rate": 1,
    "throughput": 707.2,
    "token_ratio": "2048:512",
    "version": "v1.1.0"
  },
  {
    "testcaseID": "acg_gw_aggregate_2048_512",
    "concurrency": 64,
    "execution_id": "exec-20261212-cluster-v11",
    "P90_E2EL": 17400,
    "P90_TTFT": 1390,
    "access_path": "gateway",
    "baseline": false,
    "cpu_type": "x86_64",
    "custom": {
      "sample_count": 200,
      "duration_s": 600,
      "run_finished_at": new Date("2026-12-12T10:10:00Z"),
      "resource_metrics": {
        "cpu_avg_pct": 66,
        "mem_peak_mb": 64200
      },
      "errors": {
        "dist": {},
        "details": []
      }
    },
    "date_version": "20261212",
    "env_key_hardware_config": {
      "nodes": 4,
      "gpu_per_node": "8x H100 80GB",
      "cpu": "Intel Xeon Platinum 8480+",
      "mem_gb_per_node": 1024,
      "interconnect": "InfiniBand 400G"
    },
    "env_key_software_config": {
      "engine": "vLLM 0.6.4",
      "model": "DeepSeek-V3",
      "cuda": "12.4",
      "gateway": "acg-router",
      "gateway_ver": "v1.1.0"
    },
    "hw_info_id": "hw-cluster-4x-h100-01",
    "mean_E2EL": 15260,
    "mean_TTFT": 960,
    "mean_throughput": 35.8,
    "node_count": 4,
    "product_type": "ACG-Cluster",
    "router_type": "aggregate",
    "run_id": "run-20261212-v1.1-cluster",
    "run_started_at": new Date("2026-12-12T10:00:00Z"),
    "slo": {
      "tier": "L2",
      "p90_ttft_ms": 2500,
      "success_rate_min": 0.99
    },
    "success_rate": 1,
    "throughput": 2291.2,
    "token_ratio": "2048:512",
    "version": "v1.1.0"
  },
  {
    "execution_id": "exec-20261212-cluster-v11",
    "concurrency": 128,
    "testcaseID": "acg_gw_aggregate_2048_512",
    "P90_E2EL": 28900,
    "P90_TTFT": 2420,
    "access_path": "gateway",
    "baseline": false,
    "cpu_type": "x86_64",
    "custom": {
      "sample_count": 200,
      "duration_s": 600,
      "run_finished_at": new Date("2026-12-12T10:10:00Z"),
      "resource_metrics": {
        "cpu_avg_pct": 89.5,
        "mem_peak_mb": 86400
      },
      "errors": {
        "dist": {
          "504_timeout": 5,
          "502_bad_gateway": 3
        },
        "details": [
          {
            "code": 504,
            "msg": "upstream request timeout after 30s"
          }
        ]
      }
    },
    "date_version": "20261212",
    "env_key_hardware_config": {
      "nodes": 4,
      "gpu_per_node": "8x H100 80GB",
      "cpu": "Intel Xeon Platinum 8480+",
      "mem_gb_per_node": 1024,
      "interconnect": "InfiniBand 400G"
    },
    "env_key_software_config": {
      "engine": "vLLM 0.6.4",
      "model": "DeepSeek-V3",
      "cuda": "12.4",
      "gateway": "acg-router",
      "gateway_ver": "v1.1.0"
    },
    "hw_info_id": "hw-cluster-4x-h100-01",
    "mean_E2EL": 24250,
    "mean_TTFT": 1890,
    "mean_throughput": 22.9,
    "node_count": 4,
    "product_type": "ACG-Cluster",
    "router_type": "aggregate",
    "run_id": "run-20261212-v1.1-cluster",
    "run_started_at": new Date("2026-12-12T10:00:00Z"),
    "slo": {
      "tier": "L2",
      "p90_ttft_ms": 2500,
      "success_rate_min": 0.99
    },
    "success_rate": 0.96,
    "throughput": 2931.2,
    "token_ratio": "2048:512",
    "version": "v1.1.0"
  }
];

let inserted = 0;
for (const doc of seedDocs) {
  const res = targetDb.perf_latency.updateOne(
    {
      execution_id: doc.execution_id,
      testcaseID: doc.testcaseID,
      concurrency: doc.concurrency,
    },
    { $setOnInsert: doc },
    { upsert: true }
  );
  if (res.upsertedCount > 0) inserted += 1;
}

print("Seed completed: inserted " + inserted + " / " + seedDocs.length + " documents into perf_db.perf_latency.");
