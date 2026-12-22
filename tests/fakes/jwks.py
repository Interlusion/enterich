"""A fake JWKS endpoint and tokens signed by its keys."""

import base64
import functools
import time
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx2
import jwt
from cryptography import x509
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec, rsa
from cryptography.hazmat.primitives.serialization import Encoding
from cryptography.x509.oid import NameOID

from tests.fakes.settings import CLIENT_ID, ISSUER, RESOURCE_URL, SUBJECT


@dataclass
class Signer:
    kid: str
    key: rsa.RSAPrivateKey | ec.EllipticCurvePrivateKey
    alg: str

    def jwk(self) -> dict[str, Any]:
        algorithm = jwt.get_algorithm_by_name(self.alg)
        public = algorithm.to_jwk(self.key.public_key(), as_dict=True)
        return {**public, "kid": self.kid, "use": "sig", "alg": self.alg}


@functools.cache
def _rsa_key(number: int) -> rsa.RSAPrivateKey:
    # Generated once per run: a 2048-bit key takes tens of milliseconds.
    return rsa.generate_private_key(public_exponent=65537, key_size=2048)


def rsa_signer(kid: str = "key-1", key: int = 0) -> Signer:
    """A signer with the run's RSA key `key`: the identity's signer has key 0, and a
    signer that must not share its key material (a stranger, a rotated key) another."""
    return Signer(kid, _rsa_key(key), "RS256")


def ec_signer(kid: str = "key-ec") -> Signer:
    return Signer(kid, ec.generate_private_key(ec.SECP256R1()), "ES256")


def claims(**overrides: Any) -> dict[str, Any]:
    """The claims of a valid access token for the agent identity; None drops a claim."""
    now = int(time.time())
    base: dict[str, Any] = {
        "iss": ISSUER,
        "aud": [RESOURCE_URL, "account"],
        "azp": CLIENT_ID,
        "sub": SUBJECT,
        "typ": "Bearer",
        "iat": now,
        "exp": now + 300,
        "scope": "openid profile",
        "sid": "00000000-0000-0000-0000-0000000000aa",
    }
    base.update(overrides)
    return {k: v for k, v in base.items() if v is not None}


def token(signer: Signer, headers: dict[str, Any] | None = None, **overrides: Any) -> str:
    return jwt.encode(
        claims(**overrides),
        signer.key,
        algorithm=signer.alg,
        headers={"kid": signer.kid, **(headers or {})},
    )


def token_of_length(signer: Signer, length: int) -> str:
    # Base64 grows in steps, so padding one claim skips some lengths; a second
    # padded header field fills them.
    for extra in range(3):
        base = len(token(signer, headers={"x": "x" * extra}, padding=""))
        n = max(0, (length - base) * 3 // 4 - 4)
        while len(t := token(signer, headers={"x": "x" * extra}, padding="x" * n)) < length:
            n += 1
        if len(t) == length:
            return t
    raise AssertionError(f"no token of {length} characters")


def certificate(signer: Signer) -> str:
    """The signer's self-signed certificate, as an `x5c` header carries it."""
    assert isinstance(signer.key, rsa.RSAPrivateKey)
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "attacker.example.net")])
    now = datetime.now(UTC)
    signed = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(signer.key.public_key())
        .serial_number(1)
        .not_valid_before(now)
        .not_valid_after(now + timedelta(days=1))
        .sign(signer.key, hashes.SHA256())
    )
    return base64.b64encode(signed.public_bytes(Encoding.DER)).decode()


@dataclass
class FakeJwks:
    """Serves the signers' public keys; counts fetches and records each one's method and
    URL; can be taken down, or be `unreachable`: no connection at all."""

    signers: list[Signer]
    extra_keys: list[dict[str, Any]] = field(default_factory=list[dict[str, Any]])
    down: bool = False
    unreachable: bool = False
    fetches: int = 0
    requested: list[tuple[str, str]] = field(default_factory=list[tuple[str, str]])

    def handle(self, request: httpx2.Request) -> httpx2.Response:
        self.requested.append((request.method, str(request.url)))
        self.fetches += 1
        if self.unreachable:
            raise httpx2.ConnectError("Connection refused", request=request)
        if self.down:
            return httpx2.Response(503)
        keys = [s.jwk() for s in self.signers] + self.extra_keys
        return httpx2.Response(200, json={"keys": keys})

    def client(self) -> httpx2.AsyncClient:
        return httpx2.AsyncClient(transport=httpx2.MockTransport(self.handle))
