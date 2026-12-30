import { createContext, useEffect, useState } from 'react';
import { api } from '../shared/api/client';
import type { MenuAccess } from '../shared/api/workspaceAuthorization';

export const MenuVisibility = createContext<(id: string) => boolean>(() => false);
const changed = 'nexusdesk:menu-changed';
export function refreshMenuAccess() {
  window.dispatchEvent(new Event(changed));
}

interface Identity {
  auth_source?: string;
  menu_access?: MenuAccess;
}

interface Snapshot {
  identity: Identity;
  page: string;
  path: string;
  data?: MenuAccess;
  failed?: boolean;
}

// Department selection only filters the directory already visible to the user.
function menuPath(route: string) {
  const [base, query] = route.split('?');
  if (base !== '/workspace-authorization') return route;
  const params = new URLSearchParams(query);
  if (params.get('section') !== 'organization' || params.get('view') === 'verify') return route;
  params.delete('node');
  params.delete('namespace');
  return base + '?' + params.toString();
}

// Retain the last authorized subroute while a decision is pending. The shell
// hides it without discarding an editor's local state or mounting the next page.
export function useMenuAccess(page: string, route: string, identity: Identity | null) {
  const path = menuPath(route);
  const [state, setState] = useState<Snapshot>();
  const [busy, setBusy] = useState(false);
  const [retry, setRetry] = useState(0);
  const enabled = !!identity && ('menu_access' in identity || 'auth_source' in identity);
  useEffect(() => {
    if (!identity || !enabled) return;
    const snapshot = { page, path, identity };
    let pending: AbortController | undefined;
    function load() {
      pending?.abort();
      pending = new AbortController();
      const { signal } = pending;
      setBusy(true);
      void api<MenuAccess>('/authorization/workspace/menu-access', { signal }).then(data => {
        if (!signal.aborted) setState({ ...snapshot, data });
      }).catch(() => {
        if (!signal.aborted) setState({ ...snapshot, failed: true });
      }).finally(() => { if (!signal.aborted) setBusy(false); });
    }
    load();
    window.addEventListener('focus', load);
    window.addEventListener(changed, load);
    return () => {
      pending?.abort();
      window.removeEventListener('focus', load);
      window.removeEventListener(changed, load);
    };
  }, [identity, enabled, page, path, retry]);
  const current = state?.identity === identity && state?.page === page ? state : undefined;
  const items = current?.data?.items;
  const failed = !!current?.failed || (!!current && !Array.isArray(items));
  // Keep the navigation tree stable while the new page awaits its own decision.
  const sidebarItems = state?.identity === identity ? state.data?.items : undefined;
  const sidebarVisible = (id: string) => ['finance', 'sales', 'development'].includes(id)
    || (Array.isArray(sidebarItems) && sidebarItems.some(item => item.id === id && item.allowed === true));
  const visible = (id: string) => {
    if (['finance', 'sales', 'development'].includes(id)) return true;
    return !failed && !!items?.some(item => item.id === id && item.allowed === true);
  };
  return {
    enabled, visible, sidebarVisible, sidebarReady: Array.isArray(sidebarItems), failed, pending: enabled && !current,
    refreshing: enabled && !!current && (busy || current.path !== path),
    path: current && current.path !== path ? current.path : route, retry: () => setRetry(n => n + 1),
  };
}
