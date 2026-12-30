import { useEffect, useRef, useState } from 'react';
import {
  CheckCircleFilled, ExclamationCircleFilled, FileTextOutlined, LoadingOutlined, PaperClipOutlined,
} from '@ant-design/icons';
import { Attachment } from './Attachment';
import type { Material } from './Delivery';
import c from './zh-CN.json';
import './composer-files.css';

function detail(file: Material) {
  if (file.id === undefined) return `${Array.from(file.text).length.toLocaleString()} ${c.characters}`;
  const size = `${Math.max(1, Math.ceil(file.size_bytes / 1024))} KB`;
  const state = file.status === 'ready' ? c.readyFile : file.status === 'failed' ? c.failedFile : c.parsingFile;
  return `${size} · ${state}`;
}

function Status({file}:{file:Material}) {
  if (file.id === undefined) return null;
  if (file.status === 'parsing') return <LoadingOutlined spin aria-hidden="true" className="file-chip-state is-parsing"/>;
  if (file.status === 'failed') return <ExclamationCircleFilled aria-hidden="true" className="file-chip-state is-failed"/>;
  return <CheckCircleFilled aria-hidden="true" className="file-chip-state is-ready"/>;
}

export interface ComposerFilesProps {
  files: Material[];
  chat?: boolean;
  reading?: boolean;
  onChange?: (files: Material[]) => void;
  onRemove?: () => void;
}

/**
 * Attachments rendered as compact chips next to the composer "+" button. Clicking
 * a chip opens a floating panel with the original preview, download and retry
 * actions, keeping the input card visually quiet.
 */
export function ComposerFiles({files, chat=false, reading=false, onChange, onRemove}: ComposerFilesProps) {
  const [open, setOpen] = useState<string>();
  const root = useRef<HTMLDivElement>(null);
  useEffect(()=>{
    if(!open) return;
    function onPointerDown(event: PointerEvent) {
      if(root.current && !root.current.contains(event.target as Node)) setOpen(undefined);
    }
    function onKeyDown(event: KeyboardEvent) {
      if(event.key==='Escape') setOpen(undefined);
    }
    document.addEventListener('pointerdown', onPointerDown);
    document.addEventListener('keydown', onKeyDown);
    return ()=>{
      document.removeEventListener('pointerdown', onPointerDown);
      document.removeEventListener('keydown', onKeyDown);
    };
  },[open]);
  useEffect(()=>{
    if(open && !files.some(file=>(file.id ?? file.name)===open)) setOpen(undefined);
  },[files, open]);
  if (!files.length) return null;
  return <div className="ws-files composer-files" ref={root}>
    {files.map(file=>{
      const key = file.id ?? file.name;
      const active = open === key;
      return <div className={'composer-file' + (active ? ' is-open' : '')} key={key}>
        <div className="file-chip" title={`${file.name} · ${detail(file)}`}>
          <button type="button" className="file-chip-main" aria-expanded={active}
            disabled={reading || !onChange} onClick={()=>setOpen(active ? undefined : key)}>
            {file.id !== undefined ? <PaperClipOutlined aria-hidden="true"/> : <FileTextOutlined aria-hidden="true"/>}
            <span className="file-chip-name">{file.name}</span>
            <Status file={file}/>
          </button>
          {onChange && <button type="button" className="file-chip-remove" aria-label={'× '+file.name}
            disabled={reading} onClick={()=>{onRemove?.(); setOpen(undefined); onChange(files.filter(item=>item!==file));}}>×</button>}
        </div>
        {/* Attachment owns the parse-status subscription until the file is ready. */}
        {(active || (file.id !== undefined && file.status==='parsing')) &&
          <div className="file-panel" hidden={!active}>
          {file.id !== undefined
            ? <Attachment file={file} disabled={reading}
                update={onChange ? next=>onChange(files.map(item=>item.id===next.id?next:item)) : undefined}/>
            : <div className="file-panel-text">
                <strong>{file.name}</strong>
                <div className={chat ? 'ws-text chat-reference' : 'ws-text'}>{file.text}</div>
              </div>}
        </div>}
      </div>;
    })}
  </div>;
}
