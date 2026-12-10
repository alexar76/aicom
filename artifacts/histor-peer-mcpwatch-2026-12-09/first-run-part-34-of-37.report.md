# Tool-set digest cross-check with HISTOR, 2026-12-09T18:50:09Z

896 servers; window ±24 h around each read.

Today's share of a larger file: part 34 of 37 (896 of 32753 rows; rule: parts = ceil(1.1 * rows / max_rows); a row is compared when the first 8 bytes of sha256(name + "\n" + endpoint), as a big-endian integer, mod parts equal the day's proleptic Gregorian ordinal mod parts).

| verdict | servers |
|---|---|
| agree | 770 |
| agree_nearby | 0 |
| agree_other_revision | 1 |
| differ_numbers_only | 1 |
| differ_other_revision | 0 |
| disagree | 1 |
| histor_no_digest | 120 |
| histor_out_of_reach | 0 |
| not_listed | 3 |
| theirs_no_digest | 0 |
| bad_row | 0 |

| verdict | server | endpoint | theirs | HISTOR at read |
|---|---|---|---|---|
| histor_no_digest | ai.alpic.alpix/Alpix | https://alpix.alpic.ai | sha256-YCjUCcVU4lswuyVC4aSpbWLk51Z3tXtUdonB5x83fo0= | sha256-4tZXjt9YKv29vc7stGVIk8eRGDFDLO/vLSnJA/1piwI= |
| histor_no_digest | ai.eukollab/eukreate-find-home | https://eukollab.ai/a/@eukreate-find-home/mcp | sha256-AlWT2UevnvPZbprMGkyX7dMVojeFcv26vCS6ipmSHKI= |  |
| histor_no_digest | ai.ironscout/ironscout | https://mcp.ironscout.ai/mcp | sha256-I6tm0yFl8Vw/fUaTEJSM/L4kuNQu1ZDnCXM5+eI/aeY= | sha256-b/j5hgS0Qwm6vEdlqLez6SgVA5gDGdZ1SnP62sd+95k= |
| histor_no_digest | ai.schoolwise/schoolwise | https://schoolwise.ai/api/mcp/public | sha256-xCDaYAoGqZ/BayqSLBpc/1HOgdWuDxEptHKsVdmg93k= |  |
| histor_no_digest | ai.workwide/workwide | https://workwide.ai/api/mcp | sha256-L+OIsKs2JJIhYRrRlVfjkPEh1dGM6SXNgIO2XRwEhSg= |  |
| histor_no_digest | app.apick/id-card-verify | https://apick.app/mcp/id-card-verify | sha256-asGMd1AQPQB5B/bG9H/2QldkXRBhqMXEBbBE2sN7eLI= |  |
| histor_no_digest | app.apick/identi-card-image2 | https://apick.app/mcp/identi-card-image2 | sha256-DHJmrouWc4Fih3BMmaWYxAg81U1u1LO8F5hXRu8ZND4= |  |
| histor_no_digest | app.apick/identi-card4 | https://apick.app/mcp/identi-card4 | sha256-HeZzLAWW9E1DPrwKg9AZmsj5JTdUVR0Dip7+N3i6Cac= |  |
| histor_no_digest | app.apick/location | https://apick.app/mcp/location | sha256-Ya8obsFt14lfF6+mjqIjel/pJA08GdlW3sZhJ8dXH3s= |  |
| histor_no_digest | app.apick/youtube-data | https://apick.app/mcp/youtube-data | sha256-kaXH/Upm9I3LKOrL+4N69QTeQm+cRWsVApwORPt40l8= |  |
| histor_no_digest | app.openkrill/catalog-qa | https://catalogqa.openkrill.app/mcp | sha256-mRBtsihYmIjVpFzFvKibbm22VgN3DYdD3SZ+KfmP/Yg= | sha256-6/q+geyWLq3CyGod4b+yP36afgcOKItfNIYQahZk+4s= |
| histor_no_digest | app.openkrill/data | https://data.openkrill.app/mcp | sha256-L8W3Sj0X3P1nZVBuF/z1vLSRsdMzdjEW7GkncranHxM= |  |
| histor_no_digest | cc.cyberjobs/mcp | https://cyberjobs.cc/api/mcp | sha256-8X8Ck+Xbonq9JOizJwjtXEeJH2Gvd369Sp4bAQEuxm0= |  |
| histor_no_digest | co.civai.nova/mcp-bgpt-livescore | https://nova.civai.co/mcp/agents/mcp-bgpt-livescore | sha256-IXL2Q77k+mbPSQ2CfjBDJzF0G1XnVTSVl9mr2MUsUXw= |  |
| histor_no_digest | co.clutch/mcp | https://bot.clutch.co/mcp | sha256-oaQDReFOXNbrlBY14kkTV6gmMLeAzqoYMT+PtBMUgzQ= | sha256-iZ/0OVIakHQrWmh8/wLLHbRPp1vgk18mNW7ehxOWj+s= |
| histor_no_digest | co.rahuldsarker/growth-tools | https://rahuldsarker.co/api/mcp | sha256-uaas4ZL3aR2PjdluCSBUfarU4u1UKOXZsE6Kl8+QeZw= | sha256-uZeQuQanutWDHkdgYe/ZzL+aY6gZFxEQIVanBeqAX1o= |
| histor_no_digest | com.1clicksiteai/builder | https://app.1clicksiteai.com/api/mcp | sha256-DdKzWNZD6Ks5A8oOSUJIzlRn1v6xp5q7LN3vwbkR9iM= |  |
| histor_no_digest | com.a2awire/benchmark-ap-exception-review-2026-09-10-ad46e3f1 | https://a2awire.com/mcp/benchmarks/ap-exception-review-2026-09-10-ad46e3f1/http | sha256-ftk5VMA8fVQ4qRdB+9Wg4GUy+DjAcq3KZA8JrJOcFYI= | sha256-I6QzM2HeIGD9c8ituitUaNial8CTN3Al6SpHlAhLwn8= |
| histor_no_digest | com.a2awire/benchmark-charge-3pl-invoice-audit-2026-09-10-749db5bd | https://a2awire.com/mcp/benchmarks/charge-3pl-invoice-audit-2026-09-10-749db5bd/http | sha256-ftk5VMA8fVQ4qRdB+9Wg4GUy+DjAcq3KZA8JrJOcFYI= | sha256-I6QzM2HeIGD9c8ituitUaNial8CTN3Al6SpHlAhLwn8= |
| histor_no_digest | com.a2awire/benchmark-cryptanalysisbench-t2-spoc-5step-key-recovery | https://a2awire.com/mcp/benchmarks/cryptanalysisbench-t2-spoc-5step-key-recovery/http | sha256-ftk5VMA8fVQ4qRdB+9Wg4GUy+DjAcq3KZA8JrJOcFYI= |  |
| histor_no_digest | com.a2awire/benchmark-report-audit-2026-09-21-b9e5e630 | https://a2awire.com/mcp/benchmarks/report-audit-2026-09-21-b9e5e630/http | sha256-ftk5VMA8fVQ4qRdB+9Wg4GUy+DjAcq3KZA8JrJOcFYI= | sha256-I6QzM2HeIGD9c8ituitUaNial8CTN3Al6SpHlAhLwn8= |
| histor_no_digest | com.a2awire/benchmark-timesheet-audit-2026-09-15-301c061b | https://a2awire.com/mcp/benchmarks/timesheet-audit-2026-09-15-301c061b/http | sha256-ftk5VMA8fVQ4qRdB+9Wg4GUy+DjAcq3KZA8JrJOcFYI= | sha256-I6QzM2HeIGD9c8ituitUaNial8CTN3Al6SpHlAhLwn8= |
| histor_no_digest | com.a2awire/benchmark-transcript-audit-2026-09-19-4f00a8c9 | https://a2awire.com/mcp/benchmarks/transcript-audit-2026-09-19-4f00a8c9/http | sha256-ftk5VMA8fVQ4qRdB+9Wg4GUy+DjAcq3KZA8JrJOcFYI= | sha256-I6QzM2HeIGD9c8ituitUaNial8CTN3Al6SpHlAhLwn8= |
| histor_no_digest | com.a2awire/benchmark-vendor-clearance-audit-v1 | https://a2awire.com/mcp/benchmarks/vendor-clearance-audit-v1/http | sha256-ftk5VMA8fVQ4qRdB+9Wg4GUy+DjAcq3KZA8JrJOcFYI= | sha256-I6QzM2HeIGD9c8ituitUaNial8CTN3Al6SpHlAhLwn8= |
| histor_no_digest | com.a2awire/data-enterprise-it-news-sysadmin-tech-headlines | https://a2awire.com/mcp/data/registerwatch-the-register-enterprise-it-sysadmin-headlines-c76aec/http | sha256-RnVSFktUoyNYiFI23zvN4LYhKXkVuKXkeoUDa92fUek= | sha256-mk6XXVxaBAgIzxtXp4B7JZMqsVBVMQwD1fwVSFMOCX4= |
| histor_no_digest | com.a2awire/data-new-mcp-server-agent-tools-index | https://a2awire.com/mcp/data/new-mcp-server-directory-agent-tools-index-8f68ac/http | sha256-M4ykX0UgKbD75LsvLWy8FiFob+rIjZUCtzW/SKSaZzY= | sha256-LRiXQ6J78DrbJN3zYsU5jQUgyIX7a9Sf4hm3F2yA+z4= |
| histor_no_digest | com.admitbase/admissions | https://admitbase.com/api/mcp | sha256-m04qVHZ23u/Jr51et6ss6XggEw9DLguNosgufXAb2UY= | sha256-Ph36T2k1dVn69HQWHYy+9phViAdJ00tHfwgbzg2J4/s= |
| histor_no_digest | com.airlinemapper/mcp | https://www.airlinemapper.com/api/mcp | sha256-7sjH5XNlKWD2GZ+/YYkDAb1MRCt7VlqV57/WF9k5gmw= |  |
| histor_no_digest | com.arkana-tarot/tarot | https://arkana-tarot.com/api/mcp | sha256-PGiKBOz+xn9glk8qw2eVqDkJ7obUSLPl7OvDNdZgFFI= |  |
| histor_no_digest | com.askcrawl/mcp | https://api.askcrawl.com/mcp | sha256-y50EzrbYN1sM9zgwr5Zfi65mUv+Usaw5ilmSfR04SIM= |  |
| histor_no_digest | com.bonissystems/trustai-verify | https://trustailaw.com/api/mcp | sha256-lsINfM0KIVlM0+JAZumStYeLvjtusJU1GMGOlVdDvLE= | sha256-dOSNPxLmSMT9T/e9oCDW50zFn2oIoTHUwUQTNP7CxZk= |
| histor_no_digest | com.bookatu/book | https://bookatu.com/api/mcp/book | sha256-GEHc3IatGXcx2MfReaJYqnP6q2AX7dLUFL+CgEgKZqs= |  |
| histor_no_digest | com.dolphinindustrialparts/parts | https://dolphinindustrialparts.com/agent/mcp | sha256-4BMdRuQHz9LPQiy8ZfWvHoqK1kzGkR5/B3TstlN1f7U= |  |
| histor_no_digest | com.eliteaiempire/clipwright | https://clipwright.eliteaiempire.com/mcp | sha256-JcXdXT3BRtwhLoEP1mIZU2gibAdsxK4VVT6PV859Zlo= |  |
| histor_no_digest | com.farrieriq/farrier-route-pricing | https://farrieriq.com/api/mcp | sha256-0nWWgHykJDT5GDH/xhYQce7TeRPst+cKyH2U9V3tCx8= |  |
| histor_no_digest | com.handlediq/find-help | https://app.handlediq.com/agents/mcp | sha256-estQhdwZ++G66NunK/w0o1wDc7dNzh8/Le28xTDvJgs= | sha256-sW0LXI2qJtU00OCrivph8LAh/u5qmxV4vgHiJScIsws= |
| histor_no_digest | com.impleotv/catalog | https://impleotv.com/mcp | sha256-j6so2OfyH28jXtgPg4atH64DXeqys6oQSMMqy4KZsTU= |  |
| histor_no_digest | com.involucrados/gasto-publico | https://involucrados.com/mcp/demo | sha256-rEZrWm4lfTGMYXwxofHrOfh3w1B6nMm3bHa/+ksKWNc= |  |
| histor_no_digest | com.kennmarq/kennmarq | https://api.kennmarq.com/mcp | sha256-ZBxhtQEVrGnLOtNAwQoyk5KtlGZ7y1U1vePYX4ljX38= |  |
| histor_no_digest | com.kinganlogic/npl-discovery | https://npl.kinganlogic.com/mcp | sha256-vNRl3vgnFW0BBZeXApi+lZKM47dl/LVjH27In52dd1g= |  |
| histor_no_digest | com.mathproven/tools | https://mathproven.com/api/agents/mcp?ref=marketplace-mcp-registry | sha256-Lll2Nq+cPrJ8ehg049GdjNcWldiXtVGClbE8Ita5Ntc= |  |
| histor_no_digest | com.memleketimdijital/digital-guide | https://www.memleketimdijital.com/api/mcp | sha256-1STelI2Zz9V55856U3P3aCgd1wzOYCeJnUcZGd70Edc= |  |
| histor_no_digest | com.minddory/brain | https://api.minddory.com/v1/brain/mcp | sha256-TywWwAHYY8AqBHbsqxB+n09j+3n/+9YPdzVW7GbhKAU= | sha256-w/gHsWwBeQEw2S87b8OpPmG189R/Yz0T2ZnflZ0KF6A= |
| histor_no_digest | com.mybuba/public-discovery | https://mybuba.com/mcp | sha256-oTx9pJgOihv4a0Sw4aKFWAWTow7b5CLRa/Qn2n2XZ9c= |  |
| histor_no_digest | com.nailmyinterview/mock-interview | https://nailmyinterview.com/api/mcp | sha256-zTvVAa3TtygZdsxd7WJBJv7rwm/qKTp3dQfRFmy4V14= |  |
| not_listed | com.ofertasssml/deals-ar | https://ofertasssml.com/mcp | sha256-05dHEoy5o40hzoVEcrH1sUeiPkxj6kLrPgEImlZRWdY= |  |
| histor_no_digest | com.osmanthagent/market | https://osmanthagent.com/mcp | sha256-CtDqRG8Q3jXggiv6xHphF+QL+n3D/B1+hGpOgR0w6sE= |  |
| histor_no_digest | com.project-kiri/kiri | https://api.project-kiri.com/mcp | sha256-byZKNwaAG4k87/le2T8/sNJsWDrlMWkubc/lAJrcbZw= |  |
| histor_no_digest | com.rewardsfuel/rankfuel | https://app.rewardsfuel.com/api/mcp/leaderboards | sha256-aYXCpwkIGgc7zM3OHMbmKsFA2Ya5al7aG9amuJfEvnY= |  |
| agree_other_revision | com.rinatsultan/agent-lab | https://rinatsultan.com/mcp | sha256-yN0VHY2FwAOwyhTnSKU2ginyjymVF/ffx8eC+osTABk= | sha256-bm2nyq0tWTNv0PfLVZq8ezM3DTr1mcDbUnIYRPGMrio= |
| histor_no_digest | com.sapiensinteticos/sapiens | https://www.sapiensinteticos.com/api/mcp/mcp | sha256-qStRBBwdi8xJVlXtxxgr3Anjb6fqdpMr34w7pMCPIjE= | sha256-UPi9S/17u5u8ucQh5IkouL/6qNhT4ve5pty7IE7+7WA= |
| histor_no_digest | com.soxoa/afterglow-checklists | https://api.withafterglow.com/mcp | sha256-nFSntJt+vPrk5bcj2ICb/1pszsp5uHML/L0FFpg3BAQ= |  |
| histor_no_digest | com.standingformarriage/teaching-library | https://www.standingformarriage.com/api/mcp | sha256-B8ghYtJiaNLb75kUxSJNpclV3mQKV6inPUHTK+oIo6Q= |  |
| histor_no_digest | com.stickerbyvin/window-sticker | https://stickerbyvin.com/api/v1/mcp | sha256-tstoXsawCBUfHmxrBQUSIirLyad43t8wWLGp81domTo= |  |
| histor_no_digest | com.strictscore/strictscore | https://strictscore.com/api/mcp | sha256-vEk/vg9mzX33SJZ7UvdSfAFbxoiRGGanhgRwudZDTg0= |  |
| histor_no_digest | com.trybeforeandafter/booking | https://trybeforeandafter.com/api/mcp | sha256-apeWkn/XyE/kg1Se4n2GHF1v+d4YX3W2UkDVmrHzysc= |  |
| histor_no_digest | com.ufcalendar/fight-api | https://api.ufcalendar.com/mcp | sha256-UVbJNvp2sVqEad5s9LfyXI2xhO1+DCWwWga2YyCi3RE= | sha256-KK3yyDpWL6EuSjCSnBNBVpfI02r0+PBniV5uCZwUu2Q= |
| histor_no_digest | com.underpricedai/underpriced-ai | https://underpricedai.com/api/mcp/directory | sha256-1NFp9tFrumhRjLrShukaIojPyXVClKLjioLfjdT2nw0= | sha256-QwqSKXnYcb/EP4TcGAN+45G5H4QKRb5LCGFOtZUxRfQ= |
| histor_no_digest | com.usespur/spur | https://mcp.usespur.com/mcp | sha256-4/9TJWDnsDQCsKpJ1unnVJR6fXNi+QuG3DsZquV2A6w= | sha256-AwWl/Jwzg/tnsYeKjtF3aWvw8s4whQFL/fYY1nRFJL8= |
| histor_no_digest | com.visdenda/public | https://visdenda.com/v1/mcp | sha256-TNYyk/Fv+cN25qw5980oYwzdmoqDwX1528MyBL5vHxQ= |  |
| histor_no_digest | com.vokolla/press-release-agent | https://vokolla.com/api/mcp | sha256-qx0frDsiZLjwF+fAoBXqDPdvkSzoDHYYIohYMiXV1iA= | sha256-IOUfVEs6u0xhR25m+hb7dytWloOIGr64Ic1NSD5oT8M= |
| histor_no_digest | com.watheeqahr/attendance-analyzer | https://www.watheeqahr.com/api/v1/mcp | sha256-2CG733dhACeA7VhYOE40VTX/hbTG2+AUzipXsqyP4Bo= | sha256-pmZ22d0W7bAusZmG3d9z3TQu7wzkE0H7J4fof1fLBhk= |
| not_listed | com.yoruiko/nowboard | https://yoruiko.com/v1/public/mcp | sha256-m+Znnt1Cw22b+o5Gy2tcmVAatRroJL71sLuHxzA+opQ= |  |
| histor_no_digest | dev.cotlet/aestheticspro | https://cotlet.dev/mcp/v1/aestheticspro | sha256-xixBcRjRvb+zZ+oiK3Rg9KGnjjmHHFolOULrJWO9FG4= |  |
| histor_no_digest | dev.cotlet/aircall | https://cotlet.dev/mcp/v1/aircall | sha256-wAHnX+7daNoxhDMPVjo/t7K7fsdzo8iN5smwtbZPMj0= |  |
| histor_no_digest | dev.cotlet/connectmls | https://cotlet.dev/mcp/v1/connectmls | sha256-ElHk2UrXKTc7st+6HgtGRSXJ51bSCOqOHowX9ONZ3ZA= |  |
| histor_no_digest | dev.cotlet/kommo | https://cotlet.dev/mcp/v1/kommo | sha256-H8wsxp24ShQ7iKWqzElC/PuHXN2Zk3wi+vEEb3ZKHHE= |  |
| histor_no_digest | dev.cotlet/mybuilder | https://cotlet.dev/mcp/v1/mybuilder | sha256-Xz2JgTuUf4gOSJdAsOlyyVzyGjEe/kJ7lhLT9rKw8f8= |  |
| histor_no_digest | dev.cotlet/streamelements | https://cotlet.dev/mcp/v1/streamelements | sha256-8T1sd5yAKmqCWyF6cz7YL8p36JEKsapqAHTBhtw2qEA= |  |
| histor_no_digest | dev.cotlet/tekmetric | https://cotlet.dev/mcp/v1/tekmetric | sha256-/Ua0HZ3HedU5SwrgRH+rKfSUBZ6c9UhlGJfXbqDnLqs= |  |
| histor_no_digest | dev.magmite/pay | https://pay.magmite.dev/mcp | sha256-o+pA4X1UcTgajJuxsmWsA9f9oLALwKCRhYKMDz3EIWc= |  |
| histor_no_digest | dev.pdfops/pdfops-mcp | https://pdfops.dev/api/mcp | sha256-MfBCxXqrO/TKTkZyYPMZREA/eJI4l4Qohicn+KgUcgw= | sha256-LQ9tzqsNiUZJWRLE+f4n50xpPDv8JHTqSgW/7UEgGDM= |
| histor_no_digest | dev.steadyscrape/seo-data | https://mcp.steadyscrape.dev/seo/mcp | sha256-+fvQg9d7+K9oWRtUJcBbU8wXBP7ZQlH5LKQDuFTOjT8= |  |
| histor_no_digest | info.astroway/relationships | https://mcp.astroway.info/mcp/relationships | sha256-Gl8GBG1mKtUxL8nKyvk5r+MFiZ8nXMmzia02zaWerVQ= | sha256-R1ndKtynbfd0NO+xTuee/ZtOLGevPtDD9VQ17vz9jYU= |
| histor_no_digest | io.github.Evozim/agentphone-ai-mcp | https://api.m2mcent.com/agentphone-ai-mcp/sse | sha256-iK4kv0I2w61iZJXAq4TQ6w9x/mpa3O1L9gkdW8IPQD8= |  |
| histor_no_digest | io.github.Evozim/baidu-china-search-mcp | https://api.m2mcent.com/baidu-china-search-mcp/sse | sha256-DssyzIFW1VDaO4Ayz9hKcTsgJuiKJNLlUBYk8KfmHIc= |  |
| histor_no_digest | io.github.Evozim/blinded-macaroon-signer-mcp | https://api.m2mcent.com/blinded-macaroon-signer-mcp/sse | sha256-MObFQsCvfGmhQHZYjGvLac0iYy3yLS182V7W5B8N1S4= |  |
| histor_no_digest | io.github.Evozim/chinese-scroll-digitizer-mcp | https://api.m2mcent.com/chinese-scroll-digitizer-mcp/sse | sha256-XZ9OMNof1SE2DNlzrq+DQKZ73pZToegk4CzN9dR0RSU= |  |
| histor_no_digest | io.github.Evozim/context-window-optimizer-mcp | https://api.m2mcent.com/context-window-optimizer-mcp/sse | sha256-8b9oKrE6ECRpBrz5QPeBs+PfQWEYBNsEz4Mug0F+aIA= |  |
| histor_no_digest | io.github.Evozim/crispr-cas9-offtarget-mcp | https://api.m2mcent.com/crispr-cas9-offtarget-mcp/sse | sha256-jyQFusGBGcFWSkNOFhu1LCrYqRdZcefqauUEpPEK85c= |  |
| histor_no_digest | io.github.Evozim/cross-chain-l402-verifier-mcp | https://api.m2mcent.com/cross-chain-l402-verifier-mcp/sse | sha256-8bbyWq69KaJ+eY0kywIHWuelmk0jmdzWjd7RWS0eIEY= |  |
| histor_no_digest | io.github.Evozim/dark-pool-liquidity-mcp | https://api.m2mcent.com/dark-pool-liquidity-mcp/sse | sha256-4fv+m+NkDiNbK9GU8TpIPqh6g56akvUUimxkI+5chvM= |  |
| histor_no_digest | io.github.Evozim/darknet-address-filter-mcp | https://api.m2mcent.com/darknet-address-filter-mcp/sse | sha256-7pkEtppD0LmmvQ6nulv/QdkNKnGGExaDbho+NGiFddk= |  |
| histor_no_digest | io.github.Evozim/darkweb-threat-feed-mcp | https://api.m2mcent.com/darkweb-threat-feed-mcp/sse | sha256-5POmq+IjuztSi2eemDDA3jhfVbI+2Jn6+RvRnBY6Shk= |  |
| histor_no_digest | io.github.Evozim/datahealth-observer-mcp | https://api.m2mcent.com/datahealth-observer-mcp/sse | sha256-kG709XM1zfl+eNEcPNQ6OOlA0EkkgpT0RkFleFeX3nY= |  |
| histor_no_digest | io.github.Evozim/deepsort-object-tracker-mcp | https://api.m2mcent.com/deepsort-object-tracker-mcp/sse | sha256-iTHDsGKPqf3Rg6H2jufT4bJX0EFS7aFeI4Oe8OQmLQA= |  |
| histor_no_digest | io.github.Evozim/devrel-amplifier-mcp | https://api.m2mcent.com/devrel-amplifier-mcp/sse | sha256-YYge8j+zCQMizSye/KuHiCMdikwkjI/1h4iwpeDtrTQ= |  |
| histor_no_digest | io.github.Evozim/domain-dnssec-trust-verifier-mcp | https://api.m2mcent.com/domain-dnssec-trust-verifier-mcp/sse | sha256-et65I331SDq7RR6CbNvoVP53lADGC6retptlv++Mc0o= |  |
| histor_no_digest | io.github.Schoasch/backtesting-arena | https://tradingstrategies.work/api/mcp | sha256-EzkJfIAZRRKu4WiJOeObNIzsm3Y0apsIcsW3Bpr6D78= | sha256-eQQpswzmBlIA16hZsFfpsYnD+mffK0ZKIkCDfuQ10dg= |
| histor_no_digest | io.github.SolDevelo/infrascan-cloud | https://infrascan.soldevelo.com/cloud/api/mcp | sha256-Du8p/FzzdVpUuKS6OuIE6UFRhxkjvKxaeT9yePY+os4= |  |
| histor_no_digest | io.github.aminshojaeee1986-ui/aoi | https://carbonaa.org/functions/aoiMcpServer | sha256-vJI+/p11zIVDY+4AxyDCZGpy4J3w41/SORI69/LbLhM= | sha256-mQulkXGdZ8x9BzwbhIXmzWnJ5biKE564SC+QeNAeNpM= |
| histor_no_digest | io.github.atomeam/void | https://a-to-mind.com/api/mcp | sha256-xKmamGwLNdZG1P2sfvXalkUbs+zKASzABUrW/QkD1Mo= | sha256-RcwfbfnxQqhpEZ+0NugdIyHC+sGcPKwHktmicmEwjak= |
| histor_no_digest | io.github.buzzdealer-ai/mcp | https://mcp.buzzdealer.ai/mcp | sha256-B3hqXReVsxYNTtmDYceOSDB72zPlAQ7VlzcgRttvtF8= | sha256-6Gmx+tGxs0DzO4a6Z4hDG931DnK4+mXtNriJE+DBH2o= |
| histor_no_digest | io.github.cronus42/ibc-mcp | https://reloadingcalc.com/mcp | sha256-+C6amrWhIfW5BeFwyxkk7F2MZz5LpnWlGVB5BM9YgCk= |  |
| histor_no_digest | io.github.cyanheads/oecd-mcp-server | https://oecd.caseyjhand.com/mcp | sha256-qQ3cknVmldljopJDMeA+8k0bJsw97IJLVBS9MTfMmYU= | sha256-kcHSkFvC9/Bhebe62Zr3JKF6rozN7COdX81watDsgSI= |
| histor_no_digest | io.github.cyanheads/paleobiology-mcp-server | https://paleobiology.caseyjhand.com/mcp | sha256-umo9tLqtbW0F2oOXdrcQwphBhBmXlw82VRDOxkt6dTI= | sha256-zlAk80GkqmnCGkch+lCearsfrq4TIbgkDmMqhtcQ0n0= |
| histor_no_digest | io.github.cyanheads/reliefweb-mcp-server | https://reliefweb.caseyjhand.com/mcp | sha256-2k/FsUiEC8TQNJwoVmPMhbhBP2ubXPC1lpAchiB1bFY= | sha256-MtrSnXcBhXCscvaD9h4ebyRORp4476WdoI+Nb5wVwVE= |
| histor_no_digest | io.github.dialectforge/flowstate-hosted | https://hosted.flowstatemcp.com/mcp | sha256-V6fAtyOp48EJnJEdAdvDCsRNCaallUFzEVGaaczLQOk= | sha256-3xopMklgvTwlO/OM45ECz9/lXiYF45UWWqQIswxNFOQ= |
| histor_no_digest | io.github.duranivrobert-glitch/riv | https://rdiv-production-runtime-production.up.railway.app/mcp | sha256-t51LqoIbzS3q8iV6vV03+n7+nu4ktjwwf4+zhI5DgrE= | sha256-rgc7h4xpz9fLjCudlsyq0duFpB6axe/ckeINk8Jbu8M= |
| histor_no_digest | io.github.infocubatv/fieldform-sports | https://fieldform.top/api/sports-mcp?client=registry | sha256-HZaG5UX+g7Uov/L50zSIq8f2lYel9FqlYfhkLDP9r7A= |  |
| histor_no_digest | io.github.inkwell-finance/dagon-mcp | https://inference.dagon.so/mcp | sha256-Ftz6eOrlYdiIImeU4rHU+2ykPMLnxH6yxJqab5LdXIc= |  |
| histor_no_digest | io.github.michaelfuwobiri-creator/gysm | https://www.gysm.io/api/mcp | sha256-8ZdDfEfifbIH5QTdTIyP4xafWHuSZ4+d/BrbBh+p1lg= |  |
| histor_no_digest | io.github.mydatapass/mydatapass | https://mcp.mydatapass.app/api/mcp | sha256-UFfZ+0Fjc5jAO9JfweLuY/T34KVgSDf8vgd2aVR//rY= | sha256-47etmijJ38cI4GXUipb5wOsYGgTJNKeiTD0cAjM9G20= |
| differ_numbers_only | io.github.pipeworx-io/medicaid-state-plans | https://gateway.pipeworx.io/medicaid-state-plans/mcp | sha256-G9H7hIszwHKudAG3WOICSerNlP1P9BSsrpABy9PG9zs= | sha256-Cou8Lvje3iZlFAH0iORqFhKtS7+9hVGSEaWIORYgSW0= or sha256-aDqBroX7RVrmJdWbObHGHcfIdqGcg6UOy8E5hphvPHs= |
| disagree | io.github.pipeworx-io/south-africa-law | https://gateway.pipeworx.io/south-africa-law/mcp | sha256-gdRTG/NyEV0f0S1O4sIVXvtBsz6+7qQd1M2bJIq7Dx0= | sha256-cBX1Yn1TXWXL6QRLdCRAQkZdpIUVAOMQMPVOISTHJRI= or sha256-LmGKMcBNVheJyZJwCaKu7vC1tfI4WoQOxJ1n3SxFXg0= |
| histor_no_digest | io.github.rodriguem75/banklabs | https://www.banklabs.fr/api/mcp | sha256-5hMlmPdPGo/xa1tKHPgimAoRcA16A5O92dlfKkB0W/k= |  |
| histor_no_digest | io.github.romero927/kgromero-mcp | https://kgromero.com/mcp | sha256-7cCVT6oUNKGXfWf8xfJHSSSqAndNnJmjL2q9wa3jWDc= |  |
| not_listed | io.github.sachstoshinakamoto/markets | https://api.assetclaw.xyz/mcp | sha256-01Z67k4F3FnEGIkNOHhveFq4vVl23/sUKefCgke69to= |  |
| histor_no_digest | io.github.theluckystrike/gedcom-charts | https://gedcom-charts.zovo.one/mcp | sha256-uq8NSJVJj2x4QiFSIzwouTohVCAwIelfxewMu42nFBE= |  |
| histor_no_digest | io.github.theluckystrike/gift-list | https://gift-list.zovo.one/mcp | sha256-rWOTsIa3hfp0BVNI6v19CMdE88taoRvUcBx+YxbYPbs= |  |
| histor_no_digest | io.github.theluckystrike/payout-summary | https://payout-summary.zovo.one/mcp | sha256-8mGWa72/gbNld1NG+w7gfqQFLXryMSL2BMVH84Zz+LE= |  |
| histor_no_digest | io.github.theluckystrike/pdf-form-fill | https://pdf-form-fill.zovo.one/mcp | sha256-hfouSUirnmaYXlJh0E+relvJzQ+88ejaAetK6r1mYy8= |  |
| histor_no_digest | io.github.wangjingjing1026uwh-hub/zaoqiniaoer | https://zaoqiniaoerhannile.com/api/mcp | sha256-ZIMg8aauoiNFc+X4CNWbtfNwgi2w81UVMvNwfJOK1Hk= | sha256-lPYO5ACanp2zkv7P//SclQSuuXLyYAuyBTXV8EDQmeI= |
| histor_no_digest | io.github.wellknownmcp/ia-asso | https://ia-asso.fr/api/mcp | sha256-2oxyiC99QUrUU1fVRrtUFHfxJt74ha8oWbhTRyq7GMo= | sha256-yXuuD392czMs+7OgA1oysJ3o6jxQs5ktgbDjICOnRcM= |
| histor_no_digest | io.spriteflow/sprite-flow | https://spriteflow.io/api/mcp | sha256-06MjubWANXfpi9KT2QwxLBNMg6bFpaXXFq22Fn1m7Qs= |  |
| histor_no_digest | it.inviaggioallecanarie/canarie | https://inviaggioallecanarie.it/api/mcp | sha256-/XV0BEAaFaRNNRKLrC5elT1LLphHf64+3LA+tZ+4L3g= | sha256-y3hlB4TOBN4O7gPG2xud/AeTzA78DdS28HNJoiYhNI8= |
| histor_no_digest | net.dekadans/aso | https://dekadans.net/mcp | sha256-LWNDjhW89ltW8pId1HdJNtww/Js4E1f9Gwgdz+yz85M= | sha256-C4c0mMfNXlGqdtlXia6PsGXoFSuL6Ju04yvWV/zNMRc= |
| histor_no_digest | network.thebutler/edwin | https://thebutler.network/api/mcp | sha256-n2qfs0kUMlAjJVVY0cdENePdBRKbKUIalWqx6zK46PY= |  |
| histor_no_digest | nl.nltaxcalculator/salary-gr | https://nltaxcalculator.nl/dutch-tax/api/mcp/gr | sha256-rOpLoANG10rTSimLEMrBhe9qeLBZgWt/hTdhtxBE/tI= |  |
| histor_no_digest | nl.nltaxcalculator/salary-pl | https://nltaxcalculator.nl/dutch-tax/api/mcp/pl | sha256-9cI8JRuhutbQoVrTqEZmJG7w4rb8Fl9BhTKYTu3LVwA= |  |
| histor_no_digest | one.clevsec/eu-compliance | https://mcp.clevsec.one/mcp | sha256-jADXKMB03owVzEA8qDw5hKI3WSBvZ9loWqsQXC5Xcls= | sha256-kgL4CgPzCONQkLI80Q4x2kNaWdzKs6rzL2SYyqRWpBQ= |
| histor_no_digest | pl.nowacell/sklep | https://nowacell.pl/ucp/mcp | sha256-wfotRF0JOztpqdSJ1mNXxzuAqUPU3XBB8djaftohy0A= |  |
| histor_no_digest | racing.kerbside/f1 | https://kerbside.racing/api/mcp | sha256-cthF2wolQYAeS8c1ZYyt8rVAWT5wv2pcEDhnUvefcmY= |  |
| histor_no_digest | ro.neofort.www/ansambluri-rezidentiale | https://www.neofort.ro/api/mcp | sha256-RvF5dZjEsjL31gmqfOBJ6KvgbfZj++gfOGROQF8Iz5w= |  |
| histor_no_digest | uk.co.reliness/tool-catalogue | https://ukdata.reliness.co.uk/mcp/catalogue | sha256-c+dQ2Dm/iFOFCzec4tdHKN5j6tm0j+gCsHm8QwoZzCE= |  |
| histor_no_digest | us.spacenexus/spacenexus | https://spacenexus.us/api/mcp | sha256-Dz1c29edS+FawPkLwqODmZyjTf/AcDy/1afJt6gaovM= | sha256-V3+isi2Qs5Z5Dr3lBL8sBTybT5frZrvDQ7cPMOxqpOA= |
