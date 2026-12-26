import { useEffect, useState, type ReactNode } from 'react';
import { token } from '../api/client';
import { scopedHeaders } from '../api/consoleScope';

/**
 * Avatar URLs are authenticated and private, so `<img src>` cannot fetch them
 * directly (it cannot send the bearer header). Fetch once per digest URL,
 * keep the object URL for the session, and fall back to the original icon
 * whenever the entity has no avatar or loading fails.
 */
const cache = new Map<string, Promise<string>>();

function load(url: string): Promise<string> {
  let pending = cache.get(url);
  if (!pending) {
    pending = (async () => {
      const headers = scopedHeaders();
      const credential = token();
      if (credential) headers.set('Authorization', `Bearer ${credential}`);
      const response = await fetch(url, { headers });
      if (!response.ok) throw new Error(`avatar_${response.status}`);
      return URL.createObjectURL(await response.blob());
    })();
    cache.set(url, pending);
    pending.catch(() => cache.delete(url));
  }
  return pending;
}

export function useAvatarUrl(url?: string | null): string | undefined {
  const [src, setSrc] = useState<string>();
  useEffect(() => {
    let active = true;
    setSrc(undefined);
    if (!url) return;
    void load(url).then(
      value => { if (active) setSrc(value); },
      () => { /* Keep the placeholder when the avatar cannot be loaded. */ },
    );
    return () => { active = false; };
  }, [url]);
  return src;
}

export function AvatarImage({ url, fallback }: { url?: string | null; fallback: ReactNode }) {
  const src = useAvatarUrl(url);
  if (!src) return <>{fallback}</>;
  return <img className="entity-avatar" src={src} alt="" draggable={false} />;
}
