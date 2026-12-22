# REQ-002: Enterich Service — Requirement Specification

| Meta | Value |
| :- | :- |
| **Status** | Baselined |
| **Version** | 1.2 |
| **Date** | 2026-12-22 |
| **Next case key** | D204 |
| **Author** | loxy (drafted with Claude) |

## Intended Use

The service around Enterich's operations: who may connect and how (an OAuth resource server for MCP over Streamable HTTP), the one ERPNext credential it holds, its configuration, its log, its limits on requests and on the wait for ERPNext, and its health endpoint.

Out of scope: as [REQ-001's Intended Use](req-001-core.md#intended-use) says, issuing tokens and signing users in, browser-based clients and network access control among it.

[REQ-001](req-001-core.md) holds the personas, user stories and terms used here, and the rules for the operations.

## Requirement Rules

- SHALL = mandatory · SHOULD = recommended · MAY = optional
- Every SHALL verifiable (test / benchmark / inspection / analysis)
- One requirement = one idea

## URS — Non-Functional

#### REQ-002-URS-NF001: Only the agent identity gets in

**Description**: Enterich SHALL serve operations only to a caller presenting an access token issued for Enterich by the configured authorization server to the agent identity.

**Related User Stories**: REQ-001-P1-3, REQ-001-P1-4 | **Rationale**: A browser signed in as a person can obtain a token for that person through the agent's client; the subject check is then the only fence.

#### REQ-002-URS-NF002: Standard MCP sign-in

**Description**: An MCP client following the MCP authorization specification SHALL be able to discover the authorization server from Enterich and start the sign-in on its own.

**Related User Stories**: REQ-001-P1-1, REQ-001-P5-2 | **Rationale**: Clients start the sign-in only from a 401 that points to the protected resource metadata. A client that finds no `scopes_supported` there requests every scope the authorization server advertises, and the authorization server refuses the sign-in when the client isn't allowed one of them (`invalid_scope`).

#### REQ-002-URS-NF003: ERPNext's permissions are the hard limit

**Description**: Every call Enterich makes to ERPNext SHALL run as the agent user, and Enterich SHALL hold no other ERPNext credential.

**Related User Stories**: REQ-001-P1-3, REQ-001-P2-1, REQ-001-P5-2 | **Rationale**: No bug in Enterich can then exceed what ERPNext allows the agent user.

#### REQ-002-URS-NF004: Kill switches take effect

**Description**: Enterich SHALL stop serving the agent:

- on the next operation after the agent user is disabled in ERPNext, and
- once the current access token expires, give or take the configured clock leeway (REQ-002-PRS-NF001), after the agent identity is disabled at the authorization server.

**Related User Stories**: REQ-001-P1-4 | **Rationale**: Clients hold refresh or offline tokens, so signing out ends nothing; disabling the users must.

#### REQ-002-URS-NF005: Attribution

**Description**: Enterich SHALL record each operation with the token's subject and session, its arguments and its outcome.

**Related User Stories**: REQ-001-P1-6, REQ-001-P2-1, REQ-001-P3-1 | **Rationale**: ERPNext shows that the agent user changed a document; Enterich's log shows which connection and when.

#### REQ-002-URS-NF006: Secrets stay secret

**Description**: Enterich SHALL NOT write the ERPNext API key or secret, or any access or refresh token, to its logs, its errors or its tool results.

**Related User Stories**: REQ-001-P1-3, REQ-001-P1-4, REQ-001-P5-2 | **Rationale**: Logs travel to log stores and screens; a leaked key bypasses every limit but ERPNext's role.

#### REQ-002-URS-NF007: Client-neutral

**Description**: Enterich SHALL behave the same for every MCP client and SHALL NOT depend on a particular client.

**Related User Stories**: REQ-001-P4-1 | **Rationale**: Further clients (local models, agents without a person) are expected; client specifics belong to the authorization server's clients and the deployment.

#### REQ-002-URS-NF008: Deployment-neutral

**Description**: Everything a deployment differs in SHALL come from configuration.

**Related User Stories**: REQ-001-P5-1 | **Rationale**: One image serves every site; no site's facts go into the code.

#### REQ-002-URS-NF009: Bounded work per request

**Description**: Enterich SHALL bound the size of each request, each result and each wait on ERPNext, and SHALL keep a rejection cheap.

**Related User Stories**: REQ-001-P4-2, REQ-001-P5-3 | **Rationale**: Clients ask for the largest page unprompted; after a refused sign-in a client was seen retrying about 50 times within minutes.

#### REQ-002-URS-NF010: Operable

**Description**: The deployment SHALL be able to tell whether Enterich is running without a token and without Enterich calling ERPNext or the authorization server.

**Related User Stories**: REQ-001-P5-3 | **Rationale**: Platform probes restart a stuck instance; a probe that needs credentials or an upstream turns an upstream outage into restarts.

#### REQ-002-URS-NF011: Rights known exactly

**Description**: The deployer SHALL be able to see exactly which ERPNext rights Enterich's operations need, which ERPNext site settings they work under, and which settings the authorization server must provide.

**Related User Stories**: REQ-001-P5-2 | **Rationale**: Rights granted "to be safe" widen what a manipulated agent can do; rights missing make operations fail at the site.

## PRS — Non-Functional

#### REQ-002-PRS-NF001: Token check

**Description**:

- **Token**: Enterich SHALL accept on its MCP endpoint only a bearer access token that:
  - is a JWT signed with an asymmetric algorithm from the configured list (default RS256) by a key from the configured JWKS URL, named by the token's `kid` and of the algorithm the key names if it names one, and no other source of keys (`jku`, `x5u`, `jwk` and `x5c` headers are ignored);
  - carries the configured issuer as `iss` and Enterich's resource URL in `aud`;
  - carries `exp` and `iat`, is not expired, not used before `nbf` and not issued in the future, each within the configured clock leeway (default 5 s, at most 60 s);
  - names the configured client in `azp`, or in `client_id` when `azp` is absent; if both are present, they are equal;
  - carries the configured subject as `sub`;
  - marks itself as an access token: header `typ` `at+jwt` or `application/at+jwt` (compared case-insensitively), or claim `typ` `Bearer`; a claim `typ` other than `Bearer` rules it out whatever the header;
  - is at most 8 KiB long.
- **Answer**: Enterich SHALL answer:
  - a missing or refused token with 401;
  - a token whose `scope` claim (space-separated) lacks a configured required scope with 403 `insufficient_scope`;
  - a token it can't check because no signing keys are available with 503 and `Retry-After: 30`.

**Related URS**: REQ-002-URS-NF001, REQ-002-URS-NF004

**Definition of Done**:

- D001 Token, Answer: wrong issuer: refused with 401.
- D002 Token, Answer: wrong audience: refused with 401.
- D003 Token, Answer: wrong client: refused with 401.
- D004 Token, Answer: wrong subject: refused with 401.
- D005 Token, Answer: wrong key: refused with 401.
- D006 Token, Answer: claim `typ` ID: refused with 401.
- D007 Token, Answer: claim `typ` Refresh: refused with 401.
- D008 Token, Answer: claim `typ` ID under header `typ` `at+jwt`: refused with 401.
- D009 Token, Answer: no access-token marker: refused with 401.
- D010 Token, Answer: `azp` missing with no `client_id`: refused with 401.
- D011 Token, Answer: `azp` and `client_id` differing: refused with 401.
- D012 Token, Answer: an `azp` or `client_id` that isn't a string: refused with 401.
- D013 Token, Answer: no `exp`: refused with 401.
- D014 Token, Answer: no `iat`: refused with 401.
- D015 Token, Answer: expired beyond the leeway: refused with 401.
- D016 Token, Answer: `nbf` in the future beyond the leeway: refused with 401.
- D017 Token, Answer: `iat` in the future beyond the leeway: refused with 401.
- D018 Token, Answer: `alg` none: refused with 401.
- D019 Token, Answer: HS256 keyed with the public key: refused with 401.
- D020 Token, Answer: an asymmetric algorithm outside the configured list: refused with 401.
- D021 Token: an algorithm other than the one the key names: refused.
- D022 Token, Answer: unknown `kid`: refused with 401.
- D023 Token, Answer: a `kid` with a newline: refused with 401.
- D024 Token: a `kid` with a newline forges no log line.
- D025 Token, Answer: not a JWT: refused with 401.
- D026 Token, Answer: a 9 KiB token: refused with 401.
- D027 Token: a token of exactly 8 KiB: accepted.
- D028 Answer: no token: 401.
- D029 Token: a token expired within the leeway: accepted.
- D030 Token: `nbf` in the future within the leeway: accepted.
- D031 Token: `iat` in the future within the leeway: accepted.
- D032 Token: the client in `client_id` alone: accepted.
- D033 Token: header `typ` `application/at+jwt`: accepted.
- D034 Token: header `typ` `AT+JWT`: accepted.
- D035 Token: a token with a `jku` header causes no fetch from that URL.
- D036 Token: a token with an `x5u` header causes no fetch from that URL.
- D037 Token: a token signed by the key in its own `jwk` header: refused.
- D038 Token: a token signed by the key of the certificate in its own `x5c` header: refused.
- D039 Token, Answer: a redirect from the JWKS URL isn't followed: 503.
- D040 Answer: without the required scope: 403 with `insufficient_scope`.
- D041 Answer: JWKS unreachable and no keys cached: 503 with `Retry-After: 30`.
- D042 Answer: a JWKS without usable signing keys counts as unreachable.
- D043 Token: a leeway above 60 s stops Enterich at start.
- D192 Token, Answer: no `kid`: refused with 401.
- Verification: test.

#### REQ-002-PRS-NF002: Protected resource metadata

**Description**:

- **Metadata**: Enterich SHALL serve its protected resource metadata at the well-known path for its resource URL (RFC 9728), without authentication and whatever the request's Authorization header, with:
  - `resource` equal to the configured resource URL;
  - `authorization_servers` holding only the issuer;
  - `scopes_supported` listing the required scopes (default `openid`);
  - `bearer_methods_supported` `header`.
- **401**: Every 401 SHALL carry `WWW-Authenticate: Bearer` with `resource_metadata` pointing to the protected resource metadata.

**Related URS**: REQ-002-URS-NF002

**Definition of Done**:

- D044 401: A request without a token gets 401 whose `WWW-Authenticate` is `Bearer` with the metadata URL as `resource_metadata`.
- D045 401: A request with a refused token gets the same `WWW-Authenticate`.
- D046 Metadata: The metadata has the four fields with the configured values.
- D047 Metadata: The metadata is served without a token at the well-known path of the configured resource URL, and at no other.
- D048 Metadata: The metadata is served with a garbage bearer token in the request.
- D049 Metadata: The metadata is served with a token while the JWKS is unreachable.
- Verification: test.

#### REQ-002-PRS-NF003: MCP endpoint

**Description**: Enterich SHALL serve MCP over Streamable HTTP, stateless, with JSON responses, at exactly the path of its resource URL, for the protocol revisions 2025-06-18, 2025-11-25 and 2026-07-28:

- POST only, any other method (including OPTIONS) answered with 405 and `Allow: POST` before the token check;
- its path with a trailing slash answered with 404, not redirected;
- no session state between requests.

**Related URS**: REQ-002-URS-NF002, REQ-002-URS-NF007

**Definition of Done**:

- D050 Under revision 2025-06-18, POST `initialize` answers 200 with JSON.
- D051 Under revision 2025-06-18, POST `tools/list` answers 200 with JSON.
- D052 Under revision 2025-11-25, POST `initialize` answers 200 with JSON.
- D053 Under revision 2025-11-25, POST `tools/list` answers 200 with JSON.
- D054 Under revision 2026-07-28, a single `tools/list` exchange without `initialize` answers 200 with JSON.
- D055 GET with a garbage token answers 405 with `Allow: POST`.
- D056 DELETE with a garbage token answers 405 with `Allow: POST`.
- D057 OPTIONS with a garbage token answers 405 with `Allow: POST`.
- D058 The endpoint is served at exactly the path of the configured resource URL.
- D059 The path with a trailing slash answers 404.
- D060 Two requests to different Enterich processes behind one URL succeed in sequence without an MCP session.
- Verification: test.

#### REQ-002-PRS-NF004: No client-specific behaviour

**Description**:

- **No branch**: Enterich's code SHALL NOT branch on the client's own name and version (`clientInfo`), User-Agent or Origin.
- **Origin**: Enterich's code SHALL accept requests with any or no Origin header ([ADR-002](../arc42/adr/ADR-002-mcp-sdk-stateless-streamable-http.md) records why this departs from the MCP transport's Origin check).

**Related URS**: REQ-002-URS-NF007

**Definition of Done**:

- D061 No branch, Origin: Requests with three different Origin values and none get the same answer.
- D062 No branch: Requests with three different User-Agent values and none get the same answer.
- D063 No branch: Requests whose `clientInfo` names three different clients get the same answer.
- D064 No branch: No code path reads User-Agent for a decision (inspection)
- D065 No branch: No code path reads the client's name or version for a decision (inspection)
- Verification: test and inspection.

#### REQ-002-PRS-NF005: Configuration from the environment

**Description**:

- **Source**: Enterich SHALL take its whole configuration from environment variables whose names begin with `ENTERICH_`; the HTTP server's own variables, such as `WEB_CONCURRENCY`, change nothing.
- **Start**: Enterich SHALL validate its whole configuration at start, and refuse to start with a message naming each missing or invalid variable, without printing the value of a secret. A listen address (`ENTERICH_HOST`) that can't be resolved is invalid; one that resolves but isn't this machine's stops Enterich after the `start` line, with the server's own message.
- **URLs**: Enterich SHALL accept:
  - the resource, issuer and JWKS URLs only with `https` (plain `http` only for a loopback host);
  - the resource URL only in canonical form: lower-case scheme and host, no default port, and a path of plain segments (letters, digits, `-`, `.`, `_` and `~`, none starting with a dot) without a trailing slash;
  - the issuer URL only with a lower-case host and no default port;
  - no URL with user information, a query or a fragment.
- **Warnings**: An `http` ERPNext URL to a host other than loopback, and an `ENTERICH_` variable Enterich doesn't know, SHALL each log a warning at start.

**Related URS**: REQ-002-URS-NF008, REQ-002-URS-NF006, REQ-002-URS-NF001

**Definition of Done**:

- D066 Start: Starting without each required variable stops Enterich with its name.
- D067 Start: Starting with several missing and invalid variables stops Enterich, naming each.
- D068 Start: An invalid URL stops Enterich with name and rule.
- D069 Start: An invalid leeway stops Enterich with name and rule.
- D070 Start: An invalid algorithm stops Enterich with name and rule.
- D071 Start: An invalid time zone stops Enterich with name and rule.
- D072 Start: An invalid operation name stops Enterich with name and rule.
- D073 Start: An empty list of operations stops Enterich with name and rule.
- D074 Start: An invalid limit of drafts per hour stops Enterich with name and rule.
- D075 Start: An empty scope list stops Enterich with name and rule.
- D076 Start: An invalid port stops Enterich with name and rule.
- D077 Start: An invalid log level stops Enterich with name and rule.
- D203 Start: A listen address that can't be resolved stops Enterich with name and rule.
- D078 Start: An empty ERPNext Host stops Enterich with name and rule.
- D079 Start: An invalid ERPNext Host stops Enterich with name and rule.
- D080 Start, URLs: `http://id.example.com/…` as issuer URL stops Enterich.
- D081 Start, URLs: `http://id.example.com/…` as JWKS URL stops Enterich.
- D082 Start, URLs: A plain `http` resource URL to a host other than loopback stops Enterich.
- D083 URLs: Plain `http` resource, issuer and JWKS URLs to loopback hosts are taken.
- D084 Start, URLs: A resource URL with an upper-case scheme stops Enterich.
- D085 Start, URLs: A resource URL with an upper-case host stops Enterich.
- D086 Start, URLs: A resource URL with its scheme's default port stops Enterich.
- D087 Start, URLs: A resource URL whose path ends in a slash stops Enterich.
- D088 Start, URLs: `https://erp.example.com` as resource URL, without a path, stops Enterich.
- D089 Start, URLs: A resource URL with a query stops Enterich.
- D090 Start, URLs: A resource URL with a fragment stops Enterich.
- D091 Warnings: `http://erp.internal` as ERPNext URL starts Enterich with a warning in the `start` line.
- D092 Warnings: A plain `http` ERPNext URL to a loopback host starts Enterich without a warning.
- D093 Warnings: A variable `ENTERICH_TOOL` starts Enterich with a warning in the `start` line.
- D094 Start: The line for a configuration Enterich refuses contains neither the API key nor the API secret.
- D095 Source: The configuration guide lists exactly the variables Enterich knows.
- D096 Source: Enterich's code reads every `ENTERICH_` variable it knows and no other variable.
- D193 Start, URLs: An issuer URL with an upper-case host stops Enterich.
- D194 Start, URLs: An issuer URL with its scheme's default port stops Enterich.
- D195 Start, URLs: A resource URL whose path has a percent-encoded, an empty or a dot segment stops Enterich.
- D196 Start, URLs: Each URL with user information stops Enterich.
- D197 Start, URLs: An issuer, JWKS, ERPNext or public ERPNext URL with a query or a fragment stops Enterich.
- D199 Source: With `WEB_CONCURRENCY` 2 in the environment, Enterich starts as without it.
- Verification: test and inspection.

#### REQ-002-PRS-NF006: One ERPNext credential

**Description**:

- **Calls**: Enterich SHALL authenticate every ERPNext call with the configured API key and secret of the agent user and no other credential, a cookie included, and SHALL send the configured Host and `Accept-Language: en`.
- **Redirects**: Enterich SHALL NOT follow redirects from ERPNext.
- **Proxy**: Enterich SHALL NOT take a proxy from the environment.

**Related URS**: REQ-002-URS-NF003, REQ-002-URS-NF006

**Definition of Done**:

- D097 Calls: Every request the fake ERPNext receives carries `Authorization: token <key>:<secret>`.
- D098 Calls: Every request the fake ERPNext receives carries the configured Host.
- D099 Calls: Every request the fake ERPNext receives carries `Accept-Language: en`.
- D100 Calls: After an answer that sets a cookie, the next request carries none.
- D101 Redirects: A redirect from ERPNext ends as a refusal, not a second request.
- D102 Proxy: With `HTTPS_PROXY` and `HTTP_PROXY` set, requests still go directly to the configured URL.
- D103 Calls: On a site whose System Settings language is German, the General Ledger's `party_type` comes in English.
- D104 Calls: On a site whose System Settings language is German, ERPNext's error messages come in English.
- D105 Calls: On a site whose System Settings language is German, the remark ERPNext writes on a journal entry draft comes in English.
- Verification: test and inspection.

#### REQ-002-PRS-NF007: No authorization cache

**Description**:

- **No cache**: Enterich SHALL check the token on every request and SHALL keep no ERPNext session, response cache or token cache, except the agent user's name (REQ-001, ERPNext calls).
- **JWKS**: The JWKS MAY be cached for at most 5 minutes.

**Related URS**: REQ-002-URS-NF004

**Definition of Done**:

- D106 No cache: After the fake ERPNext starts refusing the agent's key, the next operation fails with ERPNext's refusal.
- D107 No cache, JWKS: A token that was accepted is refused within 5 minutes after its key is removed from a JWKS that can be fetched.
- D108 JWKS: With the JWKS unreachable, tokens signed with cached keys are accepted until the cache is 5 minutes old.
- D109 JWKS: With the JWKS unreachable, tokens signed with cached keys are answered with 503 after the cache is 5 minutes old.
- Verification: test.

#### REQ-002-PRS-NF008: Log

**Description**:

- **Log**: Enterich SHALL write its log to standard output as one JSON object per line, including lines from the libraries and the HTTP server, with the events below.
- **Level**: `ENTERICH_LOG_LEVEL` SHALL filter only the `library` lines; Enterich's own events are always written.

| Event | When | Fields besides `time`, `level`, `event` |
| :- | :- | :- |
| `start` | at start | version, resource URL, issuer, client, subject, company, leeway, offered operations, warnings |
| `operation` | each operation | operation, `call` (Enterich's random ID of the operation, 12 hexadecimal digits, which a written draft's comment names; REQ-001-PRS-F015), `request_id` (the ID of the client's JSON-RPC request, as a string cut to 200 characters), arguments (strings and keys cut to 200 characters, lists and objects to their first 100 items), `sub`, `sid` (null when the token has none), `outcome` (`{"rows": n}`, `{"document": "<name>"}`, or `{"refusal": "<text>"}` with the refusal as in REQ-001-PRS-F008), duration, number of ERPNext calls and their total duration |
| `rejection` | each rejection | status, reason, and `sub` and client, each cut to 64 characters as JSON writes them, where the signature, the issuer, the audience, the times and the required claims were valid |
| `jwks` | each JWKS fetch | outcome, number of keys, and for a failed fetch the reason: `status <code>`, `too large`, `too slow`, `no keys`, `no usable signing keys`, or the type of a transport or JSON error |
| `error` | an unexpected exception, or a configuration Enterich refuses | operation and its `call` if any, exception type, message (cut to 300 characters) and traceback without secrets; for a refused configuration, the problems |
| `library` | a line from a library or the HTTP server | logger, message, and the exception type and traceback if any |

**Related URS**: REQ-002-URS-NF005

**Definition of Done**:

- D110 Log: The start writes one `start` line to standard output with the fields of the table.
- D111 Log: A test that creates a draft finds one `operation` line with the operation, `sid`, the request's ID, the draft's number and the call ID the draft's comment names.
- D112 Log: A list writes one `operation` line with its arguments, `sub`, the number of rows, the number of ERPNext calls and both durations.
- D113 Log: A refused update finds one `operation` line with the refusal.
- D114 Log: Two operations have different call IDs.
- D115 Log: With a fake ERPNext that delays each answer, a create making three ERPNext calls logs 3 calls and an ERPNext duration of at least the three delays, within its total duration.
- D116 Log: A newline in an argument doesn't break the line.
- D117 Log: A quote in an argument doesn't break the line.
- D118 Log: A Unicode line separator (U+0085) in an argument doesn't break the line.
- D119 Log: A Unicode line separator (U+2028) in an argument doesn't break the line.
- D120 Log: A Unicode line separator (U+2029) in an argument doesn't break the line.
- D121 Log: A 10,000-character key is cut to 200 characters.
- D122 Log: A 10,000-character string in an argument is cut to 200 characters.
- D123 Log: A list of 10,000 items is cut to its first 100.
- D124 Log: An object of 10,000 members is cut to its first 100.
- D125 Log: A 10,000-character request ID is cut to 200 characters.
- D126 Log: An unexpected exception in an operation writes one `error` line with the operation, its call ID and the traceback, and one `operation` line with the same call ID.
- D127 Log: On an unexpected exception in an operation, the agent gets a tool error without the exception's text (REQ-001-PRS-F008).
- D128 Log: An unexpected exception outside an operation writes one `error` line with its type, message and traceback.
- D129 Log: A configuration Enterich refuses writes one `error` line with the problems.
- D130 Log: A line from the HTTP server is written as a `library` line with its logger and message.
- D131 Log: An exception a library logs is written with its type and traceback.
- D132 Log: Every line captured in a test run parses as JSON.
- D133 Log: Every line captured in a test run has a known event.
- D134 Level: With `ENTERICH_LOG_LEVEL=ERROR`, `start` lines are still written.
- D135 Level: With `ENTERICH_LOG_LEVEL=ERROR`, `rejection` lines are still written.
- D136 Level: With `ENTERICH_LOG_LEVEL=ERROR`, library lines below error are not written.
- D137 Log: A successful JWKS fetch writes one `jwks` line with the outcome and the number of keys.
- D138 Log: A JWKS fetch answered with a status other than 200 writes one `jwks` line naming the status.
- D139 Log: A JWKS over 1 MiB writes one `jwks` line with the reason `too large`.
- D140 Log: A JWKS without a list of keys writes one `jwks` line with the reason `no keys`.
- D141 Log: A JWKS without a usable signing key writes one `jwks` line with the reason `no usable signing keys`.
- D142 Log: A JWKS answer that arrives too slowly writes one `jwks` line with the reason `too slow`.
- D143 Log: A JWKS answer the JSON parser fails on writes one `jwks` line with the error's type.
- D198 Log: A JWKS fetch whose connection fails writes one `jwks` line with the error's type.
- D200 Log: The message of a 1,000-character exception is cut to 300 characters in the `error` line.
- D201 Log: A `sub` and a client of 65 characters are cut to 64 in the `rejection` line.
- Verification: test.

#### REQ-002-PRS-NF009: Rejection log

**Description**:

- **Rejections**: Enterich SHALL log each rejection on the MCP path as one line of at most 300 characters, whatever the cause (missing token, refused token, missing scope, no signing keys), and SHALL NOT log rejections for other paths. A rejected request SHALL cause no ERPNext call.
- **JWKS**: Enterich SHALL NOT fetch the JWKS more than once in 30 seconds because of unknown key IDs or after a failed fetch.

**Related URS**: REQ-002-URS-NF005, REQ-002-URS-NF009

**Definition of Done**:

- D144 Rejections: 50 requests with a token for a person's subject produce 50 lines of at most 300 characters each, with the reason, `sub` and client.
- D145 Rejections: 50 requests with a token for a person's subject produce no ERPNext call.
- D146 Rejections: A refused token with a long `sub` and client of characters JSON escapes produces one line of at most 300 characters.
- D147 Rejections: A token with a bad signature produces a line without `sub` and client.
- D148 Rejections: A request without a token produces one line.
- D149 Rejections: A request with a missing scope produces one line.
- D150 Rejections: A request while no signing keys are available produces one line.
- D151 Rejections: A garbage bearer token sent to `/healthz` produces no `rejection` line.
- D152 Rejections: A garbage bearer token sent to the metadata path produces no `rejection` line.
- D153 JWKS: Five tokens with unknown `kid` within 30 s cause at most one JWKS fetch.
- D154 JWKS: Five tokens within 30 s after a failed fetch cause no further JWKS fetch.
- Verification: test.

#### REQ-002-PRS-NF010: Nothing secret leaves Enterich

**Description**: No log line, error message or tool result SHALL contain the API key, the API secret or a bearer token, including from a failed token check or a failed ERPNext call.

**Related URS**: REQ-002-URS-NF006

**Definition of Done**:

- D155 For every token case of REQ-002-PRS-NF001, neither the payload nor the signature segment of the token is in the captured log or the response.
- D156 An ERPNext refusal whose message contains the API key or the API secret reaches the agent without them.
- D202 An ERPNext call that ends without a usable answer (ERPNext unreachable, a redirect, no JSON, over the size limit) reaches the agent without the API key and the API secret, even if ERPNext's answer or the error has them.
- D157 An unexpected exception whose message contains the API key and the API secret is logged and answered without them.
- D158 A test run that calls every operation finds neither the API key, the API secret, nor the payload or signature segment of the token in the captured log or in any answer.
- Verification: test.

#### REQ-002-PRS-NF011: Limits

**Description**:

- **Request body**: Enterich SHALL refuse request bodies over 1 MiB with 413, before the token check.
- **ERPNext response**: Enterich SHALL read at most 10 MiB of each ERPNext response.
- **ERPNext call**: Enterich SHALL end each ERPNext call after 30 seconds.
- **Operation**: Enterich SHALL end each operation, its comment on the draft included, after 60 seconds.
- **JWKS fetch**: Enterich SHALL end each JWKS fetch, its whole answer included, after 15 seconds, and read at most 1 MiB of it.

**Related URS**: REQ-002-URS-NF009

**Definition of Done**:

- D159 Request body: A 2 MiB POST gets 413 before the token check.
- D160 Request body: A body of exactly 1 MiB is taken.
- D161 Request body: A body one byte over 1 MiB gets 413, whether its length is declared or only counted.
- D162 ERPNext response: A 20 MiB ERPNext response ends as a tool error.
- D163 ERPNext response: A response of exactly 10 MiB is read whole.
- D164 ERPNext call: The limit of an ERPNext call is 30 s.
- D165 ERPNext call: A fake ERPNext that doesn't answer within the limit of a call produces a tool error.
- D166 Operation: The limit of an operation is 60 s.
- D167 Operation: A create whose calls together exceed the limit of an operation before ERPNext answers its write ends with a tool error.
- D168 Operation: Once the draft is written, the comment gets what is left of the operation's time, and REQ-001-PRS-F015 says what the result carries.
- D169 JWKS fetch: The limits of a JWKS fetch are 15 s and 1 MiB.
- D170 JWKS fetch: A JWKS answer still arriving at the time limit counts as a failed fetch.
- D171 JWKS fetch: A JWKS one byte over the size limit counts as a failed fetch.
- Verification: test.

#### REQ-002-PRS-NF012: Health endpoint

**Description**: Enterich SHALL answer `GET /healthz`, and `HEAD` as `GET`, with 200 without a token and without calling ERPNext or the authorization server.

**Related URS**: REQ-002-URS-NF010

**Definition of Done**:

- D172 `GET /healthz` without a token answers 200 while the fake ERPNext and JWKS are down.
- D173 `GET /healthz` calls neither ERPNext nor the JWKS.
- D174 `HEAD /healthz` answers 200.
- Verification: test.

#### REQ-002-PRS-NF013: Rights listed and proven

**Description**: Every operation SHALL work with exactly the ERPNext rights its area spec lists for it, and under the ERPNext site settings the configuration guide asks for; the settings Enterich needs from the authorization server SHALL be those its token check requires (REQ-002-PRS-NF001).

**Related URS**: REQ-002-URS-NF011

**Definition of Done**:

- D175 Every operation of the area specs has its rights listed in its area spec's Rights section.
- D176 Where a row lists write only if creator (REQ-001 Terms), ERPNext refuses the agent user's key to change a draft a person created.
- D177 Where a row lists write only if creator (REQ-001 Terms), ERPNext refuses the agent user's key to discard a draft a person created.
- D178 Run as an agent user holding exactly the DocType rights an operation's row lists, besides the role on the reports of every row and the rights ERPNext gives every desk user through the roles All and Desk User, the operation works.
- D179 With one listed right removed from an agent user holding the rights the area specs list, besides the rights ERPNext gives every desk user through the roles All and Desk User, the operations that need it are refused, except as D180 and D181 say. Enterich's refusal of a list that lacks fields counts (REQ-001-PRS-F018): with another row's select or the roles All and Desk User, ERPNext answers `list_items` without read on Item, and `list_customers` without read on Customer, with fewer fields.
- D180 Without read on Address, `get_customer` answers without addresses (All's rule for a user's own addresses).
- D181 Without read on Address, `get_supplier` answers without addresses (All's rule for a user's own addresses).
- D182 Every field the configuration guide's site settings name exists on the pinned ERPNext.
- D183 The end-to-end site has the switches the configuration guide asks for: customers and suppliers named by naming series, document sharing off, API request logging on, Frappe's MCP endpoint off.
- D184 The end-to-end site's agent user has the configuration guide's User Permission on the company, and no other.
- D185 A switch among the configuration guide's site settings that closes an endpoint closes it to the agent user's key.
- D186 The settings the guides ask of the authorization server are those the token check requires, or they are marked as going beyond it (inspection)
- Verification: inspection and test.

#### REQ-002-PRS-NF014: Nothing of a deployment in the repository

**Description**:

- **Deployment**: The repository SHALL name no host or email address of a deployment.
- **Hosts**: Each host in a URL SHALL be a reserved example or test name, an address that isn't public, a name no public site can have (a single label such as `valkey`, or under `internal`), a placeholder, or a public site on the repository's list of public hosts.
- **Email addresses**: Each email address SHALL be at a reserved example domain.

**Related URS**: REQ-002-URS-NF008

**Definition of Done**:

- D187 Hosts, Email addresses: A check over every tracked file finds no host in a URL and no email address that isn't allowed.
- D188 Deployment, Hosts: A company's host in a URL, planted in a file, fails the check, which names the file, the line and the host.
- D189 Deployment, Email addresses: An email address at a company's domain, planted in a file, fails the check, which names the file, the line and the address.
- D190 Hosts: Reserved example and test names, addresses that aren't public, names no public site can have and placeholders pass.
- D191 Hosts: A new public host passes only with an entry on the list.
- Verification: test.

## Acceptance Criteria Summary

- Only tokens of the configured agent identity, for Enterich, from the configured issuer, are accepted; every token case is answered as REQ-002-PRS-NF001 says; a missing token starts a client's sign-in through the metadata.
- Each operation is logged with `sub`, `sid` and outcome; no key, secret or token appears in any log, error or result.
- The whole configuration comes from the environment and is validated at start.
- Requests, ERPNext answers and waits are bounded; the health endpoint answers without credentials.

## Assumptions

Checked against Frappe v16.52 source:

- API key authentication accepts only enabled users, so disabling the agent user stops its key at the next request.
- ERPNext takes `Accept-Language` only for a Language that is enabled on the site (`get_all_languages`); with English disabled, it answers in the System Settings language again. Dates and amounts in the texts it writes keep the site's formats, which come from System Settings while the English Language sets none.

Checked on a real ERPNext v16 site by the end-to-end test:

- For a request with an API key, ERPNext takes the language from `Accept-Language`, else from System Settings, never from the agent user: it chooses before it checks the key (`HTTPRequest.set_lang`, `get_language`). Its messages, translated report values and the texts it writes at save, such as a journal entry's "Reference #… dated …" remark, come in that language; Enterich asks for English (REQ-002-PRS-NF006).

Not checked yet:

- The deployment limits who can reach Enterich's endpoint and how often; Enterich doesn't rate-limit per client.
- The authorization server issues short-lived access tokens (minutes, not hours); the second kill switch acts only when they expire.
- One Enterich instance serves one agent identity and one agent user; several identities run several instances ([ADR-003](../arc42/adr/ADR-003-local-token-check.md)).

## Open Questions

None at the moment.
