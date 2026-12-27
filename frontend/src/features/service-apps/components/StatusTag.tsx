import { StatusLabel } from '../../../shared/components/StatusLabel';
import type { ReadinessStatus } from '../contracts';
import { say, statusLabel } from '../labels';

export function StatusTag({ status }: { status: string }) {
    return <StatusLabel status={status}>{statusLabel(status)}</StatusLabel>;
}

export function ReadinessTag({ status }: { status: ReadinessStatus }) {
    const label = status === 'pass'
        ? say('通过')
        : status === 'warning'
            ? say('待处理')
            : say('阻止发布');
    return <StatusLabel status={status} tone={status === 'pass' ? 'success' : status === 'warning' ? 'warning' : 'danger'}>{label}</StatusLabel>;
}

export function CountTag({ label, value, color }: {
    label: string;
    value: number | string;
    color?: string;
}) {
    return <div className="sa-count-tag">
        <span>{label}</span>
        <strong style={{ color }}>{value}</strong>
    </div>;
}
