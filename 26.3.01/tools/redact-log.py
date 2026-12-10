#!/usr/bin/env python3
"""Standalone best-effort deployment log redaction; no proxy dependency."""
import os, re, sys
from urllib.parse import quote, quote_plus

def scrub(text, secret=''):
    if secret:
        for value in {secret,quote(secret,safe=''),quote_plus(secret)}:
            if value: text=text.replace(value,'[REDACTED]')
    text=re.sub(r'(?i)(\b(?:AR-JWT|Bearer|Basic)\s+)[^\s,;"<>]+',r'\1[REDACTED]',text)
    text=re.sub(r'eyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+','[REDACTED JWT]',text)
    text=re.sub(r'(?i)(["\']?(?:password|developerPassword|access_token|refresh_token|token|authorization|cookie|sessionId|apiKey|secret)["\']?\s*[:=]\s*)(?:"[^"\r\n]*"|\'[^\'\r\n]*\'|[^\s,;}&<>]+)',r'\1[REDACTED]',text)
    return text

def self_test():
    secret='test password+/&'
    raw=' '.join([secret,quote(secret,safe=''),quote_plus(secret)])
    assert all(s not in scrub(raw,secret) for s in (secret,quote(secret,safe=''),quote_plus(secret)))
    for raw, value in [('Authorization: Bearer abc123','abc123'),('password="secret value"','secret value'),('AR-JWT testjwt','testjwt'),('eyJabc.def.ghi','eyJabc.def.ghi'),('token=some-token','some-token')]:
        assert value not in scrub(raw)
    assert scrub('Final Status: Deployed')=='Final Status: Deployed'

if __name__=='__main__':
    if sys.argv[1:]==['--self-test']:
        self_test()
    elif not sys.argv[1:]:
        secret=os.environ.get('HELIX_PASSWORD','')
        for line in sys.stdin:
            print(scrub(line.rstrip('\n'),secret),flush=True)
    else:
        raise SystemExit('Usage: redact-log.py [--self-test]')
