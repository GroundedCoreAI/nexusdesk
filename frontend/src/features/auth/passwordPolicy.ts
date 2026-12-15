import {useEffect, useState} from 'react';
import {api} from '../../shared/api/client';

// HTML maxLength counts UTF-16 code units. Each of the 128 allowed Unicode
// characters can take two units. Form rules and the API count code points.
export const PASSWORD_INPUT_LIMIT = 128 * 2;

export type PasswordPolicy = 'simple' | 'complex';

export interface PasswordPolicyInfo {
  initialized: boolean;
  development_access: boolean;
  password_policy: PasswordPolicy;
  password_min_length: number;
}

// Initialization and development access can change between login attempts.
export function readPasswordPolicy(signal: AbortSignal): Promise<PasswordPolicyInfo> {
  return api<PasswordPolicyInfo>('/auth/local/status', {signal});
}

export function usePasswordPolicy(active = true) {
  const [minimum, setMinimum] = useState<number | null>(null);
  const [failed, setFailed] = useState(false);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    setMinimum(null);
    setFailed(false);
    if (!active) return;
    const controller = new AbortController();
    const {signal} = controller;
    void readPasswordPolicy(signal).then(info => {
      // Servers predating the policy switch enforce a 12-character minimum.
      const min = info.password_min_length ?? (info.password_policy === 'simple' ? 6 : 12);
      if (!signal.aborted) setMinimum(min);
    }).catch(() => {
      if (!signal.aborted) setFailed(true);
    });
    return () => controller.abort();
  }, [active, attempt]);

  return {minimum, failed, retry: () => setAttempt(value => value + 1)};
}
