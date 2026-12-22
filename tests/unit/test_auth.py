"""REQ-002-PRS-NF001 (token check), REQ-002-PRS-NF007 (JWKS cache) and the
fetch limit of REQ-002-PRS-NF009."""

import base64
import hashlib
import hmac
import json
import time
from collections.abc import AsyncIterator, Callable
from datetime import UTC, datetime, timedelta
from typing import Any

import anyio
import httpx2
import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from cryptography.x509.oid import NameOID

from enterich import auth
from enterich.auth import MAX_JWKS_BYTES, JwksCache, KeysUnavailable, Verifier, last_refusal
from enterich.config import Settings
from tests.conftest import Logs
from tests.fakes.jwks import FakeJwks, Signer, claims, ec_signer, rsa_signer, token
from tests.fakes.settings import CLIENT_ID, JWKS_URL, RESOURCE_URL, SUBJECT, settings

pytestmark = pytest.mark.anyio


class Clock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


def verifier(jwks: FakeJwks, s: Settings | None = None, clock: Clock | None = None) -> Verifier:
    s = s or settings()
    return Verifier(s, JwksCache(s.jwks_url, jwks.client(), clock or Clock()))


async def refusal(v: Verifier, t: str) -> str:
    assert await v.verify_token(t) is None
    found = last_refusal.get()
    assert found is not None
    return found.reason


class Rel(int):
    """A time claim relative to when the test runs."""


# Time claims sit 10 s inside or outside this leeway, so a slow run (an
# emulated arm64 image takes minutes) doesn't move them across it.
LEEWAY = 30


def at_runtime(overrides: dict[str, Any]) -> dict[str, Any]:
    now = int(time.time())
    return {k: now + v if isinstance(v, Rel) else v for k, v in overrides.items()}


def b64(data: dict[str, Any]) -> str:
    return base64.urlsafe_b64encode(json.dumps(data).encode()).rstrip(b"=").decode()


async def test_a_valid_token_is_accepted(jwks: FakeJwks, signer: Signer) -> None:
    access = await verifier(jwks).verify_token(token(signer))
    assert access is not None
    assert access.client_id == CLIENT_ID
    assert access.subject == SUBJECT
    assert access.scopes == ["openid", "profile"]
    assert access.resource == RESOURCE_URL
    assert access.claims == {
        "iss": "https://id.example.com/realms/example",
        "sid": "00000000-0000-0000-0000-0000000000aa",
    }


async def test_expires_at_carries_the_leeway(jwks: FakeJwks, signer: Signer) -> None:
    exp = int(time.time()) + 100
    access = await verifier(jwks).verify_token(token(signer, exp=exp))
    assert access is not None
    assert access.expires_at == exp + 5


@pytest.mark.parametrize("scope", [["openid"], 123, None])
async def test_a_scope_that_is_not_a_string_grants_no_scopes(
    jwks: FakeJwks, signer: Signer, scope: Any
) -> None:
    # None drops the claim. The token stays valid; a required scope then gets 403.
    access = await verifier(jwks).verify_token(token(signer, scope=scope))
    assert access is not None
    assert access.scopes == []


@pytest.mark.parametrize(
    ("overrides", "reason"),
    [
        # REQ-002-D001
        ({"iss": "https://id.example.com/realms/other"}, "wrong issuer"),
        # REQ-002-D002
        ({"aud": "https://erp.example.com/other"}, "wrong audience"),
        ({"aud": "https://erp.example.com/mcp/"}, "wrong audience"),
        # REQ-002-D003
        ({"azp": "another-client"}, "wrong client"),
        # REQ-002-D004
        ({"sub": "00000000-0000-0000-0000-000000000002"}, "wrong subject"),
        # REQ-002-D006
        ({"typ": "ID"}, "not an access token"),
        # REQ-002-D007
        ({"typ": "Refresh"}, "not an access token"),
        # REQ-002-D009
        ({"typ": None}, "not an access token"),
        # REQ-002-D010
        ({"azp": None}, "wrong client"),
        # REQ-002-D011
        ({"azp": CLIENT_ID, "client_id": "another-client"}, "azp and client_id differ"),
        # REQ-002-PRS-NF001: a claim present but not a string names no client
        # REQ-002-D012
        ({"azp": 123, "client_id": CLIENT_ID}, "wrong client"),
        ({"client_id": 123}, "wrong client"),
        # REQ-002-D015
        ({"exp": Rel(-LEEWAY - 10)}, "expired"),
        # REQ-002-D016
        ({"nbf": Rel(LEEWAY + 10)}, "not yet valid"),
        # REQ-002-D017
        ({"iat": Rel(LEEWAY + 10)}, "not yet valid"),
        ({"sub": None}, "missing claim"),
        # REQ-002-D014
        ({"iat": None}, "missing claim"),
        # REQ-002-D013
        ({"exp": None}, "missing claim"),
    ],
)
async def test_tokens_are_refused(
    jwks: FakeJwks, signer: Signer, overrides: dict[str, Any], reason: str
) -> None:
    v = verifier(jwks, settings(clock_leeway=str(LEEWAY)))
    assert await refusal(v, token(signer, **at_runtime(overrides))) == reason


async def test_signature_valid_refusals_carry_subject_and_client(
    jwks: FakeJwks, signer: Signer
) -> None:
    v = verifier(jwks)
    await v.verify_token(token(signer, sub="person"))
    found = last_refusal.get()
    assert found is not None
    assert (found.subject, found.client) == ("person", CLIENT_ID)


# REQ-002-D005
async def test_signature_invalid_refusals_carry_nothing_unsigned(jwks: FakeJwks) -> None:
    stranger = rsa_signer("key-1", key=1)  # same kid, another key
    v = verifier(jwks)
    assert await refusal(v, token(stranger, sub="person")) == "bad signature"
    found = last_refusal.get()
    assert found is not None
    assert (found.subject, found.client) == (None, None)


@pytest.mark.parametrize(
    "overrides",
    [
        # REQ-002-D029
        {"exp": Rel(-LEEWAY + 10)},
        # REQ-002-D030
        {"nbf": Rel(LEEWAY - 10)},
        # REQ-002-D031
        {"iat": Rel(LEEWAY - 10)},
    ],
)
async def test_times_within_the_leeway_are_accepted(
    jwks: FakeJwks, signer: Signer, overrides: dict[str, Any]
) -> None:
    v = verifier(jwks, settings(clock_leeway=str(LEEWAY)))
    assert await v.verify_token(token(signer, **at_runtime(overrides))) is not None


# REQ-002-D033, REQ-002-D034
@pytest.mark.parametrize("typ", ["at+jwt", "application/at+jwt", "AT+JWT"])
async def test_the_header_typ_marks_an_access_token(
    jwks: FakeJwks, signer: Signer, typ: str
) -> None:
    assert await verifier(jwks).verify_token(token(signer, {"typ": typ}, typ=None)) is not None


# REQ-002-D008
@pytest.mark.parametrize("claim", ["ID", "Refresh"])
async def test_a_claim_typ_other_than_bearer_is_refused_even_with_the_header(
    jwks: FakeJwks, signer: Signer, claim: str
) -> None:
    t = token(signer, {"typ": "at+jwt"}, typ=claim)
    assert await refusal(verifier(jwks), t) == "not an access token"


async def test_a_key_without_alg_verifies_every_configured_algorithm(signer: Signer) -> None:
    ps = Signer("key-ps", signer.key, "PS256")
    no_alg = {k: v for k, v in ps.jwk().items() if k != "alg"}
    jwks = FakeJwks([], extra_keys=[no_alg])
    s = settings(token_algorithms="RS256,PS256")
    assert await verifier(jwks, s).verify_token(token(ps)) is not None


# REQ-002-D021
async def test_a_key_is_used_only_with_the_algorithm_it_names(signer: Signer) -> None:
    named = {**signer.jwk(), "alg": "RS256"}
    jwks = FakeJwks([], extra_keys=[named])
    s = settings(token_algorithms="RS256,PS256")
    other_alg = Signer(signer.kid, signer.key, "PS256")
    assert await refusal(verifier(jwks, s), token(other_alg)) == "algorithm not the key's"


OCT_KEY = {"kty": "oct", "k": base64.urlsafe_b64encode(b"s" * 32).rstrip(b"=").decode()}


@pytest.mark.parametrize(
    ("published", "alg"),
    [
        pytest.param(lambda: ec_signer("key-x").jwk(), "RS256", id="EC key, RS256"),
        pytest.param(lambda: rsa_signer("key-x").jwk(), "ES256", id="RSA key, ES256"),
        pytest.param(lambda: {**OCT_KEY, "kid": "key-x"}, "ES256", id="oct key, ES256"),
        pytest.param(lambda: {**OCT_KEY, "kid": "key-x"}, "RS256", id="oct key, RS256"),
    ],
)
async def test_a_key_without_alg_is_refused_for_an_algorithm_of_another_key_type(
    published: Callable[[], dict[str, Any]], alg: str
) -> None:
    no_alg = {k: v for k, v in published().items() if k != "alg"}
    jwks = FakeJwks([], extra_keys=[no_alg])
    s = settings(token_algorithms="RS256,ES256")
    signer = rsa_signer("key-x") if alg == "RS256" else ec_signer("key-x")
    assert await refusal(verifier(jwks, s), token(signer)) == "algorithm not the key's"


# REQ-002-D032
async def test_client_id_counts_when_azp_is_absent(jwks: FakeJwks, signer: Signer) -> None:
    t = token(signer, azp=None, client_id=CLIENT_ID)
    assert await verifier(jwks).verify_token(t) is not None


# REQ-002-D018
async def test_alg_none_is_refused(jwks: FakeJwks, signer: Signer) -> None:
    t = f"{b64({'alg': 'none', 'kid': signer.kid})}.{b64({'sub': SUBJECT})}."
    assert await refusal(verifier(jwks), t) == "algorithm not allowed"


# REQ-002-D019
async def test_hs256_keyed_with_the_public_key_is_refused(jwks: FakeJwks, signer: Signer) -> None:
    pem = signer.key.public_key().public_bytes(Encoding.PEM, PublicFormat.SubjectPublicKeyInfo)
    signing_input = f"{b64({'alg': 'HS256', 'kid': signer.kid})}.{b64(claims())}"
    mac = hmac.new(pem, signing_input.encode(), hashlib.sha256).digest()
    t = f"{signing_input}.{base64.urlsafe_b64encode(mac).rstrip(b'=').decode()}"
    assert await refusal(verifier(jwks), t) == "algorithm not allowed"


# REQ-002-D020
async def test_an_algorithm_outside_the_configured_list_is_refused(jwks: FakeJwks) -> None:
    ec = ec_signer()
    jwks.signers.append(ec)
    assert await refusal(verifier(jwks), token(ec)) == "algorithm not allowed"
    s = settings(token_algorithms="RS256,ES256")
    assert await verifier(jwks, s).verify_token(token(ec)) is not None


# REQ-002-D022
async def test_unknown_kid_is_refused(jwks: FakeJwks) -> None:
    other = rsa_signer("key-2", key=1)
    assert await refusal(verifier(jwks), token(other)) == "unknown key"


# REQ-002-D023
async def test_a_kid_with_a_newline_is_refused(jwks: FakeJwks) -> None:
    other = rsa_signer('x"\n{"event":"start"}', key=1)
    assert await refusal(verifier(jwks), token(other)) == "unknown key"


# REQ-002-D025
@pytest.mark.parametrize("t", ["", "garbage", "a.b.c", "a.b"])
async def test_a_non_jwt_is_refused(jwks: FakeJwks, t: str) -> None:
    assert await refusal(verifier(jwks), t) == "not a JWT"


# REQ-002-D026
async def test_a_9_kib_token_is_refused(jwks: FakeJwks, signer: Signer) -> None:
    t = token(signer, padding="x" * 9 * 1024)
    assert await refusal(verifier(jwks), t) == "token too long"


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


# REQ-002-D027
async def test_a_token_of_exactly_8_kib_is_accepted(jwks: FakeJwks, signer: Signer) -> None:
    t = token_of_length(signer, 8 * 1024)
    assert await verifier(jwks).verify_token(t) is not None
    assert await refusal(verifier(jwks), t + "x") == "token too long"


# REQ-002-D035, REQ-002-D036
@pytest.mark.parametrize("header", ["jku", "x5u"])
async def test_a_header_naming_a_url_of_keys_causes_no_fetch(
    jwks: FakeJwks, signer: Signer, header: str
) -> None:
    v = verifier(jwks)
    await v.verify_token(token(signer, {header: "https://attacker.example.net/keys"}))
    assert jwks.requested == [("GET", JWKS_URL)]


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


# REQ-002-D037, REQ-002-D038
@pytest.mark.parametrize("header", ["jwk", "x5c"])
async def test_a_key_embedded_in_the_header_is_not_used(jwks: FakeJwks, header: str) -> None:
    attacker = rsa_signer("key-1", key=1)
    embedded = attacker.jwk() if header == "jwk" else [certificate(attacker)]
    t = token(attacker, {header: embedded})
    assert await refusal(verifier(jwks), t) == "bad signature"


async def test_encryption_keys_in_the_jwks_are_ignored(signer: Signer) -> None:
    oaep = {**rsa_signer("enc-1", key=1).jwk(), "use": "enc", "alg": "RSA-OAEP"}
    jwks = FakeJwks([signer], extra_keys=[oaep])
    assert await verifier(jwks).verify_token(token(signer)) is not None


async def test_a_key_marked_for_encryption_never_verifies_a_token(signer: Signer) -> None:
    encryption = rsa_signer("enc-2", key=1)
    jwks = FakeJwks([signer], extra_keys=[{**encryption.jwk(), "use": "enc"}])
    assert await refusal(verifier(jwks), token(encryption)) == "unknown key"


async def test_a_key_without_use_verifies_tokens(signer: Signer) -> None:
    no_use = {k: v for k, v in signer.jwk().items() if k != "use"}
    jwks = FakeJwks([], extra_keys=[no_use])
    assert await verifier(jwks).verify_token(token(signer)) is not None


@pytest.mark.parametrize(
    "broken",
    [
        {"kty": "RSA", "kid": "broken", "n": "x", "e": "AQAB"},
        {"kty": "RSA", "kid": "broken", "alg": ["RS256"], "n": "AQAB", "e": "AQAB"},
    ],
)
async def test_an_unusable_key_doesnt_hide_the_keys_after_it(
    signer: Signer, broken: dict[str, Any]
) -> None:
    jwks = FakeJwks([], extra_keys=[broken, signer.jwk()])
    assert await verifier(jwks).verify_token(token(signer)) is not None


async def test_jwks_is_cached_for_5_minutes(jwks: FakeJwks, signer: Signer) -> None:
    clock = Clock()
    v = verifier(jwks, clock=clock)
    for _ in range(3):
        assert await v.verify_token(token(signer)) is not None
    assert jwks.fetches == 1
    clock.now += 299
    await v.verify_token(token(signer))
    assert jwks.fetches == 1
    clock.now += 2
    await v.verify_token(token(signer))
    assert jwks.fetches == 2


# REQ-002-D107
async def test_a_removed_key_stops_working_within_5_minutes(jwks: FakeJwks, signer: Signer) -> None:
    clock = Clock()
    v = verifier(jwks, clock=clock)
    assert await v.verify_token(token(signer)) is not None
    jwks.signers[:] = [rsa_signer("key-2", key=1)]  # rotated: key-1 removed, key-2 added
    clock.now += 301
    assert await refusal(v, token(signer)) == "unknown key"


# REQ-002-D153
async def test_unknown_kids_refetch_at_most_once_in_30_s(jwks: FakeJwks, signer: Signer) -> None:
    clock = Clock()
    v = verifier(jwks, clock=clock)
    await v.verify_token(token(signer))
    assert jwks.fetches == 1
    clock.now += 31
    for i in range(5):
        await v.verify_token(token(rsa_signer(f"unknown-{i}", key=1)))
    assert jwks.fetches == 2


async def test_a_new_key_is_found_by_its_kid(jwks: FakeJwks, signer: Signer) -> None:
    clock = Clock()
    v = verifier(jwks, clock=clock)
    await v.verify_token(token(signer))
    rotated = rsa_signer("key-2", key=1)
    jwks.signers.append(rotated)
    clock.now += 31
    assert await v.verify_token(token(rotated)) is not None


async def test_unreachable_jwks_without_keys_raises(jwks: FakeJwks, signer: Signer) -> None:
    jwks.down = True
    with pytest.raises(KeysUnavailable):
        await verifier(jwks).verify_token(token(signer))


# REQ-002-D108, REQ-002-D109
async def test_cached_keys_work_until_5_minutes_then_503(jwks: FakeJwks, signer: Signer) -> None:
    clock = Clock()
    v = verifier(jwks, clock=clock)
    assert await v.verify_token(token(signer)) is not None
    jwks.down = True
    clock.now += 299
    assert await v.verify_token(token(signer)) is not None
    clock.now += 2
    with pytest.raises(KeysUnavailable):
        await v.verify_token(token(signer))


# REQ-002-D137
async def test_each_jwks_fetch_logs_its_outcome_and_keys(
    jwks: FakeJwks, signer: Signer, logs: Logs
) -> None:
    """The `jwks` line of REQ-002-PRS-NF008."""
    clock = Clock()
    v = verifier(jwks, clock=clock)
    assert await v.verify_token(token(signer)) is not None
    jwks.down = True
    clock.now += 301
    with pytest.raises(KeysUnavailable):
        await v.verify_token(token(signer))
    lines = [
        {k: value for k, value in line.items() if k not in ("time", "event")}
        for line in logs.events("jwks")
    ]
    assert lines == [
        {"level": "info", "outcome": "fetched", "keys": 1},
        {"level": "warning", "outcome": "failed", "reason": "status 503", "keys": 0},
    ]


# REQ-002-D138, REQ-002-D139, REQ-002-D140, REQ-002-D141, REQ-002-D143
@pytest.mark.parametrize(
    ("response", "reason"),
    [
        (httpx2.Response(404), "status 404"),
        (httpx2.Response(200, content=b" " * (MAX_JWKS_BYTES + 1)), "too large"),
        (httpx2.Response(200, json={"jwks": []}), "no keys"),
        (
            httpx2.Response(
                200, json={"keys": [{"kty": "RSA", "kid": "b", "n": "x", "e": "AQAB"}]}
            ),
            "no usable signing keys",
        ),
        (httpx2.Response(200, content=b"[" * 200_000), "RecursionError"),
    ],
)
async def test_a_failed_jwks_fetch_logs_why(
    signer: Signer, logs: Logs, response: httpx2.Response, reason: str
) -> None:
    """The `jwks` line of REQ-002-PRS-NF008 tells a wrong URL from keys Enterich can't use."""

    def handle(request: httpx2.Request) -> httpx2.Response:
        return response

    client = httpx2.AsyncClient(transport=httpx2.MockTransport(handle))
    v = Verifier(settings(), JwksCache(JWKS_URL, client))
    with pytest.raises(KeysUnavailable):
        await v.verify_token(token(signer))
    [line] = logs.events("jwks")
    assert (line["outcome"], line["reason"]) == ("failed", reason)


# REQ-002-D042
@pytest.mark.parametrize("keys", [[], [{"kty": "RSA", "kid": "broken", "n": "x", "e": "AQAB"}]])
async def test_a_jwks_without_usable_keys_counts_as_unavailable(
    signer: Signer, keys: list[dict[str, Any]]
) -> None:
    jwks = FakeJwks([], extra_keys=keys)
    with pytest.raises(KeysUnavailable):
        await verifier(jwks).verify_token(token(signer))


@pytest.mark.parametrize("body", [[], None, "x", 1])
async def test_a_jwks_that_is_not_a_json_object_counts_as_unavailable(
    signer: Signer, body: object
) -> None:
    def handle(request: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(200, content=json.dumps(body).encode())

    client = httpx2.AsyncClient(transport=httpx2.MockTransport(handle))
    v = Verifier(settings(), JwksCache(JWKS_URL, client))
    with pytest.raises(KeysUnavailable):
        await v.verify_token(token(signer))


# The JWKS body is read in chunks up to a cap (REQ-002-URS-NF009, bounded work).
class Chunks(httpx2.AsyncByteStream):
    def __init__(self, body: bytes, size: int = 64 * 1024) -> None:
        self._parts = [body[i : i + size] for i in range(0, len(body), size)]

    async def __aiter__(self) -> AsyncIterator[bytes]:
        for part in self._parts:
            yield part


class Trickle(httpx2.AsyncByteStream):
    """An answer that never ends: each part comes soon after the one before."""

    async def __aiter__(self) -> AsyncIterator[bytes]:
        while True:
            await anyio.sleep(0.05)
            yield b" "


# REQ-002-D169
def test_the_limits_of_a_jwks_fetch_are_those_of_the_spec() -> None:
    assert auth.JWKS_FETCH_TIMEOUT == 15
    assert auth.MAX_JWKS_BYTES == 1024 * 1024


# REQ-002-D142, REQ-002-D170
async def test_a_jwks_still_arriving_after_the_limit_counts_as_unavailable(
    signer: Signer, logs: Logs, monkeypatch: pytest.MonkeyPatch
) -> None:
    # REQ-002-PRS-NF011: the client's own timeout starts anew with each part
    monkeypatch.setattr(auth, "JWKS_FETCH_TIMEOUT", 0.2)

    def handle(request: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(200, stream=Trickle())

    client = httpx2.AsyncClient(transport=httpx2.MockTransport(handle))
    v = Verifier(settings(), JwksCache(JWKS_URL, client))
    with anyio.fail_after(2), pytest.raises(KeysUnavailable):
        await v.verify_token(token(signer))
    [line] = logs.events("jwks")
    assert (line["outcome"], line["reason"]) == ("failed", "too slow")


def chunked_jwks(signer: Signer, length: int) -> JwksCache:
    """A JWKS of `length` bytes, padded with an extra member, sent in 64 KiB chunks."""
    head = json.dumps({"keys": [signer.jwk()], "pad": ""}).encode()
    body = head[:-2] + b" " * (length - len(head)) + head[-2:]

    def handle(request: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(200, stream=Chunks(body))

    return JwksCache(JWKS_URL, httpx2.AsyncClient(transport=httpx2.MockTransport(handle)))


async def test_a_jwks_of_1_mib_in_chunks_is_read_whole(signer: Signer) -> None:
    v = Verifier(settings(), chunked_jwks(signer, MAX_JWKS_BYTES))
    assert await v.verify_token(token(signer)) is not None


# REQ-002-D171
async def test_a_jwks_over_1_mib_counts_as_unavailable(signer: Signer, logs: Logs) -> None:
    v = Verifier(settings(), chunked_jwks(signer, MAX_JWKS_BYTES + 1))
    with pytest.raises(KeysUnavailable):
        await v.verify_token(token(signer))
    [line] = logs.events("jwks")
    assert line["outcome"] == "failed"


async def test_an_empty_refresh_keeps_the_known_keys(jwks: FakeJwks, signer: Signer) -> None:
    clock = Clock()
    v = verifier(jwks, clock=clock)
    assert await v.verify_token(token(signer)) is not None
    saved = list(jwks.signers)
    jwks.signers.clear()
    clock.now += 31
    await v.verify_token(token(rsa_signer("unknown", key=1)))
    jwks.signers.extend(saved)
    assert await v.verify_token(token(signer)) is not None


async def test_a_slow_fetch_doesnt_hold_up_known_keys(signer: Signer) -> None:
    release = anyio.Event()
    fetches = 0

    async def handle(request: httpx2.Request) -> httpx2.Response:
        nonlocal fetches
        fetches += 1
        if fetches > 1:
            await release.wait()
        return httpx2.Response(200, json={"keys": [signer.jwk()]})

    clock = Clock()
    s = settings()
    v = Verifier(
        s, JwksCache(s.jwks_url, httpx2.AsyncClient(transport=httpx2.MockTransport(handle)), clock)
    )
    assert await v.verify_token(token(signer)) is not None
    clock.now += 31
    async with anyio.create_task_group() as tg:
        tg.start_soon(v.verify_token, token(rsa_signer("unknown", key=1)))
        await anyio.sleep(0.05)
        with anyio.fail_after(1):
            assert await v.verify_token(token(signer)) is not None
        release.set()


# REQ-002-D154
async def test_an_outage_is_retried_at_most_every_30_s(jwks: FakeJwks, signer: Signer) -> None:
    clock = Clock()
    jwks.down = True
    v = verifier(jwks, clock=clock)
    for _ in range(5):
        with pytest.raises(KeysUnavailable):
            await v.verify_token(token(signer))
    assert jwks.fetches == 1
    jwks.down = False
    clock.now += 30
    assert await v.verify_token(token(signer)) is not None
    assert jwks.fetches == 2
