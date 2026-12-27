import { authorizationSections } from '../features/authorization-governance/sections';
import { useLayoutEffect, useRef, useState, type ReactNode } from 'react';
import { Button, Dropdown, Tooltip } from 'antd';
import {
  AccountBookOutlined,
  ApiOutlined,
  AppstoreOutlined,
  AuditOutlined,
  BookOutlined,
  CheckOutlined,
  CheckSquareOutlined,
  CodeOutlined,
  CustomerServiceOutlined,
  DollarOutlined,
  DownOutlined,
  ExperimentOutlined,
  FileTextOutlined,
  FundOutlined,
  HistoryOutlined,
  HomeOutlined,
  IdcardOutlined,
  LineChartOutlined,
  LinkOutlined,
  LockOutlined,
  MenuFoldOutlined,
  MenuUnfoldOutlined,
  MessageOutlined,
  NodeIndexOutlined,
  RightOutlined,
  RobotOutlined,
  SafetyOutlined,
  SettingOutlined,
  TeamOutlined,
  ThunderboltOutlined,
  UnorderedListOutlined,
} from '@ant-design/icons';
import { t } from '../i18n';
import { BrandMark } from '../shared/components/BrandMark';

export interface SidebarExtensionGroup {
  title: string;
  ids: string[];
}

/** Top-level space: the enterprise workspace or one business application. */
export type SpaceId = 'enterprise' | 'customer-service' | 'finance' | 'sales' | 'development';

interface ConsoleSidebarProps {
  ready: boolean;
  storageKey: string;
  searchTarget?: { id: string };
  page: string;
  systemName?: string;
  showVersion: boolean;
  admin: boolean;
  visible?: (id: string) => boolean;
  collapsed: boolean;
  mobile: boolean;
  space: SpaceId;
  extensionGroups: SidebarExtensionGroup[];
  labelFor: (id: string) => string;
  onNavigate: (id: string) => void;
  onSpaceSelect: (id: SpaceId) => void;
  onCollapsedChange: (collapsed: boolean) => void;
}

interface NavLeaf {
  id: string;
  label: string;
  icon: ReactNode;
  planned?: boolean;
  children?: never;
}

interface NavBranch {
  id: string;
  label: string;
  icon: ReactNode;
  children: NavLeaf[];
}

type NavItem = NavLeaf | NavBranch;

interface NavSection {
  title?: string;
  items: NavItem[];
}

const businesses = () => [
  {
    id: 'customer-service',
    name: t('AI 客服'),
    description: t('会话、工单与客户服务'),
    icon: <CustomerServiceOutlined />,
    available: true,
  },
  {
    id: 'finance',
    name: t('AI 财务运营'),
    description: t('智能财务处理'),
    icon: <AccountBookOutlined />,
    available: false,
  },
  {
    id: 'sales',
    name: t('AI 销售'),
    description: t('挖掘更多商机'),
    icon: <LineChartOutlined />,
    available: false,
  },
  {
    id: 'development',
    name: t('AI 研发'),
    description: t('加速产品交付'),
    icon: <CodeOutlined />,
    available: false,
  },
];

function BusinessSwitcher({ collapsed, space, onSelect, visible }: {
  visible: (id: string) => boolean;
  collapsed: boolean;
  space: SpaceId;
  onSelect: (id: SpaceId) => void;
}) {
  const items = businesses();
  const canSwitch = ['overview', 'conversations', 'tickets', 'memory', 'business-analytics', 'service-apps', 'handoff'].some(visible);
  const isEnterprise = space === 'enterprise';
  const current = items.find(item => item.id === space) ?? items[0];
  return (
    <Dropdown
      trigger={['click']}
      placement={collapsed ? 'bottomLeft' : 'bottom'}
      overlayClassName="business-switcher-dropdown"
      dropdownRender={menu => (
        <div className="business-switcher-menu">
          <div className="business-switcher-menu-title">{t('切换空间')}</div>
          {menu}
        </div>
      )}
      menu={{
        items: [
          {
            key: 'enterprise',
            disabled: !visible('enterprise'),
            label: (
              <div className="business-option">
                <span className="business-option-icon is-enterprise"><AppstoreOutlined /></span>
                <span className="business-option-copy">
                  <strong>{t('企业总工作台')}</strong>
                  <small>{t('企业级总览与协同')}</small>
                </span>
                {isEnterprise && <CheckOutlined className="business-option-check" aria-hidden />}
              </div>
            ),
          },
          { type: 'divider' as const },
          ...items.map(business => ({
            key: business.id,
            disabled: business.available && !canSwitch,
            label: (
              <div className="business-option">
                <span className="business-option-icon">{business.icon}</span>
                <span className="business-option-copy">
                  <strong>{business.name}</strong>
                  <small>{business.description}</small>
                </span>
                {space === business.id
                  ? <CheckOutlined className="business-option-check" aria-hidden />
                  : !business.available && <span className="business-option-status">{t('待接入')}</span>}
              </div>
            ),
          })),
        ],
        onClick: ({ key }) => onSelect(key as SpaceId),
      }}
    >
      <Button
        type="text"
        className="business-switcher"
        aria-label={isEnterprise ? t('企业工作空间') : `${t('当前业务应用')}：${current.name}`}
      >
        {isEnterprise ? (
          <span className="business-switcher-body">
            <span className="business-switcher-icon is-enterprise"><AppstoreOutlined /></span>
            <span className="business-switcher-copy">
              <small className="business-switcher-eyebrow">{t('企业工作空间')}</small>
              <strong>{t('企业总工作台')}</strong>
            </span>
            <DownOutlined className="business-switcher-arrow" aria-hidden />
          </span>
        ) : (
          <span className="business-switcher-body">
            <span className="business-switcher-icon">{current.icon}</span>
            <span className="business-switcher-copy">
              <small className="business-switcher-eyebrow">{t('当前业务应用')}</small>
              <strong>{current.name}</strong>
            </span>
            <DownOutlined className="business-switcher-arrow" aria-hidden />
          </span>
        )}
      </Button>
    </Dropdown>
  );
}

export function getConsoleSections({ admin, space, extensionGroups, labelFor, visible }:
  Pick<ConsoleSidebarProps, 'admin' | 'visible' | 'space' | 'extensionGroups' | 'labelFor'>): NavSection[] {
  const extensionIds = extensionGroups.flatMap(group => group.ids);
  const leaf = (id: string, icon: ReactNode, label?: string): NavLeaf => ({
    id,
    icon,
    label: label ?? labelFor(id),
  });
  const planned = (id: string, icon: ReactNode, label: string): NavLeaf => ({
    id,
    icon,
    label,
    planned: true,
  });
  // Shared platform branches — identical in both the enterprise and the
  // business sidebar; only the leading entries differ.
  const platformSections: NavSection[] = [
    {
      title: t('平台工作空间'),
      items: [
        {
          id: 'ai-employees',
          label: t('AI 员工'),
          icon: <RobotOutlined />,
          children: [
            leaf('employees', <RobotOutlined />, t('员工管理')),
            leaf('employee-teams', <TeamOutlined />, t('团队管理')),
          ],
        },
        {
          id: 'tasks',
          label: t('任务中心'),
          icon: <AuditOutlined />,
          children: [leaf('team-tasks', <TeamOutlined/>, t('teamOps.title')), ...(extensionIds.length
            ? extensionIds.map(id => leaf(id, <AuditOutlined />))
            : [
              planned('task-list', <UnorderedListOutlined />, t('全部任务')),
              planned('task-runs', <HistoryOutlined />, t('执行记录')),
              planned('task-approvals', <CheckSquareOutlined />, t('审批与待办')),
            ])],
        },
        {
          id: 'resources',
          label: t('资源中心'),
          icon: <BookOutlined />,
          children: [
            leaf('skills', <ThunderboltOutlined />, t('Skill 能力库')),
            leaf('knowledge', <BookOutlined />),
            leaf('tools', <LinkOutlined />),
            leaf('models', <ApiOutlined />),
          ],
        },
        {
          id: 'operations',
          label: t('运营中心'),
          icon: <LineChartOutlined />,
          children: [
            leaf('evaluation', <ExperimentOutlined />, t('质量评估')),
            leaf('observability', <AuditOutlined />, t('运行监控与审计')),
            planned('cost-analytics', <DollarOutlined />, t('成本分析')),
          ],
        },
        // Open platform closes the platform-capability group, directly under
        // Operations: it is something operators reach while running the platform,
        // not an admin permission surface like the group that follows.
        leaf('open-platform', <ApiOutlined />),
      ],
    },
    {
      items: [
        admin ? {
          id: 'permissions',
          label: t('permission.group'),
          icon: <SafetyOutlined />,
          children: authorizationSections().map(item => leaf('authz-' + item.key, item.icon, item.label)),
        } : leaf('workspace-authorization', <LockOutlined />),
        {
          id: 'system',
          label: t('系统管理'),
          icon: <SettingOutlined />,
          children: [
            leaf('access', <SafetyOutlined />),
            ...(admin || visible?.('system-settings') || visible?.('extensions')
              ? [
                leaf('system-settings', <SettingOutlined />),
                leaf('extensions', <NodeIndexOutlined />, t('插件与扩展')),
              ]
              : []),
            leaf('security', <LockOutlined />),
          ],
        },
      ],
    },
  ];
  const enterpriseHome = leaf('enterprise', <HomeOutlined />, t('企业总工作台'));
  const enterpriseSpace = space !== 'customer-service';
  const sections: NavSection[] = enterpriseSpace ? [
    {
      items: [
        enterpriseHome,
        leaf('service-apps', <AppstoreOutlined />, t('应用中心')),
      ],
    },
    ...platformSections,
  ] : [
    {
      // The enterprise workspace entry sits above every business menu item
      // so a business view can always switch back.
      items: [
        enterpriseHome,
        leaf('overview', <HomeOutlined />, t('工作台')),
      ],
    },
    {
      title: t('业务工作'),
      items: [
        leaf('conversations', <MessageOutlined />),
        leaf('tickets', <FileTextOutlined />),
        leaf('memory', <IdcardOutlined />),
        leaf('business-analytics', <FundOutlined />, t('数据分析')),
        {
          id: 'service-policy',
          label: t('服务策略'),
          icon: <SafetyOutlined />,
          children: [
            leaf('service-apps', <AppstoreOutlined />),
            leaf('handoff', <CustomerServiceOutlined />),
          ],
        },
      ],
    },
    ...platformSections,
  ];
  if (!visible) return sections;
  const include = (leaf: NavLeaf) => leaf.planned || visible(leaf.id.startsWith('authz-') ? 'workspace-authorization' : leaf.id);
  return sections.map(section => ({
    ...section,
    items: section.items.flatMap<NavItem>(item => {
      if (!item.children) return include(item) ? [item] : [];
      const children = item.children.filter(include);
      return children.length ? [{ ...item, children }] : [];
    }),
  })).filter(section => section.items.length);
}

function readNavigation(key: string) {
  try {
    const saved = JSON.parse(sessionStorage.getItem(key) ?? 'null');
    if (Array.isArray(saved?.groups) && Number.isFinite(saved.top)) {
      return { groups: new Set<string>(saved.groups), top: Number(saved.top) };
    }
  } catch { /* Storage may be unavailable. */ }
  return { groups: new Set<string>(), top: 0 };
}

export function ConsoleSidebar({
  ready,
  storageKey,
  searchTarget,
  page,
  systemName,
  showVersion,
  admin,
  visible,
  collapsed,
  mobile,
  space,
  extensionGroups,
  labelFor,
  onNavigate,
  onSpaceSelect,
  onCollapsedChange,
}: ConsoleSidebarProps) {
  const nav = useRef<HTMLElement>(null);
  const [saved] = useState(() => readNavigation(storageKey));
  const [expanded, setExpanded] = useState(saved.groups);
  const scrollTop = useRef(saved.top);
  const sections = getConsoleSections({ admin, space, extensionGroups, labelFor, visible });
  const branches = sections.flatMap(section => section.items).filter(
    (item): item is NavBranch => Boolean(item.children),
  );
  const activeBranch = branches.find(branch => branch.children.some(child => child.id === page));

  const reveal = searchTarget?.id === page;
  useLayoutEffect(() => {
    if (!activeBranch) return;
    setExpanded(previous => previous.has(activeBranch.id)
      ? previous
      : new Set(previous).add(activeBranch.id));
  }, [activeBranch?.id, page, reveal]);

  function persist(top: number) {
    scrollTop.current = top;
    try {
      sessionStorage.setItem(storageKey, JSON.stringify({ top, groups: [...expanded] }));
    } catch { /* Keep in-memory navigation working without storage. */ }
  }

  const hasItems = ready && sections.length > 0;
  useLayoutEffect(() => {
    const container = nav.current;
    if (!container || collapsed || !hasItems) return;
    container.scrollTop = scrollTop.current;
    if (reveal) {
      container.querySelector('[aria-current="page"]')?.scrollIntoView({ block: 'nearest' });
    }
    persist(container.scrollTop);
  }, [expanded, collapsed, hasItems, reveal]);

  function toggleBranch(branch: NavBranch) {
    if (collapsed) onCollapsedChange(false);
    setExpanded(previous => {
      const next = new Set(previous);
      if (next.has(branch.id) && !collapsed) next.delete(branch.id);
      else next.add(branch.id);
      return next;
    });
  }

  function renderLeaf(item: NavLeaf, nested = false) {
    const selected = page === item.id;
    const button = (
      <Button
        block
        type="text"
        icon={item.icon}
        className={`${selected ? 'nav-selected' : ''} ${nested ? 'nav-child' : ''} ${item.planned ? 'nav-planned' : ''}`}
        aria-label={item.label}
        aria-current={selected ? 'page' : undefined}
        disabled={item.planned}
        onClick={() => {
          if (item.planned) return;
          onNavigate(item.id);
          if (mobile) onCollapsedChange(true);
        }}
      >
        <span className="nav-label">{item.label}</span>
        {item.planned && <span className="nav-status">{t('规划中')}</span>}
      </Button>
    );
    return (
      <div className={`console-nav-item nav-item-${item.id}`} key={item.id}>
        {collapsed ? <Tooltip title={item.label} placement="right">{button}</Tooltip> : button}
      </div>
    );
  }

  function renderBranch(branch: NavBranch) {
    const open = !collapsed && (expanded.has(branch.id) || (reveal && activeBranch?.id === branch.id));
    const active = activeBranch?.id === branch.id;
    const button = (
      <Button
        block
        type="text"
        icon={branch.icon}
        className={`nav-parent ${active ? 'nav-parent-selected' : ''}`}
        aria-label={branch.label}
        aria-expanded={open}
        aria-controls={`sidebar-group-${branch.id}`}
        onClick={() => toggleBranch(branch)}
      >
        <span className="nav-label">{branch.label}</span>
        <RightOutlined className={`nav-parent-arrow ${open ? 'is-open' : ''}`} aria-hidden />
      </Button>
    );
    return (
      <div className={`console-nav-item nav-item-${branch.id}`} key={branch.id}>
        {collapsed ? <Tooltip title={branch.label} placement="right">{button}</Tooltip> : button}
        {!collapsed && open && (
          <div className="nav-children" id={`sidebar-group-${branch.id}`}>
            {branch.children.map(child => renderLeaf(child, true))}
          </div>
        )}
      </div>
    );
  }

  return (
    <div className="console-sidebar-inner">
      <div className="console-brand"><BrandMark name={systemName} /></div>
      <BusinessSwitcher visible={visible ?? (() => true)} collapsed={collapsed} space={space} onSelect={onSpaceSelect} />
      <nav ref={nav} onScroll={event => {
        if (!collapsed && hasItems) persist(event.currentTarget.scrollTop);
      }} aria-label={t('主导航')} className="console-nav">
        {sections.map((section, sectionIndex) => (
          <div className="console-nav-section" key={section.title ?? sectionIndex}>
            {section.title && <div className="nav-group-title">{section.title}</div>}
            {section.items.map(item => item.children ? renderBranch(item) : renderLeaf(item))}
          </div>
        ))}
      </nav>
      <div className="console-sidebar-footer">
        <div className="console-sidebar-edition">
          <span>{t('开源版')}</span>
          {showVersion && <small>v2.0.0</small>}
        </div>
        <Button
          type="text"
          className="console-sidebar-collapse"
          aria-label={collapsed ? t('展开导航') : t('收起导航')}
          icon={collapsed ? <MenuUnfoldOutlined /> : <MenuFoldOutlined />}
          onClick={() => onCollapsedChange(!collapsed)}
        />
      </div>
    </div>
  );
}
