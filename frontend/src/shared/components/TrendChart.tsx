import { useEffect, useRef, useState } from 'react';

/**
 * A single-series area line chart drawn on a canvas.
 *
 * The console ships no charting library, so this is hand-drawn the same way
 * `EmployeeTeamAnalytics` draws its plots: a canvas sized by `ResizeObserver`
 * and redrawn on every resize, with the hover index kept in React state so the
 * tooltip is real DOM rather than something painted into the bitmap.
 */
export interface TrendPoint {
    /** Axis label, already formatted for display (e.g. `11-24`). */
    label: string;
    value: number;
}

const AXIS_LEFT = 52;
const AXIS_RIGHT = 18;
const AXIS_TOP = 14;
const AXIS_BOTTOM = 26;
const GRID_STEPS = 4;

const LINE_COLOR = '#1677ff';
const GRID_COLOR = '#eef2f9';
const LABEL_COLOR = '#7a879d';

/**
 * Round a maximum up to a readable axis top (1/2/5 × 10ⁿ) so ticks stay whole.
 *
 * `whole` pins the step to at least 1, because a count series with a top of 2
 * must not be labelled 0.5 / 1.5 — half a conversation is not a value.
 */
function niceMax(raw: number, whole: boolean): number {
    if (raw <= 0) return GRID_STEPS;
    const magnitude = 10 ** Math.floor(Math.log10(raw / GRID_STEPS));
    const step = [1, 2, 5, 10]
        .map(multiplier => multiplier * magnitude)
        .map(candidate => (whole ? Math.max(1, candidate) : candidate))
        .find(candidate => candidate * GRID_STEPS >= raw);
    return (step ?? magnitude * 10) * GRID_STEPS;
}

const formatTick = (value: number) => value.toLocaleString('en-US');

export function TrendChart({ points, unit, ariaLabel, whole = false }: {
    points: TrendPoint[];
    /** Appended to axis ticks and the tooltip, e.g. `次`. */
    unit?: string;
    ariaLabel: string;
    /** Constrain axis ticks to whole numbers; use for count series. */
    whole?: boolean;
}) {
    const canvas = useRef<HTMLCanvasElement>(null);
    const [hover, setHover] = useState<number>();

    useEffect(() => {
        const element = canvas.current;
        if (!element) return;
        const draw = () => {
            const width = element.clientWidth;
            const height = element.clientHeight;
            if (width < 80 || height < 60) return;
            const scale = window.devicePixelRatio || 1;
            element.width = Math.round(width * scale);
            element.height = Math.round(height * scale);
            const ctx = element.getContext('2d');
            if (!ctx) return;
            ctx.setTransform(scale, 0, 0, scale, 0, 0);
            ctx.clearRect(0, 0, width, height);
            const left = AXIS_LEFT;
            const right = width - AXIS_RIGHT;
            const top = AXIS_TOP;
            const bottom = height - AXIS_BOTTOM;
            if (points.length === 0 || right <= left || bottom <= top) return;
            const max = niceMax(Math.max(...points.map(point => point.value), 1), whole);
            const x = (index: number) => points.length === 1
                ? (left + right) / 2
                : left + (right - left) * index / (points.length - 1);
            const y = (value: number) => bottom - (bottom - top) * value / max;

            ctx.font = '11px system-ui, sans-serif';
            ctx.textBaseline = 'middle';
            ctx.textAlign = 'right';
            for (let step = 0; step <= GRID_STEPS; step++) {
                const value = max * step / GRID_STEPS;
                ctx.strokeStyle = GRID_COLOR;
                ctx.lineWidth = 1;
                ctx.beginPath();
                ctx.moveTo(left, Math.round(y(value)) + 0.5);
                ctx.lineTo(right, Math.round(y(value)) + 0.5);
                ctx.stroke();
                ctx.fillStyle = LABEL_COLOR;
                ctx.fillText(formatTick(value) + (unit ?? ''), left - 8, y(value));
            }

            // Labels thin out on dense series so a 90-day window stays legible
            // instead of overlapping into a smear.
            ctx.textAlign = 'center';
            ctx.textBaseline = 'top';
            const stride = Math.max(1, Math.ceil(points.length / Math.max(2, Math.floor((right - left) / 56))));
            points.forEach((point, index) => {
                if (index % stride !== 0 && index !== points.length - 1) return;
                ctx.fillStyle = LABEL_COLOR;
                ctx.fillText(point.label, x(index), bottom + 8);
            });

            const trace = () => {
                ctx.beginPath();
                points.forEach((point, index) => {
                    if (index === 0) ctx.moveTo(x(index), y(point.value));
                    else ctx.lineTo(x(index), y(point.value));
                });
            };
            trace();
            ctx.lineTo(x(points.length - 1), bottom);
            ctx.lineTo(x(0), bottom);
            ctx.closePath();
            const gradient = ctx.createLinearGradient(0, top, 0, bottom);
            gradient.addColorStop(0, 'rgba(22, 119, 255, 0.20)');
            gradient.addColorStop(1, 'rgba(22, 119, 255, 0.01)');
            ctx.fillStyle = gradient;
            ctx.fill();

            trace();
            ctx.strokeStyle = LINE_COLOR;
            ctx.lineWidth = 2;
            ctx.lineJoin = 'round';
            ctx.stroke();

            points.forEach((point, index) => {
                ctx.beginPath();
                ctx.arc(x(index), y(point.value), hover === index ? 4.5 : 3, 0, Math.PI * 2);
                ctx.fillStyle = '#ffffff';
                ctx.fill();
                ctx.strokeStyle = LINE_COLOR;
                ctx.lineWidth = 2;
                ctx.stroke();
            });
        };
        draw();
        const observer = new ResizeObserver(draw);
        observer.observe(element);
        return () => observer.disconnect();
    }, [points, unit, hover, whole]);

    const hovered = hover === undefined ? undefined : points[hover];
    return <div className="trend-chart">
        <canvas ref={canvas} role="img" aria-label={ariaLabel}
            onPointerLeave={() => setHover(undefined)}
            onPointerMove={event => {
                if (points.length === 0) return;
                const bounds = event.currentTarget.getBoundingClientRect();
                const ratio = (event.clientX - bounds.left - AXIS_LEFT) / Math.max(1, bounds.width - AXIS_LEFT - AXIS_RIGHT);
                setHover(Math.min(points.length - 1, Math.max(0, Math.round(ratio * (points.length - 1)))));
            }} />
        {hovered && <div className="trend-chart-tooltip">
            <strong>{hovered.label}</strong>
            <span>{formatTick(hovered.value)}{unit ?? ''}</span>
        </div>}
    </div>;
}
