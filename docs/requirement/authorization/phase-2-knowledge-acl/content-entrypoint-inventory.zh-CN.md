# 知识内容入口清单 · Wiki 工作区

[完整英文清单](content-entrypoint-inventory.md#wiki-workspace-routes)

下列路由依赖是第一层检查。读取页面还会校验引用来源的版本和内容摘要。受保护来源需要文档访问权限，检索还需检查搜索权限。相关行为见 Wiki 服务及 backend/tests/test_wiki_m2.py 和 backend/tests/test_wiki_m6.py。

| 注册接口 | 权限与范围 |
|---|---|
| `workspace GET /knowledge-workspace/libraries/{kid}/wiki wiki_config` | KnowledgeBrowse。检查知识库范围。 |
| `workspace PUT /knowledge-workspace/libraries/{kid}/wiki configure_wiki` | KnowledgeManage。检查知识库范围。 |
| `workspace GET /knowledge-workspace/libraries/{kid}/wiki/pages wiki_pages` | KnowledgeBrowse。仅展示有效期内的当前发布版本。 |
| `workspace GET /knowledge-workspace/libraries/{kid}/wiki/drafts wiki_drafts` | KnowledgeManage。重新校验页面依据。 |
| `workspace POST /knowledge-workspace/libraries/{kid}/wiki/pages create_wiki_page` | KnowledgeManage。重新校验页面依据。 |
| `workspace GET /knowledge-workspace/libraries/{kid}/wiki/pages/{pid} wiki_page` | KnowledgeBrowse。仅展示有效期内的当前发布版本。 |
| `workspace GET /knowledge-workspace/libraries/{kid}/wiki/pages/{pid}/draft wiki_head` | KnowledgeManage。重新校验页面依据。 |
| `workspace PUT /knowledge-workspace/libraries/{kid}/wiki/pages/{pid}/draft save_wiki_page` | KnowledgeManage。重新校验页面依据。 |
| `workspace GET /knowledge-workspace/libraries/{kid}/wiki/pages/{pid}/versions/{version} wiki_version` | KnowledgeManage。重新校验页面依据。 |
| `workspace POST /knowledge-workspace/libraries/{kid}/wiki/pages/{pid}/publish publish_wiki_page` | KnowledgePublish。重新校验页面依据。 |
| `workspace GET /knowledge-workspace/libraries/{kid}/wiki/pages/{pid}/versions wiki_versions` | KnowledgeManage。重新校验页面依据。 |
| `workspace GET /knowledge-workspace/libraries/{kid}/wiki/jobs wiki_jobs` | KnowledgeManage。限定在当前知识库的构建任务内。 |
| `workspace POST /knowledge-workspace/libraries/{kid}/wiki/jobs build_wiki` | KnowledgeManage。限定在当前知识库的构建任务内。 |
| `workspace POST /knowledge-workspace/libraries/{kid}/wiki/jobs/{jid}/cancel cancel_wiki` | KnowledgeManage。限定在当前知识库的构建任务内。 |
| `workspace POST /knowledge-workspace/libraries/{kid}/wiki/search wiki_test_search` | KnowledgeManage。检查已发布依据的搜索权限。 |
| `workspace POST /knowledge-workspace/libraries/{kid}/wiki/synthesize wiki_synthesize` | KnowledgeManage + ModelInvoke。确认模型调用并校验来源。 |
| `workspace GET /knowledge-workspace/libraries/{kid}/wiki/profiles wiki_profiles` | KnowledgeManage + ModelInvoke + ModelRead。列出符合条件的模型方案。 |
| `workspace GET /knowledge-workspace/libraries/{kid}/wiki/health wiki_health` | KnowledgeManage。仅检查可见页面的最新版本。 |
| `workspace POST /knowledge-workspace/libraries/{kid}/wiki/pages/{pid}/review wiki_review` | KnowledgePublish。重新校验页面依据。 |
