import { api, post, upload } from '../../shared/api/client';
import type { LibraryChunking } from './CreateKnowledgePage';

export const knowledgeWorkspace = '/knowledge-workspace';

interface ImportedDocument {
  processing: string;
  error_code?: string;
  total: number;
  libraries: { kb_id: string; enabled: boolean }[];
}

export interface ImportChunkingPolicy extends Omit<LibraryChunking, 'strategy'> {
  strategy: LibraryChunking['strategy'] | 'llm_semantic';
  llmProfile?: { id: string; version: number };
}

export async function importLibraryDocument(
  libraryId: string, file: File, folder: string, policy: ImportChunkingPolicy,
  signal: AbortSignal, onUploaded: () => void,
) {
  const params = new URLSearchParams({
    filename: file.name, kb: libraryId, strategy: policy.strategy,
    size: String(policy.size), overlap: String(policy.overlap),
  });
  if (folder) params.set('folder', folder);
  if (policy.strategy === 'llm_semantic' && policy.llmProfile) {
    params.set('llm_profile_id', policy.llmProfile.id);
    params.set('llm_profile_version', String(policy.llmProfile.version));
  }
  let id: string;
  let reused = false;
  try {
    ({ id } = await upload<{ id: string }>(knowledgeWorkspace + '/uploads?' + params, file));
  } catch (error) {
    const match = error instanceof Error && error.message.match(/document_already_uploaded:([\da-f-]{36})/i);
    if (!match) throw error;
    id = match[1];
    reused = true;
  }
  onUploaded();
  for (let attempt = 0; attempt < 300; attempt++) {
    signal.throwIfAborted();
    const doc = await api<ImportedDocument>(knowledgeWorkspace + '/documents/' + id + '?limit=1', { signal });
    if (doc.processing === 'ready') {
      if (reused && !doc.libraries.some(link => link.kb_id === libraryId && link.enabled)) {
        signal.throwIfAborted();
        const result = await post<{ linked: unknown[] }>(knowledgeWorkspace + '/libraries/' + libraryId + '/documents', { document_ids: [id] });
        if (!result.linked.length) throw new Error('document_not_ready');
      }
      return { documentId: id, chunks: doc.total };
    }
    if (!['queued', 'running'].includes(doc.processing)) throw new Error(doc.error_code || doc.processing);
    await new Promise(resolve => window.setTimeout(resolve, 1500));
  }
  throw new Error('document_processing_timeout');
}
