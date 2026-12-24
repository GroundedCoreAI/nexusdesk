import { useCallback, useRef, useState } from 'react';
import { PlusOutlined } from '@ant-design/icons';
import t from './zh-CN.json';
import { ResultsPanel } from './ResultsPanel';
import { AttachmentsPanel, type AttachmentsHandle } from './AttachmentsPanel';
import './library.css';

export interface LibraryProps {
  tab: 'results' | 'attachments';
  canFiles: boolean;
  onTab: (tab: 'results' | 'attachments') => void;
  open: (path: string) => void;
}

/**
 * 资料空间：把「工作成果」和「我的附件」收进同一个入口，两个标签页共用
 * 顶部标题与筛选布局，各自保留清晰的行操作。
 */
export function Library({ tab, canFiles, onTab, open }: LibraryProps) {
  const attachments = useRef<AttachmentsHandle>(null);
  const [counts, setCounts] = useState<{ results?: string; attachments?: string }>({});
  const [uploading, setUploading] = useState(false);
  const active = tab === 'attachments' && canFiles ? 'attachments' : 'results';
  const reportResults = useCallback((value: string) =>
    setCounts(old => old.results === value ? old : { ...old, results: value }), []);
  const reportAttachments = useCallback((value: string) =>
    setCounts(old => old.attachments === value ? old : { ...old, attachments: value }), []);

  return <section className="page library-space">
    <header className="lib-head">
      <div className="lib-title">
        <h1>{t.title}</h1>
        <p>{t.subtitle}</p>
      </div>
      {active === 'attachments' && canFiles && (
        <button type="button" className="lib-upload" disabled={uploading}
          onClick={() => attachments.current?.upload()}>
          <PlusOutlined aria-hidden="true" /> {uploading ? t.uploading : t.upload}
        </button>
      )}
    </header>
    <div className="lib-tabs" role="tablist" aria-label={t.title}>
      <button type="button" role="tab" aria-selected={active === 'results'}
        className={active === 'results' ? 'active' : ''} onClick={() => onTab('results')}>
        {t.resultsTab}{counts.results !== undefined && <span>{counts.results}</span>}
      </button>
      {canFiles && <button type="button" role="tab" aria-selected={active === 'attachments'}
        className={active === 'attachments' ? 'active' : ''} onClick={() => onTab('attachments')}>
        {t.attachmentsTab}{counts.attachments !== undefined && <span>{counts.attachments}</span>}
      </button>}
    </div>
    <div className="lib-panel" hidden={active !== 'results'}>
      <ResultsPanel onCount={reportResults} open={open} />
    </div>
    {canFiles && <div className="lib-panel" hidden={active !== 'attachments'}>
      <AttachmentsPanel ref={attachments} onCount={reportAttachments} onUploading={setUploading} />
    </div>}
  </section>;
}
