"""Built-in campaign adapter registry."""

from clipforge.campaigns.base import CampaignAdapter
from clipforge.campaigns.content_rewards import ContentRewardsAdapter


class CampaignRegistry:
    def __init__(self) -> None:
        self._adapters: dict[str, CampaignAdapter] = {}

    def register(self, adapter: CampaignAdapter) -> None:
        if adapter.platform in self._adapters:
            raise ValueError(f"Campaign adapter already registered: {adapter.platform}")
        self._adapters[adapter.platform] = adapter

    def get(self, platform: str) -> CampaignAdapter:
        try:
            return self._adapters[platform]
        except KeyError as exc:
            raise KeyError(f"No campaign adapter registered for {platform!r}") from exc

    def platforms(self) -> tuple[str, ...]:
        return tuple(sorted(self._adapters))


def default_registry() -> CampaignRegistry:
    registry = CampaignRegistry()
    registry.register(ContentRewardsAdapter())
    return registry
