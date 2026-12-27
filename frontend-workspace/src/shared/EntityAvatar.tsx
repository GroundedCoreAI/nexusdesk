import { useEffect, useState, type ReactNode } from 'react';
import { requestBlob } from './api/client';

/**
 * Avatars come from an authenticated endpoint, so an `<img src>` cannot load
 * them directly. Fetch each digest URL once and reuse the object URL across
 * cards, headers and messages; any failure keeps the caller's fallback.
 */
const cache = new Map<string, Promise<string>>();

function load(url: string): Promise<string> {
  let pending = cache.get(url);
  if (!pending) {
    pending = requestBlob(url).then(blob => URL.createObjectURL(blob));
    cache.set(url, pending);
    pending.catch(() => cache.delete(url));
  }
  return pending;
}

export function useEntityAvatar(url?: string | null): string | undefined {
  const [src, setSrc] = useState<string>();
  useEffect(() => {
    let active = true;
    setSrc(undefined);
    if (!url) return;
    void load(url).then(
      value => { if (active) setSrc(value); },
      () => { /* Keep the fallback when loading fails. */ },
    );
    return () => { active = false; };
  }, [url]);
  return src;
}

export function EntityAvatar({ url, className, fallback }: {
  url?: string | null;
  className?: string;
  fallback: ReactNode;
}) {
  const src = useEntityAvatar(url);
  return <span className={className} aria-hidden="true">{src
    ? <img className="entity-avatar" src={src} alt="" draggable={false} />
    : fallback}</span>;
}
