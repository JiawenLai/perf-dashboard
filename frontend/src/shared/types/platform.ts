export interface HealthResponse {
  status: string
  mongodb_connected: boolean
  database: string
  counts: Record<string, number>
}

export interface ModuleInfo {
  id: string
  name: string
  description: string
  version: string
  api_prefix: string
  capabilities: string[]
}

export interface MetricDefinitionInfo {
  key: string
  label: string
  unit: string
  lower_is_better: boolean
  category: string
}

export interface MetricProfileInfo {
  id: string
  name: string
  description: string
  metrics: MetricDefinitionInfo[]
}

export interface RunnerInfo {
  id: string
  display_name: string
  description: string
  supported_profiles: string[]
}

export interface PlatformInfoResponse {
  platform_name: string
  version: string
  api_v1_prefix: string
  modules: ModuleInfo[]
  metric_profiles: MetricProfileInfo[]
  runners: RunnerInfo[]
  subscribed_events: string[]
}
