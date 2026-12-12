"""Đọc cấu hình Firebase web công khai của VPBank NEO.

Tải trang chủ, rồi các file JavaScript cùng tên miền mà trang nạp, tìm firebaseConfig.
In ra: projectId appId apiKey messagingSenderId (cách nhau bằng dấu cách).
Thoát mã 1 nếu không tìm đủ.

Dùng: python3 firebase_config.py [URL]      (mặc định https://neo.vpbank.com.vn/)
      python3 firebase_config.py --stdin    (đọc nội dung từ stdin, để test)
"""
import re
import sys
import urllib.request
from urllib.parse import urljoin, urlsplit

KEYS = ("projectId", "appId", "apiKey", "messagingSenderId")
DEFAULT_URL = "https://neo.vpbank.com.vn/"


def extract(text):
    values = []
    for key in KEYS:
        m = re.search(r"\b" + key + r"""["']?\s*:\s*["']([^"'\s]+)["']""", text)
        if not m:
            return None
        values.append(m.group(1))
    return values


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.read(5_000_000).decode("utf-8", "replace")


def find(url):
    page = fetch(url)
    found = extract(page)
    if found:
        return found
    host = urlsplit(url).hostname
    for src in re.findall(r"""<script[^>]+src=["']([^"']+)["']""", page, re.I):
        full = urljoin(url, src)
        if urlsplit(full).hostname != host:
            continue  # chỉ đọc file của chính trang, bỏ thư viện ngoài
        found = extract(fetch(full))
        if found:
            return found
    return None


if __name__ == "__main__":
    try:
        if sys.argv[1:] == ["--stdin"]:
            result = extract(sys.stdin.read())
        else:
            result = find(sys.argv[1] if len(sys.argv) > 1 else DEFAULT_URL)
    except OSError:
        result = None
    if not result:
        sys.exit(1)
    print(" ".join(result))
