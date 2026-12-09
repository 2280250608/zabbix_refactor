export interface FailureTrendDay {
  date: string;
  label?: string;
  date_label?: string;
  failures: number;
  recoveries: number;
  confirmed_failures?: number;
  confirmed_recoveries?: number;
  problem_equipment?: number;
  problem_vehicles?: number;
  carried_failures?: number;
}

export interface FailureTrendResponse {
  days: FailureTrendDay[];
  generated_at?: number;
  vehicle_count?: number;
  item_count?: number;
  problem_events?: number;
  recovery_events?: number;
  open_problems?: number;
  long_failures?: number;
  long_recoveries?: number;
  truncated?: boolean;
}
