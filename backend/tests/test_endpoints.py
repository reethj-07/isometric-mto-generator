"""API endpoint tests: happy path (upload -> poll -> csv) and error cases."""

from __future__ import annotations

from tests.conftest import poll_until_done


def test_health_reports_mock_mode(client):
    body = client.get("/api/health").json()
    assert body["status"] == "ok"
    assert body["mock_mode"] is True
    assert body["provider"] == "mock"


def test_full_happy_path_upload_poll_csv_preview(client, png_bytes):
    # Upload
    r = client.post("/api/upload", files={"file": ("iso.png", png_bytes, "image/png")})
    assert r.status_code == 202
    job_id = r.json()["job_id"]

    # Poll to completion
    body = poll_until_done(client, job_id)
    assert body["status"] == "done"
    mto = body["mto"]
    assert mto["provider"] == "mock"
    assert len(mto["items"]) > 0
    assert mto["summary"]["gaskets"] == mto["summary"]["bolt_sets"]

    # CSV
    csv = client.get(f"/api/mto/{job_id}/csv")
    assert csv.status_code == 200
    assert csv.headers["content-type"].startswith("text/csv")
    assert "attachment;" in csv.headers["content-disposition"]
    assert "item_no" in csv.text

    # Preview
    pv = client.get(f"/api/mto/{job_id}/preview")
    assert pv.status_code == 200
    assert pv.headers["content-type"] == "image/jpeg"
    assert len(pv.content) > 0


def test_upload_rejects_unsupported_type(client):
    r = client.post("/api/upload", files={"file": ("x.txt", b"hello", "text/plain")})
    assert r.status_code == 415
    assert r.json()["detail"]["code"] == "unsupported_file_type"


def test_upload_rejects_empty_file(client):
    r = client.post("/api/upload", files={"file": ("x.pdf", b"", "application/pdf")})
    assert r.status_code == 400
    assert r.json()["detail"]["code"] == "empty_file"


def test_unknown_job_returns_404(client):
    assert client.get("/api/mto/does-not-exist").status_code == 404


def test_csv_before_ready_returns_409(client, png_bytes):
    # Craft a job that exists but force the CSV check against a fresh unknown-ish flow:
    r = client.post("/api/upload", files={"file": ("iso.png", png_bytes, "image/png")})
    job_id = r.json()["job_id"]
    # Immediately request CSV; if it already finished this may 200, so only assert
    # that a not-done job yields 409 by checking status first.
    status = client.get(f"/api/mto/{job_id}").json()["status"]
    csv = client.get(f"/api/mto/{job_id}/csv")
    if status != "done":
        assert csv.status_code == 409
    else:
        assert csv.status_code == 200
