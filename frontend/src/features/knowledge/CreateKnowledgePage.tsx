import { useState } from 'react';
import { ArrowLeftOutlined, ArrowRightOutlined, BookOutlined, CheckCircleFilled, CodeOutlined, FileTextOutlined, InfoCircleOutlined, QuestionCircleOutlined, SettingOutlined } from '@ant-design/icons';
import { Button, Checkbox, Form, Input, InputNumber, Radio, Select, Steps } from 'antd';
import { t } from '../../i18n';
import './knowledge-create.css';

export interface KnowledgeDraft {
  name: string;
  business: string;
  description: string;
  type: string;
}

interface CreateKnowledgePageProps {
  onCancel: () => void;
  onCreate: (draft: KnowledgeDraft) => void;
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
  name: '产品知识库',
  business: '客户服务',
  description: '用于管理公司产品介绍、功能说明、使用指南、常见问题、版本更新等资料，为 AI 客服提供准确的产品知识支持。',
  type: types[0][0],
  embedding: 'bge-large-zh-v1.5',
  strategy: '智能分片（自动识别标题与段落）',
  size: 800,
  overlap: 100,
  retrieval: ['向量检索', '关键词检索', '混合检索'],
  rerank: 'bge-reranker-v2-m3',
  indexing: '自动索引（导入后立即处理）',
  access: '当前业务',
};

export function CreateKnowledgePage({ onCancel, onCreate }: CreateKnowledgePageProps) {
  const [step, setStep] = useState(0);
  const [form] = Form.useForm<typeof defaults>();
  const data: typeof defaults = form.getFieldsValue(true);

  function processingFields() {
    return <div className="kw-grid">
      <div>
        <Form.Item name="embedding" label={t('Embedding 模型')} rules={[{ required: true }]}><Select options={options(['bge-large-zh-v1.5', 'bge-m3'])} /></Form.Item>
        <Form.Item name="strategy" label={t('默认分片策略')} rules={[{ required: true }]}><Select options={options([defaults.strategy, '固定长度分片', '按段落分片'])} /></Form.Item>
        <Form.Item name="size" label={t('分片大小')} rules={[{ required: true }]}><InputNumber min={1} suffix="Token" /></Form.Item>
        <Form.Item name="overlap" label={t('分片重叠')} rules={[{ required: true }]}><InputNumber min={0} suffix="Token" /></Form.Item>
      </div>
      <div>
        <Form.Item name="retrieval" label={t('检索方式')}><Checkbox.Group options={options(defaults.retrieval)} /></Form.Item>
        <Form.Item name="rerank" label={t('重排序模型')}><Select allowClear options={options(['bge-reranker-v2-m3', 'bge-reranker-large'])} /></Form.Item>
        <Form.Item name="indexing" label={t('索引方式')}><Radio.Group options={options([defaults.indexing, '手动索引（导入后由人工触发）'])} /></Form.Item>
      </div>
    </div>;
  }

  return <div className="kw-page">
    <div className="kw-top">
      <div><Button icon={<ArrowLeftOutlined />} aria-label={t('返回')} onClick={onCancel} /><h2>{t('创建知识库')}</h2></div>
      <Steps current={step} items={steps.map(title => ({ title: t(title) }))} />
    </div>
    <div className="kw-layout">
      <Form form={form} className="kd-panel kw-form" initialValues={defaults} layout="horizontal"
        onFinish={() => {
          if (step < steps.length - 1) { setStep(step + 1); return; }
          const { name, business, description, type } = form.getFieldsValue(true);
          onCreate({ name: name.trim(), business, description: description.trim(), type });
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
        {step === 1 && <section><h3><SettingOutlined /> {t('数据处理配置')}</h3>{processingFields()}</section>}
        {step === 2 && <section><h3><BookOutlined /> {t('访问权限')}</h3>
          <Form.Item name="access" label={t('可见范围')}><Radio.Group options={options(['当前业务', '全体成员', '仅创建者'])} /></Form.Item>
        </section>}
        {step === 3 && <section><h3><CheckCircleFilled /> {t('确认创建')}</h3>
          <dl className="kw-summary">{[
            ['知识库名称', data.name], ['所属业务', t(data.business)], ['知识库描述', data.description], ['知识库类型', t(data.type)],
            ['Embedding 模型', data.embedding], ['默认分片策略', t(data.strategy)], ['分片大小', data.size],
            ['分片重叠', data.overlap], ['检索方式', data.retrieval.map(value => t(value)).join('、')], ['重排序模型', data.rerank ?? '—'],
            ['索引方式', t(data.indexing)], ['访问权限', t(data.access)],
          ].map(([label, value]) => <div key={label}><dt>{t(String(label))}</dt><dd>{value}</dd></div>)}</dl>
        </section>}
        <footer>
          <Button onClick={onCancel}>{t('取消')}</Button>
          {step > 0 && <Button onClick={() => setStep(step - 1)}>{t('上一步')}</Button>}
          <Button type="primary" htmlType="submit" icon={<ArrowRightOutlined />} iconPlacement="end">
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
