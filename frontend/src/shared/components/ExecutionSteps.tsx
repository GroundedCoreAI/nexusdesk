import { useEffect, useState } from 'react';
import { api } from '../api/client';
import { currentWorkspace } from '../api/consoleScope';
import { t } from '../../i18n';

interface Step {
  event_seq: number | null;
  step_seq: number;
  step_id: string;
  parent_id: string | null;
  kind: string;
  round: number | null;
  tool_index: number | null;
  created_at: string;
  duration_ms: number | null;
  facts: { ok?: boolean; first_token_ms?: number; total_tokens?: number };
}
interface StepPage {
  items: Step[];
  watermark: number;
  next_after: number;
  has_more: boolean;
  coverage: 'complete' | 'incomplete' | 'expired' | 'legacy';
}

export function useExecutionSteps(path: string, finished: boolean, revision: number) {
  const workspace = currentWorkspace();
  const [page, setPage] = useState<StepPage>();
  useEffect(() => {
    const controller = new AbortController();
    const { signal } = controller;
    let timer: number | undefined;
    let after = 0;
    const rows = new Map<number, Step>();
    async function load() {
      let watermark: number | undefined;
      try {
        while (!signal.aborted) {
          const query = '?limit=100&after=' + after + (watermark == null ? '' : '&watermark=' + watermark);
          const data: StepPage = await api<StepPage>(path + query, { signal, cache: 'no-store' });
          if (signal.aborted || workspace !== currentWorkspace()) return;
          if (!Array.isArray(data.items) || (data.has_more && data.next_after <= after)) throw new Error();
          watermark = data.watermark;
          if (data.coverage === 'expired' || data.coverage === 'legacy') {
            // Discard previously visible pages when the server advances retention.
            rows.clear();
            after = 0;
            setPage({ ...data, items: [] });
            break;
          }
          for (const item of data.items) rows.set(item.step_seq, item);
          after = data.next_after;
          if (!data.has_more) {
            setPage({ ...data, items: [...rows.values()] });
            break;
          }
        }
      } catch {
        if (!signal.aborted) setPage(undefined);
      }
      if (!finished && !signal.aborted) timer = window.setTimeout(load, 3500);
    }
    setPage(undefined);
    void load();
    return () => {
      controller.abort();
      window.clearTimeout(timer);
    };
  }, [path, finished, revision, workspace]);
  return page;
}

export interface ExecutionStepsProps {
  page: StepPage;
  refresh: () => void;
}
export function ExecutionSteps({ page, refresh }: ExecutionStepsProps) {
  return (
    <>
      <div>
        <strong>{t('runDetail.steps')}</strong>
        <button type="button" onClick={refresh}>
          {t('runDetail.reload')}
        </button>
      </div>
      {page.items.map((step) => (
        <div
          key={step.step_seq}
          data-step={step.step_id}
          data-parent={step.parent_id}
          className={step.tool_index != null ? 'run-branch' : undefined}
        >
          <time>
            {new Date(step.created_at).toLocaleTimeString([], {
              hour12: false,
              fractionalSecondDigits: 3,
              hour: '2-digit',
              minute: '2-digit',
              second: '2-digit',
            })}
          </time>
          {step.round != null && (
            <strong>
              {t('runDetail.round')} {step.round}
            </strong>
          )}
          {step.tool_index != null && <span>#{step.tool_index}</span>}
          <span>{t('runDetail.step.' + step.kind)}</span>
          {step.facts.ok === false && <strong>{t('runDetail.fail')}</strong>}
          {step.duration_ms != null && <span>{step.duration_ms} ms</span>}
          {step.facts.total_tokens != null && (
            <span>
              {step.facts.total_tokens} {t('runDetail.usage')}
            </span>
          )}
          <code>{step.kind}</code>
        </div>
      ))}
    </>
  );
}

export function DiagnosticTimeline({ path, finished = true }: { path: string; finished?: boolean }) {
  const [revision, refresh] = useState(0);
  const page = useExecutionSteps(path, finished, revision);
  return (
    <section className="run-detail-steps">
      {page && page.coverage !== 'complete' && <p>{t('runDetail.' + page.coverage)}</p>}
      {page ? (
        <ExecutionSteps page={page} refresh={() => refresh(revision + 1)} />
      ) : (
        <button type="button" onClick={() => refresh(revision + 1)}>
          {t('runDetail.reload')}
        </button>
      )}
    </section>
  );
}
