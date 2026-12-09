export interface TeamMember {
  agent_id: string;
  role: string;
  responsibility: string;
}

export interface TeamCandidate {
  id: string;
  name: string;
  role: string;
  responsibility: string;
  tag: string;
  available: boolean;
}

export interface TeamSettings {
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

export interface TeamSummary extends Omit<TeamDraft, 'members'> {
  id: string;
  revision: number;
  created_at: string;
  owner_name: string | null;
  member_count: number;
  mine: boolean;
}

export interface TeamDetail extends Omit<TeamSummary, 'member_count' | 'mine'> {
  members: (TeamMember & {
    name: string;
    published_version: number | null;
    archived: boolean;
    work_enabled: boolean;
  })[];
}

export interface TeamOptions {
  agents: { id: string; name: string; description: string; job_title: string | null;
    job_description: string | null; employee_no: string | null;
    published_version: number | null; work_enabled: boolean }[];
  owners: { id: string; name: string }[];
}

export interface TeamTask {
  id: string;
  content: string;
  agent_name: string;
  created_at: string;
  status: string | null;
  output: string | null;
}
