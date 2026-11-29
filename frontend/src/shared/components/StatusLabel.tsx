import type { ReactNode } from 'react';

export type StatusTone = 'neutral' | 'info' | 'success' | 'warning' | 'danger';

const tones: Partial<Record<string, StatusTone>> = {
  active: 'info', bot: 'info', building: 'info', human: 'info', in_progress: 'info',
  processing: 'info', reviewing: 'info', running: 'info', starting: 'info',
  approved: 'success', completed: 'success', confirmed: 'success', done: 'success',
  enabled: 'success', healthy: 'success', passed: 'success', published: 'success',
  ready: 'success', resolved: 'success', succeeded: 'success', success: 'success',
  changed: 'warning', degraded: 'warning', needs_review: 'warning', open: 'warning',
  pending: 'warning', queued: 'warning', requires_confirmation: 'warning', review: 'warning',
  staged: 'warning', waiting: 'warning', waiting_customer: 'warning',
  error: 'danger', failed: 'danger', rejected: 'danger',
};

export interface StatusLabelProps {
  status?: string;
  tone?: StatusTone;
  children: ReactNode;
}

/** The caller owns the wording and can override the tone for domain-specific meanings. */
export function StatusLabel({ status, tone, children }: StatusLabelProps) {
  return <span className="ui-status-label" data-tone={tone ?? (status && Object.hasOwn(tones, status) ? tones[status] : undefined) ?? 'neutral'}>{children}</span>;
}
