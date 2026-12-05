# Licensing register

Original project code: MIT, by explicit owner authorization (LICENSE).
Third-party software retains its own licence. Installed dependency metadata is
captured in results/m0_remediation/dependencies.json; upstream terms have not
been independently reviewed and are not relicensed by this project.
No real dataset is approved. Yahoo Finance and yfinance are excluded until
applicable access and use terms have been verified against primary sources.
Synthetic arrays are generated locally; this does not establish rights to any
future dataset. M2 must maintain per-source licence and acquisition records.

## M2 source register, reviewed 2026-12-06

| Source | Access and retention decision | Historical limitations |
|---|---|---|
| FRED and ALFRED | API registration and a per-application key are required. The consolidated FRED Services terms restrict storage, caching, archival and incorporation into a database, including through the API. Third-party series can carry separate rights. Keep the adapter fixture-only until the required permissions and exact series are approved. [Consolidated terms](https://fred.stlouisfed.org/legal/terms/) · [API key and series rights](https://fred.stlouisfed.org/docs/api/terms_of_use.html) | The API returns real-time date intervals. Vintage dates may be reconstructed or refer to the date data first entered the archive. Date precision cannot establish intraday access. [Observations API](https://fred.stlouisfed.org/docs/api/fred/series_observations.html) · [ALFRED help](https://alfred.stlouisfed.org/help) |
| U.S. Treasury daily par yields | Public downloads and a documented unauthenticated feed. The scope is limited to the U.S. Government-produced numeric par-yield table. U.S. copyright generally excludes U.S. Government works under 17 U.S.C. §105. Keep attribution and the exact resource and retrieval receipt. No external redistribution occurred. Registry ID `us-treasury-par-yield-v1`. [Treasury archives](https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rate-archives) · [Feed](https://home.treasury.gov/treasury-daily-interest-rate-xml-feed) · [17 U.S.C. §105](https://uscode.house.gov/us/usc/t17/s105/) | Par constant-maturity yields are estimates in bond-equivalent percentage points. The downloaded table does not establish original publication timestamps or preserve earlier revisions. The adapter uses retrieval time as availability. [Treasury FAQs](https://home.treasury.gov/policy-issues/financing-the-government/interest-rate-statistics/interest-rates-frequently-asked-questions) |
| Kenneth French Data Library | Public CSV and text downloads are advertised. No dataset-specific grant to cache and redistribute the CRSP-derived series was established in the reviewed primary pages. Candidate only. [Data library](https://mba.tuck.dartmouth.edu/pages/Faculty/ken.french/data_library.html) | Some tables have periodic archive cuts. The switch from CRSP FIZ to CIZ changed return construction. A current download can revise historical values. [Historical archive example](https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/Data_Library/six_portfolios_me_inv_archive.html) |
| BEA releases | The BEA website describes its information as public domain unless otherwise stated. The API requires registration and agreement to its terms. The direct release archive is a candidate for a future timestamped GDP adapter. [Reuse FAQ](https://www.bea.gov/help/faq/147) · [API documentation](https://apps.bea.gov/API/docs/) | The release archive retains superseded publications. Each specific release and publication timestamp must be verified. [News release archive](https://www.bea.gov/news/archive) |
| Yahoo Finance | Excluded pending approval. | No acquisition or adapter. |

No live response was acquired during M2 fixture development. Test bodies use
invented values labelled synthetic. They do not reproduce any source data.
