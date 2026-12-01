"""Data ingestion pipelines (Phase 3)."""

from pipelines.ingestion.dataco import IngestionError, IngestionSummary, ingest_dataco

__all__ = ["IngestionError", "IngestionSummary", "ingest_dataco"]
