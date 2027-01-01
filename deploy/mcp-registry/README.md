# Official MCP registry entries under dev.modelmarket/*

The okx-a2mcp gateway (`okx-a2mcp/src/mcp/`) publishes its remote servers to
registry.modelcontextprotocol.io using HTTP domain authentication for modelmarket.dev.
`https://modelmarket.dev/.well-known/mcp-registry-auth` holds the public half of an Ed25519 key that
lives only in `/opt/mcp-registry/key.pem` on the apex host (factory-vps), next to `mcp-publisher` v1.8.1.

Publish a new version (bump `version` first), on the apex host:

    cd /opt/mcp-registry
    PK=$(openssl pkey -in key.pem -noout -text | grep -A3 "priv:" | tail -n +2 | tr -d " :\n")
    HOME=/opt/mcp-registry ./mcp-publisher login http --domain modelmarket.dev --private-key "$PK"; unset PK
    HOME=/opt/mcp-registry ./mcp-publisher publish <dir>/server.json

## Connection guides published on 2027-01-01

The [published entries and checks](../../artifacts/outside-signals-2027-01-01-growth/production/README.md) for SYMMARTYS, EMPORION, weather, domains and MCP security point to a profile section under `/tools/mcp`. EMPORION remains deprecated and keeps its original remote URL. Its guide and copied configuration use SYMMARTYS. Existing directory records can still link to `/tools/`, which also links to these sections.

Each registry version needs a signed declaration carrying that version. Verify the served declaration against the domain record and the live tool list before publishing. Retain the by-hash URLs referenced by earlier versions. A new EMPORION version defaults to active, so restore its deprecation message and verify the resulting status.

For a local check run `node okx-a2mcp/scripts/check-guides.mjs` from the monorepo with Playwright and Chromium installed. It exercises both configuration formats, URL and request copy, and a sample VAT call through a test hub. Check the recipient's actual MCP client separately if confirming installation.

The gateway's local `/tools/mcp/_counters` groups guide events by profile, source, action and client family. For example, `symmartys:guide:atlas:copy-config` records a successful clipboard write with an L’Atlas referrer. Without a referrer, tagged links use `registry` or `registry-emporion`. Other sources include `atlas-emporion`, `tools` and `direct`. Opens count fragment visits, including navigation within the guide. Copies count browser clipboard success only. Sample calls have a separate `sample-ok`, `sample-error` or `sample-capacity` outcome. The existing demand exporter keeps the counters across restarts. Configured own addresses and recognizable automated clients are excluded. Source tags are hints. These totals cannot identify unique installations or tie a later client call to a particular visitor.

### MCP Security 1.0.12

The sixth tool, `histor_changes_by_date`, accepts one server, a UTC range and optional exact tool and field filters. [Connect and try the example](https://modelmarket.dev/tools/mcp?from=registry#security). [Evidence and coverage](../../histor/docs/changes-by-date.md#find-the-edit-to-one-tool) describe what the response means.

Old tools-index links now offer direct JSON copy. Referrer labels include `stork`, `contextdog` and their `-emporion` variants. A full listing path can select the corresponding guide. An origin alone cannot identify the listing. Directory caches refresh independently of the official registry.
