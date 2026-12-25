import pytest
from fastapi.testclient import TestClient

import config
from app.api.routes.profiles import get_db
from app.models.domain import Income, PersonProfile, Vehicle
from main import app

PROFILE = PersonProfile(
    last_name="ПРИКЛАДЕНКО",
    first_name="ТЕСТ",
    rnokpp="0000000001",
    vehicles=[Vehicle(make="TOYOTA", model="LAND CRUISER", year=2022, registration_number="ZZ0000ZZ")],
    incomes=[Income(amount=300000, year=2021)],
)


class FakeDb:
    def get_profile(self, rnokpp):
        return PROFILE if rnokpp == PROFILE.rnokpp else None


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "REPORTS_DIR", str(tmp_path))
    app.dependency_overrides[get_db] = FakeDb
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_root(client):
    assert client.get("/").json() == {"status": "ok", "service": "Profile Creator"}


def test_profile_as_json(client):
    response = client.get("/api/v1/profiles/0000000001")

    assert response.status_code == 200
    assert response.json()["vehicles"][0]["model"] == "LAND CRUISER"


def test_profile_as_pdf(client):
    response = client.get("/api/v1/profiles/0000000001/pdf")

    assert response.headers["content-type"] == "application/pdf"
    assert response.content.startswith(b"%PDF")


@pytest.mark.parametrize("suffix", ["", "/pdf"])
def test_unknown_person(client, suffix):
    assert client.get(f"/api/v1/profiles/9{suffix}").status_code == 404
