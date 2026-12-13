import { refreshMenuAccess } from '../../app/menuAccess';
import { BusinessRoleManagement } from '../authorization-governance/WorkspaceAuthorization';
import { SearchField } from '../../shared/components/SearchField';
import { useEffect, useMemo, useState } from 'react';
import {
  Alert,
  App,
  Button,
  Drawer,
  Form,
  Input,
  Modal,
  Popconfirm,
  Select,
  Space,
  Switch,
  Table,
  Tag,
  Tabs,
  Typography,
} from 'antd';
import type { TableColumnsType } from 'antd';
import {
  CheckOutlined,
  CloseOutlined,
  PlusOutlined,
  ReloadOutlined,
  SafetyCertificateOutlined,
  TeamOutlined,
} from '@ant-design/icons';
import { t } from '../../i18n';
import { patch, post } from '../../shared/api/client';
import { workspaceAuthorization, type BusinessRole, type MemberBusinessRole } from '../../shared/api/workspaceAuthorization';
import { Alert as InlineAlert, time, useAccess, useResource } from '../../shared/components/ui';
import './access-control.css';

interface MemberIdentity {
  id: string;
  source: string;
  subject: string;
}

interface Member {
  id: string;
  name: string;
  role: string | null;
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

interface MemberPage {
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

interface Role {
  name: string;
  permissions: string[];
}

interface Permission {
  code: string;
  description: string;
}

const ROLE_OPTIONS = [
  ['admin', '管理员'],
  ['operator', '客服操作员'],
  ['viewer', '只读查看'],
] as const;

const roleLabel = (role: string | null) =>
  role ? t(ROLE_OPTIONS.find(item => item[0] === role)?.[1] || role) : t('未授权');

const roleColor = (role: string | null) =>
  role === 'admin' ? 'purple' : role === 'operator' ? 'blue' : 'default';

const errorOf = (error: unknown) => (error instanceof Error ? error.message : String(error));

function AuthSourceTags({ member }: { member: Member }) {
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

export interface MembersPageProps {
  workspace: string;
  memberId?: string;
  onMemberChange: (id?: string) => void;
  onRoleOpen: (id: string) => void;
  onResourceOpen: (id: string) => void;
}

export function MembersPage({ workspace, memberId, onMemberChange, onRoleOpen, onResourceOpen }: MembersPageProps) {
  const { admin } = useAccess();
  const { message, modal } = App.useApp();
  const [query, setQuery] = useState('');
  const [role, setRole] = useState<string>();
  const [status, setStatus] = useState<string>('all');
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(10);
  const [inviteOpen, setInviteOpen] = useState(false);
  const [editOpen, setEditOpen] = useState(false);
  const [editing, setEditing] = useState<Member | null>(null);
  const [selected, setSelected] = useState<Member | null>(null);
  const [credential, setCredential] = useState<{ name: string; password: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [inviteForm] = Form.useForm();
  const [editForm] = Form.useForm();

  const params = [
    `page=${page}`,
    `page_size=${pageSize}`,
    `q=${encodeURIComponent(query)}`,
    role ? `role=${role}` : '',
    `status=${status}`,
  ].filter(Boolean).join('&');
  const members = useResource<MemberPage>(admin ? `/members?${params}` : null);
  const sessions = useResource<{ items: Session[] }>(
    admin && selected ? `/members/${selected.id}/sessions` : null,
  );

  const client = useMemo(() => workspaceAuthorization(workspace), [workspace]);
  const memberDetails = useResource<Member>(admin && memberId ? '/members/' + encodeURIComponent(memberId) : null);
  const managedMember = memberDetails.data?.id === memberId ? memberDetails.data : null;
  const [membership, setMembership] = useState<MemberBusinessRole[]>([]);
  const [workspaceRoles, setWorkspaceRoles] = useState<BusinessRole[]>([]);
  const [roleChoice, setRoleChoice] = useState<string>();
  const [membershipError, setMembershipError] = useState('');
  const [membershipBusy, setMembershipBusy] = useState(false);
  const [membershipRevision, setMembershipRevision] = useState(0);
  const visibleIds = [...new Set([...(members.data?.items ?? []).map(item => item.id), ...(memberId ? [memberId] : [])])].join(',');
  const managedRoles = membership.filter(item => item.member_id === memberId);

  useEffect(() => {
    const controller = new AbortController();
    setMembership([]);
    setMembershipError('');
    if (admin && visibleIds) {
      void client.memberRoles(visibleIds.split(','), controller.signal)
        .then(result => { if (!controller.signal.aborted) setMembership(result.items); })
        .catch(error => { if (!controller.signal.aborted) setMembershipError(errorOf(error)); });
    }
    return () => controller.abort();
  }, [admin, client, membershipRevision, visibleIds]);

  useEffect(() => {
    if (!admin || !memberId) return;
    let active = true;
    setRoleChoice(undefined);
    void client.roles().then(result => { if (active) setWorkspaceRoles(result.items); })
      .catch(error => { if (active) setMembershipError(errorOf(error)); });
    return () => { active = false; };
  }, [admin, client, memberId]);

  async function setBusinessRole(roleId: string, assigned: boolean) {
    if (!managedMember) return;
    setMembershipBusy(true);
    setMembershipError('');
    try {
      await client.setMember(roleId, managedMember.id, assigned);
      refreshMenuAccess();
      setRoleChoice(undefined);
      setMembershipRevision(revision => revision + 1);
    } catch (error) {
      setMembershipError(errorOf(error));
    } finally {
      setMembershipBusy(false);
    }
  }

  if (!admin) return <Alert type="warning" showIcon title={t('仅管理员可管理成员')} />;

  const refresh = () => { members.refresh(); if (memberId) memberDetails.refresh(); };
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

  const columns: TableColumnsType<Member> = [
    {
      title: t('成员'),
      render: (_, member) => (
        <div className="access-member-cell">
          <strong>{member.name}</strong>
          <small>{member.username || member.id}</small>
        </div>
      ),
    },
    {
      title: t('workspaceAuthorization.platformRole'),
      dataIndex: 'role',
      render: value => <Tag color={roleColor(value)}>{roleLabel(value)}</Tag>,
    },
    {
      title: t('workspaceAuthorization.workspaceBusinessRoles'),
      render: (_, member) => {
        const roles = membership.filter(item => item.member_id === member.id);
        return roles.length ? <Space size={4} wrap>{roles.map(item =>
          <Button type="link" size="small" key={item.id} onClick={() => onRoleOpen(item.id)}>{item.name}</Button>)}</Space> : '—';
      },
    },
    {
      title: t('认证来源'),
      render: (_, member) => <AuthSourceTags member={member} />,
    },
    {
      title: t('状态'),
      render: (_, member) => (
        <Space size={4} wrap>
          <Tag color={member.enabled ? 'success' : 'default'}>
            {member.enabled ? t('已启用') : t('已停用')}
          </Tag>
          {member.is_emergency && <Tag color="red">{t('应急管理员')}</Tag>}
          {!member.role && <Tag color="orange">{t('待分配')}</Tag>}
        </Space>
      ),
    },
    {
      title: t('最近登录'),
      dataIndex: 'last_login_at',
      render: value => (value ? time(value) : '—'),
    },
    {
      title: t('操作'),
      render: (_, member) => <Space size={2} wrap><Button type="link" size="small" onClick={() => onMemberChange(member.id)}>
        {t('workspaceAuthorization.manageMember')}
      </Button>
      {member.enabled && member.role && <Button type="link" size="small" onClick={() => onResourceOpen(member.id)}>
        {t('workspaceAuthorization.configureRolePermissions')}
      </Button>}</Space>,
    },
  ];

  return (
    <div className="access-control-page">
      <InlineAlert error={error || members.error} />
      {!memberId && <InlineAlert error={membershipError} />}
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
      <div className="access-toolbar workspace-controls ui-filterbar">
        <SearchField
          className="access-search"
          allowClear
          placeholder={t('搜索姓名、用户名、身份或 ID')}
          onSearch={value => {
            setQuery(value);
            setPage(1);
          }}
        />
        <Select
          allowClear
          className="access-filter"
          placeholder={t('全部角色')}
          value={role}
          onChange={value => {
            setRole(value);
            setPage(1);
          }}
          options={ROLE_OPTIONS.map(([value, label]) => ({ value, label: t(label) }))}
        />
        <Select
          className="access-filter"
          value={status}
          onChange={value => {
            setStatus(value);
            setPage(1);
          }}
          options={[
            { value: 'all', label: t('全部状态') },
            { value: 'enabled', label: t('已启用') },
            { value: 'disabled', label: t('已停用') },
            { value: 'pending', label: t('待分配') },
          ]}
        />
        <Button icon={<ReloadOutlined />} onClick={() => refresh()}>
          {t('刷新')}
        </Button>
        <Button type="primary" icon={<PlusOutlined />} onClick={() => setInviteOpen(true)}>
          {t('新增成员')}
        </Button>
      </div>
      <div className="access-counts">
        <span>{t('共 {{v0}} 名成员', { v0: members.data?.counts.total ?? '—' })}</span>
        <span className="ok">{t('启用 {{v0}}', { v0: members.data?.counts.enabled ?? '—' })}</span>
        <span className="danger">{t('停用 {{v0}}', { v0: members.data?.counts.disabled ?? '—' })}</span>
        <span className="warn">{t('待分配 {{v0}}', { v0: members.data?.counts.pending ?? '—' })}</span>
      </div>
      <Table<Member>
        rowKey="id"
        loading={members.loading}
        columns={columns}
        dataSource={members.data?.items || []}
        scroll={{ x: 1100 }}
        locale={{ emptyText: t('暂无成员') }}
        pagination={{
          current: page,
          pageSize,
          total: members.data?.total || 0,
          showSizeChanger: true,
          pageSizeOptions: [10, 20, 50],
          showTotal: total => t('共 {{v0}} 条', { v0: total }),
          onChange: (next, size) => {
            setPage(size === pageSize ? next : 1);
            setPageSize(size);
          },
        }}
      />

      <Drawer title={managedMember?.name ?? t('workspaceAuthorization.manageMember')}
        open={!!memberId} onClose={() => onMemberChange()} destroyOnHidden size="large">
        <InlineAlert error={memberDetails.error || membershipError || error} />
        {managedMember && <Space orientation="vertical" size="large" style={{ width: '100%' }}>
          <Space wrap>
            <Tag color={roleColor(managedMember.role)}>{roleLabel(managedMember.role)}</Tag>
            <AuthSourceTags member={managedMember} />
            <Tag color={managedMember.enabled ? 'success' : 'default'}>
              {t(managedMember.enabled ? '已启用' : '已停用')}
            </Tag>
          </Space>
          <Space wrap>
            <Button onClick={() => {
              setEditing(managedMember);
              editForm.setFieldsValue({ name: managedMember.name, role: managedMember.role, enabled: managedMember.enabled });
              setEditOpen(true);
            }}>{t('编辑')}</Button>
            <Button onClick={() => setSelected(managedMember)}>{t('会话')}</Button>
            <Button onClick={() => resetPassword(managedMember)}>{t('重置密码')}</Button>
            <Button danger={managedMember.enabled} disabled={managedMember.is_emergency && managedMember.enabled}
              onClick={() => void toggle(managedMember)}>
              {t(managedMember.enabled ? '停用' : '启用')}
            </Button>
          </Space>
          <Typography.Title level={5}>{t('workspaceAuthorization.workspaceBusinessRoles')}</Typography.Title>
          <Typography.Text type="secondary">{t('workspaceAuthorization.workspaceName')} {workspace}</Typography.Text>
          <Table size="small" pagination={false} rowKey="id" dataSource={managedRoles} columns={[
            { title: t('workspaceAuthorization.businessRole'), render: (_, item) =>
              <Button type="link" onClick={() => onRoleOpen(item.id)}>{item.name}</Button> },
            { title: t('操作'), render: (_, item) =>
              <Popconfirm title={t('workspaceAuthorization.removeConfirm')} onConfirm={() => setBusinessRole(item.id, false)}>
                <Button type="link" danger loading={membershipBusy}>{t('workspaceAuthorization.remove')}</Button>
              </Popconfirm> },
          ]} />
          <Space wrap>
            <Select aria-label={t('workspaceAuthorization.businessRole')} placeholder={t('workspaceAuthorization.roleFilter')}
              style={{ minWidth: 210 }} showSearch optionFilterProp="label" value={roleChoice} onChange={setRoleChoice}
              disabled={!managedMember.enabled || !managedMember.role}
              options={workspaceRoles.filter(item => !item.retired_at && !managedRoles.some(role => role.id === item.id))
                .map(item => ({ value: item.id, label: item.name }))} />
            <Button type="primary" disabled={!roleChoice || !managedMember.enabled || !managedMember.role}
              loading={membershipBusy} onClick={() => { if (roleChoice) void setBusinessRole(roleChoice, true); }}>
              {t('workspaceAuthorization.assignBusinessRole')}
            </Button>
          </Space>
        </Space>}
      </Drawer>

      <Modal
        open={inviteOpen}
        title={t('新增成员')}
        destroyOnHidden
        confirmLoading={busy}
        onCancel={() => setInviteOpen(false)}
        onOk={() => inviteForm.submit()}
      >
        <Form
          form={inviteForm}
          layout="vertical"
          initialValues={{ role: 'operator' }}
          onFinish={async values => {
            setBusy(true);
            setError('');
            try {
              const result = await post<{ temporary_password: string; member: Member }>(
                '/members/invite',
                values,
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
            description={t('适合未接入企业 SSO 的团队。首次登录后必须修改临时密码。')}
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
          <Form.Item name="role" label={t('角色')} rules={[{ required: true }]}>
            <Select options={ROLE_OPTIONS.map(([value, label]) => ({ value, label: t(label) }))} />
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
                role: values.role || null,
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
          <Form.Item name="role" label={t('角色')}>
            <Select
              allowClear
              placeholder={t('未授权')}
              options={ROLE_OPTIONS.map(([value, label]) => ({ value, label: t(label) }))}
            />
          </Form.Item>
          <Form.Item name="enabled" label={t('启用')} valuePropName="checked">
            <Switch />
          </Form.Item>
          <Alert
            type="warning"
            showIcon
            title={t('修改角色或停用会立即撤销该成员现有会话。')}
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
    </div>
  );
}

export interface RolesPageProps {
  onPlatformOpen: (id: string) => void;
  initialTab?: string;
  workspace: string;
  roleId?: string;
  onRoleChange: (id?: string) => void;
  onMemberOpen: (id: string) => void;
  onResourceOpen: (id: string) => void;
}

export function RolesPage({ initialTab, onPlatformOpen, ...props }: RolesPageProps) {
  const { admin } = useAccess();
  if (!admin) return <Alert type="warning" showIcon title={t('仅管理员可查看角色与权限')} />;
  return <div className="access-control-page">
    <Tabs defaultActiveKey={initialTab === 'platform' ? 'platform' : 'business'} items={[
      { key: 'business', label: t('workspaceAuthorization.roles'), children: <BusinessRoleManagement {...props} /> },
      { key: 'platform', label: t('workspaceAuthorization.platformRole'), children: <PlatformRoles onOpen={onPlatformOpen} /> },
    ]} />
  </div>;
}

function PlatformRoles({ onOpen }: { onOpen: (id: string) => void }) {
  const roles = useResource<{ items: Role[] }>('/roles');
  const permissions = useResource<{ items: Permission[] }>('/permissions');

  const byRole = (name: string) => roles.data?.items.find(item => item.name === name);
  const columns: TableColumnsType<Permission> = [
    {
      title: t('权限'),
      dataIndex: 'code',
      render: value => <Typography.Text code>{value}</Typography.Text>,
    },
    {
      title: t('管理员'),
      render: (_, row) => <PermissionMark value={!!byRole('admin')?.permissions.includes(row.code)} />,
    },
    {
      title: t('客服操作员'),
      render: (_, row) => <PermissionMark value={!!byRole('operator')?.permissions.includes(row.code)} />,
    },
    {
      title: t('只读查看'),
      render: (_, row) => <PermissionMark value={!!byRole('viewer')?.permissions.includes(row.code)} />,
    },
  ];

  return (
    <div className="access-control-page">
      <InlineAlert error={roles.error || permissions.error} />
      <Alert
        type="info"
        showIcon
        title={t('workspaceAuthorization.platformMatrix')}
        description={t('workspaceAuthorization.platformReadOnly')}
        style={{ marginBottom: 20 }}
      />
      <Space wrap style={{ marginBottom: 16 }}>
        {t('workspaceAuthorization.menu')}
        {['admin','operator','viewer'].map(id => <Button key={id} onClick={() => onOpen(id)}>
          {t('workspaceAuthorization.' + id)}
        </Button>)}
      </Space>
      <Table<Permission>
        rowKey="code"
        loading={roles.loading || permissions.loading}
        dataSource={permissions.data?.items || []}
        pagination={{
          pageSize: 10,
          showSizeChanger: false,
          showTotal: total => t('共 {{v0}} 条', { v0: total }),
        }}
        columns={columns}
      />
    </div>
  );
}

function PermissionMark({ value }: { value: boolean }) {
  return value ? (
    <span className="permission-yes"><CheckOutlined /> {t('允许')}</span>
  ) : (
    <span className="permission-no"><CloseOutlined /> {t('不允许')}</span>
  );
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
