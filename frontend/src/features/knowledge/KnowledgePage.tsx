import { Alert, Empty, Spin } from 'antd';
import { useState } from 'react';
import { BookFilled } from '@ant-design/icons';
import { t } from '../../i18n';
import { knowledgeSections, type KnowledgeSection } from '../../app/hashRouter';
import { KnowledgePreview, knowledgeHeroIcons } from './KnowledgePreview';
import { CreateKnowledgePage } from './CreateKnowledgePage';
import { post } from '../../shared/api/client';
import { useAccess, useResource } from '../../shared/components/ui';
import './knowledge-center.css';

const tabLabels: Record<KnowledgeSection, string> = {
  manage: '知识库管理',
  applications: '知识应用',
  review: '知识审核',
  analytics: '知识分析',
};

function ReadableLibraries() {
  const choices = useResource<{ items: { id: string; name: string }[] }>('/knowledge-workspace/search-library-choices');
  if (choices.error) return <Alert type="error" showIcon title={choices.error} />;
  if (!choices.data) return <Spin />;
  return <section className="kd-panel">
    <h1>{t('知识库')}</h1>
    {choices.data.items.length
      ? <ul>{choices.data.items.map(item => <li key={item.id}>{item.name}</li>)}</ul>
      : <Empty description={t('暂无数据')} />}
  </section>;
}

export function KnowledgePage({ routeSection = 'manage', creating, importing, libraryId, onLibrary, onCreate, onNavigate }: {
  routeSection?: KnowledgeSection;
  creating?: boolean;
  libraryId?: string;
  importing?: boolean;
  onLibrary?: (id: string, importing?: boolean) => void;
  onCreate?: () => void;
  onNavigate?: (section: KnowledgeSection) => void;
}) {
  const [importedLibrary, setImportedLibrary] = useState<string>();
  const { admin, permissions } = useAccess();
  if (!permissions.includes('knowledge.browse')) {
    return permissions.includes('knowledge.read') ? <ReadableLibraries />
      : <Alert type="info" showIcon title={t('workspaceAuthorization.menuDenied')} />;
  }
  const close = () => onNavigate?.('manage');
  return <div className="kc-shell kp-shell">
    <section className="kc-hero kp-hero">
      <div className="kc-hero-copy">
        <span className="kc-hero-icon" aria-hidden><BookFilled /></span>
        <h1>{t('知识库')}</h1>
        <p className="kc-hero-sub">{t('统一管理企业知识资产，赋能 AI 员工更好地服务业务')}</p>
      </div>
      <div className="kp-hero-art" aria-hidden>
        <span className="kp-hero-sheet" /><span className="kp-hero-object">{knowledgeHeroIcons[routeSection]}</span><span className="kp-hero-sheet" />
      </div>
    </section>
    <div className="kc-tabs" role="tablist" aria-label={t('知识库')}>
      {knowledgeSections.map(section => <button type="button" role="tab" key={section}
        aria-selected={routeSection === section} className={'kc-tab' + (routeSection === section ? ' active' : '')}
        onClick={() => onNavigate?.(section)}>{t(tabLabels[section])}</button>)}
      {(routeSection === 'applications' || routeSection === 'review') && <span className="kp-demo-label">{t('演示数据')}</span>}
    </div>
    {creating && admin ? <CreateKnowledgePage onCancel={close} onCreate={async (draft, chunking, mode, embedding) => {
      const library = await post<{ id: string }>('/knowledge-bases', { ...draft, chunking, mode, embedding });
      onLibrary?.(library.id);
    }} /> : <KnowledgePreview key={libraryId ?? routeSection} section={routeSection} onCreate={onCreate} libraryId={libraryId} importing={importing} onLibrary={onLibrary} onBack={close} onAnalytics={() => onNavigate?.('analytics')}
      showDocuments={!!libraryId && importedLibrary === libraryId} onImported={id => {
        setImportedLibrary(id);
        onLibrary?.(id);
      }} />}
  </div>;
}
