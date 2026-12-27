import { useEffect, useState } from 'react';
import type { RemoteFile } from '../../shared/api/client';
import type { Delivery } from '../dispatch/Delivery';

export type LibraryTab = 'results' | 'attachments';
export type ResultSource = 'all' | 'task' | 'chat';
export type Kind = 'doc' | 'sheet' | 'slide' | 'pdf' | 'image' | 'text';
export type FileKind = 'all' | Kind;
export type FileSource = 'all' | 'upload' | 'paste';
export type TimeRange = 'all' | '7' | '30';

export interface TaskSummary {
  id: string;
  team_id: string;
  team_name: string;
  agent_name: string;
  mode: string;
  status: string | null;
  created_at: string;
  preview?: string;
  output_preview?: string;
  file_count?: number;
  delivery?: Delivery;
  mine: boolean;
}

export interface TaskList {
  items: TaskSummary[];
  total: number;
}

export interface LinkItem {
  id: string;
  agent_id: string;
  agent_name: string;
  conversation_id: string;
  content: string;
  status: string | null;
  saved_at: string;
}

export interface LinkList {
  items: LinkItem[];
  has_more: boolean;
}

export interface AttachmentEntry extends RemoteFile {
  created_at: string;
  expires_at: string | null;
}

export interface AttachmentList {
  items: AttachmentEntry[];
  has_more: boolean;
}

export const pageSize = 12;
export const attachmentSize = 20;

export const shortDate = (value: string) =>
  new Date(value).toLocaleString('zh-CN', {
    month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', hour12: false,
  });

export const fullDate = (value: string) =>
  new Date(value).toLocaleString('zh-CN', { dateStyle: 'medium', timeStyle: 'short' });

export function fileSize(bytes: number) {
  if (bytes >= 1024 ** 2) return (bytes / 1024 ** 2).toFixed(1) + ' MB';
  if (bytes >= 1024) return Math.ceil(bytes / 1024) + ' KB';
  return bytes + ' B';
}

export const since = (range: TimeRange) =>
  range === 'all' ? '' : new Date(Date.now() - Number(range) * 86400000).toISOString();

export function kindOf(name: string): Kind {
  const extension = name.includes('.') ? name.slice(name.lastIndexOf('.') + 1).toLowerCase() : '';
  if (['xls', 'xlsx', 'csv', 'tsv'].includes(extension)) return 'sheet';
  if (['ppt', 'pptx'].includes(extension)) return 'slide';
  if (extension === 'pdf') return 'pdf';
  if (['png', 'jpg', 'jpeg'].includes(extension)) return 'image';
  if (['doc', 'docx'].includes(extension)) return 'doc';
  return 'text';
}

const badges: Record<Kind, string> = {
  doc: 'DOC', sheet: 'XLS', slide: 'PPT', pdf: 'PDF', image: 'IMG', text: 'TXT',
};

export function KindBadge({ kind }: { kind: Kind }) {
  return <span className={'lib-kind ' + kind} aria-hidden="true">{badges[kind]}</span>;
}

/** Pasted chat text is stored under a generated name, which is the only source marker the listing exposes. */
export const isPasted = (name: string) => /^粘贴内容_\d+\.txt$/.test(name);

export function useDebounced<T>(value: T, delay = 250): T {
  const [current, setCurrent] = useState(value);
  useEffect(() => {
    const timer = window.setTimeout(() => setCurrent(value), delay);
    return () => window.clearTimeout(timer);
  }, [value, delay]);
  return current;
}

export function textFileName(title: string) {
  const base = title.replace(/[\\/:*?"<>|\r\n]+/g, ' ').replace(/\s+/g, ' ').trim().slice(0, 48);
  return (base || 'result') + '.txt';
}
