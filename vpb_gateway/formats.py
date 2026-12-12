"""Gửi webhook theo định dạng riêng của từng tuyến (mẫu JSON).

Mẫu không chứa mã chạy được: chỉ thay {{biến|bộ_lọc}} và chọn vài tuỳ chọn cố định.
Xem docs/TEMPLATES.md.
"""
import base64
import hashlib
import hmac
import json
import re
from datetime import datetime
from urllib.parse import urlencode

TEMPLATE_KEYS = {'version', 'content_type', 'headers', 'query', 'body', 'sign', 'success', 'allow_simulation', 'vpg_headers', 'note'}
CONTENT_TYPES = {'json': 'application/json', 'form': 'application/x-www-form-urlencoded'}
FIELDS = {'event_id', 'type', 'route', 'simulated', 'secret', 'timestamp', 'body',
          'id', 'uid', 'code', 'order_id', 'amount', 'currency', 'direction', 'content',
          'account', 'bank_time', 'received_at', 'raw', 'codes', 'assigned_manually'}
FILTERS = {'int', 'str', 'float', 'bool', 'upper', 'lower', 'date', 'default', 'abs', 'json'}
PLACEHOLDER = re.compile(r'\{\{\s*([a-z_]+)\s*((?:\|[^{}]*?)?)\s*\}\}')
HASHES = {'sha256': hashlib.sha256, 'sha512': hashlib.sha512, 'sha1': hashlib.sha1, 'md5': hashlib.md5}


class TemplateError(ValueError):
    pass


def _walk_strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for k, v in value.items():
            yield from _walk_strings(k)
            yield from _walk_strings(v)
    elif isinstance(value, list):
        for v in value:
            yield from _walk_strings(v)


def _check_placeholders(text, allow_body=False):
    for m in PLACEHOLDER.finditer(text):
        name = m.group(1)
        if name not in FIELDS:
            raise TemplateError(f'Unknown field {{{{{name}}}}}')
        if name == 'body' and not allow_body:
            raise TemplateError('{{body}} is only allowed in sign.message')
        for part in filter(None, m.group(2).split('|')):
            fname = part.split(':', 1)[0].strip()
            if fname not in FILTERS:
                raise TemplateError(f'Unknown filter |{fname}')
    if '{{' in PLACEHOLDER.sub('', text):
        raise TemplateError('Malformed placeholder in ' + repr(text[:60]))


def parse_template(text):
    """Đọc và kiểm tra mẫu; trả về JSON chuẩn hoá (chuỗi) để lưu."""
    try:
        t = json.loads(text) if isinstance(text, str) else text
    except json.JSONDecodeError as e:
        raise TemplateError(f'Template is not valid JSON: {e}') from None
    if not isinstance(t, dict):
        raise TemplateError('Template must be a JSON object')
    unknown = set(t) - TEMPLATE_KEYS
    if unknown:
        raise TemplateError('Unknown template keys: ' + ', '.join(sorted(unknown)))
    if t.get('version', 1) != 1:
        raise TemplateError('Unsupported template version')
    if t.get('content_type', 'json') not in CONTENT_TYPES:
        raise TemplateError('content_type must be json or form')
    if 'body' not in t:
        raise TemplateError('Template needs a body')
    for key in ('headers', 'query'):
        v = t.get(key, {})
        if not isinstance(v, dict) or not all(isinstance(a, str) and isinstance(b, str) for a, b in v.items()):
            raise TemplateError(f'{key} must map strings to strings')
    for name in t.get('headers', {}):
        if not re.fullmatch(r'[A-Za-z0-9-]{1,64}', name) or name.lower() in ('host', 'content-length', 'content-type'):
            raise TemplateError(f'Header {name!r} is not allowed')
    if t.get('content_type') == 'form' and (not isinstance(t['body'], dict) or any(isinstance(v, (dict, list)) for v in t['body'].values())):
        raise TemplateError('form body must be a flat object')
    for s in _walk_strings({k: t.get(k) for k in ('headers', 'query', 'body')}):
        _check_placeholders(s)
    sign = t.get('sign')
    if sign is not None:
        if not isinstance(sign, dict) or not isinstance(sign.get('header'), str) or not sign['header']:
            raise TemplateError('sign needs a header')
        if sign.get('algorithm', 'sha256') not in HASHES:
            raise TemplateError('sign.algorithm must be one of ' + ', '.join(HASHES))
        if sign.get('encoding', 'hex') not in ('hex', 'base64'):
            raise TemplateError('sign.encoding must be hex or base64')
        if sign.get('mode', 'hmac') not in ('hmac', 'hash'):
            raise TemplateError('sign.mode must be hmac or hash')
        for key in ('message', 'prefix'):
            if not isinstance(sign.get(key, ''), str):
                raise TemplateError(f'sign.{key} must be a string')
        _check_placeholders(sign.get('message', '{{timestamp}}.{{body}}'), allow_body=True)
    success = t.get('success')
    if success is not None:
        if not isinstance(success, dict) or not isinstance(success.get('path'), str) or 'equals' not in success:
            raise TemplateError('success needs path and equals')
    for key in ('allow_simulation', 'vpg_headers'):
        if not isinstance(t.get(key, False), bool):
            raise TemplateError(f'{key} must be true or false')
    return json.dumps(t, ensure_ascii=False, separators=(',', ':'))


def _apply_filter(value, spec):
    name, _, arg = spec.partition(':')
    name = name.strip()
    if name == 'default':
        return arg if value in (None, '') else value
    if value is None:
        return None
    if name == 'int':
        return int(float(value))
    if name == 'float':
        return float(value)
    if name == 'str':
        return str(value)
    if name == 'bool':
        return bool(value)
    if name == 'abs':
        return abs(value)
    if name == 'upper':
        return str(value).upper()
    if name == 'lower':
        return str(value).lower()
    if name == 'json':
        return json.dumps(value, ensure_ascii=False, separators=(',', ':'))
    if name == 'date':
        dt = datetime.fromisoformat(str(value).replace('Z', '+00:00'))
        fmt = arg or '%Y-%m-%d %H:%M:%S'
        return str(int(dt.timestamp())) if fmt == 'unix' else dt.strftime(fmt)
    raise TemplateError('Unknown filter ' + name)


def _value(match, ctx):
    value = ctx.get(match.group(1))
    for part in filter(None, match.group(2).split('|')):
        value = _apply_filter(value, part)
    return value


def _fill(value, ctx):
    if isinstance(value, dict):
        return {_fill(k, ctx) if isinstance(k, str) else k: _fill(v, ctx) for k, v in value.items()}
    if isinstance(value, list):
        return [_fill(v, ctx) for v in value]
    if not isinstance(value, str):
        return value
    whole = PLACEHOLDER.fullmatch(value.strip())
    if whole:  # giữ nguyên kiểu (số vẫn là số)
        return _value(whole, ctx)
    return PLACEHOLDER.sub(lambda m: '' if (v := _value(m, ctx)) is None else (v if isinstance(v, str) else json.dumps(v, ensure_ascii=False)), value)


def context(payload, secret, timestamp):
    tx = payload.get('transaction') or {}
    ctx = {k: tx.get(k) for k in ('id', 'uid', 'code', 'order_id', 'amount', 'currency', 'direction', 'content', 'account', 'bank_time', 'received_at', 'raw', 'codes', 'assigned_manually')}
    ctx.update(event_id=payload.get('event_id'), type=payload.get('type'), route=payload.get('route'),
               simulated=bool(payload.get('simulated')), secret=secret, timestamp=str(timestamp))
    return ctx


def render(template_json, payload, secret, timestamp):
    """Trả về (body_bytes, headers, query, content_type) theo mẫu."""
    t = json.loads(template_json)
    if payload.get('simulated') and not t.get('allow_simulation'):
        raise TemplateError('Simulation blocked: template does not set allow_simulation')
    ctx = context(payload, secret, timestamp)
    body = _fill(t['body'], ctx)
    kind = t.get('content_type', 'json')
    if kind == 'form':
        raw = urlencode({k: '' if v is None else (v if isinstance(v, str) else json.dumps(v, ensure_ascii=False)) for k, v in body.items()}).encode()
    else:
        raw = json.dumps(body, ensure_ascii=False, separators=(',', ':')).encode()
    headers = {k: str(_fill(v, ctx)) for k, v in t.get('headers', {}).items()}
    query = {k: str(_fill(v, ctx)) for k, v in t.get('query', {}).items()}
    sign = t.get('sign')
    if sign:
        message = PLACEHOLDER.sub(lambda m: raw.decode() if m.group(1) == 'body' else str(_value(m, ctx) or ''), sign.get('message', '{{timestamp}}.{{body}}')).encode()
        algo = HASHES[sign.get('algorithm', 'sha256')]
        digest = hmac.new(secret.encode(), message, algo).digest() if sign.get('mode', 'hmac') == 'hmac' else algo(message).digest()
        encoded = digest.hex() if sign.get('encoding', 'hex') == 'hex' else base64.b64encode(digest).decode()
        headers[sign['header']] = sign.get('prefix', '') + encoded
    return raw, headers, query, CONTENT_TYPES[kind]


def succeeded(template_json, response_body):
    """Mẫu có 'success' thì kiểm thêm nội dung trả về (sau khi đã là HTTP 2xx)."""
    rule = json.loads(template_json).get('success')
    if not rule:
        return True
    try:
        value = json.loads(response_body)
    except (ValueError, UnicodeDecodeError):
        return False
    for part in filter(None, rule['path'].split('.')):
        if isinstance(value, dict) and part in value:
            value = value[part]
        elif isinstance(value, list) and part.isdigit() and int(part) < len(value):
            value = value[int(part)]
        else:
            return False
    expected = rule['equals']
    return value in expected if isinstance(expected, list) else value == expected
