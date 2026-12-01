"""Exact API versions reviewed for Better's feature gates."""

from typing import Final

HINDSIGHT_1X_API_VERSIONS: Final = frozenset(
    {"1.0.0", "1.1.0", "1.2.0", "1.2.1", "1.2.2", "1.2.3", "1.3.0"}
)
MULTIMODAL_AND_SUMMARY_API_VERSIONS: Final = HINDSIGHT_1X_API_VERSIONS | {"0.10.2"}
MENTAL_MODEL_API_VERSIONS: Final = MULTIMODAL_AND_SUMMARY_API_VERSIONS | {"0.10.0"}
SUPPORTED_HINDSIGHT_API_VERSIONS: Final = MENTAL_MODEL_API_VERSIONS | {"0.8.5", "0.9.1", "0.9.2"}
