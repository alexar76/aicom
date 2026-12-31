# Japan eSIM guide placement

Proposed publisher: The Not So Innocents Abroad. Its Japan connectivity guide already explains which travel tasks use mobile data. An embed fits just below its data-use section. Editorial acceptance and placement are pending. [Guide](https://www.thenotsoinnocentsabroad.com/blog/staying-connected-in-japan-sim-card-pocket-wi-fi-or-esim) · [Editorial contact](https://www.thenotsoinnocentsabroad.com/contact)

- [Preview the embed with Japan selected](https://modelmarket.dev/services/embed/esim?country=japan&from=widget-not-so-innocents-japan).
- [Direct link if the publisher cannot embed an iframe](https://modelmarket.dev/services/esim/japan?from=widget-not-so-innocents-japan).

```html
<iframe title="Compare eSIMs for Japan and plan your data"
  src="https://modelmarket.dev/services/embed/esim?country=japan&amp;from=widget-not-so-innocents-japan"
  loading="lazy" width="100%" height="300"></iframe>
```

The embed opens the comparison and its data planner after a click. ModelMarket may earn a commission on Atli purchases. Tutu links identify ModelMarket as the source. Placement attribution stays on ModelMarket. The seller link uses the normal partner parameters.

In the funnel, filter `channel=widget-not-so-innocents-japan`, area `travel`. `via=widget` distinguishes clicks from the embed. Track actual estimates and seller clicks after browser filtering. Seller clicks alone cannot establish purchases.

Local verification covered 296 rendered pages, the localized embeds, a browser handoff to the comparison and the placement label through estimate and seller events. All 21 selected Python tests passed.

Production runs the widget and funnel files from `5d7b09c6ca2e2df42ae3e531ca2e8e0d0da1724f`. All 18 affected files matched the preceding `main` build before rollout and the expected new checksums afterward. The live embed markup and script also matched the staged output. Chromium opened the live widget from a different origin, selected Japan and followed the link with `from=widget` and the guide's `ch` parameter. The smoke check intercepted quote and analytics calls. The rollout kit and original bytes are in `/root/japan-widget-placement-20261226.XbMMNV/` on factory-vps.
