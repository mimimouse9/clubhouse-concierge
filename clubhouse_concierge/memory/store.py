"""Persistent repository for saved courses, HITL booking holds, and profiles.

Supports Google Cloud Firestore in production (``STORAGE_BACKEND=firestore``)
and a clean local JSON directory fallback (``STORAGE_BACKEND=local_json``) for
local development and offline CI tests.
"""

from __future__ import annotations

import json
import threading
from pathlib import Path
from typing import Any, Protocol

from clubhouse_concierge.config import Settings, get_settings
from clubhouse_concierge.observability.logging import get_logger
from clubhouse_concierge.schemas import BookingHoldRecord, CourseDossier, GolferProfile

logger = get_logger(__name__)


class AppStore(Protocol):
    """Persistence contract for Clubhouse Concierge domain entities."""

    def save_course(self, user_id: str, dossier: CourseDossier) -> CourseDossier: ...
    def list_courses(self, user_id: str) -> list[CourseDossier]: ...
    def get_course(self, user_id: str, dossier_id: str) -> CourseDossier | None: ...
    def delete_course(self, user_id: str, dossier_id: str) -> bool: ...

    def save_hold(self, hold: BookingHoldRecord) -> BookingHoldRecord: ...
    def get_hold(self, hold_id: str) -> BookingHoldRecord | None: ...
    def list_holds(self) -> list[BookingHoldRecord]: ...

    def get_profile(self, user_id: str) -> GolferProfile: ...
    def save_profile(self, profile: GolferProfile) -> GolferProfile: ...


class LocalJsonStore:
    """Thread-safe JSON file persistence for local development and tests."""

    def __init__(self, base_dir: str | Path) -> None:
        self.base_dir = Path(base_dir)
        self.base_dir.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()

    def _read_bucket(self, name: str) -> dict[str, Any]:
        path = self.base_dir / f"{name}.json"
        if not path.exists():
            return {}
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return {}

    def _write_bucket(self, name: str, data: dict[str, Any]) -> None:
        path = self.base_dir / f"{name}.json"
        path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")

    def save_course(self, user_id: str, dossier: CourseDossier) -> CourseDossier:
        with self._lock:
            data = self._read_bucket("courses")
            user_courses = data.setdefault(user_id, {})
            user_courses[dossier.dossier_id] = dossier.model_dump()
            self._write_bucket("courses", data)
        return dossier

    def list_courses(self, user_id: str) -> list[CourseDossier]:
        with self._lock:
            data = self._read_bucket("courses")
            raw_items = list(data.get(user_id, {}).values())
        items = [CourseDossier.model_validate(item) for item in raw_items]
        items.sort(key=lambda item: item.created_at, reverse=True)
        return items

    def get_course(self, user_id: str, dossier_id: str) -> CourseDossier | None:
        with self._lock:
            data = self._read_bucket("courses")
            raw = data.get(user_id, {}).get(dossier_id)
        return CourseDossier.model_validate(raw) if raw else None

    def delete_course(self, user_id: str, dossier_id: str) -> bool:
        with self._lock:
            data = self._read_bucket("courses")
            user_courses = data.get(user_id, {})
            if dossier_id not in user_courses:
                return False
            del user_courses[dossier_id]
            self._write_bucket("courses", data)
        return True

    def save_hold(self, hold: BookingHoldRecord) -> BookingHoldRecord:
        with self._lock:
            data = self._read_bucket("holds")
            data[hold.hold_id] = hold.model_dump()
            self._write_bucket("holds", data)
        return hold

    def get_hold(self, hold_id: str) -> BookingHoldRecord | None:
        with self._lock:
            data = self._read_bucket("holds")
            raw = data.get(hold_id)
        return BookingHoldRecord.model_validate(raw) if raw else None

    def list_holds(self) -> list[BookingHoldRecord]:
        with self._lock:
            data = self._read_bucket("holds")
            raw_items = list(data.values())
        items = [BookingHoldRecord.model_validate(item) for item in raw_items]
        items.sort(key=lambda item: item.created_at, reverse=True)
        return items

    def get_profile(self, user_id: str) -> GolferProfile:
        with self._lock:
            data = self._read_bucket("profiles")
            raw = data.get(user_id)
        return GolferProfile.model_validate(raw) if raw else GolferProfile(user_id=user_id)

    def save_profile(self, profile: GolferProfile) -> GolferProfile:
        with self._lock:
            data = self._read_bucket("profiles")
            data[profile.user_id] = profile.model_dump()
            self._write_bucket("profiles", data)
        return profile


class FirestoreStore:  # pragma: no cover - requires live GCP Firestore
    """Google Cloud Firestore persistence adapter for production deployment."""

    def __init__(self, project_id: str, database: str = "(default)") -> None:
        from google.cloud import firestore  # type: ignore[import-untyped]

        self.client = firestore.Client(project=project_id, database=database)

    def _course_col(self, user_id: str) -> Any:
        return self.client.collection("users").document(user_id).collection("saved_courses")

    def save_course(self, user_id: str, dossier: CourseDossier) -> CourseDossier:
        self._course_col(user_id).document(dossier.dossier_id).set(dossier.model_dump())
        return dossier

    def list_courses(self, user_id: str) -> list[CourseDossier]:
        docs = self._course_col(user_id).stream()
        items = [CourseDossier.model_validate(doc.to_dict()) for doc in docs if doc.to_dict()]
        items.sort(key=lambda item: item.created_at, reverse=True)
        return items

    def get_course(self, user_id: str, dossier_id: str) -> CourseDossier | None:
        snap = self._course_col(user_id).document(dossier_id).get()
        return CourseDossier.model_validate(snap.to_dict()) if snap.exists else None

    def delete_course(self, user_id: str, dossier_id: str) -> bool:
        ref = self._course_col(user_id).document(dossier_id)
        if not ref.get().exists:
            return False
        ref.delete()
        return True

    def save_hold(self, hold: BookingHoldRecord) -> BookingHoldRecord:
        self.client.collection("booking_holds").document(hold.hold_id).set(hold.model_dump())
        return hold

    def get_hold(self, hold_id: str) -> BookingHoldRecord | None:
        snap = self.client.collection("booking_holds").document(hold_id).get()
        return BookingHoldRecord.model_validate(snap.to_dict()) if snap.exists else None

    def list_holds(self) -> list[BookingHoldRecord]:
        docs = self.client.collection("booking_holds").stream()
        items = [BookingHoldRecord.model_validate(doc.to_dict()) for doc in docs if doc.to_dict()]
        items.sort(key=lambda item: item.created_at, reverse=True)
        return items

    def get_profile(self, user_id: str) -> GolferProfile:
        snap = self.client.collection("profiles").document(user_id).get()
        if not snap.exists:
            return GolferProfile(user_id=user_id)
        return GolferProfile.model_validate(snap.to_dict())

    def save_profile(self, profile: GolferProfile) -> GolferProfile:
        self.client.collection("profiles").document(profile.user_id).set(profile.model_dump())
        return profile


_store_instance: AppStore | None = None


def get_store(settings: Settings | None = None) -> AppStore:
    """Return the singleton configured ``AppStore``."""
    global _store_instance
    if _store_instance is not None:
        return _store_instance

    cfg = settings or get_settings()
    if cfg.storage_backend == "firestore" and cfg.has_gcp_project:
        try:
            _store_instance = FirestoreStore(
                project_id=cfg.google_cloud_project,
                database=cfg.firestore_database,
            )
            logger.info("store_initialized", backend="firestore")
            return _store_instance
        except Exception as exc:
            logger.warning(
                "firestore_init_failed_falling_back",
                error=str(exc),
                fallback="local_json",
            )

    _store_instance = LocalJsonStore(cfg.local_data_dir)
    logger.info("store_initialized", backend="local_json", path=cfg.local_data_dir)
    return _store_instance


def set_store_for_tests(store: AppStore | None) -> None:
    """Override the process-wide store during automated testing."""
    global _store_instance
    _store_instance = store
