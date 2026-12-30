"""
Marketing Ads Provider Package — Phase 21
Provides abstract base + concrete Meta Ads and Google Ads provider implementations.
All credentials are read exclusively from environment variables — never from DB values or logs.
"""
from .base import BaseAdsProvider, ProviderMetricsRow, ProviderError, ProviderAuthError, ProviderRateLimitError

__all__ = [
    "BaseAdsProvider",
    "ProviderMetricsRow",
    "ProviderError",
    "ProviderAuthError",
    "ProviderRateLimitError",
]

