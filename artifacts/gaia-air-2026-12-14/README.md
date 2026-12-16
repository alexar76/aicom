# GAIA and ATLAS source coverage, 14 December 2026

All times are UTC. [Rollout measurements](rollout.json) and [dependency checks](dependencies.json) contain the aggregate evidence. No signing material or raw production logs are included.

## Reproduction and changes

The GAIA call journal from 16:15:01 to 16:42:22 contained 27 Safecast failures in 73 calls and 16 ČHMÚ failures in 30 calls. These counts include application errors delivered with HTTP 200.

* Safecast timed out 26 times. One additional archive request overlapped an unfinished read. Old first-page requests for Denver, Chornobyl and Bangkok returned 280 CPM records dated 2051 or 2080. The relay now uses [Safecast request filters](https://github.com/Safecast/safecastapi/blob/master/app/controllers/measurements_controller.rb), shares first-page checks, fixes the time window for pagination, and validates timestamps, values and locations locally. Recent queries prefer seven days and fall back to the configured window on an empty page. The default remains 30 days. Melbourne and Adelaide retain their archive semantics and a 20-second read deadline.
* At 16:29 the [ČHMÚ CSV](https://opendata.chmi.cz/air_quality/now/data/airquality_1h_avg_CZ.csv) still held observations from 05:00. At 16:30 the provider published observations for 15:00, restoring 14 stations before deployment. All 15 identifiers matched [ČHMÚ metadata](https://opendata.chmi.cz/air_quality/now/metadata/metadata.json). Praha 4-Libuš had no operational value for 40288. A single bounded refresh now covers the entire mesh, including missing and stale rows. The six-hour limit is enforced again at read time.
* ATLAS accepts short pauses for the corresponding source only. The hint may expire between fleet polls. An expired hint never supplies a measurement. A refreshed snapshot can change from checking coverage to no measurements or to a valid reading.

## Release and verification

GAIA 0.6.0 came from main at 2ca5c95f1, ATLAS 0.5.2 from 3db28bedf. The later GAIA commit did not change ATLAS. Comparison covered 118 tracked GAIA and core files and 127 ATLAS files. Only the three files recorded in the release changes differed. Image checks also covered the remaining deployment files, package contents, configuration and pip consistency. Package versions were unchanged. Full test results were 1,184 passed for GAIA and 843 passed with eight skipped for ATLAS.

The original GAIA container stopped at the start of the switch at 16:45:11. GAIA became ready at 16:47:23. The gateway logged 56 invoke responses with HTTP 502 during the switch. The first ATLAS preflight stopped before replacing anything because the previous snapshot was stale. After recovery the ATLAS switch took 54.76 seconds. One GAIA invoke ended with HTTP 499 during the ATLAS switch. There were no invoke 504 responses in this window. Health samples marked 200_not_ready received HTTP 200 before the service reported readiness. Pre-restart counters reset as expected. Two public checks after startup saw two additional fleet polls with zero new errors.

Both original images and volumes remain available. Detached rollback copies 9cc75e7fb094 and c47b23f23fda carry no Compose labels. Database checks covered the GAIA database and four ATLAS databases.

Before and after the switch, isolated adapter checks used temporary signing keys and real source responses. Both returned eight Safecast readings including the two archives, and 14 ČHMÚ readings from one CSV. All 22 signatures verified. Denver, Chornobyl, Vancouver, Honolulu, Bangkok and Los Angeles had no recent CPM within the configured area. Praha 4-Libuš lacked PM2.5. All 29 public ATLAS card requests returned HTTP 200. Twenty-two contained readings. The other seven showed an empty or refreshing state.

During the transition, the old ATLAS requested Denver once and got an empty response. From 16:49:47 through 16:53:51 the GAIA journal recorded 15 successful Safecast and 14 successful ČHMÚ calls with no failures for these sources. The corresponding edge window through 16:53:52 had 253 invoke responses, all HTTP 200. These are short observation windows of different lengths and include verification traffic. A quiet source remains unavailable until it publishes valid data.

Public OSV PyPI and Vulnesis data matched none of 89 installed Python package instances (67 distinct name/version pairs). This comparison excludes operating system packages and private advisory sources. The Gitea push also passed the repository's Vulnetix-class and Semgrep checks.
