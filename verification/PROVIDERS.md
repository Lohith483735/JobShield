# Verification, privacy and safety

External requests are off by default. Set JOBSHIELD_ONLINE=1 before starting Streamlit. Each scanner checks for an exact employer directory match and chooses the first eligible public domain, preferring recruiter email over website and skipping known public mail providers. Review the named services and public values and explicitly allow lookup for that scan. Leave the box unchecked for local analysis. Changed inputs clear consent. Keep confidential internal domains out of the selection. No API key, paid provider, message body, file, URL path, credentials, local part of an email or free-form job text is required by any adapter.

| Source | Network input | Interpretation |
|---|---|---|
| [GLEIF](https://www.gleif.org/en/lei-data/gleif-api/) | Directory legal name, up to ten LEI records | An exact legal name supports company existence. Multiple exact records or inexact results require review. No match does not exclude a lawful business. |
| [Greenhouse](https://developers.greenhouse.io/job-board.html) | Fixed public [Cloudflare](https://www.cloudflare.com/careers/jobs/) board | Matching runs locally by title and identifier, plus location, employment type, publication date and description if present. The list often lacks description, type and posting date. No vacancy proves sender identity. |
| [Google DNS](https://developers.google.com/speed/public-dns/docs/doh/json) | Selected registrable domain, A and MX queries | Positive answers show infrastructure only. Null MX and missing answers do not prove fraud. Subdomain-specific mail routes can differ. |
| [Verisign RDAP](https://www.verisign.com/news-insights/registration-data-access-protocol/help/) | Public .com or .net name | Only a matching registered name with a dated registration event yields age. Other suffixes remain unavailable. |
| [Infosys](https://www.infosys.com/careers/apply/recruitment-fraud-alert.html) and [Cloudflare](https://www.cloudflare.com/careers/jobs/) | Local reference directory | Known domain comparison, subdomains and fuzzy lookalike checks. No employer-site crawl. Other employers require manual checking. |
| [PIB](https://www.pib.gov.in/PressReleasePage.aspx?PRID=2260999&lang=2&reg=3) | Local comparison of two documented campaign names | The linked notice needs manual comparison. A similar name is only a lead. |
| [MCA](https://www.mca.gov.in/) and [I4C](https://cybercrime.gov.in/Webform/suspect_search_repository.aspx) | Manual only | Use appropriate direct access. No scraping, automated CAPTCHA interaction or automatic accusation. |

[Google Safe Browsing](https://developers.google.com/safe-browsing/terms) and [VirusTotal](https://docs.virustotal.com/reference/public-vs-premium-api) have usage and sharing restrictions. Their lookups are unavailable here. A full URL can include secrets. No reputation requests or submissions are made. Disposable email lists were omitted because an authoritative licensed list was unavailable.

## Threat boundaries

Only static HTTPS provider hosts are allowed. The adapter validates resolved addresses and connects to a selected public IP with hostname verification, SNI and a trusted CA bundle. Redirects, cookies, ambient proxies, remote suffix updates and automatic client retries are disabled. Connect and read timeouts, one delayed transient retry, response type and size checks and no retry on HTTP 429 bound routine failure. OS resolver timing can exceed those timeouts. Providers see the network address and approved query values. A registered domain can itself contain personal data. Review it before opting in.

Remote fields are compared as data. Links shown by the app come from approved endpoint templates or fixed official references. A check records source, reason, category, limitation and time. Manual or failed checks have no invented retrieval time. Reports can contain approved public lookup names in source links. Check before sharing.

Private SQLite history keeps only scan metadata and fixed indicator names. The original schema is unchanged. The app rejects non-loopback binding, unfamiliar host headers and common proxy-forwarding headers. Do not publish through tunnels or reverse proxies. There is no account isolation. Shared machines require separate OS profiles and private databases. Files are limited and parsed locally, but malicious compressed documents can consume resources. Isolated workers, authentication and deployment security review remain necessary for internet use.

## Reproducible checks

The [live log](../evaluation/live_check.json) shows public checks on 22 December 2026, separate from deterministic tests. Cloudflare's exact legal name matched, a generic Software Engineer query returned a possible opening, and example.com returned an A record and dated registry record without usable MX. They are separate test inputs, with no implied relationship between them.

To extend the directory, independently verify the employer domain and ATS ownership, add a reviewed mapping in providers.py, add the fixed endpoint and parser, and update consent, PDF allowlist and mock tests. Never derive an HTTP destination from a submission.