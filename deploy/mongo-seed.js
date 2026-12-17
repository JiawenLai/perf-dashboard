// 本地演示与集成测试种子数据脚本（终稿 2 表：perf_runs + perf_benchmarks）
// 覆盖 4 个压测轮次（单节点 + 3节点集群，3.1.0_P 基线 + 3.2.0_P 候选）：
//   1. run-20261210-3.1.0p-single  (3.1.0_P 单节点官方基线，1K/70K/300K × C=100/200/400)
//   2. run-20261215-3.2.0p-single  (3.2.0_P 单节点候选，含聚合 round_robin vs least_conn 双算法)
//   3. run-20261212-3.1.0p-cluster (3.1.0_P 3节点集群官方基线，1K/70K/300K × C=100/200/400/600)
//   4. run-20261216-3.2.0p-cluster (3.2.0_P 3节点集群候选，含双算法 + 300K@C=400/600 acg-node-03 慢节点)
//
// 幂等执行：按唯一键使用 $setOnInsert，不会覆盖已有数据。
// 用法（请先执行 deploy/mongo-init.js）：
//   mongosh "<MONGO_URI>" deploy/mongo-seed.js

const targetDb = db.getSiblingDB("perf_db");

const TOKEN_PROFILES = [
  { label: "1K:1K", key: "1k_1k", input: 1024, output: 1024, baseMockTtft: 110, baseBodyUs: 12000, memPerC: 18, netPerC: 2.2 },
  { label: "70K:1K", key: "70k_1k", input: 71680, output: 1024, baseMockTtft: 640, baseBodyUs: 190000, memPerC: 125, netPerC: 14.5 },
  { label: "300K:1K", key: "300k_1k", input: 307200, output: 1024, baseMockTtft: 1260, baseBodyUs: 680000, memPerC: 310, netPerC: 36.0 },
];

function round2(n) {
  return Math.round(n * 100) / 100;
}

function clamp(v, lo, hi) {
  return Math.max(lo, Math.min(hi, v));
}

function buildBenchmarkDoc(plan, profile, sc, concurrency, stepIdx) {
  const isCluster = plan.deploy_mode === "cluster";
  const isDirect = sc.accessPath === "direct";
  const algoSlug = sc.routerAlgorithm ? `_${sc.routerAlgorithm}` : "";
  const testcaseId = isDirect
    ? `acg_direct_${profile.key}`
    : `acg_gw_${sc.routerType}${algoSlug}_${profile.key}`;
  const benchmarkId = `bm-${plan.shortTag}-${testcaseId}-c${concurrency}`;

  const slowNodeBug =
    plan.run_id === "run-20261216-3.2.0p-cluster" &&
    profile.input === 307200 &&
    concurrency >= 400 &&
    !isDirect;

  // 3-node cluster scales ~2.65x single-node capacity
  const capacityScale = isCluster ? 2.65 : 1.0;
  const promptWeight = profile.input === 1024 ? 1.0 : profile.input === 71680 ? 2.1 : 4.05;
  const loadRatio = (concurrency * promptWeight) / (260 * capacityScale);

  const mockHeaderMs = profile.baseMockTtft * (1 + 0.34 * Math.pow(loadRatio, 1.35));
  const sseGapMs =
    (profile.input === 1024 ? 40 : profile.input === 71680 ? 135 : 270) * (1 + 0.2 * loadRatio);

  let reqToMockMs = 0;
  let respToPerfMs = 0;

  if (!isDirect) {
    const routeMult = sc.routerType === "semantic" ? 1.45 : 1.0;
    const overloadPenalty = loadRatio > 1.05 ? Math.pow(loadRatio - 0.85, 2.3) * 400 : 0;
    const bugBoost = slowNodeBug ? 1.35 : 1.0;
    const bodyFactorMs = (profile.baseBodyUs / 1000) * (1 + 0.42 * loadRatio) * plan.versionSpeedup;

    // Request through ACG -> Mock (I1 - O0)
    reqToMockMs =
      ((26 + bodyFactorMs * 0.88) * routeMult * sc.algoFactor + overloadPenalty * 0.78) *
      plan.versionSpeedup *
      bugBoost;
    // Mock response through ACG -> Perf (O3 - I2)
    respToPerfMs =
      ((12 + bodyFactorMs * 0.14) * routeMult * sc.algoFactor + overloadPenalty * 0.22) *
      plan.versionSpeedup *
      bugBoost;
  }

  const p90Ttft = round2(mockHeaderMs + sseGapMs + reqToMockMs + respToPerfMs);
  const meanTtft = round2(p90Ttft * 0.74);
  const p50Ttft = round2(p90Ttft * 0.7);
  const p95Ttft = round2(p90Ttft * 1.18);
  const p99Ttft = round2(p90Ttft * (loadRatio > 1.25 ? 1.85 : 1.36));
  const maxTtft = round2(p99Ttft * 1.32);

  const tpotMean = round2(18.5 + 4.8 * loadRatio + (isDirect ? 0 : 1.1 * sc.algoFactor));
  const tpotP50 = round2(tpotMean * 0.93);
  const tpotP90 = round2(tpotMean * 1.18);
  const tpotP99 = round2(tpotMean * 1.62);

  const meanE2el = round2(meanTtft + profile.output * tpotMean * 0.96);
  const p50E2el = round2(p50Ttft + profile.output * tpotP50 * 0.96);
  const p90E2el = round2(p90Ttft + profile.output * tpotP90 * 1.04);
  const p99E2el = round2(p99Ttft + profile.output * tpotP99 * 1.1);

  const itlMean = round2(tpotMean * 0.98);
  const itlP50 = round2(tpotMean * 0.91);
  const itlP90 = round2(tpotMean * 1.28);
  const itlP99 = round2(tpotMean * (loadRatio > 1.2 ? 3.8 : 2.1));
  const itlMax = round2(itlP99 * 2.2);

  const perReqTp = round2(profile.output / (meanE2el / 1000));
  const saturationEff = loadRatio > 1.2 ? Math.max(0.45, 1 - (loadRatio - 1.2) * 0.28) : 1.0;
  const completionTokS = round2(perReqTp * concurrency * saturationEff);
  const rps = round2(completionTokS / profile.output);
  const promptTokS = round2(rps * profile.input);
  const totalTokS = round2(completionTokS);

  // SLO thresholds from run policy (ACG gateway overhead P90 limit in ms)
  const acgOverheadP90Ms = isDirect ? 0 : round2(reqToMockMs + respToPerfMs);
  const sloLimit =
    (plan.slo.by_input &&
      plan.slo.by_input[profile.label] &&
      plan.slo.by_input[profile.label].p90_acg_overhead_ms) ||
    plan.slo.default.p90_acg_overhead_ms;

  let errRate = 0;
  if ((!isDirect && acgOverheadP90Ms > sloLimit * 1.45) || loadRatio > 1.45) {
    errRate = clamp((loadRatio - 1.1) * 0.08 + (slowNodeBug ? 0.045 : 0), 0.015, 0.25);
  } else if (!isDirect && acgOverheadP90Ms > sloLimit * 1.05) {
    errRate = clamp((loadRatio - 0.9) * 0.015, 0.005, 0.025);
  } else if (loadRatio > 0.78) {
    errRate = 0.002;
  }

  const totalRequests = Math.round(concurrency * (profile.input === 1024 ? 14 : profile.input === 71680 ? 9 : 6));
  const errorTotal = Math.round(totalRequests * errRate);
  const cancelledCount = errorTotal > 0 ? Math.max(0, Math.round(errorTotal * 0.12)) : 0;
  const failedCount = Math.max(0, errorTotal - cancelledCount);
  const succeededCount = totalRequests - failedCount - cancelledCount;
  const successRate = round2(succeededCount / totalRequests);

  const errDist = {};
  const errDetails = [];
  if (errorTotal > 0) {
    const t504 = Math.max(1, Math.round(failedCount * 0.78));
    const t502 = Math.max(0, failedCount - t504);
    if (t504 > 0) {
      errDist["504_timeout"] = t504;
      errDetails.push({
        code: 504,
        msg: slowNodeBug
          ? "upstream/router timeout on acg-node-03 (>30s)"
          : "gateway upstream timeout after 30s",
      });
    }
    if (t502 > 0) {
      errDist["502_bad_gateway"] = t502;
      errDetails.push({ code: 502, msg: "inner envoy connection pool overflow" });
    }
    if (cancelledCount > 0) {
      errDist["stream_cancelled"] = cancelledCount;
      errDetails.push({ code: 499, msg: "SSE stream cancelled / reset during decode" });
    }
  }

  const cpuAvg = round2(clamp(16 + loadRatio * 48 * (isDirect ? 0.45 : 1.0), 8, 96.5));
  const cpuPeak = round2(clamp(cpuAvg + 12.5, 12, 99.2));
  const memPeakMb = Math.round(
    (isCluster ? 14000 : 6400) +
      concurrency * profile.memPerC * (isDirect ? 0.25 : 1.0) * (plan.build_info.version.startsWith("3.2") ? 0.82 : 1.0)
  );
  const netInMbps = round2(concurrency * profile.netPerC * (isDirect ? 0.95 : 1.0));
  const netOutMbps = round2(netInMbps * 0.96);
  const activeFdsPeak = Math.round(concurrency * (isDirect ? 2.2 : 6.4) + 180);

  // Two clean ACG lifecycle halves (us): req_to_mock (I1 - O0) & resp_to_perf (O3 - I2)
  const acgLifecycleUs = isDirect
    ? null
    : {
        req_to_mock: {
          mean: Math.round(reqToMockMs * 740),
          p50: Math.round(reqToMockMs * 700),
          p90: Math.round(reqToMockMs * 1000),
          p99: Math.round(reqToMockMs * 1650),
        },
        resp_to_perf: {
          mean: Math.round(respToPerfMs * 760),
          p50: Math.round(respToPerfMs * 720),
          p90: Math.round(respToPerfMs * 1000),
          p99: Math.round(respToPerfMs * 1550),
        },
      };

  const durationS = 390;
  const startedAt = new Date(plan.started_at.getTime() + stepIdx * 420 * 1000);
  const finishedAt = new Date(startedAt.getTime() + durationS * 1000);

  // 10s time_buckets (matches perf-benchmark Timeline BUCKET_NS=10s)
  const timeBuckets = [];
  for (let t = 0; t <= 380; t += 10) {
    const phase = t < 60 ? "ramp_up" : t < 360 ? "steady" : "cooldown";
    const rampFactor = phase === "ramp_up" ? 0.25 + (t / 60) * 0.75 : phase === "cooldown" ? 0.55 : 1.0;
    const inSpike = slowNodeBug && t >= 180 && t <= 220;
    const jitter = 0.94 + ((t * 17 + concurrency) % 13) * 0.01;
    const spikeMult = inSpike ? 1.62 : 1.0;
    const bucketP90 = round2(p90Ttft * (0.45 + 0.55 * rampFactor) * jitter * spikeMult);
    const bucketGw = isDirect
      ? 0
      : round2((reqToMockMs + respToPerfMs) * (0.45 + 0.55 * rampFactor) * jitter * spikeMult);
    const bucketErr =
      errorTotal === 0 || phase !== "steady"
        ? 0
        : inSpike
          ? Math.max(2, Math.round(errorTotal / 6))
          : t % 30 === 0
            ? Math.max(1, Math.round(errorTotal / 18))
            : 0;
    timeBuckets.push({
      t_s: t,
      phase,
      active_conc: Math.max(1, Math.round(concurrency * rampFactor)),
      rps: round2(rps * rampFactor * (inSpike ? 0.74 : 1.0)),
      p50_ttft_ms: round2(bucketP90 * 0.7),
      p90_ttft_ms: bucketP90,
      p99_ttft_ms: round2(bucketP90 * (inSpike ? 1.85 : 1.35)),
      p90_gw_ms: bucketGw,
      err_cnt: bucketErr,
      cpu_pct: round2(clamp(cpuAvg * (0.35 + 0.65 * rampFactor) * (inSpike ? 1.15 : 1.0), 5, 99)),
      mem_gb: round2((memPeakMb / 1024) * (0.45 + 0.55 * Math.min(1, t / 240))),
    });
  }

  // 3-node cluster node balance (single node = 1 entry)
  const byNode = [];
  if (!isDirect) {
    const nodes = isCluster ? ["acg-node-01", "acg-node-02", "acg-node-03"] : ["acg-node-01"];
    nodes.forEach((nodeId, idx) => {
      const isSlow = slowNodeBug && nodeId === "acg-node-03";
      const share = isCluster ? (idx === 2 ? 0.34 : 0.33) : 1.0;
      const reqCnt = Math.round(totalRequests * share);
      byNode.push({
        node_id: nodeId,
        req_count: reqCnt,
        req_share: round2(share),
        p90_ttft_ms: round2(p90Ttft * (isSlow ? 1.62 : isCluster ? 0.88 + idx * 0.02 : 1.0)),
        p90_req_to_mock_ms: round2(reqToMockMs * (isSlow ? 1.95 : 0.86)),
        p90_resp_to_perf_ms: round2(respToPerfMs * (isSlow ? 1.55 : 0.9)),
        error_rate: round2(
          errorTotal === 0 ? 0 : isSlow ? Math.min(0.28, errRate * 2.3) : errRate * 0.45
        ),
      });
    });
  }

  return {
    benchmark_id: benchmarkId,
    run_id: plan.run_id,
    testcase_id: testcaseId,
    routing: {
      access_path: sc.accessPath,
      router_type: sc.routerType,
      algorithm: sc.routerAlgorithm,
      config: sc.routerConfig || {},
    },
    workload: {
      input_tokens: profile.input,
      output_tokens: profile.output,
      label: profile.label,
      concurrency,
    },
    window: {
      started_at: startedAt,
      finished_at: finishedAt,
      duration_s: durationS,
      steady_start_s: 60,
      steady_end_s: 360,
    },
    counts: {
      total: totalRequests,
      succeeded: succeededCount,
      failed: failedCount,
      cancelled: cancelledCount,
      success_rate: successRate,
    },
    metrics: {
      ttft_ms: {
        mean: meanTtft,
        p50: p50Ttft,
        p90: p90Ttft,
        p95: p95Ttft,
        p99: p99Ttft,
        max: maxTtft,
      },
      e2el_ms: {
        mean: meanE2el,
        p50: p50E2el,
        p90: p90E2el,
        p99: p99E2el,
      },
      tpot_ms: {
        mean: tpotMean,
        p50: tpotP50,
        p90: tpotP90,
        p99: tpotP99,
      },
      itl_ms: {
        mean: itlMean,
        p50: itlP50,
        p90: itlP90,
        p99: itlP99,
        max: itlMax,
      },
      throughput: {
        total_tok_s: totalTokS,
        completion_tok_s: completionTokS,
        prompt_tok_s: promptTokS,
        per_req_tok_s: perReqTp,
        rps,
      },
    },
    acg_lifecycle_us: acgLifecycleUs,
    resources: {
      cpu_avg_pct: cpuAvg,
      cpu_peak_pct: cpuPeak,
      mem_peak_mb: memPeakMb,
      net_in_mbps: netInMbps,
      net_out_mbps: netOutMbps,
      active_fds_peak: activeFdsPeak,
    },
    errors: {
      dist: errDist,
      details: errDetails,
    },
    time_buckets: timeBuckets,
    by_node: byNode,
    trace_file: {
      path: `${plan.run_id}/${benchmarkId}.parquet`,
      format: "parquet",
      total_count: totalRequests,
      size_bytes: Math.round(totalRequests * 68),
    },
    extra: {},
  };
}

const RUN_PLANS = [
  {
    run_id: "run-20261210-3.1.0p-single",
    shortTag: "310s",
    build_info: {
      product: "ACG",
      version: "3.1.0_P",
      build_time: "20261209183000",
      git_branch: "release-acg-3.1.0-p",
      git_commit_id: "9c8a1f3e7b4d2a0156e8f12c90b7d3e4a1c6f890",
    },
    deploy_mode: "single",
    is_baseline: true,
    test_mode: "step_steady",
    mode_config: { ramp_up_s: 60, steady_s: 300, cooldown_s: 30 },
    env: {
      hw_info_id: "hw-hci-acg-1n-16c64g",
      testbed_id: "tb-single-01",
      hardware: { cpu_type: "x86_64", hci_cluster: "hci-sz-lab-01", vcpu: 16, mem_gb: 64, nic: "25GbE" },
      software: { engine: "Mock-LLM-systemd", model: "DeepSeek-V3-Mock", mock_commit: "a83f91c", loadgen_commit: "4d2e10b" },
    },
    slo: {
      tier: "L2",
      default: { p90_acg_overhead_ms: 800, success_rate_min: 0.99 },
      by_input: {
        "1K:1K": { p90_acg_overhead_ms: 100, success_rate_min: 0.99 },
        "300K:1K": { p90_acg_overhead_ms: 1200, success_rate_min: 0.99 },
      },
    },
    started_at: new Date("2026-12-10T02:00:00Z"),
    finished_at: new Date("2026-12-10T05:10:00Z"),
    concurrencies: [100, 200, 400],
    versionSpeedup: 1.0,
    scenarios: [
      { accessPath: "direct", routerType: "direct", routerAlgorithm: null, algoFactor: 1.0 },
      { accessPath: "gateway", routerType: "aggregate", routerAlgorithm: "round_robin", algoFactor: 1.05, routerConfig: { policy: "round_robin" } },
      { accessPath: "gateway", routerType: "semantic", routerAlgorithm: "embedding_cosine", algoFactor: 1.08, routerConfig: { threshold: 0.82, model: "bge-m3" } },
    ],
  },
  {
    run_id: "run-20261215-3.2.0p-single",
    shortTag: "320s",
    build_info: {
      product: "ACG",
      version: "3.2.0_P",
      build_time: "20261211123456",
      git_branch: "release-acg-3.2.0-p",
      git_commit_id: "2ffd51d279b5d98143e04dfa07f4cd4b6bc97f0a",
    },
    deploy_mode: "single",
    is_baseline: false,
    test_mode: "step_steady",
    mode_config: { ramp_up_s: 60, steady_s: 300, cooldown_s: 30 },
    env: {
      hw_info_id: "hw-hci-acg-1n-16c64g",
      testbed_id: "tb-single-01",
      hardware: { cpu_type: "x86_64", hci_cluster: "hci-sz-lab-01", vcpu: 16, mem_gb: 64, nic: "25GbE" },
      software: { engine: "Mock-LLM-systemd", model: "DeepSeek-V3-Mock", mock_commit: "a83f91c", loadgen_commit: "4d2e10b" },
    },
    slo: {
      tier: "L2",
      default: { p90_acg_overhead_ms: 800, success_rate_min: 0.99 },
      by_input: {
        "1K:1K": { p90_acg_overhead_ms: 100, success_rate_min: 0.99 },
        "300K:1K": { p90_acg_overhead_ms: 1200, success_rate_min: 0.99 },
      },
    },
    started_at: new Date("2026-12-15T02:00:00Z"),
    finished_at: new Date("2026-12-15T06:20:00Z"),
    concurrencies: [100, 200, 400],
    versionSpeedup: 0.78,
    scenarios: [
      { accessPath: "direct", routerType: "direct", routerAlgorithm: null, algoFactor: 1.0 },
      { accessPath: "gateway", routerType: "aggregate", routerAlgorithm: "round_robin", algoFactor: 1.02, routerConfig: { policy: "round_robin" } },
      { accessPath: "gateway", routerType: "aggregate", routerAlgorithm: "least_conn", algoFactor: 0.88, routerConfig: { policy: "least_conn", active_probe: true } },
      { accessPath: "gateway", routerType: "semantic", routerAlgorithm: "embedding_cosine", algoFactor: 0.94, routerConfig: { threshold: 0.82, model: "bge-m3-int8" } },
    ],
  },
  {
    run_id: "run-20261212-3.1.0p-cluster",
    shortTag: "310c",
    build_info: {
      product: "ACG",
      version: "3.1.0_P",
      build_time: "20261209183000",
      git_branch: "release-acg-3.1.0-p",
      git_commit_id: "9c8a1f3e7b4d2a0156e8f12c90b7d3e4a1c6f890",
    },
    deploy_mode: "cluster",
    is_baseline: true,
    test_mode: "step_steady",
    mode_config: { ramp_up_s: 60, steady_s: 300, cooldown_s: 30 },
    env: {
      hw_info_id: "hw-hci-acg-3n-16c64g",
      testbed_id: "tb-cluster-3n-01",
      hardware: { cpu_type: "x86_64", hci_cluster: "hci-sz-lab-01", nodes: 3, vcpu_per_node: 16, mem_gb_per_node: 64, nic: "25GbE" },
      software: { engine: "Mock-LLM-systemd", model: "DeepSeek-V3-Mock", mock_commit: "a83f91c", loadgen_commit: "4d2e10b" },
    },
    slo: {
      tier: "L2",
      default: { p90_acg_overhead_ms: 800, success_rate_min: 0.99 },
      by_input: {
        "1K:1K": { p90_acg_overhead_ms: 100, success_rate_min: 0.99 },
        "300K:1K": { p90_acg_overhead_ms: 1200, success_rate_min: 0.99 },
      },
    },
    started_at: new Date("2026-12-12T06:00:00Z"),
    finished_at: new Date("2026-12-12T10:15:00Z"),
    concurrencies: [100, 200, 400, 600],
    versionSpeedup: 1.0,
    scenarios: [
      { accessPath: "direct", routerType: "direct", routerAlgorithm: null, algoFactor: 1.0 },
      { accessPath: "gateway", routerType: "aggregate", routerAlgorithm: "least_conn", algoFactor: 0.96, routerConfig: { policy: "least_conn" } },
      { accessPath: "gateway", routerType: "semantic", routerAlgorithm: "embedding_cosine", algoFactor: 1.05, routerConfig: { threshold: 0.82, model: "bge-m3" } },
    ],
  },
  {
    run_id: "run-20261216-3.2.0p-cluster",
    shortTag: "320c",
    build_info: {
      product: "ACG",
      version: "3.2.0_P",
      build_time: "20261211123456",
      git_branch: "release-acg-3.2.0-p",
      git_commit_id: "2ffd51d279b5d98143e04dfa07f4cd4b6bc97f0a",
    },
    deploy_mode: "cluster",
    is_baseline: false,
    test_mode: "step_steady",
    mode_config: { ramp_up_s: 60, steady_s: 300, cooldown_s: 30 },
    env: {
      hw_info_id: "hw-hci-acg-3n-16c64g",
      testbed_id: "tb-cluster-3n-01",
      hardware: { cpu_type: "x86_64", hci_cluster: "hci-sz-lab-01", nodes: 3, vcpu_per_node: 16, mem_gb_per_node: 64, nic: "25GbE" },
      software: { engine: "Mock-LLM-systemd", model: "DeepSeek-V3-Mock", mock_commit: "a83f91c", loadgen_commit: "4d2e10b" },
    },
    slo: {
      tier: "L2",
      default: { p90_acg_overhead_ms: 800, success_rate_min: 0.99 },
      by_input: {
        "1K:1K": { p90_acg_overhead_ms: 100, success_rate_min: 0.99 },
        "300K:1K": { p90_acg_overhead_ms: 1200, success_rate_min: 0.99 },
      },
    },
    started_at: new Date("2026-12-16T02:00:00Z"),
    finished_at: new Date("2026-12-16T07:45:00Z"),
    concurrencies: [100, 200, 400, 600],
    versionSpeedup: 0.8,
    scenarios: [
      { accessPath: "direct", routerType: "direct", routerAlgorithm: null, algoFactor: 1.0 },
      { accessPath: "gateway", routerType: "aggregate", routerAlgorithm: "round_robin", algoFactor: 1.04, routerConfig: { policy: "round_robin" } },
      { accessPath: "gateway", routerType: "aggregate", routerAlgorithm: "least_conn", algoFactor: 0.86, routerConfig: { policy: "least_conn", prefix_aware: true } },
      { accessPath: "gateway", routerType: "semantic", routerAlgorithm: "embedding_cosine", algoFactor: 0.92, routerConfig: { threshold: 0.82, model: "bge-m3-int8" } },
    ],
  },
];

// Additional 24 realistic runs spanning 6 versions, 5 test modes & L1/L2/L3 SLO tiers
// Total = 28 runs (6 official baselines + 22 candidate/dev/regression runs)
const SLO_PRESETS = {
  L1: {
    tier: "L1",
    default: { p90_acg_overhead_ms: 500, success_rate_min: 0.995 },
    by_input: {
      "1K:1K": { p90_acg_overhead_ms: 80, success_rate_min: 0.998 },
      "300K:1K": { p90_acg_overhead_ms: 900, success_rate_min: 0.995 },
    },
  },
  L2: {
    tier: "L2",
    default: { p90_acg_overhead_ms: 800, success_rate_min: 0.99 },
    by_input: {
      "1K:1K": { p90_acg_overhead_ms: 100, success_rate_min: 0.99 },
      "300K:1K": { p90_acg_overhead_ms: 1200, success_rate_min: 0.99 },
    },
  },
  L3: {
    tier: "L3",
    default: { p90_acg_overhead_ms: 1200, success_rate_min: 0.98 },
    by_input: {
      "1K:1K": { p90_acg_overhead_ms: 150, success_rate_min: 0.99 },
      "300K:1K": { p90_acg_overhead_ms: 1800, success_rate_min: 0.98 },
    },
  },
};

const ENV_SINGLE = {
  hw_info_id: "hw-hci-acg-1n-16c64g",
  testbed_id: "tb-single-01",
  hardware: { cpu_type: "x86_64", hci_cluster: "hci-sz-lab-01", vcpu: 16, mem_gb: 64, nic: "25GbE" },
  software: { engine: "Mock-LLM-systemd", model: "DeepSeek-V3-Mock", mock_commit: "a83f91c", loadgen_commit: "4d2e10b" },
};

const ENV_CLUSTER = {
  hw_info_id: "hw-hci-acg-3n-16c64g",
  testbed_id: "tb-cluster-3n-01",
  hardware: { cpu_type: "x86_64", hci_cluster: "hci-sz-lab-01", nodes: 3, vcpu_per_node: 16, mem_gb_per_node: 64, nic: "25GbE" },
  software: { engine: "Mock-LLM-systemd", model: "DeepSeek-V3-Mock", mock_commit: "a83f91c", loadgen_commit: "4d2e10b" },
};

const MODE_CONFIGS = {
  step_steady: { ramp_up_s: 60, steady_s: 300, cooldown_s: 30 },
  open_loop_rps: { target_rps: [20, 40, 80], arrival_dist: "poisson", steady_s: 300 },
  soak: { ramp_up_s: 120, steady_s: 21600, sample_interval_s: 30 },
  spike: { base_conc: 100, peak_conc: 600, burst_s: 45, cycles: 5 },
  mixed_workload: { ratio_1k: 0.6, ratio_70k: 0.3, ratio_300k: 0.1, steady_s: 600 },
};

const EXTRA_SCENARIOS_LITE = [
  { accessPath: "direct", routerType: "direct", routerAlgorithm: null, algoFactor: 1.0 },
  { accessPath: "gateway", routerType: "aggregate", routerAlgorithm: "least_conn", algoFactor: 0.9, routerConfig: { policy: "least_conn" } },
  { accessPath: "gateway", routerType: "semantic", routerAlgorithm: "embedding_cosine", algoFactor: 0.96, routerConfig: { threshold: 0.82, model: "bge-m3-int8" } },
];

const EXTRA_SCENARIOS_GATEWAY = [
  { accessPath: "gateway", routerType: "aggregate", routerAlgorithm: "round_robin", algoFactor: 1.03, routerConfig: { policy: "round_robin" } },
  { accessPath: "gateway", routerType: "aggregate", routerAlgorithm: "least_conn", algoFactor: 0.87, routerConfig: { policy: "least_conn", prefix_aware: true } },
];

const EXTRA_RUN_SPECS = [
  // --- 3.3.0_DEV (latest nightly & experiment runs) ---
  {
    run_id: "run-20261217-3.3.0dev-cluster-mix",
    shortTag: "330cm",
    version: "3.3.0_DEV",
    build_time: "20261217061500",
    git_branch: "main",
    git_commit_id: "e41b90c3f8a21d7e44c509ab2f18d6731a9c0042",
    deploy_mode: "cluster",
    is_baseline: false,
    test_mode: "mixed_workload",
    sloTier: "L1",
    started_at: "2026-12-17T08:10:00Z",
    durationMin: 95,
    speedup: 0.72,
    concurrencies: [200, 400, 600],
    profileIdx: [0, 1, 2],
    scenarios: EXTRA_SCENARIOS_LITE,
  },
  {
    run_id: "run-20261217-3.3.0dev-single-rps",
    shortTag: "330sr",
    version: "3.3.0_DEV",
    build_time: "20261217061500",
    git_branch: "main",
    git_commit_id: "e41b90c3f8a21d7e44c509ab2f18d6731a9c0042",
    deploy_mode: "single",
    is_baseline: false,
    test_mode: "open_loop_rps",
    sloTier: "L1",
    started_at: "2026-12-17T03:20:00Z",
    durationMin: 58,
    speedup: 0.74,
    concurrencies: [100, 200, 400],
    profileIdx: [0, 1],
    scenarios: EXTRA_SCENARIOS_GATEWAY,
  },
  {
    run_id: "run-20261216-3.3.0dev-cluster-spike",
    shortTag: "330ck",
    version: "3.3.0_DEV",
    build_time: "20261216093000",
    git_branch: "feat/zero-copy-sse",
    git_commit_id: "a19d447b8c320f619e2a0038d7c51b9e4f128810",
    deploy_mode: "cluster",
    is_baseline: false,
    test_mode: "spike",
    sloTier: "L2",
    started_at: "2026-12-16T11:30:00Z",
    durationMin: 28,
    speedup: 0.75,
    concurrencies: [100, 400, 600],
    profileIdx: [0, 2],
    scenarios: EXTRA_SCENARIOS_GATEWAY,
  },
  // --- 3.2.1_RC1 (release candidate verification) ---
  {
    run_id: "run-20261216-3.2.1rc1-cluster-soak",
    shortTag: "321cs",
    version: "3.2.1_RC1",
    build_time: "20261215201000",
    git_branch: "release-acg-3.2.1-rc1",
    git_commit_id: "8b71c20e5f3a41d809c6e2f7a4b5d1c093e77a11",
    deploy_mode: "cluster",
    is_baseline: false,
    test_mode: "soak",
    sloTier: "L2",
    started_at: "2026-12-15T14:00:00Z",
    durationMin: 485,
    speedup: 0.79,
    concurrencies: [200, 400],
    profileIdx: [0, 1],
    scenarios: EXTRA_SCENARIOS_LITE,
  },
  {
    run_id: "run-20261215-3.2.1rc1-cluster-step",
    shortTag: "321cp",
    version: "3.2.1_RC1",
    build_time: "20261215201000",
    git_branch: "release-acg-3.2.1-rc1",
    git_commit_id: "8b71c20e5f3a41d809c6e2f7a4b5d1c093e77a11",
    deploy_mode: "cluster",
    is_baseline: false,
    test_mode: "step_steady",
    sloTier: "L2",
    started_at: "2026-12-15T09:15:00Z",
    durationMin: 162,
    speedup: 0.77,
    concurrencies: [100, 200, 400, 600],
    profileIdx: [0, 1],
    scenarios: EXTRA_SCENARIOS_LITE,
  },
  {
    run_id: "run-20261214-3.2.1rc1-single-step",
    shortTag: "321sp",
    version: "3.2.1_RC1",
    build_time: "20261214174500",
    git_branch: "release-acg-3.2.1-rc1",
    git_commit_id: "6c10e84d2a79b5f3180e44a9c2d17f0b81e33c50",
    deploy_mode: "single",
    is_baseline: false,
    test_mode: "step_steady",
    sloTier: "L2",
    started_at: "2026-12-14T13:40:00Z",
    durationMin: 138,
    speedup: 0.78,
    concurrencies: [100, 200, 400],
    profileIdx: [0, 1],
    scenarios: EXTRA_SCENARIOS_LITE,
  },
  {
    run_id: "run-20261214-3.2.1rc1-single-spike",
    shortTag: "321sk",
    version: "3.2.1_RC1",
    build_time: "20261214174500",
    git_branch: "release-acg-3.2.1-rc1",
    git_commit_id: "6c10e84d2a79b5f3180e44a9c2d17f0b81e33c50",
    deploy_mode: "single",
    is_baseline: false,
    test_mode: "spike",
    sloTier: "L1",
    started_at: "2026-12-14T07:05:00Z",
    durationMin: 22,
    speedup: 0.80,
    concurrencies: [100, 200, 400],
    profileIdx: [0, 1],
    scenarios: EXTRA_SCENARIOS_GATEWAY,
  },
  // --- 3.2.0_P additional regression / soak / rps runs ---
  {
    run_id: "run-20261213-3.2.0p-cluster-soak",
    shortTag: "320ck",
    version: "3.2.0_P",
    build_time: "20261211123456",
    git_branch: "release-acg-3.2.0-p",
    git_commit_id: "2ffd51d279b5d98143e04dfa07f4cd4b6bc97f0a",
    deploy_mode: "cluster",
    is_baseline: false,
    test_mode: "soak",
    sloTier: "L2",
    started_at: "2026-12-13T16:00:00Z",
    durationMin: 725,
    speedup: 0.81,
    concurrencies: [200, 400],
    profileIdx: [0, 1],
    scenarios: EXTRA_SCENARIOS_GATEWAY,
  },
  {
    run_id: "run-20261213-3.2.0p-single-rps",
    shortTag: "320sr",
    version: "3.2.0_P",
    build_time: "20261211123456",
    git_branch: "release-acg-3.2.0-p",
    git_commit_id: "2ffd51d279b5d98143e04dfa07f4cd4b6bc97f0a",
    deploy_mode: "single",
    is_baseline: false,
    test_mode: "open_loop_rps",
    sloTier: "L2",
    started_at: "2026-12-13T05:30:00Z",
    durationMin: 64,
    speedup: 0.80,
    concurrencies: [100, 200, 400],
    profileIdx: [0, 1],
    scenarios: EXTRA_SCENARIOS_GATEWAY,
  },
  {
    run_id: "run-20261212-3.2.0p-cluster-mix",
    shortTag: "320cm",
    version: "3.2.0_P",
    build_time: "20261211123456",
    git_branch: "release-acg-3.2.0-p",
    git_commit_id: "2ffd51d279b5d98143e04dfa07f4cd4b6bc97f0a",
    deploy_mode: "cluster",
    is_baseline: false,
    test_mode: "mixed_workload",
    sloTier: "L2",
    started_at: "2026-12-12T13:20:00Z",
    durationMin: 112,
    speedup: 0.82,
    concurrencies: [200, 400, 600],
    profileIdx: [0, 2],
    scenarios: EXTRA_SCENARIOS_LITE,
  },
  {
    run_id: "run-20261211-3.2.0p-single-smoke",
    shortTag: "320sm",
    version: "3.2.0_P",
    build_time: "20261211123456",
    git_branch: "release-acg-3.2.0-p",
    git_commit_id: "2ffd51d279b5d98143e04dfa07f4cd4b6bc97f0a",
    deploy_mode: "single",
    is_baseline: false,
    test_mode: "step_steady",
    sloTier: "L3",
    started_at: "2026-12-11T15:00:00Z",
    durationMin: 42,
    speedup: 0.83,
    concurrencies: [100, 200],
    profileIdx: [0, 1],
    scenarios: EXTRA_SCENARIOS_GATEWAY,
  },
  // --- 3.1.0_P pre-baseline & supplemental runs ---
  {
    run_id: "run-20261209-3.1.0p-cluster-rps",
    shortTag: "310cr",
    version: "3.1.0_P",
    build_time: "20261209183000",
    git_branch: "release-acg-3.1.0-p",
    git_commit_id: "9c8a1f3e7b4d2a0156e8f12c90b7d3e4a1c6f890",
    deploy_mode: "cluster",
    is_baseline: false,
    test_mode: "open_loop_rps",
    sloTier: "L2",
    started_at: "2026-12-09T20:10:00Z",
    durationMin: 74,
    speedup: 1.01,
    concurrencies: [100, 200, 400],
    profileIdx: [0, 1],
    scenarios: EXTRA_SCENARIOS_GATEWAY,
  },
  {
    run_id: "run-20261208-3.1.0p-single-soak",
    shortTag: "310sk",
    version: "3.1.0_P",
    build_time: "20261207142000",
    git_branch: "release-acg-3.1.0-p",
    git_commit_id: "5e21b9a0c4d73f8812a6c90e4b17f2d38a015b77",
    deploy_mode: "single",
    is_baseline: false,
    test_mode: "soak",
    sloTier: "L2",
    started_at: "2026-12-08T10:00:00Z",
    durationMin: 365,
    speedup: 1.03,
    concurrencies: [100, 200],
    profileIdx: [0, 1],
    scenarios: EXTRA_SCENARIOS_GATEWAY,
  },
  {
    run_id: "run-20261206-3.1.0p-cluster-pre",
    shortTag: "310cp",
    version: "3.1.0_P",
    build_time: "20261205220500",
    git_branch: "release-acg-3.1.0-p",
    git_commit_id: "3d80f4c19a2e7b5046c1d83f90a2b4e671c98d22",
    deploy_mode: "cluster",
    is_baseline: false,
    test_mode: "step_steady",
    sloTier: "L2",
    started_at: "2026-12-06T03:45:00Z",
    durationMin: 215,
    speedup: 1.04,
    concurrencies: [100, 200, 400, 600],
    profileIdx: [0, 1],
    scenarios: EXTRA_SCENARIOS_LITE,
  },
  {
    run_id: "run-20261204-3.1.0p-single-spike",
    shortTag: "310sp",
    version: "3.1.0_P",
    build_time: "20261204091500",
    git_branch: "release-acg-3.1.0-p",
    git_commit_id: "1f94a7b2e8c03d6517b4e29a08c6f3d120a45e66",
    deploy_mode: "single",
    is_baseline: false,
    test_mode: "spike",
    sloTier: "L3",
    started_at: "2026-12-04T11:20:00Z",
    durationMin: 34,
    speedup: 1.06,
    concurrencies: [100, 200, 400],
    profileIdx: [0, 1],
    scenarios: EXTRA_SCENARIOS_GATEWAY,
  },
  // --- 3.0.0_P (2 official baselines + 3 extra runs) ---
  {
    run_id: "run-20261128-3.0.0p-cluster",
    shortTag: "300c",
    version: "3.0.0_P",
    build_time: "20261126164000",
    git_branch: "release-acg-3.0.0-p",
    git_commit_id: "7a42e9c1b0d58f3294a1c67e0b83d4f521c09e33",
    deploy_mode: "cluster",
    is_baseline: true,
    test_mode: "step_steady",
    sloTier: "L2",
    started_at: "2026-11-28T02:30:00Z",
    durationMin: 268,
    speedup: 1.14,
    concurrencies: [100, 200, 400, 600],
    profileIdx: [0, 1, 2],
    scenarios: EXTRA_SCENARIOS_LITE,
  },
  {
    run_id: "run-20261127-3.0.0p-single",
    shortTag: "300s",
    version: "3.0.0_P",
    build_time: "20261126164000",
    git_branch: "release-acg-3.0.0-p",
    git_commit_id: "7a42e9c1b0d58f3294a1c67e0b83d4f521c09e33",
    deploy_mode: "single",
    is_baseline: true,
    test_mode: "step_steady",
    sloTier: "L2",
    started_at: "2026-11-27T04:00:00Z",
    durationMin: 196,
    speedup: 1.15,
    concurrencies: [100, 200, 400],
    profileIdx: [0, 1, 2],
    scenarios: EXTRA_SCENARIOS_LITE,
  },
  {
    run_id: "run-20261125-3.0.0p-cluster-mix",
    shortTag: "300cm",
    version: "3.0.0_P",
    build_time: "20261124190000",
    git_branch: "release-acg-3.0.0-p",
    git_commit_id: "4b19d8e2c7a05f4138e6b29a10d7c3f845a21b90",
    deploy_mode: "cluster",
    is_baseline: false,
    test_mode: "mixed_workload",
    sloTier: "L3",
    started_at: "2026-11-25T08:40:00Z",
    durationMin: 145,
    speedup: 1.18,
    concurrencies: [100, 200, 400],
    profileIdx: [0, 2],
    scenarios: EXTRA_SCENARIOS_GATEWAY,
  },
  {
    run_id: "run-20261122-3.0.0p-single-rps",
    shortTag: "300sr",
    version: "3.0.0_P",
    build_time: "20261121112000",
    git_branch: "release-acg-3.0.0-p",
    git_commit_id: "2c73f0a9d1e48b6520a9c37f4e18b5d263a08c44",
    deploy_mode: "single",
    is_baseline: false,
    test_mode: "open_loop_rps",
    sloTier: "L2",
    started_at: "2026-11-22T06:15:00Z",
    durationMin: 51,
    speedup: 1.17,
    concurrencies: [100, 200],
    profileIdx: [0, 1],
    scenarios: EXTRA_SCENARIOS_GATEWAY,
  },
  {
    run_id: "run-20261119-3.0.0p-cluster-soak",
    shortTag: "300ck",
    version: "3.0.0_P",
    build_time: "20261118151000",
    git_branch: "release-acg-3.0.0-p",
    git_commit_id: "9e51b3c8a2f74d1063c8e29b50a4f1d782b63a15",
    deploy_mode: "cluster",
    is_baseline: false,
    test_mode: "soak",
    sloTier: "L3",
    started_at: "2026-11-19T12:00:00Z",
    durationMin: 390,
    speedup: 1.20,
    concurrencies: [200, 400],
    profileIdx: [0, 1],
    scenarios: EXTRA_SCENARIOS_GATEWAY,
  },
  // --- 2.9.0_P (2 official baselines + 2 archive runs) ---
  {
    run_id: "run-20261114-2.9.0p-cluster",
    shortTag: "290c",
    version: "2.9.0_P",
    build_time: "20261112103000",
    git_branch: "release-acg-2.9.0-p",
    git_commit_id: "0a84c6e3b1f92d7540e2a81c6b39f4d017e52c88",
    deploy_mode: "cluster",
    is_baseline: true,
    test_mode: "step_steady",
    sloTier: "L3",
    started_at: "2026-11-14T03:00:00Z",
    durationMin: 242,
    speedup: 1.28,
    concurrencies: [100, 200, 400],
    profileIdx: [0, 1, 2],
    scenarios: EXTRA_SCENARIOS_LITE,
  },
  {
    run_id: "run-20261112-2.9.0p-single",
    shortTag: "290s",
    version: "2.9.0_P",
    build_time: "20261112103000",
    git_branch: "release-acg-2.9.0-p",
    git_commit_id: "0a84c6e3b1f92d7540e2a81c6b39f4d017e52c88",
    deploy_mode: "single",
    is_baseline: true,
    test_mode: "step_steady",
    sloTier: "L3",
    started_at: "2026-11-12T05:10:00Z",
    durationMin: 175,
    speedup: 1.30,
    concurrencies: [100, 200, 400],
    profileIdx: [0, 1, 2],
    scenarios: EXTRA_SCENARIOS_LITE,
  },
  {
    run_id: "run-20261108-2.9.0p-cluster-pre",
    shortTag: "290cp",
    version: "2.9.0_P",
    build_time: "20261107184500",
    git_branch: "release-acg-2.9.0-p",
    git_commit_id: "d320f9b7c4a16e8352b7d40a9c18e6f234b91d07",
    deploy_mode: "cluster",
    is_baseline: false,
    test_mode: "step_steady",
    sloTier: "L3",
    started_at: "2026-11-08T09:00:00Z",
    durationMin: 128,
    speedup: 1.33,
    concurrencies: [100, 200],
    profileIdx: [0, 1],
    scenarios: EXTRA_SCENARIOS_GATEWAY,
  },
  {
    run_id: "run-20261105-2.9.0p-single-pre",
    shortTag: "290sp",
    version: "2.9.0_P",
    build_time: "20261105082000",
    git_branch: "release-acg-2.9.0-p",
    git_commit_id: "f183a2c5d9b04e7613c5a92f8e40b1d657a80e19",
    deploy_mode: "single",
    is_baseline: false,
    test_mode: "step_steady",
    sloTier: "L3",
    started_at: "2026-11-05T07:30:00Z",
    durationMin: 19,
    speedup: 1.35,
    concurrencies: [100, 200],
    profileIdx: [0],
    scenarios: EXTRA_SCENARIOS_GATEWAY,
  },
];

for (const spec of EXTRA_RUN_SPECS) {
  const startedAt = new Date(spec.started_at);
  const finishedAt = new Date(startedAt.getTime() + spec.durationMin * 60 * 1000 + 30 * 1000);
  RUN_PLANS.push({
    run_id: spec.run_id,
    shortTag: spec.shortTag,
    build_info: {
      product: "ACG",
      version: spec.version,
      build_time: spec.build_time,
      git_branch: spec.git_branch,
      git_commit_id: spec.git_commit_id,
    },
    deploy_mode: spec.deploy_mode,
    is_baseline: spec.is_baseline,
    test_mode: spec.test_mode,
    mode_config: MODE_CONFIGS[spec.test_mode],
    env: spec.deploy_mode === "cluster" ? ENV_CLUSTER : ENV_SINGLE,
    slo: SLO_PRESETS[spec.sloTier],
    started_at: startedAt,
    finished_at: finishedAt,
    concurrencies: spec.concurrencies,
    versionSpeedup: spec.speedup,
    profiles: spec.profileIdx.map((idx) => TOKEN_PROFILES[idx]),
    scenarios: spec.scenarios,
  });
}

let insertedRuns = 0;
let insertedBench = 0;
let totalBench = 0;

for (const plan of RUN_PLANS) {
  const runDoc = {
    run_id: plan.run_id,
    build_info: plan.build_info,
    deploy_mode: plan.deploy_mode,
    is_baseline: plan.is_baseline,
    test_mode: plan.test_mode,
    mode_config: plan.mode_config,
    env: plan.env,
    slo: plan.slo,
    started_at: plan.started_at,
    finished_at: plan.finished_at,
  };
  const rRun = targetDb.perf_runs.updateOne(
    { run_id: plan.run_id },
    { $setOnInsert: runDoc },
    { upsert: true }
  );
  if (rRun.upsertedCount > 0) insertedRuns += 1;

  let stepIdx = 0;
  const profiles = plan.profiles || TOKEN_PROFILES;
  for (const profile of profiles) {
    for (const sc of plan.scenarios) {
      for (const conc of plan.concurrencies) {
        stepIdx += 1;
        totalBench += 1;
        const bmDoc = buildBenchmarkDoc(plan, profile, sc, conc, stepIdx);
        const rBm = targetDb.perf_benchmarks.updateOne(
          {
            run_id: bmDoc.run_id,
            testcase_id: bmDoc.testcase_id,
            "workload.concurrency": bmDoc.workload.concurrency,
          },
          { $setOnInsert: bmDoc },
          { upsert: true }
        );
        if (rBm.upsertedCount > 0) insertedBench += 1;
      }
    }
  }
}

print(
  "Seed completed: inserted " +
    insertedRuns +
    "/" +
    RUN_PLANS.length +
    " docs into perf_runs, " +
    insertedBench +
    "/" +
    totalBench +
    " docs into perf_benchmarks."
);
