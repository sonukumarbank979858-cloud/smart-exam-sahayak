"""निजी जानकारी को logs से दूर रखना (repo और Actions logs public हैं)।

- install(): sys.stdout / sys.stderr और logging पर filter — आधार (12 अंक), मोबाइल (10 अंक),
  और register() से दर्ज हर profile value '***' बन जाती है। traceback भी इसी से गुज़रता है।
- mask_aadhaar(): संदेशों में आधार के सिर्फ़ आख़िरी 4 अंक।
"""
import logging, re, sys, threading

_SECRETS = set()
_LOCK = threading.Lock()
AADHAAR_RE = re.compile(r"(?<!\d)(\d{4})[\s-]?(\d{4})[\s-]?(\d{4})(?!\d)")
MOBILE_RE = re.compile(r"(?<!\d)(?:\+?91[\s-]?)?[6-9]\d{9}(?!\d)")


def register(*values):
    """इन values को logs में कभी न दिखने दो (नाम, पता, आधार…)।"""
    with _LOCK:
        for v in values:
            v = str(v or "").strip()
            if len(v) >= 3 and not v.isdigit() or len(v) >= 6:
                _SECRETS.add(v)
                if "/" in v:                 # 'DANDARI/डंडारी' के दोनों हिस्से
                    for part in v.split("/"):
                        if len(part.strip()) >= 3: _SECRETS.add(part.strip())


def forget_all():
    with _LOCK: _SECRETS.clear()


def redact(text):
    s = str(text)
    if not s: return s
    s = AADHAAR_RE.sub("XXXX-XXXX-****", s)
    s = MOBILE_RE.sub("**********", s)
    with _LOCK: secrets = sorted(_SECRETS, key=len, reverse=True)
    for v in secrets:
        if v.isascii(): s = re.sub(re.escape(v), "***", s, flags=re.I)
        elif v in s: s = s.replace(v, "***")
    return s


def mask_aadhaar(a):
    d = re.sub(r"\D", "", str(a or ""))
    return f"XXXX XXXX {d[-4:]}" if len(d) >= 4 else ""


class RedactStream:
    def __init__(self, inner): self._inner = inner
    def write(self, s): return self._inner.write(redact(s))
    def flush(self): return self._inner.flush()
    def __getattr__(self, k): return getattr(self._inner, k)


class RedactFilter(logging.Filter):
    def filter(self, record):
        try:
            record.msg = redact(record.getMessage()); record.args = ()
        except Exception: pass
        return True


_installed = False


def install():
    """एक बार चलाओ (bot.main में)। दोबारा बुलाने से कुछ नहीं बिगड़ता।"""
    global _installed
    if _installed: return
    _installed = True
    if not isinstance(sys.stdout, RedactStream): sys.stdout = RedactStream(sys.stdout)
    if not isinstance(sys.stderr, RedactStream): sys.stderr = RedactStream(sys.stderr)
    root = logging.getLogger()
    root.addFilter(RedactFilter())
    for h in root.handlers: h.addFilter(RedactFilter())
