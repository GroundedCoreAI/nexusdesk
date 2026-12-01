import { useEffect, useRef, useState, type PointerEvent } from 'react';
import { ArrowRightOutlined, CloseOutlined, FullscreenExitOutlined, FullscreenOutlined, PlusOutlined, SendOutlined, UserOutlined } from '@ant-design/icons';
import { Button, Input, Tag, type InputRef } from 'antd';
import { t } from '../i18n';
import './system-assistant.css';

const help = [
  { id: 'knowledge', path: '/knowledge/manage', link: '知识库', question: '如何导入文档到知识库？', keywords: ['知识库', '导入', '文档', 'import', 'knowledge', 'दस्तावेज़'], steps: [
    '在资源中心打开知识库，选择要导入的知识库并进入详情。',
    '点击详情顶部或文档管理中的「导入文档」。',
    '选择文件，设置文档目录、分片策略和向量化模型。',
    '确认导入，并查看处理进度和导入结果。',
  ] },
  { id: 'agents', path: '/agents', link: 'Agent 管理', question: '保存草稿和发布有什么区别？', keywords: ['agent', '草稿', '发布', '记忆', '智能体', 'draft', 'publish', 'ड्राफ़्ट'], steps: [
    '从 AI 员工进入 Agent 管理，打开需要配置的 Agent。',
    '保存草稿会保留修改，方便回到编辑页继续配置。',
    '确认配置后点击发布，生成可供试聊或服务应用使用的版本。',
  ] },
  { id: 'tools', path: '/tools', link: '连接器中心', question: '如何查看工具调用记录？', keywords: ['工具', '调用记录', 'tool', 'logs', 'टूल'], steps: [
    '在资源中心打开连接器中心，选择对应连接器。',
    '打开「调用记录」，可按名称、状态或时间查找记录。',
  ] },
  { id: 'tickets', path: '/tickets', link: '服务工单', question: '如何查看待处理工单？', keywords: ['工单', 'ticket', 'टिकट'], steps: [
    '打开服务工单，选择「待处理」状态。',
    '也可以按工单编号或标题搜索，点击标题查看详情。',
  ] },
] as const;

type Point = { x: number; y: number };
type LauncherDrag = { pointerId: number; start: Point; origin: Point; moved: boolean };

function keepLauncherInViewport(position: Point, button: HTMLButtonElement): Point {
  const edge = 8;
  return {
    x: Math.max(edge, Math.min(position.x, document.documentElement.clientWidth - button.offsetWidth - edge)),
    y: Math.max(edge, Math.min(position.y, window.innerHeight - button.offsetHeight - edge)),
  };
}

type Guide = typeof help[number];
type Message = { id: number; text: string; guide?: Guide };

export interface AssistantRequest { text?: string }
interface SystemAssistantProps {
  page: string;
  request?: AssistantRequest;
  onNavigate: (path: string) => void;
}

export function SystemAssistant({ page, request, onNavigate }: SystemAssistantProps) {
  const [open, setOpen] = useState(false);
  const [expanded, setExpanded] = useState(false);
  const [messages, setMessages] = useState<Message[]>([]);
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

  function addMessage(text: string, selectedGuide?: Guide) {
    const question = text.trim();
    if (!question) return;
    const normalized = question.toLocaleLowerCase();
    const guide = selectedGuide ?? help.find(item => question === t(item.question) || item.keywords.some(word => normalized.includes(word)));
    setMessages(previous => [...previous, { id: (previous.at(-1)?.id ?? 0) + 1, text: question, guide }]);
  }
  useEffect(() => {
    if (!request || request === lastRequest.current) return;
    lastRequest.current = request;
    setOpen(true);
    if (request.text) addMessage(request.text);
  }, [request]);

  useEffect(() => {
    if (open) input.current?.focus();
  }, [open]);
  useEffect(() => {
    if (open && log.current) log.current.scrollTop = log.current.scrollHeight;
  }, [messages, open]);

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
        <div><h2>{t('NexusDesk 系统助手')} <Tag color="blue">{t('演示数据')}</Tag></h2><p>{t('系统使用、功能配置和常见问题')}</p></div>
        <Button type="text" icon={expanded ? <FullscreenExitOutlined /> : <FullscreenOutlined />} aria-label={t(expanded ? '退出全屏' : '展开助手')}
          aria-pressed={expanded} onClick={() => setExpanded(!expanded)} />
        <Button type="text" icon={<CloseOutlined />} aria-label={t('关闭')} onClick={close} />
      </header>
      <div className="system-assistant-thread" ref={log}>
        <div role="log" aria-live="polite" aria-label={t('助手对话')}>
          {!messages.length && <p className="system-assistant-greeting">{t('你好，我可以介绍系统功能。试试下面的快捷问题。')}</p>}
          {messages.map(({ id, text, guide }) => <div key={id} className="system-assistant-turn">
            <div className="system-assistant-message is-user"><span>{text}</span><UserOutlined aria-hidden /></div>
            <div className="system-assistant-message is-assistant"><img className="system-assistant-avatar" src="/assets/assistant/nexus-mark.png" alt="" /><div>
              {guide ? <>
                <strong>{t(guide.question)}</strong>
                <ol>{guide.steps.map(step => <li key={step}>{t(step)}</li>)}</ol>
                <Button type="link" icon={<ArrowRightOutlined />} onClick={() => onNavigate(guide.path)}>{t(guide.link)}</Button>
              </> : <p>{t('演示助手暂未覆盖这个问题。你可以选择下方的快捷问题。')}</p>}
            </div></div>
          </div>)}
        </div>
        <div className="system-assistant-suggestions">
          <strong>{t('你可能还想了解')}</strong>
          {suggestions.map(guide => <Button key={guide.id} onClick={() => addMessage(t(guide.question), guide)} icon={<ArrowRightOutlined />} iconPlacement="end">{t(guide.question)}</Button>)}
        </div>
      </div>
      <form className="system-assistant-composer" onSubmit={event => { event.preventDefault(); addMessage(draft); setDraft(''); }}>
        <Input.TextArea ref={input} value={draft} maxLength={2000} autoSize={{ minRows: 2, maxRows: 4 }} variant="borderless"
          aria-label={t('请输入你的问题')} placeholder={t('请输入你的问题')} onChange={event => setDraft(event.target.value)}
          onKeyDown={event => {
            if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing) {
              event.preventDefault(); addMessage(draft); setDraft('');
            }
          }} />
        <div>
          <Button type="text" icon={<PlusOutlined />} aria-label={t('新会话')} onClick={() => { setMessages([]); setDraft(''); input.current?.focus(); }}>{t('新会话')}</Button>
          <Button type="primary" htmlType="submit" disabled={!draft.trim()} icon={<SendOutlined />} aria-label={t('发送')} />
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
