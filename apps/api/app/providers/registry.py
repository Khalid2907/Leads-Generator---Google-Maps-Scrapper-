"""Mode-aware DiscoveryProvider registry.

Enforces engineering rule #7 ("Clearly distinguish demo mode from live mode"):
* In ``APP_MODE=demo``, both ``demo`` (enabled & default) and ``google_places`` (inspectable for
  cost planning / live key testing) are registered.
* In ``APP_MODE=live``, the ``demo`` provider is NEVER registered and cannot be invoked.
"""

from __future__ import annotations

from app.core.config import AppMode, Settings, get_settings
from app.core.errors import NotFoundError
from app.providers.base import DiscoveryProvider
from app.providers.discovery.demo import DemoDiscoveryProvider
from app.providers.discovery.google_places import GooglePlacesDiscoveryProvider


class ProviderRegistry:
    def __init__(self, settings: Settings | None = None) -> None:
        self._settings = settings or get_settings()
        self._discovery: dict[str, DiscoveryProvider] = {}
        self._register_defaults()

    def _register_defaults(self) -> None:
        if self._settings.app_mode == AppMode.DEMO:
            self._discovery["demo"] = DemoDiscoveryProvider()
        self._discovery["google_places"] = GooglePlacesDiscoveryProvider(
            api_key=self._settings.google_places_key_value,
            base_url=self._settings.google_places_base_url,
            timeout_s=self._settings.google_places_timeout_s,
        )

    @property
    def mode(self) -> AppMode:
        return self._settings.app_mode

    @property
    def default_discovery_key(self) -> str:
        if self._settings.app_mode == AppMode.DEMO:
            return "demo"
        return "google_places"

    def default_provider_key(self) -> str:
        return self.default_discovery_key

    def list_discovery(self) -> list[DiscoveryProvider]:
        return list(self._discovery.values())

    def list_discovery_keys(self) -> list[str]:
        return list(self._discovery.keys())

    def enabled_discovery_keys(self) -> list[str]:
        return self.list_discovery_keys()

    def get_discovery(self, key: str) -> DiscoveryProvider:
        if key == "demo" and self._settings.app_mode == AppMode.LIVE:
            raise NotFoundError(
                "The synthetic 'demo' provider is not available when APP_MODE=live.",
                code="provider_not_found",
            )
        provider = self._discovery.get(key)
        if provider is None:
            raise NotFoundError(
                f"Unknown discovery provider '{key}'",
                code="provider_not_found",
                details={"available_providers": self.list_discovery_keys()},
            )
        return provider


def build_provider_registry(settings: Settings | None = None) -> ProviderRegistry:
    return ProviderRegistry(settings=settings)
