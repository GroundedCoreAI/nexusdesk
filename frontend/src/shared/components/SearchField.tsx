import { SearchOutlined } from '@ant-design/icons';
import { Button, Input, type InputRef } from 'antd';
import type { ComponentProps, Ref } from 'react';
import { t } from '../../i18n';

export type SearchFieldProps = ComponentProps<typeof Input.Search> & { ref?: Ref<InputRef> };

export function SearchField({
  className, onSearch, prefix, enterButton, placeholder, allowClear = true, ref, ...props
}: SearchFieldProps) {
  const styled = {
    ...props,
    'aria-label': props['aria-label'] ?? placeholder,
    className: ['ui-search-field', className].filter(Boolean).join(' '),
    placeholder,
    allowClear,
    prefix: prefix ?? <SearchOutlined aria-hidden />,
  };
  if (onSearch) {
    return <Input.Search {...styled} ref={ref} onSearch={onSearch} enterButton={enterButton ?? <Button aria-label={t('搜索')}>{t('搜索')}</Button>} />;
  }
  return <Input {...styled} ref={ref} />;
}
