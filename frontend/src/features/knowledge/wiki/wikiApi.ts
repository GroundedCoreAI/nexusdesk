import { knowledgeWorkspace } from '../knowledgeOperations';
import { t } from '../../../i18n';

export const wikiPath = (id: string) => knowledgeWorkspace + '/libraries/' + encodeURIComponent(id) + '/wiki';
export interface WikiSettings { enabled: boolean; generation: number; auto_update: boolean }
export interface WikiRow {
  id: string; title: string; version: number; published: boolean; created_at: string; links?: string[];
}
export interface Article extends WikiRow {
  valid_until?: string|null; expired?: boolean; live_version?: {version:number}|null;
  reviews?: {action:'publish'|'return'|'withdraw'; actor:string; reason:string|null; created_at:string}[];
  body: string;
  sources: { document_id: string; published_version: number; chunk_id: string }[];
  previews: { chunk_id: string; ordinal: number; content: string }[];
}
export interface Job {
  id: string; mode: 'incremental' | 'full'; created_at: string;
  status: 'queued' | 'running' | 'completed' | 'cancelled' | 'failed';
  processed: number; total: number; drafted: number; protected: number; attempts: number;
}
export function jobLabel(job: Job) {
  return { queued:t('待处理'), running:t('运行中'), completed:t('已完成'),
    cancelled:t('已取消'), failed:t('失败') }[job.status];
}
