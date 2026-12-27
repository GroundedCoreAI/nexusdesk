// 行业 / 用途标签 / 案例数据三个分类维度已从控制台移除（方案 A）：
// 详情页不再暴露编辑入口，列表页不再提供对应筛选。agents.industry / tags /
// is_example 三列在数据库与后端 API 中保留，仅作为兼容字段与运行时开关
// （is_example 决定会话是否做客户身份解析），前端不再读写。
// 「发布状态」与「范围」两个筛选也已下线：后端 /agents/catalog 仍接受 status
// （默认 all）与 mine_only（默认 false，即查询全部），前端不再传，走默认值即不过滤。
// archived 由工具栏的「仅看已归档」勾选框驱动：勾选后只列归档员工（archived_only），
// 未勾选只列未归档员工，两者互斥。
export interface Filters {
    q: string;
    department: string;
    team: string;
    archived: boolean;
    page: number;
    pageSize: number;
}
export const emptyFilters: Filters = { q: '', department: '', team: '', archived: false, page: 1, pageSize: 12 };
export function readFilters(route: string): Filters {
    const p = new URLSearchParams(route.split('?')[1]);
    const id = (key: string) => { const value = p.get(key) || ''; return /^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i.test(value) ? value : ''; };
    return { department: id('department'), team: id('team'), q: (p.get('q') || '').slice(0, 100),
        archived: p.get('archived') === '1',
        page: Math.floor(Math.max(1, Math.min(100000, Number(p.get('page')) || 1))), pageSize: [12, 24, 48].includes(Number(p.get('size'))) ? Number(p.get('size')) : 12 };
}
export function filterSuffix(f: Filters) {
    const p = new URLSearchParams();
    if (f.q)
        p.set('q', f.q);
    if (f.department) p.set('department', f.department);
    if (f.team) p.set('team', f.team);
    if (f.archived)
        p.set('archived', '1');
    if (f.page > 1)
        p.set('page', String(f.page));
    if (f.pageSize !== 12)
        p.set('size', String(f.pageSize));
    return p.size ? `?${p}` : '';
}
