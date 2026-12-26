# Privacy

This plugin connects your Dify workspace to the AskPull API at `https://api.askpull.app`.

## What the plugin sends

- **Ask AI platforms:** your questions, the platforms you choose, the number of samples, and the country, region and deep thinking options.
- **Get answers:** the task ID.
- **Brand visibility:** task IDs, the brand name, and the aliases, websites and competitors you enter.
- **Every request:** your AskPull API key, over HTTPS, to identify your account.

It does not send your Dify account, conversation history, files, or anything else from your workspace. Do not put secrets or sensitive personal data in a question.

## What the plugin stores

The plugin itself stores and logs nothing. Dify stores your API key as an encrypted credential and keeps tool inputs and outputs in its own logs.

## What AskPull does with it

- Submitted questions go to the selected AI platform through a third-party service provider or an official API, depending on the platform. Some providers may process data outside your country or region.
- Metaso creates a public page for each answer, with the question and the answer, that anyone with the link can open.
- Questions and answers are cleared after 7 days. Usage and billing records are kept for reconciliation.

The full policy is at https://askpull.app/privacy. To access, correct or delete your data, write to support@askpull.app.
