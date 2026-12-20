import { useState } from 'react';
import {
  Alert,
  App,
  Button,
  Drawer,
  Form,
  Input,
  Modal,
  Space,
  Switch,
  Table,
  Tag,
  Typography,
} from 'antd';
import {
  SafetyCertificateOutlined,
  TeamOutlined,
} from '@ant-design/icons';
import { t } from '../../i18n';
import { patch, post } from '../../shared/api/client';
import { Alert as InlineAlert, time, useResource } from '../../shared/components/ui';
import './access-control.css';

interface MemberIdentity {
  id: string;
  source: string;
  subject: string;
}

export interface Member {
  id: string;
  name: string;
  enabled: boolean;
  revision: number;
  username: string | null;
  identities: MemberIdentity[];
  has_local_credential: boolean;
  is_emergency: boolean;
  last_login_at: string | null;
  last_active_at: string | null;
  disabled_reason: string | null;
  created_at: string;
}

export interface MemberPage {
  items: Member[];
  total: number;
  page: number;
  page_size: number;
  counts: { total: number; enabled: number; disabled: number; pending: number };
}

interface Session {
  id: string;
  auth_source: string;
  created_at: string;
  last_seen_at: string;
  expires_at: string;
  ip: string | null;
  user_agent: string | null;
  current: boolean;
}

const errorOf = (error: unknown) => (error instanceof Error ? error.message : String(error));

export function AuthSourceTags({ member }: { member: Member }) {
  const sources = member.identities.map(identity => identity.source);
  if (member.has_local_credential) sources.push('local');
  if (!sources.length) return <Tag>{t('未认证')}</Tag>;
  return (
    <Space size={4} wrap>
      {sources.map(source => (
        <Tag key={source} color={source === 'local' ? 'default' : 'cyan'}>
          {source === 'local' ? t('本地账号') : t('企业 SSO')}
        </Tag>
      ))}
    </Space>
  );
}

function SessionTable({
  sessions,
  onRevoke,
}: {
  sessions: Session[];
  onRevoke?: (session: Session) => void;
}) {
  return (
    <Table<Session>
      rowKey="id"
      size="small"
      dataSource={sessions}
      pagination={false}
      scroll={{ x: 760 }}
      locale={{ emptyText: t('暂无活动会话') }}
      columns={[
        {
          title: t('登录方式'),
          dataIndex: 'auth_source',
          render: value => (
            <Tag color={value === 'local' ? 'default' : 'cyan'}>
              {value === 'local' ? t('账号登录') : t('企业 SSO')}
            </Tag>
          ),
        },
        {
          title: t('访问 IP'),
          dataIndex: 'ip',
          render: value => <span className="mono">{value || '—'}</span>,
        },
        {
          title: t('最近活动'),
          dataIndex: 'last_seen_at',
          render: value => time(value),
        },
        {
          title: t('过期时间'),
          dataIndex: 'expires_at',
          render: value => time(value),
        },
        {
          title: t('状态'),
          render: (_, row) =>
            row.current ? <Tag color="green">{t('当前会话')}</Tag> : null,
        },
        ...(onRevoke
          ? [
              {
                title: t('操作'),
                render: (_: unknown, row: Session) => (
                  <Button type="link" danger onClick={() => onRevoke(row)}>
                    {t('撤销')}
                  </Button>
                ),
              },
            ]
          : []),
      ]}
    />
  );
}

export function useMemberAccounts(refresh: () => void, userId?: string) {
  const { message, modal } = App.useApp();
  const [inviteOpen, setInviteOpen] = useState(false);
  const [editOpen, setEditOpen] = useState(false);
  const [editing, setEditing] = useState<Member | null>(null);
  const [selected, setSelected] = useState<Member | null>(null);
  const [credential, setCredential] = useState<{ name: string; password: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [inviteForm] = Form.useForm();
  const [editForm] = Form.useForm();

  const sessions = useResource<{ items: Session[] }>(
    selected ? `/members/${selected.id}/sessions` : null,
  );
  const toggle = async (member: Member) => {
    setError('');
    try {
      await post(`/members/${member.id}/enabled`, {
        enabled: !member.enabled,
        revision: member.revision,
      });
      message.success(member.enabled ? t('成员已停用') : t('成员已启用'));
      refresh();
    } catch (value) {
      setError(errorOf(value));
    }
  };

  const resetPassword = (member: Member) => {
    modal.confirm({
      title: t('重置成员密码？'),
      content: t('现有会话会立即失效，新密码只显示一次。'),
      okText: t('重置密码'),
      cancelText: t('取消'),
      onOk: async () => {
        try {
          const result = await post<{ temporary_password: string }>(
            `/members/${member.id}/password/reset`,
          );
          setCredential({ name: member.name, password: result.temporary_password });
          refresh();
        } catch (value) {
          setError(errorOf(value));
        }
      },
    });
  };

  const revoke = async (session: Session) => {
    if (!selected) return;
    try {
      await post(`/members/${selected.id}/sessions/revoke`, { session_id: session.id });
      message.success(t('会话已撤销'));
      sessions.refresh();
    } catch (value) {
      setError(errorOf(value));
    }
  };

  function edit(member: Member) {
    setError('');
    setEditing(member);
    editForm.setFieldsValue({ name: member.name, enabled: member.enabled });
    setEditOpen(true);
  }

  function actions(member: Member) {
    const protectedAccount = member.is_emergency || member.id === userId;
    return [
      { key: 'edit', label: t('编辑'), disabled: member.is_emergency, onClick: () => edit(member) },
      { key: 'sessions', label: t('会话'), onClick: () => setSelected(member) },
      { key: 'reset', label: t('重置密码'), disabled: protectedAccount || !member.has_local_credential,
        onClick: () => resetPassword(member) },
      { key: 'toggle', label: t(member.enabled ? '停用' : '启用'), danger: member.enabled,
        disabled: protectedAccount, onClick: () => modal.confirm({
          title: t(member.enabled ? '停用' : '启用'), content: member.name,
          onOk: () => toggle(member),
        }) },
    ];
  }
  const dialogs = (
    <>
      {!inviteOpen && !editOpen && <InlineAlert error={error} />}
      {credential && (
        <Alert
          className="access-credential"
          type="info"
          showIcon
          closable
          onClose={() => setCredential(null)}
          title={t('临时密码已生成')}
          description={
            <Space direction="vertical" size={4}>
              <span>{t('请让 {{v0}} 登录后立即修改密码。该密码不会再次显示。', { v0: credential.name })}</span>
              <Typography.Text copyable code>{credential.password}</Typography.Text>
            </Space>
          }
        />
      )}
      <Modal
        open={inviteOpen}
        title={t('新增成员')}
        destroyOnHidden
        confirmLoading={busy}
        onCancel={() => setInviteOpen(false)}
        onOk={() => inviteForm.submit()}
      >
        <InlineAlert error={error} />
        <Form
          form={inviteForm}
          layout="vertical"
          onFinish={async values => {
            setBusy(true);
            setError('');
            try {
              const result = await post<{ temporary_password: string; member: Member }>(
                '/members/invite',
                { ...values, role: null },
              );
              setCredential({ name: result.member.name, password: result.temporary_password });
              inviteForm.resetFields();
              setInviteOpen(false);
              refresh();
            } catch (value) {
              setError(errorOf(value));
            } finally {
              setBusy(false);
            }
          }}
        >
          <Alert
            type="info"
            showIcon
            title={t('创建本地成员账号')}
            description={t('memberConsole.invitePending')}
            style={{ marginBottom: 18 }}
          />
          <Form.Item name="name" label={t('姓名')} rules={[{ required: true }]}>
            <Input maxLength={100} />
          </Form.Item>
          <Form.Item
            name="username"
            label={t('登录账号')}
            rules={[{ required: true, min: 3, max: 64 }]}
            extra={t('仅支持小写字母、数字、点、下划线和短横线。')}
          >
            <Input autoComplete="off" maxLength={64} />
          </Form.Item>
        </Form>
      </Modal>

      <Modal
        open={editOpen}
        title={t('编辑成员')}
        destroyOnHidden
        confirmLoading={busy}
        onCancel={() => setEditOpen(false)}
        onOk={() => editForm.submit()}
      >
        <InlineAlert error={error} />
        <Form
          form={editForm}
          layout="vertical"
          onFinish={async values => {
            if (!editing) return;
            setBusy(true);
            setError('');
            try {
              await patch(`/members/${editing.id}`, {
                name: values.name,
                enabled: values.enabled,
                revision: editing.revision,
              });
              message.success(t('成员已更新'));
              setEditOpen(false);
              refresh();
            } catch (value) {
              setError(errorOf(value));
            } finally {
              setBusy(false);
            }
          }}
        >
          <Form.Item name="name" label={t('姓名')} rules={[{ required: true }]}>
            <Input maxLength={100} />
          </Form.Item>
          <Form.Item name="enabled" label={t('启用')} valuePropName="checked">
            <Switch disabled={editing?.id === userId} />
          </Form.Item>
          <Alert
            type="warning"
            showIcon
            title={t('memberConsole.disableWarning')}
          />
        </Form>
      </Modal>

      <Drawer
        title={selected ? t('{{v0}} 的活动会话', { v0: selected.name }) : t('活动会话')}
        width={860}
        open={!!selected}
        onClose={() => setSelected(null)}
        destroyOnHidden
      >
        <InlineAlert error={sessions.error} />
        <div className="access-drawer-actions">
          <Button
            danger
            onClick={async () => {
              if (!selected) return;
              try {
                await post(`/members/${selected.id}/sessions/revoke`, { all: true });
                message.success(t('全部会话已撤销'));
                sessions.refresh();
              } catch (value) {
                setError(errorOf(value));
              }
            }}
          >
            {t('撤销全部会话')}
          </Button>
        </div>
        <SessionTable sessions={sessions.data?.items || []} onRevoke={session => void revoke(session)} />
      </Drawer>
    </>
  );
  return { dialogs, actions, edit, invite: () => { setError(''); setInviteOpen(true); } };
}

export function SecurityPage() {
  const { message } = App.useApp();
  const sessions = useResource<{ items: Session[] }>('/sessions');
  const [error, setError] = useState('');

  const revoke = async (session: Session) => {
    try {
      await post('/sessions/revoke', { session_id: session.id });
      message.success(t('会话已撤销'));
      sessions.refresh();
    } catch (value) {
      setError(errorOf(value));
    }
  };

  return (
    <div className="access-control-page">
      <InlineAlert error={error || sessions.error} />
      <section className="access-security-card">
        <div className="access-security-heading">
          <div>
            <h3><SafetyCertificateOutlined /> {t('我的活动会话')}</h3>
            <p>{t('查看当前账号的登录设备，并在发现异常时立即撤销。')}</p>
          </div>
          <Button
            danger
            onClick={async () => {
              try {
                await post('/sessions/revoke', { all: true });
                message.success(t('全部会话已撤销'));
                sessions.refresh();
              } catch (value) {
                setError(errorOf(value));
              }
            }}
          >
            {t('撤销全部会话')}
          </Button>
        </div>
        <SessionTable sessions={sessions.data?.items || []} onRevoke={session => void revoke(session)} />
      </section>
    </div>
  );
}

export function AccessControlSummary() {
  return (
    <div className="access-control-summary">
      <TeamOutlined />
      <span>{t('成员与权限')}</span>
    </div>
  );
}
