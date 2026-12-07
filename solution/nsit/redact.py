"""Secret redaction. Every string nsit writes to a file or to state.db goes through redact() first."""
import os
import re

MASK = "[redacted]"
# A key looks secret when one of its _-separated words is one of these (API_TOKEN, DB_PASS), or when it
# ends in one (apiKey, accessToken). "PASSED" or "keyboard" do not count.
SECRET_KEY = re.compile(r"(^|[_-])(KEY|TOKEN|SECRET|PASSWORD|PASSWD|PASS|PWD|AUTH|CREDENTIALS?|PRIVATE|COOKIE)S?($|[_-])"
                        r"|(key|token|secret|password)s?$", re.I)

PATTERNS = [
    # KEY=value / KEY: value where the key looks secret
    re.compile(r"\b([A-Za-z_][A-Za-z0-9_]*)(\s*[=:]\s*)(\"[^\"]*\"|'[^']*'|[^\s\"',;]+)"),
]
TOKEN_PATTERNS = [
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?(-----END [A-Z ]*PRIVATE KEY-----|$)", re.S),
    re.compile(r"\b(Authorization|Proxy-Authorization)\s*:\s*\S+(\s+\S+)?", re.I),
    re.compile(r"\b[Bb]earer\s+[A-Za-z0-9._~+/=-]{8,}"),
    re.compile(r"\bsk-(ant-)?[A-Za-z0-9_-]{16,}"),
    re.compile(r"\b(ghp|gho|ghs|ghu|ghr)_[A-Za-z0-9]{20,}"),
    re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}"),
    re.compile(r"\bnpm_[A-Za-z0-9]{20,}"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}"),
]
URL_CREDS = re.compile(r"\b([a-z][a-z0-9+.-]*://)[^/\s:@]+:[^/\s@]+@", re.I)


def env_values(project):
    """Values from every .env* file in the project root (4+ characters, to avoid masking 'true')."""
    values = set()
    try:
        names = os.listdir(project)
    except OSError:
        return values
    for name in names:
        if not name.startswith(".env") or name.endswith((".example", ".sample", ".template")):
            continue
        try:
            with open(os.path.join(project, name), errors="replace") as f:
                for line in f:
                    line = line.strip()
                    if not line or line.startswith("#") or "=" not in line:
                        continue
                    value = line.split("=", 1)[1].strip().strip("\"'")
                    if len(value) >= 4:
                        values.add(value)
        except OSError:
            pass
    return values


def redact(text, project=None):
    """Return `text` with secrets replaced by [redacted]. Safe on None."""
    if not text:
        return text or ""
    if project:
        # Longest first, so a value that contains another is masked whole.
        for value in sorted(env_values(project), key=len, reverse=True):
            text = text.replace(value, MASK)
    text = URL_CREDS.sub(lambda m: m.group(1) + MASK + "@", text)
    for pat in TOKEN_PATTERNS:
        text = pat.sub(MASK, text)

    def secret_pair(m):
        key, sep, value = m.group(1), m.group(2), m.group(3)
        if SECRET_KEY.search(key) and value != MASK:
            return key + sep + MASK
        return m.group(0)

    text = PATTERNS[0].sub(secret_pair, text)
    # Not a secret, but personal: the home folder becomes ~.
    home = os.path.expanduser("~")
    if len(home) > 1:
        text = text.replace(home, "~")
    return text
