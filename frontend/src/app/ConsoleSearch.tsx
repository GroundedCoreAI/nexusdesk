import { useEffect, useRef, useState, type ReactNode } from 'react';
import { ArrowRightOutlined, SearchOutlined } from '@ant-design/icons';
import { Modal, type InputRef } from 'antd';
import { SearchField } from '../shared/components/SearchField';
import { t } from '../i18n';

export interface ConsoleSearchItem {
  id: string;
  label: string;
  group?: string;
  alias?: string;
  icon: ReactNode;
}

interface ConsoleSearchProps {
  items: ConsoleSearchItem[];
  onNavigate: (id: string) => void;
}

export function ConsoleSearch({ items, onNavigate }: ConsoleSearchProps) {
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState('');
  const [active, setActive] = useState(0);
  const input = useRef<InputRef>(null);
  const trigger = useRef<HTMLButtonElement>(null);
  const terms = query.trim().toLocaleLowerCase().split(/\s+/).filter(Boolean);
  const results = items.filter(item => terms.every(term =>
    [item.label, item.group, item.alias, item.id].some(field => field?.toLocaleLowerCase().includes(term)),
  ));
  const activeIndex = Math.min(active, Math.max(0, results.length - 1));

  useEffect(() => {
    function shortcut(event: KeyboardEvent) {
      if (!(event.ctrlKey || event.metaKey) || event.altKey || event.shiftKey || event.key.toLowerCase() !== 'k') return;
      event.preventDefault();
      setQuery('');
      setActive(0);
      setOpen(true);
      input.current?.focus();
    }
    window.addEventListener('keydown', shortcut);
    return () => window.removeEventListener('keydown', shortcut);
  }, []);

  function choose(item: ConsoleSearchItem) {
    setOpen(false);
    onNavigate(item.id);
  }

  return <>
    <button ref={trigger} type="button" className="console-frame-search" onClick={() => {
      setQuery('');
      setActive(0);
      setOpen(true);
    }} aria-label={t('搜索页面或功能')} aria-haspopup="dialog" aria-expanded={open}>
      <SearchOutlined aria-hidden /><span>{t('搜索页面或功能')}</span><kbd aria-hidden>Ctrl + K</kbd>
    </button>
    <Modal title={t('搜索页面或功能')} open={open} footer={null} width={570} className="console-search-dialog"
      focusTriggerAfterClose={false} afterOpenChange={visible => {
        if (visible) input.current?.focus();
        else trigger.current?.focus();
      }} onCancel={() => setOpen(false)}>
      <SearchField ref={input} role="combobox" aria-expanded={open} aria-controls="console-search-results"
        aria-autocomplete="list" aria-activedescendant={results.length ? 'console-search-result-' + results[activeIndex].id : undefined} allowClear aria-label={t('搜索页面或功能')}
        placeholder={t('输入页面名称或功能关键词')} value={query} onChange={event => { setQuery(event.target.value); setActive(0); }}
        onKeyDown={event => {
          if (event.nativeEvent.isComposing || !results.length) return;
          if (event.key === 'Enter') {
            event.preventDefault();
            choose(results[activeIndex]);
          }
          if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
            event.preventDefault();
            const step = event.key === 'ArrowDown' ? 1 : -1;
            const next = (activeIndex + step + results.length) % results.length;
            setActive(next);
            document.getElementById('console-search-result-' + results[next].id)?.scrollIntoView({ block: 'nearest' });
          }
        }} />
      <div className="console-search-results" id="console-search-results" role="listbox" aria-label={t('搜索页面或功能')}>
        {results.length ? results.map((item, i) => <button key={item.id} id={'console-search-result-' + item.id}
          type="button" role="option" aria-selected={i === activeIndex} className={i === activeIndex ? 'is-active' : ''} onMouseEnter={() => setActive(i)} onClick={() => choose(item)}>
          <span aria-hidden>{item.icon}</span>
          <span><strong>{item.label}</strong>{item.group && <small>{item.group}</small>}</span>
          <ArrowRightOutlined aria-hidden />
        </button>) : <p role="status">{t('没有匹配的页面')}</p>}
      </div>
    </Modal>
  </>;
}
