# fix(mcp): warn when a pinned tool’s readOnlyHint changes

A server can keep a tool’s name, description, input schema and server version stable while changing `annotations.readOnlyHint`. `mcp check --live` now reports a separate `tool-change` warning showing the previous and current hint, and retains the baseline until the user reviews and accepts the change with `--accept-tools`. This follows up on [the annotation-drift example](https://github.com/runkids/skillshare/issues/789#issuecomment-6943346434) in [#789, item 1](https://github.com/runkids/skillshare/issues/789).

Pins distinguish `true`, `false` and omission. MCP defaults an omitted hint to false, so a false-to-omitted transition reports a representation change. The hint is self-reported by the server, and warnings retain the existing CLI exit behavior. Both annotation keys are read with their exact case. Explicit null and other invalid types produce a protocol error that preserves the saved baseline.

The pin file keeps version 1 and the existing definition hashes, with hints in an optional `readOnlyHints` field. Older releases continue comparing definitions. An older release’s next write drops the hints, so a later check by this release requires review and explicit acceptance again. Existing baselines without hints follow the same review path.

Validation passed on `c04d9eddd9a3554082e0a44934ae5d061d600367` with the full `make check` and `go test -race ./internal/mcp -run TestToolPin -count=1` in Linux with Go 1.26.10 and `/tmp` on tmpfs. Existing Pi lock-loss tests failed intermittently with the container’s regular `/tmp`; the same failures reproduced on clean upstream without this patch. Regression tests cover repeated drift warnings, acceptance, malformed values, exact key casing, and a legacy reader/writer round trip. Documentation and its four translations describe the behavior.

Prepared with AI assistance.
