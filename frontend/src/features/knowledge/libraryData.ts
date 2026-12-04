import { dateTime } from '../../i18n';
import type { LibraryDetail } from './KnowledgeLibraryDetail';
import type { EmbeddingRef, RetrievalMode } from './KnowledgeIndexSettings';
import type { LibraryChunking } from './CreateKnowledgePage';

export interface LibraryRecord {
  id: string;
  name: string;
  created_at: string;
  revision: number;
  updated_at?: string | null;
  document_count?: number;
  published_document_count: number;
  chunk_count?: number;
  index_task_status?: string | null;
  spec: { description?: string; business?: string; category?: string };
  settings: { chunking?: LibraryChunking; mode?: RetrievalMode; embedding?: EmbeddingRef | null };
  published_settings?: LibraryRecord["settings"];
}

export interface LibraryWorkspace extends LibraryRecord {
  documents: {
    document_id: string;
    title: string;
    chunk_count: number;
    enabled: boolean;
    document_enabled: boolean;
    processing: string;
    published_version: number | null;
    embedded_chunk_count: number | null;
    embedding_count_source?: 'none' | 'building' | 'draft' | 'published';
    chunking_strategy?: string | null;
    document_chunking?: { strategy: string; size: number; overlap: number; llm_profile_id?: string | null; llm_profile_version?: number | null } | null;
    has_original?: boolean;
  }[];
  tasks: { id: string; status: string; updated_at: string; error_code?: string }[];
  vector_ready: boolean;
}

export function toLibrary(base: LibraryRecord | LibraryWorkspace): LibraryDetail {
  const documents = 'documents' in base ? base.documents.filter(row => row.enabled && row.document_enabled) : undefined;
  const task = 'tasks' in base ? base.tasks[0]?.status : base.index_task_status;
  const index = task === 'failed' ? '异常' : task === 'queued' || task === 'running' ? '构建中'
    : task === 'completed' || ('vector_ready' in base && base.vector_ready) ? '正常' : '未构建';
  const format = new Intl.NumberFormat();
  return {
    id: base.id,
    name: base.name,
    description: base.spec?.description ?? '',
    business: base.spec?.business || '—',
    type: base.spec?.category || '—',
    docs: format.format(documents?.length ?? base.document_count ?? 0),
    chunks: format.format(documents?.reduce((sum, row) => sum + row.chunk_count, 0) ?? base.chunk_count ?? 0),
    agents: '—',
    status: base.published_document_count ? '已发布' : '待发布',
    index,
    version: base.revision ? 'r' + base.revision : '—',
    date: dateTime(base.updated_at ?? base.created_at),
  };
}

export interface KnowledgeAnalytics {
  document_total: number;
  published_document_total: number;
  search_total: number;
  search_success_total: number;
  search_hit_total: number;
  search_full_hit_total: number;
  failed_document_total: number;
  stale_document_total: number;
  trend: { day: string; calls: number; hits: number }[];
  library_usage: { kb_id: string; name: string; calls: number; hits: number; successes: number }[];
  agent_usage: { id: string; name: string; calls: number; hits: number; successes: number }[];
}

export function knowledgeRate(count: number, total: number) {
  return total ? new Intl.NumberFormat(undefined, { style: 'percent', maximumFractionDigits: 1 }).format(count / total) : '—';
}
