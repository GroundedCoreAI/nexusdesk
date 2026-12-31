import {useEffect, useState} from 'react';
import {Alert, Button, Card, Space, Spin, Typography} from 'antd';
import {DesktopOutlined} from '@ant-design/icons';
import {t} from '../../i18n';
import {BrandGlyph} from '../../shared/components/BrandMark';
import {token} from '../../shared/api/client';
import {desktopDecision} from '../../shared/api/webSession';

export interface DesktopConsentProps { account: string }

export function DesktopConsent({account}: DesktopConsentProps) {
  const [scope,setScope] = useState('');
  const [busy,setBusy] = useState(false);
  const [failed,setFailed] = useState(window.self !== window.top);
  useEffect(() => {
    if (window.self !== window.top) return;
    const controller = new AbortController();
    void desktopDecision(token(), 'preview', controller.signal)
      .then(result => { if (!controller.signal.aborted) setScope(result.scope || ''); })
      .catch(() => { if (!controller.signal.aborted) setFailed(true); });
    return () => controller.abort();
  }, []);

  async function decide(action: 'approve'|'deny') {
    setBusy(true);
    try {
      const result = await desktopDecision(token(), action);
      const callback = new URL(result.redirect_uri);
      if (callback.protocol !== 'http:' || callback.hostname !== '127.0.0.1' ||
          !callback.port || callback.pathname !== '/callback') throw Error();
      location.replace(callback.href);
    } catch { setFailed(true); }
  }

  return <main className="initial-password-page">
    <BrandGlyph/>
    <Card style={{maxWidth:460,width:'100%'}} title={<Space><DesktopOutlined/>{t('desktopAuth.title')}</Space>}>
      {failed ? <Alert showIcon type="error" title={t('desktopAuth.expired')}/> :
        !scope ? <Spin/> : <>
          <Typography.Paragraph>{t('desktopAuth.account')} <strong>{account}</strong></Typography.Paragraph>
          <Typography.Paragraph>{t('desktopAuth.access')}</Typography.Paragraph>
          {scope.split(' ').includes('offline_access') && <Typography.Paragraph>{t('desktopAuth.offline')}</Typography.Paragraph>}
          <Alert showIcon type="warning" title={t('desktopAuth.warning')}/>
          <Space style={{display:'flex',justifyContent:'flex-end',marginTop:24}}>
            <Button disabled={busy} onClick={() => void decide('deny')}>{t('取消')}</Button>
            <Button type="primary" loading={busy} onClick={() => void decide('approve')}>{t('desktopAuth.approve')}</Button>
          </Space>
        </>}
    </Card>
  </main>;
}
