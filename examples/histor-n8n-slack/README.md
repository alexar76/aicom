# HISTOR Watch for Slack

Turn changes to the MCP servers your team uses into a short Slack digest. Each entry says when HISTOR observed the update, how many tools were added, removed or modified, and links to the server's diff and the exact change record. Use those records to decide what to retest.

[Import workflow.json](workflow.json) · [HISTOR Watch](https://histor.modelmarket.dev/watch) · [Formguide example](https://histor.modelmarket.dev/integrations#retest)

1. Import `workflow.json` into n8n 2.43.7 or a compatible later version. In **Configure watch**, replace the example Formguide ID with one or more server IDs from `histor.modelmarket.dev/s/<id>` and set `slackChannel` to your channel ID. The workflow accepts up to 100 IDs.
2. In **Post digest to Slack**, select an n8n **Header Auth** credential with name `Authorization` and value `Bearer <your Slack bot token>`. Give the app the `chat:write` scope and add it to the destination channel. Keep the token in the credential. [Slack API guide](https://docs.slack.dev/reference/methods/chat.postMessage/)
3. Publish the workflow in n8n. The first scheduled run records the latest change ID for the chosen watch list without sending old notices. The workflow checks every 15 minutes. A change to the watch list or Slack channel starts a new baseline. Run one active copy per watch list and channel.

The workflow sends at most ten ordered changes in one message, then resumes from Slack's last accepted batch on the next run. An empty poll sends nothing. An explicit Slack rejection leaves the cursor unchanged, so the next run retries that batch. A duplicate is possible if Slack accepts a message but the response is lost, or if n8n stops before saving the cursor. Manual editor runs do not persist n8n workflow static data. [n8n workflow state documentation](https://docs.n8n.io/code/cookbook/builtin/get-workflow-static-data/)

Only names, counts, timestamps and HISTOR links go to Slack. Publisher names appear as plain text, and link previews are disabled. The links carry `utm_source=n8n`, `utm_medium=slack` and `utm_campaign=histor_watch` to distinguish visits from notifications.

## Verification

Imported and published in an isolated n8n 2.43.7 container with a shortened schedule, a synthetic baseline and the real public Formguide change `1049608`. A local Slack stub first returned `ok:false`, then `ok:true`. The next request after rejection kept cursor `1049607`, and the next request after success used `1049608`. Several empty polls sent no third message. The test verified the digest fields, tagged HISTOR links and use of an n8n credential. No real Slack channel was used in this test.
