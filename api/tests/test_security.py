import time
import uuid
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives import serialization

def headers(token):
    return {"Authorization": f"Bearer {token}"}

def test_station_requires_token(client):
    assert client.get("/v1/stations").status_code == 401

def test_station_scoped_to_region(client, make_token):
    r = client.get("/v1/stations", headers=headers(make_token(region="ilir-barat")))
    assert r.status_code == 200
    assert all(s["region"] == "ilir-barat" for s in r.json()["items"])

def test_admin_sees_all_regions(client, make_token):
    r = client.get("/v1/stations", headers=headers(make_token(role="admin", region=None)))
    assert {s["region"] for s in r.json()["items"]} == {"ilir-barat", "seberang-ulu"}

def test_forged_signature_rejected(client, make_token):
    other = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    wrong = other.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()).decode()
    assert client.get("/v1/stations", headers=headers(make_token(private=wrong))).status_code == 401

def test_wrong_audience_rejected(client, make_token):
    assert client.get("/v1/stations", headers=headers(make_token(aud="other-api"))).status_code == 401

def test_expired_token_rejected(client, make_token):
    assert client.get("/v1/stations", headers=headers(make_token(exp=int(time.time())-10))).status_code == 401

def test_cross_region_measurement_forbidden(client, make_token):
    r = client.get("/v1/stations/S-002/measurements", headers=headers(make_token()))
    assert r.status_code == 403

def test_unknown_station_not_found(client, make_token):
    assert client.get("/v1/stations/S-999/measurements", headers=headers(make_token())).status_code == 404

def test_sync_push_cross_region_forbidden(client, make_token):
    body = {"changes":[{"id":str(uuid.uuid4()),"station_id":"S-002","ph":7.0,"measured_at":"2026-11-10T08:00:00Z"}]}
    r = client.post("/v1/sync/push", json=body, headers=headers(make_token()))
    assert r.status_code == 200 and r.json()["results"][0]["status"] == "forbidden"

def test_sync_push_unknown_station_invalid(client, make_token):
    body = {"changes":[{"id":str(uuid.uuid4()),"station_id":"S-999","ph":7.0,"measured_at":"2026-11-10T08:00:00Z"}]}
    r = client.post("/v1/sync/push", json=body, headers=headers(make_token()))
    assert r.status_code == 200 and r.json()["results"][0]["status"] == "invalid_station"

def test_sync_cannot_take_over_foreign_uuid(client, make_token, monkeypatch):
    class FakeConnection:
        def __enter__(self): return self
        def __exit__(self, *args): return False
        def transaction(self): return self
        def execute(self, query, params=None): return self
        def fetchone(self): return {"version": 1, "station_id": "S-002"}
    class FakePool:
        def connection(self): return FakeConnection()
    import app.sync as sync
    monkeypatch.setattr(sync, "pool", FakePool())
    body = {"changes":[{"id":str(uuid.uuid4()),"base_version":1,"station_id":"S-001",
                        "ph":7.0,"measured_at":"2026-11-10T08:00:00Z"}]}
    r = client.post("/v1/sync/push", json=body, headers=headers(make_token(region="ilir-barat")))
    assert r.status_code == 200
    assert r.json()["results"][0]["status"] == "forbidden"

def test_login_issues_short_lived_bearer_token(client, monkeypatch):
    import bcrypt
    import app.auth as auth
    password_hash = bcrypt.hashpw(b"lab-password", bcrypt.gensalt()).decode()
    monkeypatch.setattr(auth, "find_user", lambda username: {
        "id": "u-test", "username": username, "password_hash": password_hash,
        "role": "petugas", "region": "ilir-barat",
    })
    response = client.post("/v1/auth/login", json={"username": "petugas.test", "password": "lab-password"})
    assert response.status_code == 200
    assert response.json()["token_type"] == "Bearer"
    assert response.json()["expires_in"] == 900

def test_login_wrong_password_is_rejected(client, monkeypatch):
    import bcrypt
    import app.auth as auth
    password_hash = bcrypt.hashpw(b"correct-password", bcrypt.gensalt()).decode()
    monkeypatch.setattr(auth, "find_user", lambda username: {
        "id": "u-test", "username": username, "password_hash": password_hash,
        "role": "petugas", "region": "ilir-barat",
    })
    response = client.post("/v1/auth/login", json={"username": "petugas.test", "password": "wrong"})
    assert response.status_code == 401

def test_sync_pull_query_is_scoped_to_users_region(client, make_token, monkeypatch):
    class FakeConnection:
        def __enter__(self): return self
        def __exit__(self, *args): return False
        def execute(self, query, params=None):
            self.query, self.params = query, params
            return self
        def fetchall(self): return []
    class FakePool:
        def __init__(self): self.conn = FakeConnection()
        def connection(self): return self.conn
    fake = FakePool()
    import app.sync as sync
    monkeypatch.setattr(sync, "pool", fake)
    r = client.get("/v1/sync/pull?since=0&limit=100", headers=headers(make_token(region="ilir-barat")))
    assert r.status_code == 200
    assert "station_id = ANY(%s)" in fake.conn.query
    assert set(fake.conn.params[1]) == {f"S-{i:03d}" for i in range(1, 501, 2)}
