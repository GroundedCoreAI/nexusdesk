import { useEffect, useState } from 'react';
import { useResource } from '../../shared/components/ui';
import type { KnowledgeBase } from '../../shared/api/client';
import { knowledgeSections, type KnowledgeSection } from '../../app/hashRouter';
import { ManageTab } from './ManageTab';
import { ApplicationsTab } from './ApplicationsTab';
import { ReviewTab } from './ReviewTab';
import { AnalyticsTab } from './AnalyticsTab';
import { WorkspacePage } from './WorkspacePage';
import './knowledge-center.css';

const tabLabels: Record<KnowledgeSection, string> = {
  manage: '知识库管理',
  applications: '知识应用',
  review: '知识审核',
  analytics: '知识分析',
};

export function KnowledgePage({ routeSection = 'manage', onNavigate }: {
  routeSection?: KnowledgeSection;
  onNavigate?: (s: KnowledgeSection) => void;
}) {
  const [activeKb, setActiveKb] = useState<{ id: string; name: string } | null>(null);
  const bases = useResource<KnowledgeBase[]>('/knowledge-bases');
  const applications = useResource<{ items: unknown[] }>('/knowledge-workspace/applications');
  const reviews = useResource<{ items: unknown[] }>('/knowledge-workspace/reviews?status=pending');
  // Leaving a knowledge base workbench whenever the section route changes.
  useEffect(() => setActiveKb(null), [routeSection]);

  const baseRows = Array.isArray(bases.data) ? bases.data : null;
  const stats = [
    { label: '知识库总数', value: baseRows?.length, tone: 'blue' },
    { label: '文档总数', value: baseRows?.reduce((n, b) => n + (b.document_count || 0), 0), tone: 'teal' },
    { label: '知识应用总数', value: applications.data?.items?.length, tone: 'orange' },
    { label: '待审核数', value: reviews.data?.items?.length, tone: 'purple' },
  ];

  function navigate(section: KnowledgeSection) {
    setActiveKb(null);
    onNavigate?.(section);
  }

  function renderTab() {
    switch (routeSection) {
      case 'applications': return <ApplicationsTab />;
      case 'review': return <ReviewTab />;
      case 'analytics': return <AnalyticsTab />;
      default: return <ManageTab onEnter={(kbId: string, kbName: string) => setActiveKb({ id: kbId, name: kbName })} />;
    }
  }

  return <div className="kc-shell">
    <section className="kc-hero">
      <div className="kc-hero-copy">
        <span className="kc-hero-badge">资源中心 · 知识中心</span>
        <h1>知识库</h1>
        <p className="kc-hero-sub">统一管理企业知识资产，赋能 AI 员工更好地服务业务</p>
      </div>
      <div className="kc-hero-art" aria-hidden="true"><img src="/assets/knowledge/knowledge-hero.svg" alt="" /></div>
    </section>

    <div className="kc-stats">
      {stats.map(stat => <div className={`kc-stat tone-${stat.tone}`} key={stat.label}>
        <span className="kc-stat-label">{stat.label}</span>
        <strong className="kc-stat-value">{stat.value == null ? '—' : stat.value}</strong>
      </div>)}
    </div>

    <div className="kc-tabs" role="tablist" aria-label="知识中心功能">
      {knowledgeSections.map(section => <button
        type="button"
        role="tab"
        key={section}
        aria-selected={routeSection === section}
        className={`kc-tab ${routeSection === section ? 'active' : ''}`}
        onClick={() => navigate(section)}
      >{tabLabels[section]}</button>)}
    </div>

    {activeKb
      ? <div className="kc-workbench">
        <div className="kc-workbench-bar">
          <div className="kc-breadcrumb"><span>知识库管理</span><span className="kc-crumb-sep">/</span><span>{activeKb.name}</span></div>
          <button type="button" className="kc-back" onClick={() => setActiveKb(null)}>返回</button>
        </div>
        <WorkspacePage />
      </div>
      : <div className="kc-panel">{renderTab()}</div>}
  </div>;
}
