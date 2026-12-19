import { useEffect, useState } from 'react';
import { currentWorkspace } from '../../shared/api/consoleScope';
import { api } from '../../shared/api/client';

// The three customer-service screens have no workspace picker. Scope delegated
// writes to the exact workspace the server evaluated. Keep other actions separate.
export function useCustomerActions() {
  const workspace = currentWorkspace() || 'default';
  const [actions, setActions] = useState<string[]>([]);
  useEffect(() => {
    const controller = new AbortController();
    void api<{actions: string[]}>('/authorization/console/my-actions', {
      headers: { 'X-Workspace-ID': workspace }, signal: controller.signal,
    }).then(result => {
      if (!controller.signal.aborted) setActions(Array.isArray(result.actions) ? result.actions : []);
    }).catch(() => { if (!controller.signal.aborted) setActions([]); });
    return () => controller.abort();
  }, [workspace]);
  function mutate<T>(path: string, body: unknown, method = 'POST') {
    return api<T>(path, { method, body: JSON.stringify(body),
      headers: { 'X-Workspace-ID': workspace } });
  }
  return { mutate, canWrite: actions.includes('conversation.write'),
    canHandoff: actions.includes('conversation.read') && actions.includes('handoff.manage'),
    canManageTicket: actions.includes('ticket.read') && actions.includes('ticket.manage') };
}
