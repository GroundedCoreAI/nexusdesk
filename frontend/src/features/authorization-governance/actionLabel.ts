import { t } from '../../i18n';

export function actionLabel(code: string) {
  return t('actionHelp.' + code, { defaultValue: code });
}

export function actionPreview(code: string) {
  const label = actionLabel(code);
  return label === code ? code : label + ' (' + code + ')';
}
