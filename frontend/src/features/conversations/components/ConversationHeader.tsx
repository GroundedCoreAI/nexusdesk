import { MenuVisibility } from '../../../app/menuAccess';
import { useContext, useState } from 'react';
import { Button, Space, Tooltip, Modal, Radio, Rate, Input, Alert } from 'antd';
import { CopyOutlined, CustomerServiceOutlined, IdcardOutlined, ReloadOutlined, ToolOutlined, UnlockOutlined, LockOutlined } from '@ant-design/icons';
import { t, dateTime } from '../../../i18n';
import { post, type Handoff } from '../../../shared/api/client';
import { Badge, useAccess, useResource, useAction } from '../../../shared/components/ui';
import { CustomerMemoryDrawer } from '../../memory/CustomerMemoryDrawer';
import type { Agent, ConversationDetail, Run } from '../../../shared/api/client';

interface Props {
  detail: ConversationDetail | null;
  agent: Agent | null;
  active: Run | null;
  operator: boolean;
  canHandoff?: boolean;
  actionBusy: boolean;
  onRefresh: () => void;
  onTrace: (runId: string) => void;
  onTransition: () => void;
  onHandoff: () => void;
}

export function ConversationHeader({
  detail,
  agent,
  active,
  operator,
  canHandoff = operator,
  actionBusy,
  onRefresh,
  onTrace,
  onTransition,
  onHandoff,
}: Props) {
  const visible = useContext(MenuVisibility);
  const admin = useAccess().permissions.includes('handoff.override');
  const action = useAction();
  const queue = visible('handoff') && (detail?.mode === 'waiting' || detail?.mode === 'human');
  const rows = useResource<Handoff[]>(queue ? `/handoffs?cid=${detail?.id}` : null, 5000);
  const me = useResource<{actor: string}>(queue ? '/me' : null);
  const handoff = rows.data?.find(row => row.conversation_id === detail?.id &&
    row.status === (detail?.mode === 'waiting' ? 'waiting' : 'active'));
  function handleHandoff() {
    if (!handoff) return;
    void action.run(async () => {
      await post(`/handoffs/${handoff.id}/transition`, {
        operation: handoff.status === 'waiting' ? 'claim' : 'resume',
        revision: handoff.revision,
      });
      rows.refresh();
      onRefresh();
    }, t('会话状态已更新'));
  }
  const [showOutcome, setShowOutcome] = useState(false);
  const [resolved, setResolved] = useState<boolean>();
  const [reason, setReason] = useState('');
  const [rating, setRating] = useState(0);
  const [copied, setCopied] = useState(false);
  const [memoryOpen, setMemoryOpen] = useState(false);
  if (!detail) {
    return (
      <div className="c-chat-header">
        <div className="c-chat-meta">{t('选择会话开始服务')}</div>
      </div>
    );
  }

  const agentName = detail.deleted_agent ? detail.deleted_agent.name : (agent?.name || t('默认 Runtime'));
  const disabled = actionBusy || !operator;
  const current = detail;

  async function copyId() {
    try {
      await navigator.clipboard.writeText(current.external_id);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1200);
    } catch {
      // Clipboard is optional; keep the selector quiet.
    }
  }

  return (
    <div className="c-chat-header">
      <div className="c-chat-title-row">
        <h3 title={detail.external_id}>{detail.external_id}</h3>
        <Badge value={detail.mode} />
        <div className="c-chat-actions">
          {detail.mode === 'closed' && (detail.outcome ?
            <Tooltip title={detail.outcome.reason}><span>
              {detail.outcome.resolved ? t('已解决') : t('未解决')} {detail.outcome.rating && '★ ' + detail.outcome.rating}
            </span></Tooltip> : operator && <Button onClick={() => setShowOutcome(true)}>{t('登记服务结果')}</Button>)}
          <Modal open={showOutcome && detail.mode === 'closed' && !detail.outcome}
            title={t('登记服务结果')} onCancel={() => setShowOutcome(false)}
            confirmLoading={action.busy} okButtonProps={{disabled: resolved == null || (!resolved && !reason.trim())}}
            onOk={() => void action.run(async () => {
              await post(`/conversations/${detail.id}/outcome`, {resolved, reason, rating:rating || null});
              setShowOutcome(false);
              onRefresh();
            }, t('已保存'))}>
            <Space orientation="vertical">
              {action.error && <Alert type="error" title={action.error}/>}
              <Radio.Group value={resolved} onChange={e => setResolved(e.target.value)}
                options={[{value:true,label:t('已解决')},{value:false,label:t('未解决')}]}/>
              <Input.TextArea value={reason} onChange={e => setReason(e.target.value)} maxLength={500} placeholder={t('未解决时请填写原因')}/>
              <div>{t('客户反馈评分（选填，仅登记客户实际评价）')}</div>
              <Rate value={rating} onChange={setRating}/>
            </Space>
          </Modal>
          {visible('memory') && detail.customer_id && (
            <Tooltip title={t('客户画像与偏好')}>
              <Button icon={<IdcardOutlined aria-hidden />} onClick={() => setMemoryOpen(true)}>
                {t('客户画像')}
              </Button>
            </Tooltip>
          )}
          {visible('observability') && detail.runs[0]?.id && (
            <Tooltip title={t('查看运行轨迹')}>
              <Button icon={<ToolOutlined aria-hidden />} disabled={actionBusy} onClick={() => onTrace(detail.runs[0].id)} />
            </Tooltip>
          )}
          <Tooltip title={t('刷新')}>
            <Button icon={<ReloadOutlined aria-hidden />} disabled={actionBusy} onClick={onRefresh} />
          </Tooltip>
          {visible('tickets') && <Button size="small" href={`#/tickets?cid=${detail.id}`}>{t('关联工单')}</Button>}
          {visible('handoff') && <Button size="small" href="#/handoff">{t('人工协同')}</Button>}
          {canHandoff && handoff && (handoff.status === 'waiting' || admin ||
            (me.data?.actor && me.data.actor === handoff.assignee)) &&
            <Button size="small" disabled={actionBusy || action.busy} onClick={handleHandoff}>
              {handoff.status === 'waiting' ? t('接管') : t('结束并恢复 Agent')}
            </Button>}
          {canHandoff && detail.mode === 'bot' && (
            <Button size="small" icon={<CustomerServiceOutlined aria-hidden />} disabled={actionBusy || !!active} onClick={onHandoff}>
              {t('转人工')}
            </Button>
          )}
          {operator && !detail.deleted_agent && ['bot', 'closed'].includes(detail.mode) && (
            <Button size="small" icon={detail.mode === 'closed' ? <UnlockOutlined aria-hidden /> : <LockOutlined aria-hidden />} disabled={disabled || !!active} onClick={onTransition}>
              {detail.mode === 'closed' ? t('重新打开会话') : t('关闭自动会话')}
            </Button>
          )}
        </div>
      </div>
      <div className="c-chat-meta">
        <span><strong>{agentName}</strong></span>
        <span>{t('会话来源')}: {detail.source || t('业务会话')}</span>
        {detail.channel && <span>{t('渠道')} {detail.channel}</span>}
        {detail.assigned_to && <span>{t('处理人')} {detail.assigned_to}</span>}
        {detail.application_id && <span title={detail.application_id}>{t('服务应用')} {detail.application_id.slice(0, 8)} · v{detail.application_version}</span>}
        <span>{t('最近更新')}: {dateTime(detail.updated_at)}</span>
        <button type="button" className="text-button c-copy-id" onClick={() => void copyId()}>
          <code>{copied ? t('已复制') : current.external_id}</code>
          <CopyOutlined aria-hidden />
        </button>
        {active && <Badge value={active.status} />}
      </div>
      {detail.deleted_agent && (
        <p className="hint">「{detail.deleted_agent.name}」{t('已永久删除。历史对话与运行记录保留，此会话为只读。')}</p>
      )}
      {visible('memory') && detail.customer_id && (
        <CustomerMemoryDrawer customerId={detail.customer_id} open={memoryOpen} onClose={() => setMemoryOpen(false)} runs={detail.runs} />
      )}
    </div>
  );
}
