import { StatusLabel } from '../../shared/components/StatusLabel';
import { useEffect, useState } from 'react';
import { ArrowLeftOutlined, ArrowRightOutlined, BookOutlined, CheckCircleFilled, CloudUploadOutlined, DeleteOutlined, FileTextOutlined, InfoCircleOutlined } from '@ant-design/icons';
import { Button, Checkbox, Collapse, InputNumber, Progress, Radio, Select, Steps, Table, Tag, Upload, message } from 'antd';
import { t } from '../../i18n';
import type { LibraryDetail } from './KnowledgeLibraryDetail';
import './knowledge-import.css';

export interface ImportFile {
  id: string;
  name: string;
  size: number;
  type: string;
}

const sample: ImportFile[] = [
  { id: '1', name: '产品使用手册_v2.0.pdf', size: 12.4, type: 'PDF' },
  { id: '2', name: '售后服务规范.docx', size: 4.8, type: 'DOCX' },
  { id: '3', name: '常见问题清单.xlsx', size: 2.1, type: 'XLSX' },
  { id: '4', name: '退换货政策说明.pdf', size: 3.6, type: 'PDF' },
  { id: '5', name: '客户服务话术模板.md', size: 1.7, type: 'MD' },
];
const formats = ['pdf','doc','docx','xls','xlsx','ppt','pptx','txt','md'];
const stages = ['文件上传','文档解析','内容分片','向量化','索引构建'];
const options = (values: string[]) => values.map(value => ({ value, label: t(value) }));

export function KnowledgeImportPage({ library, onBack, onComplete }: {
  library: LibraryDetail; onBack: () => void; onComplete: (files: ImportFile[]) => void;
}) {
  const [files, setFiles] = useState(sample);
  const [selected, setSelected] = useState<string[]>(sample.map(file => file.id));
  const [size, setSize] = useState(800);
  const [progress, setProgress] = useState<number>();
  const [messages, holder] = message.useMessage();
  const started = progress !== undefined;
  const done = progress === 100;
  const chosen = files.filter(file => selected.includes(file.id));
  const total = chosen.reduce((sum, file) => sum + file.size, 0);
  const estimated = chosen.length ? Math.max(chosen.length, Math.round(total * 106000 / size)) : 0;

  useEffect(() => {
    if (progress === undefined || progress >= 100) return;
    const id = window.setTimeout(() => setProgress(Math.min(100, progress + 20)), 420);
    return () => window.clearTimeout(id);
  }, [progress]);

  return <div className="ki-page">
    {holder}
    <div className="ki-title"><div><Button icon={<ArrowLeftOutlined />} aria-label={t('返回')} onClick={onBack} /><h2>{t('文档导入与处理配置')}</h2></div>
      <Steps current={started ? 2 : 0} status={done ? 'finish' : 'process'} items={options(['上传文件','处理配置','确认导入']).map(option => ({ title: option.label }))} />
    </div>
    <div className="ki-layout">
      <section className="kd-panel ki-files">
        <h3><b>1</b> {t('文件上传')}</h3>
        <Upload.Dragger multiple disabled={started} showUploadList={false} accept={formats.map(format => '.' + format).join(',')}
          beforeUpload={file => {
            const ext = file.name.split('.').pop()?.toLowerCase() ?? '';
            if (!formats.includes(ext) || file.size > 500000000) {
              void messages.warning(t('请选择支持的格式，单个文件最大 500 MB'));
              return Upload.LIST_IGNORE;
            }
            setFiles(previous => [...previous, { id: file.uid, name: file.name, size: file.size / 1000000, type: ext.toUpperCase() }]);
            setSelected(previous => [...previous, file.uid]);
            return false;
          }}>
          <CloudUploadOutlined className="ki-upload-icon" />
          <strong>{t('拖拽文件到此处，或点击选择文件')}</strong>
          <span>{t('支持批量上传，单个文件最大 500 MB')}</span>
        </Upload.Dragger>
        <div className="ki-formats">{t('支持格式')}{['PDF','DOC/DOCX','XLS/XLSX','PPT/PPTX','TXT','MD'].map((format, i) => <Tag key={format} color={['red','blue','green','orange','default','purple'][i]}>{format}</Tag>)}</div>
        <div className="kp-toolbar ki-selection"><span>{t('已选择 {{count}} 个文件', { count: chosen.length })} · {total.toFixed(1)} MB</span>
          <Button type="link" icon={<DeleteOutlined />} disabled={started || !files.length} onClick={() => { setFiles([]); setSelected([]); }}>{t('清空文件')}</Button></div>
        <Table size="small" rowKey="id" pagination={false} dataSource={files} scroll={{x: 420}} rowSelection={{
          selectedRowKeys: selected, onChange: keys => setSelected(keys.map(String)), getCheckboxProps: () => ({ disabled: started }),
        }} columns={[
          { title: t('文件名称'), render: (_, file) => <span className="ki-filename"><FileTextOutlined /> {file.name}</span> },
          { title: t('类型'), dataIndex: 'type' },
          { title: t('大小'), render: (_, file) => file.size.toFixed(1) + ' MB' },
          { title: t('状态'), render: (_, file) => {
            const processing = selected.includes(file.id) && started;
            return <StatusLabel status={processing ? done ? 'completed' : 'running' : 'pending'}>
              {t(processing ? done ? '已完成' : '处理中' : '待处理')}
            </StatusLabel>;
          } },
          { title: t('操作'), render: (_, file) => <Button type="text" aria-label={t('移除文件') + ' ' + file.name} disabled={started} onClick={() => {
            setFiles(previous => previous.filter(item => item.id !== file.id));
            setSelected(previous => previous.filter(id => id !== file.id));
          }}>×</Button> },
        ]} />
      </section>
      <section className="kd-panel ki-config">
        <h3><b>2</b> {t('导入配置')}</h3>
        <fieldset disabled={started}>
          <label>{t('目标知识库')}<Select value={library.name} disabled suffixIcon={<BookOutlined />} options={[{ value: library.name, label: library.name }]} /></label>
          <label>{t('文档目录')}<Select defaultValue="/产品文档" disabled={started} options={options(['/产品文档','/业务资料','/'])} /></label>
          <div className="ki-field"><span>{t('重复文件处理')}</span><Radio.Group disabled={started} defaultValue="跳过（保留已有文件）" options={options(['跳过（保留已有文件）','覆盖（使用新文件）','保留两份（创建新版本）'])} /></div>
          <h4>{t('处理配置')}</h4>
          <div className="ki-field"><span>{t('解析方式')}</span><Radio.Group className="ki-horizontal" disabled={started} defaultValue="智能解析（自动识别）" options={options(['智能解析（自动识别）','自定义解析'])} /></div>
          <label>{t('分片策略')}<Select defaultValue="智能分片（自动识别标题与段落）" disabled={started} options={options(['智能分片（自动识别标题与段落）','固定长度分片','按段落分片'])} /></label>
          <label>{t('分片大小')}<InputNumber min={1} value={size} disabled={started} suffix="Token" onChange={value => setSize(value ?? 800)} /></label>
          <label>{t('分片重叠')}<InputNumber min={0} defaultValue={100} disabled={started} suffix="Token" /></label>
          <label>{t('向量化模型')}<Select defaultValue="bge-large-zh-v1.5" disabled={started} options={options(['bge-large-zh-v1.5','bge-m3'])} /></label>
          <Collapse size="small" items={[{ key:'advanced', label:t('高级选项'), children:<Checkbox disabled={started} defaultChecked>{t('保留文档元数据')}</Checkbox> }]} />
        </fieldset>
      </section>
      <aside className="ki-side">
        <section className="kd-panel"><h3>{t('导入进度')}</h3>
          <div className="ki-progress"><Progress type="circle" size={79} percent={progress ?? 0} /><strong>{t(done ? '导入完成' : started ? '导入中' : '等待确认导入')}</strong></div>
          <ul>{stages.map((stage, i) => {
            const finished = (progress ?? 0) >= (i + 1) * 20;
            return <li key={stage}><span className={finished ? 'ki-done' : ''}><CheckCircleFilled /> {t(stage)}</span><span>{finished ? chosen.length : 0} / {chosen.length}</span></li>;
          })}</ul>
        </section>
        <section className="kd-panel"><h3>{t('处理结果预估')}</h3>
          <ul>{[['预估分片数',estimated.toLocaleString()],['预估向量数',estimated.toLocaleString()],['预计耗时',t('约 {{count}} 分钟',{ count: chosen.length ? Math.max(1, Math.ceil(total / 4.1)) : 0 })]].map(([label,value]) => <li key={label}><span>{t(label)}</span><strong>{value}</strong></li>)}</ul>
        </section>
        <section className="kd-panel"><div className="kw-tips ki-tips"><h4><InfoCircleOutlined /> {t('提示')}</h4><ul><li>{t('确认后模拟解析、分片、向量化和索引构建')}</li><li>{t('文件仅在页面中模拟处理')}</li></ul></div></section>
      </aside>
      <footer className="kd-panel ki-actions"><Button onClick={onBack}>{t('取消')}</Button>
        <Button type="primary" icon={<ArrowRightOutlined />} iconPlacement="end" disabled={!chosen.length || (started && !done)}
          onClick={() => done ? onComplete(chosen) : setProgress(0)}>{t(done ? '查看文档' : '确认导入')}</Button></footer>
    </div>
  </div>;
}
