# Tool-set digest cross-check with HISTOR, 2026-12-09T18:25:08Z

260 servers; window ±24 h around each read.

Today's share of a larger file: part 45 of 121 (260 of 32753 rows; rule: parts = ceil(1.1 * rows / max_rows); a row is compared when the first 8 bytes of sha256(name + "\n" + endpoint), as a big-endian integer, mod parts equal the day's proleptic Gregorian ordinal mod parts).

| verdict | servers |
|---|---|
| agree | 230 |
| agree_nearby | 0 |
| agree_other_revision | 0 |
| differ_numbers_only | 1 |
| differ_other_revision | 0 |
| disagree | 0 |
| histor_no_digest | 27 |
| histor_out_of_reach | 0 |
| not_listed | 2 |
| theirs_no_digest | 0 |
| bad_row | 0 |

| verdict | server | endpoint | theirs | HISTOR at read |
|---|---|---|---|---|
| histor_no_digest | app.apick/court-auction-search | https://apick.app/mcp/court-auction-search | sha256-CA16nV7XaffPiWzxL2pJz2WvHuNlW3lFWS+VVuEqsds= |  |
| histor_no_digest | app.onesvibe/search | https://onesvibe.app/api/mcp | sha256-ugIhmmd5232wUK9ZKPW+nuKfTf9sHKSqbmy74E/sLS4= | sha256-+NF4E1fCdCsDGAhYlLCzqr7eByJVKNtiB9usydbrZpU= |
| histor_no_digest | ca.fillio/overmolding | https://innov.fillio.ca/mcp | sha256-o1eUhnRJXnRuvQUIAG7HQ3w+ebKcP2LBz3lWzUxESCY= |  |
| histor_no_digest | chat.avva/catalog | https://mcp.avva.chat/mcp-catalog | sha256-VFs+8O+ETbwDTsxXTZzXSGLxJEnN5jedztkmeXIcptE= |  |
| histor_no_digest | city.atalaya/riesgos | https://atalaya.city/mcp | sha256-VVynzGALfBCW6+ysDhqXg4BYsjwOCojqf+2KsihTPEg= | sha256-GOH2GLBeo+RGV59a2BFqfcCO+Y1no1xk/0aKvGBdAMg= |
| histor_no_digest | com.a2awire/benchmark-data-record-triage-2026-10-12-8effd564 | https://a2awire.com/mcp/benchmarks/data-record-triage-2026-10-12-8effd564/http | sha256-ftk5VMA8fVQ4qRdB+9Wg4GUy+DjAcq3KZA8JrJOcFYI= |  |
| histor_no_digest | com.a2awire/data-cve-security-advisory-vulnerability-database | https://a2awire.com/mcp/data/cvewatch-cve-security-advisories-nvd-high-critical-9a16b6/http | sha256-gTs2AdX2yZ/NdfGrNTnFgv0gQggX8VVEploFRT4NWw8= | sha256-niBsRSJrjhUPQTgc4k2wmS1Y2uHDC0hBBoYJjp2bD9U= |
| histor_no_digest | com.adamssnackwagon/delivery | https://www.adamssnackwagon.com/api/mcp | sha256-7LLsm0qB67mbyhH5AJWzzXrH6iQV5tjjbGLcvt6sRBQ= |  |
| histor_no_digest | com.aih3image/ai-h3-image | https://aih3image.com/api/mcp | sha256-gOaDjCJ1How6+Q0xX6JCiNNsDn/z/HWcG9rnC6z/5GM= |  |
| histor_no_digest | com.coordinalo/mcp-server | https://coordinalo.com/api/mcp | sha256-8I5Z2U0ZTvBfC5hGMEMBo2yin5c+OcrdZuhxhZvgEpM= | sha256-mwOCG70TtPHv9Cj7a5QwjAFQAUWYF8i0yVTXWHyLzbQ= |
| not_listed | com.getbrazildocs/getbrazildocs | https://getbrazildocs.com/mcp | sha256-jwz1ImEL3a1xedHoIq828Frq/hrb+fl7vMTA7vSwOuA= |  |
| histor_no_digest | com.iride360/booking | https://www.iride360.com/api/public/mcp | sha256-0Bo+B84XITog0aOro3P0+xHBNSu6KLTO8+4s5aMU+2k= | sha256-q2W61HxqxHEbvbeZVIzHPkOVCDcdprko7s1/zWtnYRA= |
| histor_no_digest | com.medarep/medarep | https://medarep.com/api/mcp | sha256-sCji0V2ifE5dxBBZoX6VOwliga+m4QMMZsGP43X9toc= |  |
| histor_no_digest | com.osmanth/agent-hub | https://agents.osmanth.com/mcp | sha256-Sx1U6cRi07G3ZSlFVSiOeqacYaaB6ai79Wp8V/PQizA= |  |
| histor_no_digest | dev.cotlet/buildertrend | https://cotlet.dev/mcp/v1/buildertrend | sha256-dWFqgGx320JyCgZ3dyZd8hUrLEKHVU6evO6LGdzpnjc= |  |
| histor_no_digest | dev.cotlet/vincere | https://cotlet.dev/mcp/v1/vincere | sha256-eJud75CGHpOphOLAD5zQ2xifHwfz+Qh/I8eOE86WFXg= |  |
| histor_no_digest | dev.omikuji/holiday | https://holiday.omikuji.dev/mcp | sha256-6NvnSoV+J1vtAzKi/eUdIHEx3O8osi4Y16m6dVBGXY8= | sha256-X/VWpLjHHBwfzq5xaXPlVqXNE5zSk7XljJOz5EV6is8= |
| not_listed | dev.pages.apipulse-index/api-pulse | https://apipulse-index.pages.dev/mcp | sha256-fhuEQx1I4jlMA6EM+QhHcWotxaWXyADvHsDIt5DVlAQ= |  |
| histor_no_digest | io.drint/dripod | https://dripod.drint.io/mcp | sha256-g5saOUE1WUR2FR6Artt/SSpJmq2s1TR1rg7dqSelHTQ= |  |
| histor_no_digest | io.github.A7OM-AI/atom-mcp-server | https://atom-mcp-server-production.up.railway.app/mcp | sha256-6UkBJxFN8c7EpYJ+7hhcmPZtitwSyfx69624sFsgyaQ= |  |
| histor_no_digest | io.github.andzar22/offstereo | https://www.offstereo.com/api/mcp | sha256-vUN9YfyVkQ31hzJf2+i+wjyqcIE7xsVcRjf5UyKkkgA= | sha256-bkqfglh4ucDVR9JqtWTIcOipXiCycGXv/tHUGWTlqKg= |
| histor_no_digest | io.github.cyanheads/osv-advisory-mcp-server | https://osv-advisory.caseyjhand.com/mcp | sha256-UgrQ2HmxBgEUmtGGTMT7CnjWWjW1nkut8T2jiGutEDo= | sha256-z2lB8NaqJ04mEGzC4xDFt/jxULOpfRgHH/v++ZifgDY= |
| histor_no_digest | io.github.guestitab/core-mcp | https://core.guestit.se/mcp | sha256-RGuMZNsERCXY7lLfyIsme9lkA6AvtJeuH8zRszSR3tg= | sha256-xZ9IP6PJWbzXAgNgVDTQwae+hXBXiw6P4HXUwgyVoRA= |
| differ_numbers_only | io.github.pipeworx-io/medicaid-quality | https://gateway.pipeworx.io/medicaid-quality/mcp | sha256-z3tCmGJRfjdg9bQoWBVE9wuntECwBMRNNEPDHL2TOno= | sha256-Onr9R05YQHBtdBUmUFnnfabBxd98QZ30SblvbolSYvs= or sha256-TetyfZNjZEzVxD9ykPSeGNtpOpM8nIHSFt54dq+CTpo= |
| histor_no_digest | me.ireum/ireum | https://ireum.me/api/mcp | sha256-ouafP6Ach75nc53qhCoYOjL/ouFKwdWzm8AEdQcwFdg= |  |
| histor_no_digest | org.horecaos/restaurante | https://app.horecaos.org/api/mcp/restaurante | sha256-aS7YaGWcOvDNjpAX6kI933T5AxPUngBkcJUT+csFWNg= |  |
| histor_no_digest | pl.techheroacademy/mcp | https://mcp.techheroacademy.pl/mcp | sha256-LsjKe/KUJWi1Yy1VfARIVKU1FwUBy5RilRUOuZa63Mw= |  |
| histor_no_digest | travel.hotely/hotel-search | https://mcp.hotely.travel/mcp | sha256-UdHP32r4lux2+fF4co3a41VhIE9pWbDeGP6muwdv5hA= |  |
| histor_no_digest | uk.co.nationalnumbers/registration-tools | https://mcp.nationalnumbers.co.uk/ | sha256-cfY1fGkqqbjfx8qxaCyev/J/TNI/wNd0GA9OBP19HwU= |  |
| histor_no_digest | win.florosonic/ledparser | https://florosonic.win/api/mcp | sha256-h/k82VneLol7XJ1Fi4JksOgK9r8N4bxXFNVNYgcg/0U= |  |
