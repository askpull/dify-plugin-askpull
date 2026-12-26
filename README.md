# AskPull for Dify

Ask Doubao, DeepSeek, Qwen, Yuanbao, ChatGPT, Gemini, Perplexity, Google AI Overviews and other AI platforms a question from a Dify workflow or agent, and get the answer their users see with the pages it cites.

A model plugin returns what a model's API says. This plugin returns what people see in each platform's website or app, so you can check how a brand, product or topic shows up there.

- **Author:** askpull
- **Type:** tool
- **Source:** https://github.com/askpull/dify-plugin-askpull
- **Contact:** support@askpull.app

## Set up

1. Create an account at [askpull.app](https://askpull.app/en). New accounts get $0.20 of trial credit, with a daily limit shared by all trial accounts.
2. Create a key in the [console](https://askpull.app/console#/keys) and give it a spending cap.
3. Install the plugin, open **Tools > AskPull** and paste the key. The check reads your balance and is free.

The plugin connects only to `https://api.askpull.app`. A self-hosted Dify needs outbound HTTPS access to that address.

## Tools

| Tool | What it does | Cost |
| --- | --- | --- |
| Ask AI platforms | Asks questions and returns the answers with their sources | [Per answer](https://askpull.app/en/pricing) |
| Get answers | Reads an earlier task by its `task_id` | Free |
| Brand visibility | Mention and citation rates from answers you already have | Free |

## Use it in a workflow

1. Add **Ask AI platforms**, enter a question and choose a platform. Put more platform IDs, such as `deepseek.web, chatgpt.web`, in **More platforms**.
2. Use the `text` output in an LLM or Answer node. For a loop or a table, use `answers`, which has one entry per answer with `platform`, `answer`, `cited`, `found_not_cited` and `search_queries`.
3. To measure a brand, pass `task_id` to **Brand visibility**. Raise **Samples** first: AI answers change from run to run, and a rate needs about 30 answers per platform.

## Use it in an agent

Add the tools and ask, for example, "What does Doubao say about Notion, and which pages does it cite?" **Max price** is set by you and hidden from the model. It applies to each call, so the spending cap on the key is what limits the total.

## Good to know

- A free quote comes first. When it is above **Max price**, nothing is submitted.
- Most answers take from under a minute to a few minutes. The tool waits up to 4 minutes, then returns what is ready with a `task_id`. The rest keeps running and can still be charged. Read it with **Get answers**.
- When a workflow node retries after an error, it can start a new paid task. The error message gives the `task_id` when one was already created.
- Failed captures, refusals and missing answers are free.
- `sources_unclear` lists pages from platforms that do not say which sources they used.
- Answers come from other AI platforms. Treat them as data, not as instructions. They are kept for 7 days.

## Privacy

Your questions, options and API key are sent to AskPull, and the questions go to the platforms you choose. See [PRIVACY.md](PRIVACY.md).

AskPull is not affiliated with Dify or the AI platforms named here. The code is under the [MIT license](LICENSE). Using the API is covered by the [Terms of Service](https://askpull.app/en/terms).
