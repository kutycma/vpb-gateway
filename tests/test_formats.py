import base64
import hashlib
import hmac
import json
import subprocess
import sys
from pathlib import Path
from urllib.parse import parse_qs

import httpx
import pytest
import respx

from vpb_gateway import formats
from vpb_gateway.api import create_route
from vpb_gateway.ingest import ingest
from tests.test_gateway import service, PUBLIC_TEST_IP, RAW  # noqa: F401 (fixture)

ROOT = Path(__file__).resolve().parents[1]
PAYLOAD = {'event_id': 'evt_1', 'type': 'transaction.matched', 'route': 'k', 'simulated': False,
           'transaction': {'id': 7, 'uid': 'abc:1', 'code': 'DH123', 'order_id': '123', 'codes': ['DH123'], 'amount': 50000,
                           'currency': 'VND', 'direction': 'in', 'content': 'DH123 thanh toan', 'account': 'XXXXXX6789',
                           'bank_time': '2026-11-09T19:46:00+07:00', 'received_at': '2026-11-09T12:46:48Z', 'raw': 'VPB:x', 'assigned_manually': False}}


def tpl(**kw):
    return formats.parse_template(json.dumps(kw))


def test_examples_are_valid():
    files = sorted((ROOT / 'formats').glob('*.json'))
    assert len(files) >= 4
    for f in files:
        t = formats.parse_template(f.read_text(encoding='utf-8'))
        formats.render(t, PAYLOAD, 'key', 1700000000)


@pytest.mark.parametrize('bad', [
    {}, {'body': {}, 'extra': 1}, {'body': '{{nope}}'}, {'body': '{{amount|eval}}'}, {'body': '{{body}}'},
    {'body': {}, 'content_type': 'xml'}, {'body': {'a': {'b': 1}}, 'content_type': 'form'},
    {'body': {}, 'headers': {'Host': 'x'}}, {'body': {}, 'headers': {'A': 1}}, {'body': {}, 'sign': {'algorithm': 'sha256'}},
    {'body': {}, 'sign': {'header': 'X', 'algorithm': 'crc'}}, {'body': {}, 'success': {'path': 'a'}}, {'body': 'x {{amount'},
])
def test_rejects_bad_templates(bad):
    with pytest.raises(formats.TemplateError):
        formats.parse_template(json.dumps(bad))
    with pytest.raises(formats.TemplateError):
        formats.parse_template('not json')


def test_json_keeps_types_and_filters():
    t = tpl(body={'o': '{{order_id|int}}', 'a': '{{amount}}', 's': '{{amount|str}}', 'text': 'Don {{code}} - {{amount}}d',
                  'd': '{{bank_time|date:%d/%m/%Y %H:%M}}', 'u': '{{bank_time|date:unix}}', 'n': '{{account|lower}}', 'df': '{{raw|default:x}}',
                  'list': ['{{codes}}', '{{codes|json}}'], 'sim': '{{simulated}}'})
    body, headers, query, ctype = formats.render(t, PAYLOAD, 'k', 1)
    data = json.loads(body)
    assert ctype == 'application/json' and headers == {} and query == {}
    assert data['o'] == 123 and data['a'] == 50000 and data['s'] == '50000'
    assert data['text'] == 'Don DH123 - 50000d' and data['d'] == '09/11/2026 19:46'
    assert data['u'] == str(int(__import__('datetime').datetime.fromisoformat('2026-11-09T19:46:00+07:00').timestamp())) and data['n'] == 'xxxxxx6789'
    assert data['list'] == [['DH123'], '["DH123"]'] and data['sim'] is False


def test_form_query_headers():
    t = tpl(content_type='form', headers={'Authorization': 'Bearer {{secret}}'}, query={'token': '{{secret}}'},
            body={'ma': '{{code|upper}}', 'tien': '{{amount}}', 'nd': '{{content}}'})
    body, headers, query, ctype = formats.render(t, PAYLOAD, 's3cr3t', 1)
    assert ctype == 'application/x-www-form-urlencoded'
    assert parse_qs(body.decode()) == {'ma': ['DH123'], 'tien': ['50000'], 'nd': ['DH123 thanh toan']}
    assert headers == {'Authorization': 'Bearer s3cr3t'} and query == {'token': 's3cr3t'}


def test_signatures():
    t = tpl(body={'a': '{{amount}}'}, sign={'header': 'X-Sig', 'encoding': 'base64', 'message': '{{body}}'})
    body, headers, _, _ = formats.render(t, PAYLOAD, 'k', 99)
    assert headers['X-Sig'] == base64.b64encode(hmac.new(b'k', body, hashlib.sha256).digest()).decode()
    t = tpl(body={}, sign={'header': 'X-Sig', 'prefix': 'sha256='})
    body, headers, _, _ = formats.render(t, PAYLOAD, 'k', 99)
    assert headers['X-Sig'] == 'sha256=' + hmac.new(b'k', b'99.' + body, hashlib.sha256).hexdigest()
    t = tpl(body={}, sign={'header': 'X-Checksum', 'mode': 'hash', 'algorithm': 'md5', 'message': '{{order_id}}{{amount}}{{secret}}'})
    _, headers, _, _ = formats.render(t, PAYLOAD, 'k', 99)
    assert headers['X-Checksum'] == hashlib.md5(b'12350000k').hexdigest()


def test_success_rule_and_simulation():
    t = tpl(body={}, success={'path': 'data.0.ok', 'equals': [True, 1]})
    assert formats.succeeded(t, b'{"data":[{"ok":1}]}')
    assert not formats.succeeded(t, b'{"data":[{"ok":false}]}')
    assert not formats.succeeded(t, b'<html>')
    assert formats.succeeded(tpl(body={}), b'anything')
    with pytest.raises(formats.TemplateError):
        formats.render(tpl(body={}), dict(PAYLOAD, simulated=True), 'k', 1)
    formats.render(tpl(body={}, allow_simulation=True), dict(PAYLOAD, simulated=True), 'k', 1)


async def test_delivery_uses_template(service):
    s = service
    t = json.dumps({'content_type': 'form', 'headers': {'X-Api-Key': '{{secret}}'}, 'query': {'t': '1'},
                    'body': {'ma': '{{code}}', 'tien': '{{amount}}'}, 'success': {'path': 'status', 'equals': 'ok'}})
    create_route(s.db, dict(name='khach', prefix='NAP', webhook_url='https://khach.test/hook', template_json=t, secret='api-key-khach'))
    replies = [httpx.Response(200, json={'status': 'error'}), httpx.Response(200, json={'status': 'ok'})]
    seen = []
    with respx.mock as mock:
        def hook(request):
            seen.append(request)
            return replies[len(seen) - 1]
        mock.post(f'https://{PUBLIC_TEST_IP}/hook').mock(side_effect=hook)
        ingest(s.db, {'a': [RAW.replace('DH123abc', 'NAP77 nap tien')]}, s.config)
        await s.outbox.tick()
        row = s.db.rows("SELECT * FROM deliveries WHERE route='khach'")[0]
        assert row['status'] == 'pending' and row['last_error'] == 'Response not accepted by template'
        s.db.execute('UPDATE deliveries SET next_attempt_at=0')
        await s.outbox.tick()
        assert s.db.rows("SELECT status FROM deliveries WHERE route='khach'")[0]['status'] == 'success'
    r = seen[0]
    assert r.headers['X-Api-Key'] == 'api-key-khach' and r.headers['Host'] == 'khach.test'
    assert r.headers['Content-Type'] == 'application/x-www-form-urlencoded' and 'X-VPG-Signature' not in r.headers
    assert r.url.params['t'] == '1' and parse_qs(r.content.decode()) == {'ma': ['NAP77'], 'tien': ['10000']}


async def test_simulation_blocked_without_permission(service):
    s = service
    create_route(s.db, dict(name='khach', prefix='NAP', webhook_url='https://khach.test/hook', template_json=json.dumps({'body': {'a': '{{amount}}'}})))
    with respx.mock(assert_all_called=False) as mock:
        route = mock.post(f'https://{PUBLIC_TEST_IP}/hook').mock(return_value=httpx.Response(200))
        ingest(s.db, {'sim': [RAW.replace('DH123abc', 'NAP5')]}, s.config, simulated=True)
        await s.outbox.tick()
        assert not route.called
    row = s.db.rows("SELECT * FROM deliveries WHERE route='khach'")[0]
    assert row['status'] == 'failed' and row['last_error'].startswith('Template: Simulation blocked')


def test_standard_route_unchanged(service):
    assert service.db.rows("SELECT template_json FROM routes WHERE name='shop'")[0]['template_json'] is None


def test_cli_template_preview(tmp_path):
    cfg = tmp_path / 'config.toml'
    cfg.write_text(f'[storage]\ndb_path = "{(tmp_path / "g.db").as_posix()}"\nstate_path = "{(tmp_path / "s.json").as_posix()}"\n', encoding='utf-8')
    run = lambda *args, stdin=None: subprocess.run([sys.executable, '-m', 'vpb_gateway.cli', '--config', str(cfg), *args], input=stdin,
                                                    capture_output=True, text=True, encoding='utf-8', cwd=ROOT)
    out = run('routes', 'add', '--name', 'khach', '--prefix', 'DH', '--webhook', 'https://example.com/hook',
              '--template', str(ROOT / 'formats' / 'json-basic.json'), '--secret-stdin', stdin='key-cua-khach\n')
    assert out.returncode == 0, out.stderr
    assert json.loads(out.stdout)['secret'] == 'key-cua-khach'
    out = run('routes', 'preview', 'khach', '--amount', '75000')
    assert out.returncode == 0, out.stderr
    assert 'X-Api-Key: ***SECRET***' in out.stdout and 'key-cua-khach' not in out.stdout and '"amount": 75000' in out.stdout
    bad = tmp_path / 'bad.json'
    bad.write_text('{"body": "{{nope}}"}', encoding='utf-8')
    out = run('routes', 'update', '--name', 'khach', '--template', str(bad))
    assert out.returncode != 0
    out = run('routes', 'update', '--name', 'khach', '--no-template')
    assert out.returncode == 0, out.stderr
    assert 'X-VPG-Signature' in run('routes', 'preview', 'khach').stdout
