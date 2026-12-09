# MORE editorial dashboard: data connections
 
| Source | How | Files |
|---|---|---|
| GA4 | Power BI native connector (done) | none |
| Wix CMS | Velo endpoint -> Power BI Web connector | `wix/http-functions.js`, `powerquery/fnWixCollection.pq`, `Wix_Articles.pq` |
| Patreon | Patreon API v2 inside Power Query | `powerquery/Patreon_Campaigns.pq`, `Patreon_Members.pq` |
| Search Console | Search Analytics API -> CSV | `pipeline/pull_gsc.py` |
| Instagram (Meta) | Instagram Graph API -> CSV | `pipeline/pull_meta.py` |
 
Nothing here has been run against your live accounts. The JS and Python pass syntax checks and the Instagram script passed a mocked test; the M code could not be executed outside Power BI.
 
## Power BI parameters (Home > Transform data > Manage parameters > New, all type Text)
`WixFunctionsBase` (e.g. https://www.moremagazine.org/_functions), `WixApiKey`, `PatreonToken`, `PatreonCampaignId`.
Add each query via Home > New Source > Blank Query > Advanced Editor, paste, rename to match the file name.
Choose "Anonymous" when asked for web credentials (the tokens travel in headers).
If you see "Formula.Firewall": File > Options > Privacy > Ignore privacy levels (fine for a local build).
 
## Wix
1. Wix editor: turn on Dev Mode. Developer Tools > Secrets Manager: add secret `POWERBI_API_KEY` (generate with `python -c "import secrets;print(secrets.token_urlsafe(32))"`).
2. Backend > new file `http-functions.js`, paste, set the real collection ID(s) and fields in `EXPOSED`. Publish the site.
3. Test: `https://<domain>/_functions/ping` with header `x-api-key` should return status ok.
Never list personal fields (emails, names). Wix Analytics traffic is not a CMS collection, so GA4 stays your traffic source.
 
## Patreon
Creator Access Token: patreon.com/portal/registration/register-clients (must be created in the creator's Patreon account).
Load `Patreon_Campaigns`, copy the id into `PatreonCampaignId`, then load `Patreon_Members`.
Check: row count should be near 47 and `is_paid` true for about 11. If not, tell me what you see.
The API gives current membership state, not post impressions/views and not history. Export post insights as CSV from Patreon, and to trend membership, load this table on a schedule and keep the snapshots.
 
## Search Console (pull_gsc.py)
Setup is in the file header. Outputs `data/gsc_pages_daily.csv` and `data/gsc_queries.csv` (with `is_branded` and a `slug` that joins to articles).
Bulk export to BigQuery needs Owner on the property and a billed Google Cloud project, and starts from setup day with no history, so use it only if you get Owner access. Power BI reads BigQuery natively.
 
## Instagram (pull_meta.py)
Needs a Business/Creator account linked to a Facebook Page and a token with instagram_basic + instagram_manage_insights.
Outputs `data/ig_media.csv` and an appended `ig_followers_snapshots.csv`. Impressions-style metrics are retired; the script uses `views` and `reach`.
To link posts to articles, fill `raw/post_slug_map.csv` (media_id,slug).
Facebook Page metrics are not included yet: Meta is removing many of the old impression metrics.
 
## Secrets
Keep tokens out of git (`.gitignore` is set). A .pbix with parameters filled in contains your tokens, so treat it as private and publish a sanitized copy.
 
