# HISTOR 0.14.37

**`/watch` starts with what works for anyone: following servers for free.** Paste the ids of the MCP servers you use
(or the addresses of their pages on HISTOR), press one button, and get one Atom feed address and one cursor API
address with every change HISTOR records for them. No account, and nothing is stored: the list lives in the address.

The team plan follows on the same page. Its form, price and pay button are shown only where a card can be charged.
Elsewhere the page says that card payment is not open yet and that delivery to a team's own endpoint runs as a pilot.
Before this release the page showed a disabled pay button and the name of a server setting.

`GET /api/v1/watch/plan` and the refusal of `POST /api/v1/watch/subscriptions` no longer name a setting.
