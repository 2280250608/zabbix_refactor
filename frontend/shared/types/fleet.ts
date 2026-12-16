export type Status =
  | "healthy"
  | "problem"
  | "unknown"
  | "disconnected"
  | "unstable";

export interface EquipmentCheck {
  status?: Status;
  value?: string | number | boolean;
}

export interface EquipmentMetric {
  value: number;
  unit: string;
}

export interface SevereNetworkInstability {
  severe: boolean;
  transitions: number;
  sample_count: number;
  window_size: number;
  start_clock?: number | null;
  end_clock?: number | null;
}

export interface CameraEquipment {
  id: string | number;
  status?: Status;
  checks?: {
    ping?: EquipmentCheck;
    snapshot?: EquipmentCheck;
  };
}

export interface Equipment {
  status?: Status;
  checks?: {
    snmp?: EquipmentCheck;
    ping?: EquipmentCheck;
    http?: EquipmentCheck;
    rtsp?: EquipmentCheck;
    operational_status?: EquipmentCheck;
  };
  metrics?: {
    icmp_loss?: EquipmentMetric;
    response_time?: EquipmentMetric;
  };
  severe_network_instability?: SevereNetworkInstability;
  summary?: {
    healthy?: number;
    failed?: number;
    unknown?: number;
    minimum_healthy?: number;
  };
  items?: CameraEquipment[];
}

export interface VehicleHealth {
  status: Status;
  status_label?: string;
  calculated_at?: string;
  host_id?: string;
  host_name?: string;
  problems?: Array<{ description: string; severity: number }>;
  unknowns?: string[];
  disconnected_count?: number;
}

export interface Vehicle {
  schema_version: number;
  vehicle_id: string;
  host_id: string;
  name: string;
  host_enabled: boolean;
  health: VehicleHealth;
  problems_count: number;
  unknowns_count: number;
  disconnected_count: number;
  equipment: {
    router?: Equipment;
    nvr?: Equipment;
    cameras?: Equipment;
    wifi?: Equipment;
  };
}

export type VehicleSummary = Pick<Vehicle, "vehicle_id" | "name" | "health">;

export interface FleetResponse {
  generated_at: number;
  counts: {
    total: number;
    healthy: number;
    problem: number;
    unknown: number;
    disconnected: number;
    unstable: number;
    unstable_severe?: number;
    unstable_partial?: number;
    healthy_with_data?: number;
    healthy_without_data?: number;
    problem_with_data?: number;
    problem_without_data?: number;
  };
  vehicles: Vehicle[];
}
