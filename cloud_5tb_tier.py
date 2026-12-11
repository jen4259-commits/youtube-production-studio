"""Root bridge exposing the 5 TB Cloud-Primary Asset & Ephemeral Production Tier."""
from __future__ import annotations

from netflix_studio_engine.plugins.plugin_cloud_5tb_tier import (
    archive_and_reclaim_episode,
    cloud_tier_status,
    cloud_tool_env,
    ensure_cloud_5tb_layout,
    generate_contact_sheet,
    partition_episode_legal_state,
    pull_episode_for_production,
    resolve_cloud_5tb_root,
    resolve_tool,
    scrub_media_metadata,
    stage_colab_gpu_job,
    sync_specs_to_5tb,
    verify_colab_render,
)

__all__ = [
    "archive_and_reclaim_episode",
    "cloud_tier_status",
    "cloud_tool_env",
    "ensure_cloud_5tb_layout",
    "generate_contact_sheet",
    "partition_episode_legal_state",
    "pull_episode_for_production",
    "resolve_cloud_5tb_root",
    "resolve_tool",
    "scrub_media_metadata",
    "stage_colab_gpu_job",
    "sync_specs_to_5tb",
    "verify_colab_render",
]
