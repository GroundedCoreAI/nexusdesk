export const defaultSettings = {
  name: 'NexusDesk', language: 'zh-CN', timezone: 'Asia/Shanghai', showVersion: true,
  assistant: true, assistantAgentId: null as string | null, announcements: true, incidents: true, sessionReminder: true, compactDates: false,
};
export type SystemSettings = typeof defaultSettings;

export type Snapshot<T> = {
  version: number;
  values: T;
  defaults: T;
  overrides: Partial<T>;
  fields: Record<string, { minimum: number; maximum: number; type: string }>;
};
