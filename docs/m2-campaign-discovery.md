# M2 campaign discovery and intelligence

**State:** implemented locally; not committed or pushed. Public Content Rewards reads are read-only. Campaigns with insufficient evidence remain `UNKNOWN` and do not receive a numeric profitability score.

## Access boundary

The adapter requests only HTTPS public Discover, campaign detail, Terms, and `robots.txt` pages. It checks robots rules, blocks `/api/`, rejects redirects, enforces a response size and timeout, and retries only bounded transient GET failures. It does not sign in, join, fetch hidden assets, submit a post, or publish.

The direct public campaign pages display more information in a rendered browser than the static HTML response available to the adapter in this environment. On 27 November 2026, the adapter read the title and teaser but not the dynamic campaign fields. We reviewed the directly visible public pages separately and recorded a dated snapshot in [campaign-review-2026-11-27.md](campaign-review-2026-11-27.md). That snapshot is not treated as a current database fact and does not make the campaigns eligible. No private endpoint or hidden page data is used.

## Current official policy evidence

The current [Creator Terms](https://contentrewards.com/terms), last updated 17 November 2026, say:

- Creators must be 18 or older.
- CPM and Pool earnings have a 10% Creator fee. Per-post and Retainer fees are 10% below a $5,000 campaign budget and 0% at or above $5,000.
- CPM payouts normally use a seven-day earning period followed by a three-day validation hold. Recurring CPM tracking is normally 30 days, subject to campaign-specific terms, funding, eligibility and review.
- Withdrawals go through Whop; the terms describe an estimate of about three to five business days, or instant withdrawal for a Whop fee. Whop controls those fees, timing and KYC.
- A published post must be submitted within 30 minutes. A post is for one campaign unless sharing is enabled; rejection normally prevents resubmission elsewhere.
- The post must be public. The creator must clear third-party rights, including music. When a brand supplies footage/assets, the terms describe a limited license for the campaign; exact campaign asset terms still matter.
- Campaigns may require pre-post review. Draft approval is not final approval or a payment guarantee.

The [Submit a video help page](https://help.contentrewards.com/en/articles/15319814-submit-a-video) confirms the connected-and-verified account, public post, 30-minute age, no-duplicate-submission checks, and the manual portal flow.

## Eligibility and ranking

Eligibility uses explicit evidence gates for campaign status/platform, deadline, creator age, account authorization/type/country, campaign requirements, campaign join state, and source rights. A known failed gate can produce `INELIGIBLE`; an unknown required gate keeps the result `UNKNOWN`. A discovery filter for Instagram is not treated as proof that Instagram is allowed by a campaign.

Profitability uses the configured components for reward potential (30%), eligibility (20%), payout reliability (20%), content suitability (15%), and freshness (15%). If any required input is unknown, the score is null and ranking reports the campaign as unranked. A maximum reward or `up to` CPM is not used as expected revenue.

Expiry is set only from an observed exact deadline with its timezone. Relative text such as “launched two weeks ago” does not produce a synthetic expiry. `campaigns monitor` updates lifecycle only from stored verified deadlines.

## 27 November tracked campaign examples

The direct public-page facts and unresolved fields are in [the dated review](campaign-review-2026-11-27.md). On the same day a live `clipforge campaigns refresh` again discovered both IDs but left each `UNKNOWN`. The static adapter did not extract their rendered platform rates, status, budget, or requirement counts.

At that snapshot the adapter-missing fields for each campaign were:

- **Eligibility and status:** `accepting_clips`, `allowed_platforms`, `campaign_deadline`, `campaign_expiry_timezone`, `eligible_account_country`, `eligible_creator_requirements`, campaign join state, connected/verified target account, account type, creator age attestation, source rights, and campaign-rule compliance.
- **Reward:** `reward_type`, `platform_rewards`, ISO `currency_code`, campaign-specific creator fee, eligible view definition, viewer/account-country applicability, and expected eligible views.
- **Payout:** `remaining_budget` in the current database, payout method specific to this campaign, withdrawal threshold, minimum view count, tracking-window override, campaign payout timing, funding continuity and payout-history evidence.
- **Rights and submission:** exact source-material rights/license, hidden content/creator requirements, preapproval setting, and campaign-specific submission window. General current policy is 30 minutes; campaign-specific overrides remain unknown.

Some general-policy fields are known from the Terms (age floor, CPM fee, normal payout timing, Whop, rights duty, public post, 30-minute deadline). General terms do not fill campaign-specific unknowns.

## Commands

```powershell
uv run --locked clipforge campaigns refresh
uv run --locked clipforge campaigns rank
uv run --locked clipforge campaigns inspect <internal-campaign-id>
uv run --locked clipforge campaigns monitor
```

`inspect` expects ClipForge's internal database ID, not the provider's external UUID.

## Tests and limitations

The test suite covers duplicate discovery, rediscovery preservation, incomplete detail evidence, unknown eligibility and profitability, expired verified deadlines, provider failures, redirect/API-path blocking, database rollback/recovery, idempotent manual submission tasks, and malformed responses.

The public page's rendered fields are not currently retrievable by the static HTTP adapter under the allowed request boundary. No officially documented Content Rewards campaign API was verified. Until the provider documents or authorizes an access method, the adapter intentionally preserves unknowns instead of using private endpoints or reverse-engineered browser calls.

## 29 November public listing recheck

The current read-only adapter returned 73 public cards. None exposed an actual rate or allowed-platform value; the isolated snapshot contains 73 `UNKNOWN` eligibility results, zero profitability scores, and zero observed campaign reward facts. See [the dated campaign evidence snapshot](campaign-review-2026-11-29.md). This count is a point-in-time public listing result, not an account eligibility finding. No campaign was joined or applied to.
