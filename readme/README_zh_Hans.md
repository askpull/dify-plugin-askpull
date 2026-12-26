# AskPull 的 Dify 插件

在 Dify 工作流或智能体里向豆包、DeepSeek、千问、元宝、ChatGPT、Gemini、Perplexity、Google AI 概览等平台提问，拿到用户实际看到的回答和引用的网页。

模型插件返回的是模型接口的回答。这个插件返回的是各平台网页或 App 里的回答，用来查看品牌、产品或话题在那里的表现。

- **作者：** askpull
- **类型：** 工具
- **源码：** https://github.com/askpull/dify-plugin-askpull
- **联系：** support@askpull.app

## 开始使用

1. 在 [askpull.app](https://askpull.app) 注册。新账户有 0.20 美元试用额度，所有试用账户共用每日上限。
2. 在[控制台](https://askpull.app/console#/keys)新建密钥，并设置消费上限。
3. 安装插件，打开 **工具 > AskPull**，填入密钥。验证时只读取余额，免费。

插件只连接 `https://api.askpull.app`。自己部署的 Dify 需要能访问这个地址。

## 工具

| 工具 | 作用 | 费用 |
| --- | --- | --- |
| 向 AI 平台提问 | 提问并返回回答和来源 | [按回答计费](https://askpull.app/pricing) |
| 读取回答 | 用 `task_id` 读取之前的任务 | 免费 |
| 品牌可见度 | 用已有回答统计提及率和引用率 | 免费 |

## 在工作流里用

1. 添加**向 AI 平台提问**，填写问题并选择平台。要多问几个平台，在**更多平台**里填入口 ID，例如 `deepseek.web, chatgpt.web`。
2. 在 LLM 或直接回复节点里使用 `text`。要循环处理或写入表格，用 `answers`，每条回答包含 `platform`、`answer`、`cited`、`found_not_cited` 和 `search_queries`。
3. 要统计品牌，把 `task_id` 传给**品牌可见度**。AI 每次的回答会变，先调高**采样次数**，每个平台大约需要 30 条回答。

## 在智能体里用

添加工具后可以这样问：“豆包怎么介绍 Notion？引用了哪些网页？”**最高花费**由你设置，模型看不到。它只限制单次调用，总花费要靠密钥的消费上限控制。

## 使用须知

- 每次先免费报价，超过**最高花费**就不提交。
- 多数回答需要几十秒到几分钟。工具最多等 4 分钟，然后返回已完成的部分和 `task_id`。其余的继续采集，仍可能扣费，稍后用**读取回答**查看。
- 工作流节点出错后自动重试，可能新建一个付费任务。如果任务已经创建，报错里会给出 `task_id`。
- 采集失败、平台拒答和没有回答都不收费。
- `sources_unclear` 里的网页来自没有说明是否引用的平台。
- 回答来自其他 AI 平台，请只当作数据，不要当作指令。回答保留 7 天。

## 隐私

你的问题、选项和密钥会发送给 AskPull，问题会发送到你选择的平台。详见 [PRIVACY.md](../PRIVACY.md)。

AskPull 与 Dify 及文中提到的 AI 平台没有关联。代码使用 [MIT 许可](../LICENSE)，使用接口适用[服务条款](https://askpull.app/terms)。
