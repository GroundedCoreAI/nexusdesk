import {api} from '../../shared/api/client';

export type PasswordPolicy = 'simple' | 'complex';

export interface PasswordPolicyInfo {
  initialized: boolean;
  development_access: boolean;
  password_policy: PasswordPolicy;
  password_min_length: number;
}

// The policy is deployment-wide and fixed for the lifetime of the page, so one
// read is enough. A failed lookup falls back to the permissive simple rule; the
// server remains authoritative and will reject anything invalid.
let cached: Promise<PasswordPolicyInfo> | null = null;

export function readPasswordPolicy(): Promise<PasswordPolicyInfo> {
  cached ??= api<PasswordPolicyInfo>('/auth/local/status').catch(() => ({
    initialized: false,
    development_access: false,
    password_policy: 'simple',
    password_min_length: 6,
  }));
  return cached;
}

export function passwordMinLength(info: PasswordPolicyInfo | null): number {
  return info?.password_policy === 'complex' ? 12 : 6;
}
