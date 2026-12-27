import { Tag } from 'antd';
import { useTranslation } from 'react-i18next';

export interface RuleEvidenceProps {
  workspace: string;
  subject: string;
  target: string;
  effect: string;
  ruleId: string;
}

export function RuleEvidence({ workspace, subject, target, effect, ruleId }: RuleEvidenceProps) {
  const { t } = useTranslation();
  return <details className="rule-evidence">
    <summary>
      {workspace} › {subject} › {target}{' '}
      <Tag color={effect === 'ALLOW' ? 'green' : 'red'}>{t('workspaceAuthorization.' + effect)}</Tag>
    </summary>
    <code>{ruleId}</code>
  </details>;
}
