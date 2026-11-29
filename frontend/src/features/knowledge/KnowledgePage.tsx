import { useState } from 'react';
import { BookFilled } from '@ant-design/icons';
import { t } from '../../i18n';
import { knowledgeSections, type KnowledgeSection } from '../../app/hashRouter';
import { KnowledgePreview, knowledgeHeroIcons } from './KnowledgePreview';
import { CreateKnowledgePage, type KnowledgeDraft } from './CreateKnowledgePage';
import type { ImportFile } from './KnowledgeImportPage';
import './knowledge-center.css';

const tabLabels: Record<KnowledgeSection, string> = {
  manage: '知识库管理',
  applications: '知识应用',
  review: '知识审核',
  analytics: '知识分析',
};

export function KnowledgePage({ routeSection = 'manage', creating, importing, libraryId, onLibrary, onCreate, onNavigate }: {
  routeSection?: KnowledgeSection;
  creating?: boolean;
  libraryId?: string;
  importing?: boolean;
  onLibrary?: (id: string, importing?: boolean) => void;
  onCreate?: () => void;
  onNavigate?: (section: KnowledgeSection) => void;
}) {
  const [created, setCreated] = useState<KnowledgeDraft[]>([]);
  const [imports, setImports] = useState<Record<string, ImportFile[]>>({});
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
      <span className="kp-demo-label">{t('演示数据')}</span>
    </div>
    {creating ? <CreateKnowledgePage onCancel={close} onCreate={draft => {
      setCreated(previous => [draft, ...previous]);
      close();
    }} /> : <KnowledgePreview key={routeSection} section={routeSection} onCreate={onCreate} created={created} libraryId={libraryId} importing={importing} onLibrary={onLibrary} onBack={close}
      imported={libraryId ? imports[libraryId] : undefined} onImported={(id, files) => {
        setImports(previous => ({ ...previous, [id]: [...(previous[id] ?? []), ...files] }));
        onLibrary?.(id);
      }} />}
  </div>;
}
