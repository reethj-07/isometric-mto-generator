"""Persistence tests — run against the throwaway SQLite DB from conftest, never Neon.

Covers the two behaviours the DB migration exists to guarantee:
1. a job (and its MTO) survives a simulated process restart, and
2. a stored run is fetchable by id and appears in the owner's history.
"""

from __future__ import annotations

import uuid

from app.db.database import create_all, dispose
from app.db.repository import repository
from tests.conftest import poll_until_done

_SAMPLE_MTO = {
    "drawing_meta": {"drawing_no": "TEST-1", "revision": "0", "line_number": "", "nps": "",
                     "material_class": "", "service": ""},
    "items": [
        {"item_no": 1, "category": "PIPE", "description": "Pipe", "size_nps": "2\"",
         "schedule_rating": "SCH 40", "material_spec": "", "end_type": "BW",
         "quantity": 1, "unit": "M", "length_m": 12.5, "confidence": 0.7, "remarks": ""}
    ],
    "summary": {"total_pipe_length_m": 12.5, "fittings": 0, "flanges": 0, "valves": 0,
                "gaskets": 0, "bolt_sets": 0, "supports": 0, "instruments": 0,
                "field_welds": 0, "shop_welds": 0},
    "provider": "mock",
    "warnings": [],
}


async def test_job_and_mto_survive_simulated_restart():
    await create_all()
    job_id = uuid.uuid4().hex

    await repository.create(job_id, filename="iso.pdf", owner="user_1")
    await repository.set_done(job_id, _SAMPLE_MTO)

    # Simulate a restart: drop the engine + sessionmaker singletons entirely.
    await dispose()

    # A brand-new engine (same DB file) must still see the persisted job + MTO.
    row = await repository.get(job_id)
    assert row is not None
    assert row.status == "done"
    assert row.filename == "iso.pdf"
    assert row.owner == "user_1"
    assert row.mto["summary"]["total_pipe_length_m"] == 12.5
    assert row.mto["drawing_meta"]["drawing_no"] == "TEST-1"


async def test_error_state_persists():
    await create_all()
    job_id = uuid.uuid4().hex
    await repository.create(job_id, filename="bad.pdf", owner=None)
    await repository.set_error(job_id, "unreadable_drawing", "Could not open PDF")
    await dispose()

    row = await repository.get(job_id)
    assert row is not None and row.status == "error"
    assert row.error_code == "unreadable_drawing"


def test_stored_run_is_fetchable_and_listed_for_owner(client, png_bytes):
    owner = {"X-User-Id": "user_history"}

    r = client.post("/api/upload", files={"file": ("iso.png", png_bytes, "image/png")}, headers=owner)
    assert r.status_code == 202
    job_id = r.json()["job_id"]

    body = poll_until_done(client, job_id)
    assert body["status"] == "done"
    assert body["mto"]["provider"] == "mock"

    # Fetching the past run by id returns the saved MTO.
    again = client.get(f"/api/mto/{job_id}").json()
    assert again["status"] == "done"
    assert again["mto"]["summary"]["gaskets"] == again["mto"]["summary"]["bolt_sets"]

    # It shows up in this owner's history...
    runs = client.get("/api/runs", headers=owner).json()["runs"]
    assert any(run["job_id"] == job_id for run in runs)

    # ...but not for a different user.
    other = client.get("/api/runs", headers={"X-User-Id": "someone_else"}).json()["runs"]
    assert all(run["job_id"] != job_id for run in other)
