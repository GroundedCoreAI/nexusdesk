import { useCallback, useEffect, useRef, useState } from 'react';

export const modelSections = ['connections', 'models', 'profiles', 'playground', 'logs', 'monitor', 'allowed_hosts', 'access_keys', 'sensitive_words', 'alert_rules', 'quota'] as const;
export type ModelSection = typeof modelSections[number];
export const knowledgeSections = ['manage', 'applications', 'review', 'analytics'] as const;
export type KnowledgeSection = typeof knowledgeSections[number];
export const knowledgeLibraryPrefix = '/knowledge/manage/library/';
export const employeeTeamCreatePath = '/employee-teams/create';
export const knowledgeCreatePath = '/knowledge/manage/create';
const pages = ['overview', 'enterprise', 'finance', 'sales', 'development', 'conversations', 'service-apps', 'employee-teams', 'team-tasks', 'employees', 'knowledge', 'tools', 'skills', 'handoff', 'tickets', 'business-analytics', 'memory', 'open-platform', 'evaluation', 'observability', 'access', 'members', 'roles', 'workspace-authorization', 'security', 'system-settings', 'extensions', 'approvals'];
export function normalizeRoute(value: string) {
  const [base, query] = value.split('?');
  const path = normalizePath(base);
  const legacy = base.replace(/^#/, '').replace(/\/+$/, '');
  if (legacy === '/members' || legacy === '/roles' || legacy === '/authorization-check') {
    const params = new URLSearchParams(query);
    if (legacy === '/authorization-check') params.set('view', 'verify');
    else {
      params.set('section', legacy.slice(1));
      if (legacy === '/roles' && !params.has('tab') && !params.has('role')) params.set('tab', 'platform');
    }
    return '/workspace-authorization?' + params.toString();
  }
  const keepsQuery = (path === '/employees' || path.startsWith('/employees/'))
    || path === '/tickets' || path === '/handoff'
    || path === '/team-tasks' || path.startsWith('/conversations')
    || path.startsWith('/memory')
    || path.startsWith('/skills')
    || path === '/workspace-authorization'
    || path === '/open-platform/channels';
  return keepsQuery && query ? `${path}?${new URLSearchParams(query)}` : path;
}
function normalizePath(value: string) {
  const path = value.replace(/^#/, '').replace(/\/+$/, '') || '/overview';
  if (path === '/employees/create' || path === '/employees/new/wizard') return '/employees/new/wizard';
  // The prototype used local-only numeric IDs and a simulated test screen.
  if (/^\/employees\/(?:test|\d+)$/.test(path)) return '/employees';
  if (path === '/agents' || path.startsWith('/agents/')) {
    return normalizePath('/employees' + path.slice('/agents'.length));
  }
  if (path === '/login') return path;
  if (path === '/sample-operations-home') return '/extensions/sample-operations';
  if (path === '/extensions/sample-operations') return path;
  if (path === '/channels') return '/open-platform/channels';
  if (path === '/open-platform/channels') return path;
  if (/^\/knowledge\/manage\/library\/[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}(?:\/import)?$/.test(path)) return path;
  if (/^\/employee-teams\/[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}(?:\/(?:edit|tasks))?$/i.test(path)) return path;
  if (/^\/employee-teams\/\d+$/.test(path)) return '/employee-teams';
  if (path === employeeTeamCreatePath) return path;
  if (path === knowledgeCreatePath) return path;
  if (path === '/knowledge') return '/knowledge/manage';
  if (pages.some(page => path === `/${page}`)) return path;
  if (knowledgeSections.some(s => path === '/knowledge/' + s)) return path;
  if (/^\/conversations\/[0-9a-zA-Z_-]+$/.test(path)) return path;
  if (path === '/memory/pending') return path;
  if (/^\/memory\/customers\/[0-9a-zA-Z_-]+$/.test(path)) return path;
  // Service application detail tabs are the only supported shape. Keep other
  // service-app paths in the router so the page can render an explicit
  // not-found state instead of silently redirecting or adding a compatibility layer.
  if (path === '/service-apps' || path.startsWith('/service-apps/')) return path;
  if (/^\/tools\/[0-9a-f-]+\/(apis|connection|versions|calls|references)$/.test(path)) return path;
  if (path === '/skills/create') return path;
  if (/^\/skills\/[^/?#]+\/edit$/.test(path)) return path;
  if (/^\/skills\/[^/?#]+$/.test(path)) return path;
  if (/^\/open-platform\/[0-9a-f-]+\/(settings|integrations|channels|embed|webhook|keys|docs|debug|logs)$/.test(path)) return path;
  if (path === '/open-platform/identity') return path;
  if (path === '/models') return '/models/models';
  if (path === '/employees/new') return '/employees/new/config';
  if (path === '/employees/new/conversations') return '/employees/new/config';
  if (/^\/employees\/[^/?#]+$/.test(path)) return path + '/overview';
  // The resources and permissions tab was removed; keep old links on the overview tab.
  if (/^\/employees\/[^/?#]+\/usage$/.test(path)) return path.replace(/\/usage$/, '/overview');
  // The evaluation tab was removed from the employee detail page; same treatment.
  if (/^\/employees\/[^/?#]+\/evaluation$/.test(path)) return path.replace(/\/evaluation$/, '/analysis');
  if (/^\/employees\/[^/?#]+\/(overview|config|conversations|analysis|memory|test)$/.test(path)) return path;
  if (modelSections.some(section => path === `/models/${section}`)) return path;
  return '/overview';
}

// Keep an index on our history entries so cancelling Back/Forward restores the
// actual entry instead of adding a new entry or destroying the forward stack.
export function useHashRouter(guard: (destination: string) => boolean) {
  const [path, setPath] = useState(() => normalizeRoute(window.location.hash));
  const current = useRef(path);
  const index = useRef(Number(window.history.state?.agentRouteIndex) || 0);
  const check = useRef(guard); check.current = guard;
  const restoring = useRef(false);
  useEffect(() => {
    window.history.replaceState({ ...window.history.state, agentRouteIndex: index.current }, '', `#${current.current}`);
    function changed() {
      if (restoring.current) {
        if (window.location.hash === `#${current.current}`) restoring.current = false;
        return;
      }
      const next = normalizeRoute(window.location.hash);
      const targetIndex = window.history.state?.agentRouteIndex;
      if (next === current.current) {
        index.current = typeof targetIndex === 'number' ? targetIndex : index.current + 1;
        window.history.replaceState({ ...window.history.state, agentRouteIndex: index.current }, '', `#${next}`);
        return;
      }
      if (!check.current(next)) {
        if (typeof targetIndex === 'number' && targetIndex !== index.current) {
          restoring.current = true;
          window.history.go(index.current - targetIndex);
        } else {
          index.current += 1;
          window.history.replaceState({ ...window.history.state, agentRouteIndex: index.current }, '', `#${current.current}`);
        }
        return;
      }
      index.current = typeof targetIndex === 'number' ? targetIndex : index.current + 1;
      window.history.replaceState({ ...window.history.state, agentRouteIndex: index.current }, '', `#${next}`);
      current.current = next;
      setPath(next);
    }
    window.addEventListener('popstate', changed);
    window.addEventListener('hashchange', changed);
    return () => { window.removeEventListener('popstate', changed); window.removeEventListener('hashchange', changed); };
  }, []);
  const navigate = useCallback((destination: string, replace = false) => {
    const next = normalizeRoute(destination);
    if (restoring.current || next === current.current || (!replace && !check.current(next))) return;
    if (!replace) index.current += 1;
    window.history[replace ? 'replaceState' : 'pushState']({ ...window.history.state, agentRouteIndex: index.current }, '', `#${next}`);
    current.current = next;
    setPath(next);
  }, []);
  return { path, navigate };
}
