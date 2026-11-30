export const defaultSettings = {
  name: 'NexusDesk', language: 'zh-CN', timezone: 'Asia/Shanghai', showVersion: true,
  assistant: true, announcements: true, incidents: true, sessionReminder: true, compactDates: false,
};
export type SystemSettings = typeof defaultSettings;
const storageKey = 'nexusdesk-system-settings-demo';

export function readSettings(): SystemSettings {
  try {
    const saved = localStorage.getItem(storageKey);
    return saved ? { ...defaultSettings, ...JSON.parse(saved) } : defaultSettings;
  } catch {
    return defaultSettings;
  }
}

export function storeSettings(value: SystemSettings) {
  try { localStorage.setItem(storageKey, JSON.stringify(value)); return true; }
  catch { return false; }
}
