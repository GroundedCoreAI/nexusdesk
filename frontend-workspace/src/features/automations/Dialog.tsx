import { useEffect, useRef, type ReactNode } from 'react';
import t from './zh-CN.json';

export interface DialogProps {
  title: string;
  close: () => void;
  busy?: boolean;
  children: ReactNode;
}

export function Dialog({ title, close, busy, children }: DialogProps) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const dialog = ref.current!;
    dialog.showModal();
    return () => dialog.close();
  }, []);
  return (
    <dialog
      className="plan-dialog"
      ref={ref}
      aria-label={title}
      onCancel={(e) => {
        e.preventDefault();
        if (!busy) close();
      }}
    >
      <header>
        <h2>{title}</h2>
        <button disabled={busy} onClick={close}>
          {t.close}
        </button>
      </header>
      {children}
    </dialog>
  );
}
