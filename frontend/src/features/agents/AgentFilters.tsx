// 行业 / 用途标签 / 案例数据三个分类维度已从控制台移除（方案 A）：
// 详情页不再暴露编辑入口，列表页不再提供对应筛选。agents.industry / tags /
// is_example 三列在数据库与后端 API 中保留，仅作为兼容字段与运行时开关
// （is_example 决定会话是否做客户身份解析），前端不再读写。
export interface Filters {
    q: string;
    department: string;
    team: string;
    status: string;
    archived: boolean;
    scope: 'all' | 'mine';
    page: number;
    pageSize: number;
}
export const emptyFilters: Filters = { q: '', department: '', team: '', status: 'all', archived: false, scope: 'all', page: 1, pageSize: 12 };
export function readFilters(route: string): Filters {
    const p = new URLSearchParams(route.split('?')[1]);
    const id = (key: string) => { const value = p.get(key) || ''; return /^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i.test(value) ? value : ''; };
    return { department: id('department'), team: id('team'), q: (p.get('q') || '').slice(0, 100), status: ['published', 'unpublished'].includes(p.get('status') || '') ? p.get('status')! : 'all',
        archived: p.get('archived') === '1', scope: p.get('scope') === 'mine' ? 'mine' : 'all',
        page: Math.floor(Math.max(1, Math.min(100000, Number(p.get('page')) || 1))), pageSize: [12, 24, 48].includes(Number(p.get('size'))) ? Number(p.get('size')) : 12 };
}
export function filterSuffix(f: Filters) {
    const p = new URLSearchParams();
    if (f.q)
        p.set('q', f.q);
    if (f.department) p.set('department', f.department);
    if (f.team) p.set('team', f.team);
    if (f.status !== 'all')
        p.set('status', f.status);
    if (f.archived)
        p.set('archived', '1');
    if (f.scope !== 'all')
        p.set('scope', f.scope);
    if (f.page > 1)
        p.set('page', String(f.page));
    if (f.pageSize !== 12)
        p.set('size', String(f.pageSize));
    return p.size ? `?${p}` : '';
}
