"""Read-only Content Rewards discovery from its robots-allowed public pages.

This adapter uses the public Discover page and campaign detail pages. It never
calls the site's disallowed ``/api/`` paths, signs in, joins a campaign, or posts.
"""

from __future__ import annotations

import re
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from html.parser import HTMLParser
from urllib.robotparser import RobotFileParser

from clipforge.campaigns.base import (
    AdapterResult,
    AdapterStatus,
    CampaignAdapter,
    CampaignData,
    CampaignDetails,
)

_BASE_URL = "https://contentrewards.com"
_CAMPAIGN_PATH = re.compile(r"^/c/campaigns/([0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12})$")
_EXTERNAL_ID = re.compile(r"^[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$")
_CPM_RATE = re.compile(r"\$\s*(\d[\d,]*(?:\.\d+)?)\s*/\s*1k\b", re.IGNORECASE)
_PLATFORM_REWARD = re.compile(
    r"(?P<platform>instagram|tiktok|youtube|facebook|x)\s+per\s+1k\s+views\s+"
    r"(?P<up_to>up\s+to\s+)?(?P<rate>\$\s*[\d,]+(?:\.\d+)?"
    r"(?:\s*[–-]\s*\$?\s*[\d,]+(?:\.\d+)?)?)\s+"
    r"min\s+payout\s+\$\s*(?P<minimum>[\d,]+(?:\.\d+)?)\s+"
    r"max\s+payout\s+\$\s*(?P<maximum>[\d,]+(?:\.\d+)?)",
    re.IGNORECASE,
)
_MONEY = re.compile(r"\$\s*([\d,]+(?:\.\d+)?)")
_SUPPORTED_PLATFORMS = ("instagram", "tiktok", "youtube", "facebook", "x")
_DETAIL_FIELDS = (
    "accepting_clips",
    "allowed_platforms",
    "description",
    "category",
    "campaign_deadline",
    "campaign_expiry_timezone",
    "eligible_account_country",
    "eligible_creator_requirements",
    "reward_type",
    "platform_rewards",
    "currency_code",
    "remaining_budget",
    "payout_method",
    "withdrawal_threshold",
    "minimum_view_count",
    "tracking_window_days",
    "campaign_payout_timing",
    "campaign_creator_fee",
    "creator_requirements",
    "source_material_rights",
    "source_material_license",
    "content_requirements",
    "preapproval_required",
    "campaign_specific_submission_window_minutes",
)
_POLICY_FACT_FIELDS = (
    "creator_minimum_age",
    "creator_fee_rate_cpm",
    "creator_fee_rate_pool",
    "creator_fee_rate_per_post_under_5000",
    "creator_fee_rate_per_post_5000_or_more",
    "per_post_premium_budget_threshold",
    "provider_posts_on_creator_behalf",
    "cpm_earning_days",
    "cpm_validation_hold_days",
    "recurring_cpm_tracking_window_days",
    "recurring_cpm_max_earning_days_after_minimum",
    "withdrawal_processor",
    "withdrawal_timing_estimate_business_days",
    "submission_window_minutes",
    "post_must_be_public",
    "post_reusable_across_campaigns",
    "creator_must_clear_third_party_rights",
    "sanctions_screening_applies",
    "preapproval_campaigns_supported",
)
_VOID_TAGS = {
    "area",
    "base",
    "br",
    "col",
    "embed",
    "hr",
    "img",
    "input",
    "link",
    "meta",
    "param",
    "source",
    "track",
    "wbr",
}
_MAX_HTML_DEPTH = 128
_MAX_HTML_NODES = 50_000


class _HTMLStructureLimitError(ValueError):
    """Raised when external HTML exceeds the adapter's structural limits."""


@dataclass(slots=True)
class _Node:
    tag: str
    attrs: dict[str, str | None] = field(default_factory=dict)
    children: list[_Node | str] = field(default_factory=list)
    parent: _Node | None = None

    def text(self) -> str:
        parts: list[str] = []
        stack: list[_Node | str] = list(reversed(self.children))
        while stack:
            child = stack.pop()
            if isinstance(child, str):
                if child.strip():
                    parts.append(" ".join(child.split()))
            else:
                stack.extend(reversed(child.children))
        return " ".join(parts)

    def visible_text(self) -> str:
        """Return rendered text while omitting non-visible/embedded document data."""
        parts: list[str] = []
        stack: list[_Node | str] = [self]
        while stack:
            child = stack.pop()
            if isinstance(child, str):
                if child.strip():
                    parts.append(" ".join(child.split()))
            else:
                if child.tag in {"script", "style", "template", "noscript"}:
                    continue
                if "hidden" in child.attrs or child.attrs.get("aria-hidden", "").lower() == "true":
                    continue
                stack.extend(reversed(child.children))
        return " ".join(parts)

    def walk(self):
        stack = [self]
        while stack:
            node = stack.pop()
            yield node
            for child in reversed(node.children):
                if isinstance(child, _Node):
                    stack.append(child)


class _TreeParser(HTMLParser):
    """Small standard-library DOM tree used to read visible page content."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.root = _Node("document")
        self.stack = [self.root]
        self.node_count = 0

    def _append_node(self, node: _Node | str) -> None:
        self.node_count += 1
        if self.node_count > _MAX_HTML_NODES:
            raise _HTMLStructureLimitError("HTML node limit exceeded")
        self.stack[-1].children.append(node)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag not in _VOID_TAGS and len(self.stack) > _MAX_HTML_DEPTH:
            raise _HTMLStructureLimitError("HTML nesting depth limit exceeded")
        node = _Node(tag, dict(attrs), parent=self.stack[-1])
        self._append_node(node)
        if tag not in _VOID_TAGS:
            self.stack.append(node)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self._append_node(_Node(tag, dict(attrs), parent=self.stack[-1]))

    def handle_endtag(self, tag: str) -> None:
        for index in range(len(self.stack) - 1, 0, -1):
            if self.stack[index].tag == tag:
                del self.stack[index:]
                return

    def handle_data(self, data: str) -> None:
        if data.strip():
            self._append_node(data)


class _NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Reject redirects so a public-page request cannot follow into /api/ or off-site."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


@dataclass(frozen=True, slots=True)
class _CampaignCard:
    campaign: CampaignData
    visible_text: str


def _parse_listing(html: str, requested_platform: str) -> list[_CampaignCard]:
    parser = _TreeParser()
    parser.feed(html)
    cards: dict[str, _CampaignCard] = {}
    for node in parser.root.walk():
        if node.tag != "a":
            continue
        href = node.attrs.get("href") or ""
        match = _CAMPAIGN_PATH.fullmatch(href)
        label = node.attrs.get("aria-label") or ""
        label_match = re.match(r"(?:view|show|preview)\s+(.+)", label, re.IGNORECASE)
        if match is None or label_match is None:
            continue
        parent = node.parent
        campaign_id = match.group(1)
        parent_ids = (
            {
                path_match.group(1)
                for child in parent.walk()
                if child.tag == "a"
                if (path_match := _CAMPAIGN_PATH.fullmatch(child.attrs.get("href") or ""))
            }
            if parent
            else set()
        )
        # Some current listing links sit beneath a shared campaign grid. Only
        # trust nearby card text for reward rates when that subtree has one
        # distinct campaign ID; otherwise the next campaign's rate can leak in.
        card_text = parent.text() if parent and parent_ids == {campaign_id} else ""
        name = label_match.group(1).strip()
        if not name:
            continue
        rate_match = _CPM_RATE.search(card_text)
        rate = float(rate_match.group(1).replace(",", "")) if rate_match else None
        reward_type = (
            "CPM"
            if rate is not None
            else ("POOL" if re.search(r"\bpool\b", card_text, re.I) else None)
        )
        campaign = CampaignData(
            external_campaign_id=campaign_id,
            name=name,
            url=f"{_BASE_URL}{href}",
            # This filter records how the card was found, not proof of
            # campaign-level platform eligibility.
            discovery_platform_filter=requested_platform,
            reward_type=reward_type,
            reward_rate=rate,
            reward_currency=None,
            terms_url=f"{_BASE_URL}/terms",
        )
        cards[campaign_id] = _CampaignCard(campaign=campaign, visible_text=card_text)
    return list(cards.values())


def _parse_details(html: str, external_id: str, url: str) -> CampaignDetails | None:
    parser = _TreeParser()
    parser.feed(html)
    nodes = list(parser.root.walk())
    heading_index = next(
        (index for index, node in enumerate(nodes) if node.tag == "h1" and node.visible_text()),
        None,
    )
    heading = nodes[heading_index].visible_text() if heading_index is not None else None
    if not heading:
        return None
    visible = " ".join(parser.root.visible_text().split())[:20_000]
    description = None
    if heading_index is not None:
        description = next(
            (
                node.visible_text()
                for node in nodes[heading_index + 1 :]
                if node.tag == "p" and node.visible_text()
            ),
            None,
        )

    fact_values: dict[str, object] = {}
    status_match = re.search(r"\bnot accepting clips\b", visible, re.I)
    if status_match:
        fact_values["accepting_clips"] = False
    elif re.search(r"\baccepting clips\b", visible, re.I):
        fact_values["accepting_clips"] = True

    rewards: dict[str, dict[str, float | bool | str | None]] = {}
    for match in _PLATFORM_REWARD.finditer(visible):
        platform = match.group("platform").lower()
        rate_text = match.group("rate")
        amounts = [float(value.replace(",", "")) for value in _MONEY.findall(rate_text)]
        rate_is_upper_bound = bool(match.group("up_to"))
        rewards[platform] = {
            "rate_lower_bound": None if rate_is_upper_bound else amounts[0],
            "rate_upper_bound": amounts[-1],
            "rate_is_upper_bound_only": rate_is_upper_bound,
            "minimum_clip_payout": float(match.group("minimum").replace(",", "")),
            "maximum_clip_payout": float(match.group("maximum").replace(",", "")),
            "currency_symbol": "$",
            "currency_code": None,
        }
    if rewards:
        fact_values["allowed_platforms"] = sorted(rewards)
        fact_values["platform_rewards"] = rewards
        fact_values["reward_type"] = "CPM"
        fact_values["currency_symbol"] = "$"

    budget_match = re.search(
        r"budget\s+\$\s*([\d,]+(?:\.\d+)?)\s*/\s*\$\s*([\d,]+(?:\.\d+)?)",
        visible,
        re.I,
    )
    if budget_match:
        spent = float(budget_match.group(1).replace(",", ""))
        total = float(budget_match.group(2).replace(",", ""))
        remaining_match = re.search(r"\$\s*([\d,]+(?:\.\d+)?)\s+still up for grabs", visible, re.I)
        remaining = (
            float(remaining_match.group(1).replace(",", ""))
            if remaining_match
            else max(total - spent, 0)
        )
        fact_values["budget_spent"] = spent
        fact_values["budget_total"] = total
        fact_values["remaining_budget"] = remaining
        fact_values["currency_symbol"] = "$"

    launched_match = re.search(r"\bLaunched\s+([^\n.]+)", visible, re.I)
    if launched_match:
        fact_values["launched_label"] = launched_match.group(1).strip()
    creator_match = re.search(r"(\d[\d,]*) creators? are earning", visible, re.I)
    if creator_match:
        fact_values["active_creator_count"] = int(creator_match.group(1).replace(",", ""))
    materials_match = re.search(r"Reference materials\s+(\d+)\s+files?", visible, re.I)
    if materials_match:
        fact_values["reference_material_count"] = int(materials_match.group(1))
        fact_values["source_material_rights"] = "JOIN_REQUIRED"
    requirements_match = re.search(
        r"(?:Content|Creator) requirements\s+(\d+)\s+(?:rule|requirement)s?", visible, re.I
    )
    if requirements_match:
        fact_values["content_requirement_count"] = int(requirements_match.group(1))
        fact_values["content_requirements"] = "JOIN_REQUIRED"
        fact_values["creator_requirements"] = "JOIN_REQUIRED"

    category_match = re.search(
        r"\bLaunched\s+\d+\s+(?:day|week|month|year)s?\s+ago\s+"
        r"(?P<category>[A-Za-z][A-Za-z &'/-]{0,48}?)\s+\d[\d,]*\s+CPM\b",
        visible,
        re.I,
    )
    if category_match:
        fact_values["category"] = category_match.group("category").strip()

    country_marker = re.search(r"Pay by viewer country(.+?)(?:\bBudget\b|$)", visible, re.I)
    if country_marker:
        fact_values["viewer_country_reward_terms"] = country_marker.group(1).strip()

    if description:
        fact_values["description"] = description
    if not any(platform in rewards for platform in _SUPPORTED_PLATFORMS):
        fact_values["allowed_platforms"] = None
    missing = tuple(field for field in _DETAIL_FIELDS if field not in fact_values)
    return CampaignDetails(
        external_campaign_id=external_id,
        name=heading,
        url=url,
        description=description,
        visible_text=visible,
        facts=fact_values,
        missing_fields=missing,
    )


def _parse_terms_policy(html: str) -> tuple[dict[str, object], tuple[str, ...]]:
    """Extract literal policy values from visible official Creator Terms text."""
    parser = _TreeParser()
    parser.feed(html)
    visible = " ".join(parser.root.visible_text().split())
    facts: dict[str, object] = {}
    age = re.search(r"must be at least\s+(\d+)\s+years old", visible, re.I)
    if age:
        facts["creator_minimum_age"] = int(age.group(1))
    fee = re.search(r"charges a\s+(\d+(?:\.\d+)?)%\s+Creator fee on CPM", visible, re.I)
    if fee:
        facts["creator_fee_rate_cpm"] = float(fee.group(1)) / 100
        facts["creator_fee_rate_pool"] = float(fee.group(1)) / 100
    per_post_fees = re.search(
        r"(\d+(?:\.\d+)?)% on Campaigns with a Campaign budget under\s+\$([\d,]+)[.;]?\s+"
        r"0%.*?Campaign budget of\s+\$([\d,]+) or more",
        visible,
        re.I,
    )
    if per_post_fees:
        facts["creator_fee_rate_per_post_under_5000"] = float(per_post_fees.group(1)) / 100
        facts["creator_fee_rate_per_post_5000_or_more"] = 0.0
        facts["per_post_premium_budget_threshold"] = float(per_post_fees.group(3).replace(",", ""))
    payout_cycle = re.search(
        r"a\s+(\d+)-day earning period followed by a\s+(\d+)-day hold", visible, re.I
    )
    if payout_cycle:
        facts["cpm_earning_days"] = int(payout_cycle.group(1))
        facts["cpm_validation_hold_days"] = int(payout_cycle.group(2))
    submission_window = re.search(r"submit a post within\s+(\d+) minutes", visible, re.I)
    if submission_window:
        facts["submission_window_minutes"] = int(submission_window.group(1))
    if re.search(r"publicly posted by a Creator", visible, re.I):
        facts["post_must_be_public"] = True
    if re.search(r"One Campaign per post", visible, re.I):
        facts["post_reusable_across_campaigns"] = False
    if re.search(r"cleared all third-party rights", visible, re.I):
        facts["creator_must_clear_third_party_rights"] = True
    if re.search(
        r"we do not post on your behalf|you post a Clip and submit its public URL",
        visible,
        re.I,
    ):
        facts["provider_posts_on_creator_behalf"] = False
    if re.search(r"withdrawals.*through Whop", visible, re.I):
        facts["withdrawal_processor"] = "Whop"
    withdrawal_estimate = re.search(
        r"typically\s+~?(\d+)\s*[–-]\s*(\d+)\s+business days", visible, re.I
    )
    if withdrawal_estimate:
        facts["withdrawal_timing_estimate_business_days"] = [
            int(withdrawal_estimate.group(1)),
            int(withdrawal_estimate.group(2)),
        ]
    tracking_window = re.search(r"Tracking is normally\s+(\d+) days from submission", visible, re.I)
    if tracking_window:
        facts["recurring_cpm_tracking_window_days"] = int(tracking_window.group(1))
    max_recurring_window = re.search(
        r"earlier of\s+(\d+) days after the Clip first meets its minimum payout requirement",
        visible,
        re.I,
    )
    if max_recurring_window:
        facts["recurring_cpm_max_earning_days_after_minimum"] = int(max_recurring_window.group(1))
    if re.search(r"sanctions and watchlists", visible, re.I):
        facts["sanctions_screening_applies"] = True
    if re.search(r"Pre-post Review.*?upload a raw video Draft", visible, re.I):
        facts["preapproval_campaigns_supported"] = True
    missing = tuple(field for field in _POLICY_FACT_FIELDS if field not in facts)
    return facts, missing


class ContentRewardsAdapter(CampaignAdapter):
    """Read only adapter for Content Rewards' public Instagram campaign listing."""

    platform = "content-rewards"
    terms_url = f"{_BASE_URL}/terms"
    robots_url = f"{_BASE_URL}/robots.txt"

    def __init__(
        self,
        *,
        timeout_seconds: float = 20.0,
        max_response_bytes: int = 2_500_000,
        max_attempts: int = 2,
        retry_backoff_seconds: float = 0.5,
    ) -> None:
        self.timeout_seconds = timeout_seconds
        self.max_response_bytes = max_response_bytes
        self.max_attempts = max(1, max_attempts)
        self.retry_backoff_seconds = max(0.0, retry_backoff_seconds)
        self.user_agent = "ClipForgeEngine/0.1"
        self._robots: RobotFileParser | None = None

    def _load_robots(self) -> RobotFileParser:
        if self._robots is not None:
            return self._robots
        request = urllib.request.Request(
            self.robots_url,
            headers={"User-Agent": self.user_agent, "Accept": "text/plain"},
        )
        opener = urllib.request.build_opener(_NoRedirectHandler)
        with opener.open(request, timeout=self.timeout_seconds) as response:
            if response.status != 200:
                raise ValueError(f"robots.txt returned HTTP {response.status}")
            body = response.read(128_001)
        if len(body) > 128_000:
            raise ValueError("robots.txt exceeds the configured size limit")
        parser = RobotFileParser(self.robots_url)
        parser.parse(body.decode("utf-8", "replace").splitlines())
        self._robots = parser
        return parser

    def _fetch_public_page(self, url: str) -> AdapterResult[str]:
        parsed = urllib.parse.urlsplit(url)
        if parsed.scheme != "https" or parsed.netloc != "contentrewards.com":
            return AdapterResult(
                AdapterStatus.BLOCKED, message="Only Content Rewards HTTPS pages are allowed."
            )
        if parsed.path not in {"/c/discover", "/terms"} and not _CAMPAIGN_PATH.fullmatch(
            parsed.path
        ):
            return AdapterResult(
                AdapterStatus.BLOCKED,
                message="Only the public Discover and campaign detail pages are allowed.",
            )
        try:
            robots = self._load_robots()
        except (OSError, urllib.error.URLError, ValueError) as exc:
            return AdapterResult(
                AdapterStatus.TEMPORARY_FAILURE,
                message=f"Could not verify robots.txt ({type(exc).__name__}).",
                evidence_url=self.robots_url,
            )
        if not robots.can_fetch(self.user_agent, url):
            return AdapterResult(
                AdapterStatus.BLOCKED,
                message="Content Rewards robots.txt disallows this public page.",
                evidence_url=self.robots_url,
            )

        request = urllib.request.Request(
            url,
            headers={"User-Agent": self.user_agent, "Accept": "text/html"},
        )
        opener = urllib.request.build_opener(_NoRedirectHandler)
        for attempt in range(self.max_attempts):
            try:
                with opener.open(request, timeout=self.timeout_seconds) as response:
                    final_url = urllib.parse.urlsplit(response.geturl())
                    if final_url.scheme != "https" or final_url.netloc != "contentrewards.com":
                        return AdapterResult(
                            AdapterStatus.BLOCKED,
                            message=(
                                "The request redirected outside the approved Content Rewards host."
                            ),
                            evidence_url=url,
                        )
                    if not robots.can_fetch(self.user_agent, response.geturl()):
                        return AdapterResult(
                            AdapterStatus.BLOCKED,
                            message="Content Rewards robots.txt disallows the redirected page.",
                            evidence_url=response.geturl(),
                        )
                    if response.status == 404:
                        return AdapterResult(
                            AdapterStatus.NOT_FOUND,
                            message="The public campaign page no longer exists.",
                            evidence_url=url,
                        )
                    if response.status == 429 or response.status >= 500:
                        failure = AdapterResult(
                            AdapterStatus.TEMPORARY_FAILURE,
                            message=f"Public page returned HTTP {response.status}.",
                            evidence_url=url,
                        )
                        if attempt + 1 < self.max_attempts:
                            time.sleep(self.retry_backoff_seconds * (2**attempt))
                            continue
                        return failure
                    if response.status != 200:
                        return AdapterResult(
                            AdapterStatus.BLOCKED,
                            message=f"Public page returned HTTP {response.status}.",
                            evidence_url=url,
                        )
                    body = response.read(self.max_response_bytes + 1)
                    if len(body) > self.max_response_bytes:
                        return AdapterResult(
                            AdapterStatus.BLOCKED,
                            message="Public page exceeded the configured response size limit.",
                            evidence_url=url,
                        )
                    charset = response.headers.get_content_charset() or "utf-8"
                    return AdapterResult(
                        AdapterStatus.OK,
                        value=body.decode(charset, "replace"),
                        evidence_url=url,
                    )
            except urllib.error.HTTPError as exc:
                if 300 <= exc.code < 400:
                    return AdapterResult(
                        AdapterStatus.BLOCKED,
                        message="Redirects are not followed by the public-page adapter.",
                        evidence_url=url,
                    )
                if exc.code == 404:
                    return AdapterResult(
                        AdapterStatus.NOT_FOUND,
                        message="The public campaign page no longer exists.",
                        evidence_url=url,
                    )
                if exc.code in {401, 403}:
                    return AdapterResult(
                        AdapterStatus.BLOCKED,
                        message=f"Public page access was denied (HTTP {exc.code}).",
                        evidence_url=url,
                    )
                if exc.code != 429 and exc.code < 500:
                    return AdapterResult(
                        AdapterStatus.INVALID_RESPONSE,
                        message=f"Public page rejected the request (HTTP {exc.code}).",
                        evidence_url=url,
                    )
                failure = AdapterResult(
                    AdapterStatus.TEMPORARY_FAILURE,
                    message=f"Public page request failed (HTTP {exc.code}).",
                    evidence_url=url,
                )
            except (OSError, urllib.error.URLError, ValueError) as exc:
                failure = AdapterResult(
                    AdapterStatus.TEMPORARY_FAILURE,
                    message=f"Public page request failed ({type(exc).__name__}).",
                    evidence_url=url,
                )
            if attempt + 1 < self.max_attempts:
                time.sleep(self.retry_backoff_seconds * (2**attempt))
                continue
            return failure
        return AdapterResult(
            AdapterStatus.TEMPORARY_FAILURE,
            message="Public page retry limit reached.",
            evidence_url=url,
        )

    def discover_campaigns(self, *, platform: str) -> AdapterResult[list[CampaignData]]:
        normalized_platform = platform.strip().lower()
        if normalized_platform not in {"instagram", "tiktok", "youtube", "x", "facebook"}:
            return AdapterResult(
                AdapterStatus.INVALID_RESPONSE,
                message=f"Unsupported Content Rewards platform filter: {platform}",
            )
        query = urllib.parse.urlencode({"platform": normalized_platform})
        url = f"{_BASE_URL}/c/discover?{query}"
        response = self._fetch_public_page(url)
        if response.status is not AdapterStatus.OK or response.value is None:
            return AdapterResult(
                response.status, message=response.message, evidence_url=response.evidence_url
            )
        try:
            cards = _parse_listing(response.value, normalized_platform)
        except _HTMLStructureLimitError:
            return AdapterResult(
                AdapterStatus.INVALID_RESPONSE,
                message="Public campaign listing exceeded safe HTML structure limits.",
                evidence_url=url,
            )
        if not cards:
            return AdapterResult(
                AdapterStatus.INVALID_RESPONSE,
                message="No public campaign cards matched the expected accessible page structure.",
                evidence_url=url,
            )
        return AdapterResult(
            AdapterStatus.OK,
            value=[card.campaign for card in cards],
            message=f"Read {len(cards)} campaign cards from the public Discover page.",
            evidence_url=url,
        )

    def get_campaign_details(self, external_campaign_id: str) -> AdapterResult[CampaignDetails]:
        if not _EXTERNAL_ID.fullmatch(external_campaign_id):
            return AdapterResult(
                AdapterStatus.INVALID_RESPONSE,
                message="Campaign ID must be a Content Rewards UUID.",
            )
        url = f"{_BASE_URL}/c/campaigns/{external_campaign_id}"
        response = self._fetch_public_page(url)
        if response.status is not AdapterStatus.OK or response.value is None:
            return AdapterResult(
                response.status, message=response.message, evidence_url=response.evidence_url
            )
        try:
            details = _parse_details(response.value, external_campaign_id, url)
        except _HTMLStructureLimitError:
            return AdapterResult(
                AdapterStatus.INVALID_RESPONSE,
                message="Campaign detail page exceeded safe HTML structure limits.",
                evidence_url=url,
            )
        if details is None:
            return AdapterResult(
                AdapterStatus.INVALID_RESPONSE,
                message="Campaign detail page did not contain a visible title.",
                evidence_url=url,
            )
        terms_response = self._fetch_public_page(self.terms_url)
        policy_facts: dict[str, object] = {}
        policy_missing: tuple[str, ...] = _POLICY_FACT_FIELDS
        if terms_response.status is AdapterStatus.OK and terms_response.value is not None:
            try:
                policy_facts, policy_missing = _parse_terms_policy(terms_response.value)
            except _HTMLStructureLimitError:
                # Keep the campaign detail usable while leaving all terms policy facts unknown.
                pass
        details = CampaignDetails(
            external_campaign_id=details.external_campaign_id,
            name=details.name,
            url=details.url,
            description=details.description,
            visible_text=details.visible_text,
            facts=details.facts,
            missing_fields=details.missing_fields,
            policy_facts={
                **{f"terms.{key}": value for key, value in policy_facts.items()},
                **{f"terms.{key}": None for key in policy_missing if key not in policy_facts},
            },
        )
        return AdapterResult(AdapterStatus.OK, value=details, evidence_url=url)

    def check_campaign_eligibility(
        self, campaign: CampaignData, *, account_username: str
    ) -> AdapterResult[dict[str, str]]:
        return AdapterResult(
            AdapterStatus.ACTION_REQUIRED,
            value={"eligibility": "UNKNOWN", "account": account_username},
            message=(
                "Review the campaign brief and join requirements in Content Rewards. "
                "The public listing cannot verify account, country, or application eligibility."
            ),
            evidence_url=campaign.url,
        )

    def validate_campaign_rules(self, campaign: CampaignData) -> AdapterResult[dict[str, str]]:
        return AdapterResult(
            AdapterStatus.ACTION_REQUIRED,
            value={"rules": "REVIEW_REQUIRED"},
            message=(
                "Campaign-specific rules and rights must be reviewed on the official detail page."
            ),
            evidence_url=campaign.url,
        )

    def submit_published_post(self, campaign: CampaignData, *, post_url: str) -> AdapterResult[str]:
        return AdapterResult(
            AdapterStatus.ACTION_REQUIRED,
            message=(
                "Submit the published URL through Content Rewards manually. Its Creator Terms say "
                "it does not post on a creator's behalf and specify a submission window."
            ),
            evidence_url=campaign.url,
        )
