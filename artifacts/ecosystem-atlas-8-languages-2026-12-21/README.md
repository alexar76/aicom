# Ecosystem atlas in eight languages, live on 2026-12-21

The owner asked to give the ecosystem landing its own language addresses and to add Portuguese (Brazil), Japanese and
German to the five existing languages.

## What went live (19:30 UTC)

- Code: main c51669b40, built from `scripts/github-io/`.
- Host: factory-vps. `/var/www/ecosystem.modelmarket.dev` now points to `/var/www/ecosystem-atlas8-20261221`. That
  folder is a copy of the previous target, `/var/www/ecosystem-doors-20261113` from 12-02, with main's
  `scripts/github-io/` copied over it.
- Changes on the site:
  - three new pages: `/pt-br/`, `/ja/`, `/de/`;
  - the five existing language pages rebuilt with the eight-language switcher and hreflang, and with DYNAMIS and
    METIS in the project list (in main since 12-12, not live until now);
  - the inline language script fixed (missing parenthesis since 11-21);
  - the guides and the whitepaper refreshed;
  - the sitemap lists all eight languages.
- Checked after the switch: each of the seven language pages answers 200 and is byte-equal to main, with 17 hreflang
  links per page; the sitemap names `/pt-br/`, `/ja/`, `/de/`; the knowledge base answers 200. IndexNow accepted 18
  URLs.

## Left out on purpose

**The root page `/` was not changed.** It is still the older 302 KB landing ("AICOM — the open economy for autonomous
AI agents", sha256 `39b949cc…`). It is not in git in this exact form and has no hreflang. The language pages name
`/` as their English version, but `/` does not link back to them.

`scripts/github-io/README.md` and `ecosystem-landing/README.md` both name the atlas as the production homepage.
Replacing the English root page is still a visible change, so it waits for the owner's decision.

## Root page replaced (owner: «Да, заменить», 2026-12-21 19:45 UTC)

- `/` is now the atlas English page from main (`scripts/github-io/index.html`).
- The symlink points to `/var/www/ecosystem-atlas8-root-20261221`. That folder is a copy of `ecosystem-atlas8-20261221`
  with only `index.html` replaced.
- Checked after the switch:
  - `/` answers 200, is byte-equal to main and has 17 hreflang links;
  - its CSS, JS, fonts and favicon answer 200;
  - the browser console shows no errors;
  - IndexNow accepted 18 URLs.
- First visits to `/` now go to the visitor's browser language, because the redirect script works again. Search robots
  see the English page.
- The old landing stays in `/var/www/ecosystem-atlas8-20261221/index.html` and in the 12-02 folder.

## Way back

Old root page only:

```
ssh factory-vps 'ln -sfn /var/www/ecosystem-atlas8-20261221 /var/www/ecosystem.modelmarket.dev.new && mv -Tf /var/www/ecosystem.modelmarket.dev.new /var/www/ecosystem.modelmarket.dev'
```

Everything back to 12-02:

```
ssh factory-vps 'ln -sfn /var/www/ecosystem-doors-20261113 /var/www/ecosystem.modelmarket.dev.new && mv -Tf /var/www/ecosystem.modelmarket.dev.new /var/www/ecosystem.modelmarket.dev'
```
