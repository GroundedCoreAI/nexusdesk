import { useEffect, useRef, useState, type PointerEvent } from 'react';
import { ArrowRightOutlined, CloseOutlined, FullscreenExitOutlined, FullscreenOutlined, PlusOutlined, SendOutlined, UserOutlined } from '@ant-design/icons';
import { Button, Input, Select, type InputRef } from 'antd';
import { t } from '../i18n';
import './system-assistant.css';

import { post, type ConversationDetail } from '../shared/api/client';
import { useResource, useRunStream, answerRound } from '../shared/components/ui';

interface Sessions {
  agent: { id: string; name: string } | null;
  sessions: { id: string; agent_id: string; updated_at: string; title: string | null }[];
}
const sessionsPath = '/conversations/assistant/sessions';
const help = [
  { id: 'knowledge', question: '如何导入文档到知识库？' },
  { id: 'agents', question: '保存草稿和发布有什么区别？' },
  { id: 'tools', question: '如何查看工具调用记录？' },
  { id: 'tickets', question: '如何查看待处理工单？' },
];

type Point = { x: number; y: number };
type LauncherDrag = { pointerId: number; start: Point; origin: Point; moved: boolean };

function keepLauncherInViewport(position: Point, button: HTMLButtonElement): Point {
  const edge = 8;
  return {
    x: Math.max(edge, Math.min(position.x, document.documentElement.clientWidth - button.offsetWidth - edge)),
    y: Math.max(edge, Math.min(position.y, window.innerHeight - button.offsetHeight - edge)),
  };
}

export interface AssistantRequest { text?: string }
interface SystemAssistantProps {
  page: string;
  request?: AssistantRequest;
  onConsumed: () => void;
}

export function SystemAssistant({ page, request, onConsumed }: SystemAssistantProps) {
  const [open, setOpen] = useState(false);
  const [expanded, setExpanded] = useState(false);
  const [cid, setCid] = useState('');
  const [pending, setPending] = useState('');
  const [sending, setSending] = useState(false);
  const [error, setError] = useState('');
  const lock = useRef(false);
  const sessions = useResource<Sessions>(open ? sessionsPath : null);
  const detail = useResource<ConversationDetail>(open && cid ? `/conversations/${cid}` : null, 1800);
  const chat = detail.data?.id === cid ? detail.data : null;
  const active = chat?.runs.find(run => ['queued', 'running'].includes(run.status));
  const runId = active?.id || pending;
  const stream = useRunStream(open && runId ? runId : null);
  const live = answerRound(stream.rounds);
  const agent = sessions.data?.agent;
  const historical = !!chat && !!agent && agent.id !== chat.agent_id;
  const busy = sending || !!runId;
  const blocked = busy || !agent || historical || (!!cid && !chat) || !!sessions.error || !!detail.error;
  useEffect(() => {
    if (pending && chat?.runs.some(r => r.id === pending && !['queued','running'].includes(r.status))) {
      setPending('');
      sessions.refresh();
    }
  }, [pending, chat, sessions.refresh]);
  const [draft, setDraft] = useState('');
  const input = useRef<InputRef>(null);
  const launcher = useRef<HTMLButtonElement>(null);
  const [launcherPosition, setLauncherPosition] = useState<Point>();
  const launcherDrag = useRef<LauncherDrag | null>(null);
  const suppressPointerClick = useRef(false);
  const log = useRef<HTMLDivElement>(null);
  const lastRequest = useRef<AssistantRequest | undefined>(undefined);
  const pageGuide = help.find(guide => guide.id === page);
  const suggestions = [pageGuide, ...help.filter(guide => guide !== pageGuide)].filter(guide => guide !== undefined).slice(0, 3);

  function selectChat(id: string) {
    setCid(id);
    setPending('');
    setDraft('');
    setError('');
  }
  async function addMessage(text: string) {
    const content = text.trim();
    if (!content || blocked || lock.current) return;
    lock.current = true;
    setSending(true);
    setError('');
    try {
      let id = cid;
      if (!id) {
        const created = await post<{id:string}>(sessionsPath, {});
        id = created.id;
        setCid(id);
      }
      const response = await post<{run: {id:string} | null}>(`/conversations/${id}/messages`, { content });
      setPending(response.run?.id || '');
      setDraft('');
      detail.refresh();
      sessions.refresh();
    } catch (e) {
      setDraft(content);
      setError(e instanceof Error ? e.message : t('发送失败'));
      sessions.refresh();
    } finally {
      lock.current = false;
      setSending(false);
    }
  }
  useEffect(() => {
    if (!request || request === lastRequest.current) return;
    setOpen(true);
    if (!sessions.data && !sessions.error) return;
    lastRequest.current = request;
    onConsumed();
    if (request.text) {
      if (blocked) setDraft(request.text);
      else void addMessage(request.text);
    }
  }, [request, sessions.data, sessions.error, blocked]);

  useEffect(() => {
    if (open) input.current?.focus();
  }, [open]);
  useEffect(() => {
    if (open && log.current) log.current.scrollTop = log.current.scrollHeight;
  }, [chat?.messages.length, live?.text, open]);

  useEffect(() => {
    function keepVisible() {
      const button = launcher.current;
      if (button) setLauncherPosition(position => position && keepLauncherInViewport(position, button));
    }
    window.addEventListener('resize', keepVisible);
    return () => window.removeEventListener('resize', keepVisible);
  }, []);

  function startDrag(event: PointerEvent<HTMLButtonElement>) {
    if (!event.isPrimary || event.button !== 0) return;
    const { left, top } = event.currentTarget.getBoundingClientRect();
    suppressPointerClick.current = false;
    launcherDrag.current = {
      pointerId: event.pointerId,
      start: { x: event.clientX, y: event.clientY },
      origin: { x: left, y: top },
      moved: false,
    };
    event.currentTarget.setPointerCapture(event.pointerId);
  }

  function moveLauncher(event: PointerEvent<HTMLButtonElement>) {
    const drag = launcherDrag.current;
    if (!drag || drag.pointerId !== event.pointerId) return;
    const dx = event.clientX - drag.start.x;
    const dy = event.clientY - drag.start.y;
    if (!drag.moved && Math.hypot(dx, dy) < 6) return;
    drag.moved = true;
    suppressPointerClick.current = true;
    setLauncherPosition(keepLauncherInViewport({ x: drag.origin.x + dx, y: drag.origin.y + dy }, event.currentTarget));
  }

  function endDrag(event: PointerEvent<HTMLButtonElement>) {
    if (launcherDrag.current?.pointerId === event.pointerId) launcherDrag.current = null;
  }

  function activateLauncher() {
    if (open) close();
    else setOpen(true);
  }

  function releaseLauncher(event: PointerEvent<HTMLButtonElement>) {
    const drag = launcherDrag.current;
    endDrag(event);
    if (drag?.pointerId !== event.pointerId || drag.moved || event.pointerType !== 'touch') return;
    suppressPointerClick.current = true;
    activateLauncher();
  }

  function close() {
    setOpen(false);
    launcher.current?.focus();
  }

  return <div className="system-assistant">
    {open && <section id="system-assistant-panel" className={'system-assistant-panel' + (expanded ? ' is-expanded' : '')}
      aria-label={t('NexusDesk 系统助手')} onKeyDown={event => { if (event.key === 'Escape') { event.stopPropagation(); close(); } }}>
      <header className="system-assistant-header">
        <img className="system-assistant-mark" src="/assets/assistant/nexus-mark.png" alt="" />
        <div><h2>{t('个人助手')}</h2><p>{agent?.name || t('系统助手')}</p></div>
        <Button type="text" icon={expanded ? <FullscreenExitOutlined /> : <FullscreenOutlined />} aria-label={t(expanded ? '退出全屏' : '展开助手')}
          aria-pressed={expanded} onClick={() => setExpanded(!expanded)} />
        <Button type="text" icon={<CloseOutlined />} aria-label={t('关闭')} onClick={close} />
      </header>
      <Select style={{ margin: '8px 12px', flexShrink: 0 }} aria-label={t('历史会话')}
        placeholder={t('历史会话')} disabled={sending} value={cid || undefined}
        onChange={selectChat} labelRender={({label}) => label || t('当前会话')}
        options={sessions.data?.sessions.map(row => ({value:row.id,
          label: (row.title || t('新会话')) + ' · ' + new Date(row.updated_at).toLocaleString()}))} />
      <div className="system-assistant-thread" ref={log}>
        <div role="log" aria-live="polite" aria-label={t('助手对话')}>
          {sessions.data && !agent && <p>{t('助手未绑定或不可用，请联系管理员检查系统设置。')}</p>}
          {historical && <p>{t('助手已更换，此会话仅供查看。请新建会话。')}</p>}
          {(error || sessions.error || detail.error) && <p role="alert">{error || sessions.error || detail.error}</p>}
          {chat?.messages.map(m => m.role === 'user'
            ? <div key={m.id} className="system-assistant-message is-user"><span>{m.content}</span><UserOutlined /></div>
            : <div key={m.id} className="system-assistant-message is-assistant"><img className="system-assistant-avatar" src="/assets/assistant/nexus-mark.png" alt="" /><div>{m.content}</div></div>)}
          {busy && <div className="system-assistant-message is-assistant"><div>{runId && live?.text || t('正在处理…')}</div></div>}
          {!busy && chat?.runs[0]?.status === 'failed' && <p role="alert">{t('执行失败')} · {chat.runs[0].error_code}</p>}
        </div>
        {!cid && agent && <div className="system-assistant-suggestions">
          <strong>{t('你可能还想了解')}</strong>
          {suggestions.map(guide => <Button key={guide.id} disabled={blocked} onClick={() => void addMessage(t(guide.question))} icon={<ArrowRightOutlined />} iconPlacement="end">{t(guide.question)}</Button>)}
        </div>}
      </div>
      <form className="system-assistant-composer" onSubmit={event => { event.preventDefault(); void addMessage(draft); }}>
        <Input.TextArea ref={input} disabled={sending} value={draft} maxLength={2000} autoSize={{ minRows: 2, maxRows: 4 }} variant="borderless"
          aria-label={t('请输入你的问题')} placeholder={t('请输入你的问题')} onChange={event => setDraft(event.target.value)}
          onKeyDown={event => {
            if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing) {
              event.preventDefault(); void addMessage(draft);
            }
          }} />
        <div>
          <Button type="text" disabled={sending} icon={<PlusOutlined />} aria-label={t('新会话')} onClick={() => { selectChat(''); input.current?.focus(); }}>{t('新会话')}</Button>
          <Button type="primary" htmlType="submit" disabled={blocked || !draft.trim()} icon={<SendOutlined />} aria-label={t('发送')} />
        </div>
      </form>
    </section>}
    <button ref={launcher} type="button" className="system-assistant-launcher" aria-label={t('NexusDesk 系统助手')}
      style={launcherPosition && { position: 'fixed', left: launcherPosition.x, top: launcherPosition.y }}
      aria-expanded={open} aria-controls={open ? 'system-assistant-panel' : undefined}
      onPointerDown={startDrag} onPointerMove={moveLauncher} onPointerUp={releaseLauncher}
      onPointerCancel={endDrag} onLostPointerCapture={endDrag}
      onKeyDown={event => {
        const step = 24;
        const offsets: Record<string, Point> = {
          ArrowLeft: { x: -step, y: 0 }, ArrowRight: { x: step, y: 0 },
          ArrowUp: { x: 0, y: -step }, ArrowDown: { x: 0, y: step },
        };
        const offset = offsets[event.key];
        if (!offset) return;
        event.preventDefault();
        const { left, top } = event.currentTarget.getBoundingClientRect();
        setLauncherPosition(keepLauncherInViewport({ x: left + offset.x, y: top + offset.y }, event.currentTarget));
      }}
      onClick={event => {
        if (event.detail > 0 && suppressPointerClick.current) {
          suppressPointerClick.current = false;
          return;
        }
        activateLauncher();
      }}>
      <img src="/assets/assistant/nexus-mark.png" alt="" draggable={false} />
    </button>
  </div>;
}
