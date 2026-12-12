import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location('firebase_config', Path(__file__).resolve().parents[1] / 'deploy' / 'firebase_config.py')
fc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fc)


def test_extract_minified_and_json_styles():
    js = 'var a={x:1};firebase.initializeApp({apiKey:"AIza-example",authDomain:"d",projectId:"proj-1",storageBucket:"b",messagingSenderId:"42",appId:"1:42:web:abc"});'
    assert fc.extract(js) == ['proj-1', '1:42:web:abc', 'AIza-example', '42']
    js = "{'apiKey': 'k', 'projectId' : 'p', 'messagingSenderId': '7', 'appId': 'a'}"
    assert fc.extract(js) == ['p', 'a', 'k', '7']


def test_extract_missing_value():
    assert fc.extract('apiKey:"k",projectId:"p",appId:"a"') is None
    assert fc.extract('myapiKey:"k"') is None
