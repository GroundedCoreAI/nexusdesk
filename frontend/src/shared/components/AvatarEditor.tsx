import { useRef, useState } from 'react';
import { Dropdown } from 'antd';
import { CameraOutlined, LoadingOutlined, UndoOutlined } from '@ant-design/icons';
import { t } from '../../i18n/index';
import { resetAvatar, uploadAvatar, type AvatarResult } from '../api/client';
import { useAvatarUrl } from './AvatarImage';
import { toast } from './ui';
import './avatar-editor.css';

/** Keep in sync with avatars.UPLOAD_MAX_BYTES on the backend. */
const MAX_BYTES = 256 * 1024;
const ACCEPT = 'image/png,image/jpeg,image/webp,image/svg+xml';

function fileType(file: File) {
  if (file.type) return file.type.toLowerCase();
  const name = file.name.toLowerCase();
  if (name.endsWith('.png')) return 'image/png';
  if (name.endsWith('.jpg') || name.endsWith('.jpeg')) return 'image/jpeg';
  if (name.endsWith('.webp')) return 'image/webp';
  if (name.endsWith('.svg')) return 'image/svg+xml';
  return '';
}

function failure(error: unknown) {
  const text = error instanceof Error ? error.message : String(error);
  if (text.includes('avatar_too_large')) return t('图片需小于 256KB');
  if (text.includes('avatar_unsupported_type')) return t('仅支持 PNG、JPG、WebP 或 SVG 图片');
  if (text.includes('avatar_invalid')) return t('图片内容无法识别，请更换文件');
  if (text.includes('insufficient_permission')) return t('没有修改头像的权限');
  return t('头像更新失败');
}

/**
 * Avatar with a hover corner badge. Clicking the avatar opens a small menu
 * (upload / reset to the bundled official avatar) so the image itself is never
 * covered by a full-screen mask. Parent owns the persisted fields.
 */
export function AvatarEditor({ entity, id, url, source, fallback, className, disabled, onChanged }: {
  entity: 'agent' | 'team';
  id: string;
  url?: string | null;
  source?: 'official' | 'upload' | null;
  fallback: React.ReactNode;
  className?: string;
  disabled?: boolean;
  onChanged: (result: AvatarResult) => void;
}) {
  const src = useAvatarUrl(url);
  const input = useRef<HTMLInputElement>(null);
  const [busy, setBusy] = useState(false);

  async function pick(file: File) {
    const type = fileType(file);
    if (!ACCEPT.includes(type)) {
      toast.error(t('仅支持 PNG、JPG、WebP 或 SVG 图片'));
      return;
    }
    if (file.size > MAX_BYTES) {
      toast.error(t('图片需小于 256KB'));
      return;
    }
    setBusy(true);
    try {
      const result = await uploadAvatar(entity, id, file);
      onChanged(result);
      toast.success(t('头像已更新'));
    } catch (error) {
      toast.error(failure(error));
    } finally {
      setBusy(false);
    }
  }

  async function reset() {
    setBusy(true);
    try {
      const result = await resetAvatar(entity, id);
      onChanged(result);
      toast.success(t('已恢复默认头像'));
    } catch (error) {
      toast.error(failure(error));
    } finally {
      setBusy(false);
    }
  }

  const face = <span className="avatar-editor-face">{src ? <img src={src} alt="" draggable={false} /> : fallback}</span>;
  const items = [
    { key: 'upload', icon: <CameraOutlined aria-hidden />, label: t('上传新头像') },
    ...(source === 'upload' ? [{ key: 'reset', icon: <UndoOutlined aria-hidden />, label: t('恢复默认头像') }] : []),
  ];

  return <span className={'avatar-editor' + (className ? ' ' + className : '') + (busy ? ' is-busy' : '')}>
    {disabled ? face : <Dropdown
      trigger={['click']}
      placement="bottomLeft"
      disabled={busy}
      menu={{
        items,
        onClick: ({ key }) => {
          if (key === 'upload') input.current?.click();
          else if (key === 'reset') void reset();
        },
      }}
    >
      <button type="button" className="avatar-editor-trigger" aria-label={busy ? t('头像更新中') : t('修改头像')} title={t('修改头像')}>
        {face}
        <span className="avatar-editor-badge" aria-hidden="true">{busy ? <LoadingOutlined spin /> : <CameraOutlined />}</span>
      </button>
    </Dropdown>}
    {!disabled && <input ref={input} type="file" accept={ACCEPT} hidden
      onChange={event => { const file = event.target.files?.[0]; event.target.value = ''; if (file) void pick(file); }} />}
  </span>;
}
