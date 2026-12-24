""






from __future__ import annotations

import math
import re


_SECRET_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("aws-access-key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("google-api-key", re.compile(r"\bAIza[0-9A-Za-z_\-]{35}\b")),
    ("slack-token", re.compile(r"\bxox[baprs]-[0-9A-Za-z-]{10,}")),
    ("github-token", re.compile(r"\bgh[pousr]_[0-9A-Za-z]{36,}\b")),
    ("openai-key", re.compile(r"\bsk-[A-Za-z0-9]{20,}\b")),
    ("anthropic-key", re.compile(r"\bsk-ant-[A-Za-z0-9_\-]{20,}\b")),
    ("private-key-block", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("jwt", re.compile(r"\beyJ[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}")),
    ("bearer", re.compile(r"(?i)\bBearer\s+[A-Za-z0-9_\-.]{20,}")),



    ("slack-app-token", re.compile(r"\bxapp-\d-[A-Za-z0-9-]{10,}")),
    ("slack-token-other", re.compile(r"\bxox[eo]-[0-9A-Za-z-]{10,}")),
    (
        "slack-webhook",
        re.compile(
            r"https?://hooks\.slack\.com/(?:services|workflows|triggers)/[A-Za-z0-9+/_-]{20,}"
        ),
    ),
    ("github-fine-grained-token", re.compile(r"\bgithub_pat_[A-Za-z0-9_]{40,}")),
    ("gitlab-token", re.compile(r"\bglpat-[A-Za-z0-9_-]{20,}")),
    ("aws-access-key-other", re.compile(r"\b(?:A3T[A-Z0-9]|ASIA|ABIA|ACCA)[A-Z2-7]{16}\b")),
    ("openai-project-key", re.compile(r"\bsk-(?:proj|svcacct|admin)-[A-Za-z0-9_-]{20,}")),
    ("google-oauth-client-secret", re.compile(r"\bGOCSPX-[A-Za-z0-9_-]{20,}")),
    ("google-oauth-access-token", re.compile(r"\bya29\.[0-9A-Za-z_-]{20,}")),
    ("google-oauth-refresh-token", re.compile(r"\b1//0[0-9A-Za-z_-]{30,}")),
    ("stripe-key", re.compile(r"\b(?:sk|rk|pk)_(?:live|test|prod)_[A-Za-z0-9]{10,99}\b")),
    ("huggingface-token", re.compile(r"\bhf_[A-Za-z0-9]{30,}\b")),
    ("notion-token", re.compile(r"\b(?:secret_[A-Za-z0-9]{40,}|ntn_[A-Za-z0-9]{40,})\b")),
    ("npm-token", re.compile(r"\bnpm_[A-Za-z0-9]{36}\b")),
    ("linear-key", re.compile(r"\blin_api_[A-Za-z0-9]{40}\b")),
    ("clickup-token", re.compile(r"\bpk_\d{6,}_[A-Z0-9]{32}\b")),

    ("url-credentials", re.compile(r"(?<=://)[^\s:/@]{1,64}:[^\s/@]{3,128}(?=@)")),


    (
        "private-key-full-block",
        re.compile(
            r"-----BEGIN[ A-Z0-9_-]{0,100}PRIVATE KEY(?: BLOCK)?-----[\s\S]*?"
            r"-----END[ A-Z0-9_-]{0,100}PRIVATE KEY(?: BLOCK)?-----"
        ),
    ),
    ("private-key-header", re.compile(r"-----BEGIN[ A-Z0-9_-]{0,100}PRIVATE KEY(?: BLOCK)?-----")),
)


_ALLOWED_TOKENS = re.compile(r"^[A-Za-z0-9_.\-/@]+$")


def _shannon_entropy(s: str) -> float:
    if not s:
        return 0.0
    counts: dict[str, int] = {}
    for ch in s:
        counts[ch] = counts.get(ch, 0) + 1
    n = len(s)
    return -sum((c / n) * math.log2(c / n) for c in counts.values())


def scan_for_secrets(text: str, *, entropy_threshold: float = 4.0, min_len: int = 24) -> list[str]:
    ""






    hits: list[str] = []
    for label, pat in _SECRET_PATTERNS:
        for m in pat.findall(text):
            frag = m if isinstance(m, str) else m[0]
            hits.append(f"{label} (length {len(frag)})")

    for token in re.findall(rf"[A-Za-z0-9+/_=\-]{{{min_len},}}", text):

        if not _ALLOWED_TOKENS.match(token):
            continue

        if "-" in token or "_" in token or "." in token or "/" in token:

            longest = max(re.split(r"[-_./]", token), key=len)
        else:
            longest = token
        if len(longest) >= min_len and _shannon_entropy(longest) >= entropy_threshold:
            hits.append(
                f"high-entropy (length {len(longest)}, H={_shannon_entropy(longest):.2f})"
            )
    return hits
