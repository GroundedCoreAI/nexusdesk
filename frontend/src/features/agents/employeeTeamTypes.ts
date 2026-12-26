export interface TeamEligibility {
  engine_label: string | null;
  executor_eligible: boolean;
  executor_block_reason: string | null;
}

export type DispatchMode = 'single' | 'serial' | 'parallel';
export interface Assignment {
  agent_id: string;
  instruction: string;
}

export interface TeamStep extends Assignment {
  agent_name: string;
  status: string;
  output: string | null;
  conversation_id: string | null;
  run_id?: string;
  error_code?: string;
  reused?: boolean;
  version: number;
}

export interface TeamMember {
  agent_id: string;
  role: string;
  responsibility: string;
  avatar_url?: string | null;
  avatar_source?: 'official' | 'upload' | null;
}

export interface TeamCandidate {
  id: string;
  name: string;
  role: string;
  responsibility: string;
  tag: string;
  available: boolean;
  avatar_url?: string | null;
  avatar_source?: 'official' | 'upload' | null;
}

export interface TeamSettings {
  realtime?: boolean;
  icon: number;
  type: string;
  duties: string[];
  app_ids: number[];
  scope: string;
  channels: string[];
  sla: string;
}

export interface TeamDraft {
  name: string;
  description: string;
  identifier: string | null;
  settings: TeamSettings;
  members: TeamMember[];
  owner_agent_id: string | null;
  owner_user_id: string | null;
  default_agent_id: string;
}

export interface TeamSummary extends Omit<TeamDraft, 'members'>, TeamEligibility {
  executor_name: string | null;
  id: string;
  revision: number;
  created_at: string;
  owner_name: string | null;
  member_count: number;
  mine: boolean;
  avatar_url?: string | null;
  avatar_source?: 'official' | 'upload' | null;
}

export interface TeamDetail extends Omit<TeamSummary, 'member_count' | 'mine'> {
  members: (TeamMember & TeamEligibility & {
    name: string;
    published_version: number | null;
    archived: boolean;
    work_enabled: boolean;
  })[];
}

export interface TeamOptions {
  agents: (TeamEligibility & { id: string; name: string; description: string; job_title: string | null;
    job_description: string | null; employee_no: string | null;
    published_version: number | null; work_enabled: boolean; avatar_url?: string | null; avatar_source?: 'official' | 'upload' | null })[];
  owners: { id: string; name: string }[];
}

export interface TeamTask {
  previous_id?: string;
  operation?: string;
  executor_id?: string | null;
  deadline_at?: string;
  timeout_minutes?: number;
  events?: {run_id: string; type: string; seq: number; created_at: string}[];
  mode: DispatchMode;
  steps: TeamStep[];
  conversation_id: string | null;
  failure?: string;
  id: string;
  content: string;
  agent_name: string;
  created_at: string;
  status: string | null;
  output: string | null;
}
