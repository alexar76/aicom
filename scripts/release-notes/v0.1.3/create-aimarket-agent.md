# create-aimarket-agent 0.1.3: a generated project can publish itself

```bash
uvx create-aimarket-agent my-agent --kind data-provider --metis    # Python
npx create-aimarket-agent my-agent                                 # TypeScript, Node.js 22+
```

A generated project ran and passed its tests, and the way to a hub ended there: its README pointed to `aimarket publish`,
a command of the hub package that needs an operator's token. Both flavours now carry the way themselves.

- `make policy` / `npm run hub:policy` reads from the hub what it asks of a seller, with no account: the collateral,
  whether responses must be signed, how many publishes an hour. With `AIMARKET_API_KEY` set it also shows your account.
- `make publish-dry-run` / `npm run hub:dry-run` prints the exact request and lists everything that would stop it.
- `make publish` / `npm run hub:publish` registers the capability for the account that owns the key and writes that
  account into `capability.json` as `publisher_id` (the manifest said `community`, which a hub refuses for an ordinary key).
- No command moves money. With collateral missing, `publish` stops, says how much, and links the guide. The key is read
  from the environment or `.env`, goes in one header to the hub you named, is never printed, and no redirect is followed
  with it.
- The READMEs said the npm generator was not published. It has been on npm since 27 December 2026.

Full list: [CHANGELOG.md](https://github.com/alexar76/create-aimarket-agent/blob/main/CHANGELOG.md).
