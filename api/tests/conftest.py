import time
import uuid
import jwt
import pytest
from fastapi.testclient import TestClient
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives import serialization

@pytest.fixture(scope="session")
def keypair():
    private = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    priv = private.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()).decode()
    pub = private.public_key().public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo).decode()
    return priv, pub

@pytest.fixture
def client(monkeypatch, keypair):
    import app.auth as auth
    monkeypatch.setattr(auth, "PRIVATE_KEY", keypair[0])
    monkeypatch.setattr(auth, "PUBLIC_KEY", keypair[1])
    from app.main import app
    return TestClient(app)

@pytest.fixture
def make_token(keypair):
    def issue(role="petugas", region="ilir-barat", iss="https://auth.musiwatch.local/", aud="musiwatch-api", exp=None, private=None):
        now = int(time.time())
        claims = {"sub":"u-test","role":role,"region":region,"iss":iss,"aud":aud,"iat":now,"exp":exp or now+900,"jti":str(uuid.uuid4())}
        return jwt.encode(claims, private or keypair[0], algorithm="RS256")
    return issue
