import { useState } from 'react';
import { ArrowLeftOutlined, ArrowRightOutlined, BookOutlined, CheckCircleFilled, CodeOutlined, FileTextOutlined, InfoCircleOutlined, QuestionCircleOutlined, SettingOutlined } from '@ant-design/icons';
import { Alert, Button, Form, Input, InputNumber, Radio, Select, Steps } from 'antd';
import { useAction, useResource } from '../../shared/components/ui';
import { t } from '../../i18n';
import { profileList, type EmbeddingRef, type RetrievalMode } from './KnowledgeIndexSettings';
import './knowledge-create.css';

export interface KnowledgeDraft {
  name: string;
  business: string;
  description: string;
  type: string;
}

export interface LibraryChunking {
  strategy: 'hybrid' | 'fixed' | 'recursive';
  size: number;
  overlap: number;
}

export interface CreateKnowledgePageProps {
  onCancel: () => void;
  onCreate: (draft: KnowledgeDraft, chunking: LibraryChunking, mode: RetrievalMode, embedding: EmbeddingRef | null) => Promise<void>;
}

const steps = ['基础信息', '数据处理配置', '访问权限', '确认创建'];
const advice = ['设置知识库名称、业务归属、类型与描述', '配置嵌入模型、分片策略与检索方式', '设置知识库的可见范围与使用权限', '检查配置信息并完成创建'];
const types = [
  ['通用知识库', '适用于产品资料、业务知识、FAQ 等通用场景', <BookOutlined />],
  ['FAQ 知识库', '结构化问答，适合常见问题场景', <QuestionCircleOutlined />],
  ['制度规范库', '管理企业制度、流程规范、合规要求', <FileTextOutlined />],
  ['技术文档库', '管理开发文档、接口文档与技术方案', <CodeOutlined />],
] as const;
const options = (values: string[]) => values.map(value => ({ value, label: t(value) }));
const defaults = {
  name: '',
  business: '客户服务',
  description: '',
  type: types[0][0],
  embedding: '',
  strategy: '智能分片（自动识别标题与段落）',
  size: 800,
  overlap: 100,
  retrieval: 'hybrid' as RetrievalMode,
  rerank: 'bge-reranker-v2-m3',
  indexing: '自动索引（导入后立即处理）',
  access: '当前业务',
};

export function CreateKnowledgePage({ onCancel, onCreate }: CreateKnowledgePageProps) {
  const action = useAction();
  const [step, setStep] = useState(0);
  const [form] = Form.useForm<typeof defaults>();
  const data: typeof defaults = form.getFieldsValue(true);
  const retrieval = Form.useWatch('retrieval', form) ?? defaults.retrieval;
  const profiles = useResource<{ items: { id: string; name: string; published_version: number | null }[] }>(profileList);
  const embeddingOptions = (profiles.data?.items ?? []).flatMap(profile => profile.published_version == null ? [] : [{
    value: profile.id + ':' + profile.published_version,
    label: profile.name + ' · v' + profile.published_version,
  }]);

  function processingFields() {
    return <div className="kw-grid">
      <div>
        <Form.Item name="embedding" label={t('Embedding 模型')} rules={[{ required: retrieval !== 'keyword' }]}>
          <Select disabled={retrieval === 'keyword'} loading={profiles.loading} options={embeddingOptions}
            placeholder={t(retrieval === 'keyword' ? 'knowledgeIndex.keyword' : '向量化模型')} notFoundContent={t('knowledgeIndex.noProfiles')} />
        </Form.Item>
        <Form.Item name="strategy" label={t('默认分片策略')} rules={[{ required: true }]}><Select options={options([defaults.strategy, '固定长度分片', '按段落分片'])} /></Form.Item>
        <Form.Item name="size" label={t('分片大小')} rules={[{ required: true }]}><InputNumber min={100} max={4000} precision={0} /></Form.Item>
        <Form.Item name="overlap" label={t('分片重叠')} dependencies={['size']} rules={[{ required: true }, ({ getFieldValue }) => ({
          validator: (_, value: number) => value == null || value < getFieldValue('size')
            ? Promise.resolve() : Promise.reject(new Error(t('分片重叠必须小于分片大小'))),
        })]}><InputNumber min={0} max={500} precision={0} /></Form.Item>
      </div>
      <div>
        <Form.Item name="retrieval" label={t('检索方式')}>
          <Select options={[
            { value: 'keyword', label: t('knowledgeIndex.keyword') }, { value: 'vector', label: t('向量检索') },
            { value: 'hybrid', label: t('混合检索') },
          ]} />
        </Form.Item>
        {profiles.error && <Alert type="error" showIcon title={profiles.error}
          action={<Button onClick={profiles.refresh}>{t('重试')}</Button>} />}
        <Form.Item name="rerank" label={t('重排序模型')}><Select disabled allowClear options={options(['bge-reranker-v2-m3', 'bge-reranker-large'])} /></Form.Item>
        <Form.Item name="indexing" label={t('索引方式')}><Radio.Group disabled options={options([defaults.indexing, '手动索引（导入后由人工触发）'])} /></Form.Item>
      </div>
    </div>;
  }

  return <div className="kw-page">
    <div className="kw-top">
      <div><Button icon={<ArrowLeftOutlined />} aria-label={t('返回')} disabled={action.busy} onClick={onCancel} /><h2>{t('创建知识库')}</h2></div>
      <Steps current={step} items={steps.map(title => ({ title: t(title) }))} />
    </div>
    <div className="kw-layout">
      <Form form={form} className="kd-panel kw-form" initialValues={defaults} layout="horizontal"
        onFinish={() => {
          if (step < steps.length - 1) { setStep(step + 1); return; }
          const { name, business, description, type, strategy, size, overlap, retrieval: mode, embedding } = form.getFieldsValue(true);
          const [profileId, version] = embedding.split(':');
          void action.run(() => onCreate({ name: name.trim(), business, description: description.trim(), type }, {
            strategy: strategy === '固定长度分片' ? 'fixed' : strategy === '按段落分片' ? 'recursive' : 'hybrid',
            size,
            overlap,
          }, mode, mode === 'keyword' ? null : { id: profileId, version: Number(version) }));
        }}>
        {step === 0 && <>
          <section>
            <h3><FileTextOutlined /> {t('基础信息')}</h3>
            <div className="kw-grid">
              <Form.Item name="name" label={t('知识库名称')} rules={[{ required: true, whitespace: true, message: t('请输入知识库名称') }]}><Input maxLength={100} /></Form.Item>
              <Form.Item name="business" label={t('所属业务')} rules={[{ required: true }]}><Select options={options(['客户服务', '产品服务', '运营服务', '企业管理', '技术支持'])} /></Form.Item>
              <Form.Item className="kw-full" name="description" label={t('知识库描述')} rules={[{ required: true, whitespace: true }]}><Input.TextArea rows={2} maxLength={200} showCount /></Form.Item>
            </div>
          </section>
          <section>
            <h3><BookOutlined /> {t('知识库类型')}</h3>
            <Form.Item name="type" noStyle><Radio.Group className="kw-types">
              {types.map(([type, description, icon]) => <Radio.Button value={type} key={type}><span className="kw-type-icon">{icon}</span>
                <span><strong>{t(type)}</strong><small>{t(description)}</small></span><CheckCircleFilled className="kw-checked" /></Radio.Button>)}
            </Radio.Group></Form.Item>
          </section>
          <section><h3><SettingOutlined /> {t('配置设置')}</h3>{processingFields()}</section>
        </>}
        {step === 1 && <section><h3><SettingOutlined /> {t('数据处理配置')}</h3>{processingFields()}<Alert type="info" message={t('当前可保存分片配置')} showIcon /></section>}
        {step === 2 && <section><h3><BookOutlined /> {t('访问权限')}</h3>
          <Alert type="info" message={t('知识库沿用当前工作区的访问权限')} showIcon />
        </section>}
        {step === 3 && <section><h3><CheckCircleFilled /> {t('确认创建')}</h3>
          <dl className="kw-summary">{[
            ['知识库名称', data.name], ['所属业务', t(data.business)], ['知识库描述', data.description], ['知识库类型', t(data.type)],
            ['Embedding 模型', data.retrieval === 'keyword' ? t('knowledgeIndex.keyword') : embeddingOptions.find(option => option.value === data.embedding)?.label ?? '—'],
            ['默认分片策略', t(data.strategy)], ['分片大小', data.size],
            ['分片重叠', data.overlap],
          ].map(([label, value]) => <div key={label}><dt>{t(String(label))}</dt><dd>{value}</dd></div>)}</dl>
        </section>}
        {action.error && <Alert type="error" message={action.error} showIcon />}
        <footer>
          <Button disabled={action.busy} onClick={onCancel}>{t('取消')}</Button>
          {step > 0 && <Button disabled={action.busy} onClick={() => setStep(step - 1)}>{t('上一步')}</Button>}
          <Button type="primary" htmlType="submit" loading={action.busy} icon={<ArrowRightOutlined />} iconPlacement="end">
            {step === steps.length - 1 ? t('确认创建') : t('下一步·{{step}}', { step: t(steps[step + 1]) })}
          </Button>
        </footer>
      </Form>
      <aside className="kd-panel kw-guide">
        <h3><BookOutlined /> {t('创建向导')}</h3>
        <Steps orientation="vertical" current={step} items={steps.map((title, i) => ({ title: t(title), description: t(advice[i]) }))} />
        <div className="kw-tips"><h4><InfoCircleOutlined /> {t('提示')}</h4><ul>
          {['创建后可通过文档导入上传企业知识文件', '根据业务场景选择合适的知识库类型', 'Embedding 模型影响知识向量化效果', '分片策略影响检索的准确性与召回效果'].map(item => <li key={item}>{t(item)}</li>)}
        </ul></div>
      </aside>
    </div>
  </div>;
}
