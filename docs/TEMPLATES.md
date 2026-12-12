# Mẫu định dạng webhook (gửi đúng kiểu web khách đang nhận)

Mặc định gateway gửi webhook theo [định dạng chuẩn](INTEGRATION.md). Nếu website đã có sẵn một đầu nhận với định dạng riêng (tên trường khác, gửi dạng form, xác thực bằng API key hoặc Bearer, chữ ký kiểu khác…), gắn cho tuyến đó một **mẫu**. Gateway sẽ gửi đúng định dạng ấy, **web không phải sửa code**.

Mẫu là file JSON, không phải code: nó chỉ điền `{{biến}}` và chọn vài tuỳ chọn cố định. Dữ liệu giao dịch vẫn lưu theo chuẩn, mẫu chỉ áp dụng lúc gửi, kể cả các lần gửi lại.

## Dùng nhanh

```sh
# Tuyến mới, dùng mẫu và API key mà web khách cấp (gõ key rồi Enter, key không nằm trong lịch sử lệnh)
sudo -u vpbgw vpbgw routes add --name khach1 --prefix DH --webhook https://web-khach.vn/api/payment \
     --template /etc/vpb-gateway/formats/khach1.json --secret-stdin

# Xem trước request sẽ gửi (không gửi gì, secret được che)
sudo -u vpbgw vpbgw routes preview khach1 --amount 50000

# Gửi thử thật một giao dịch mô phỏng (mẫu phải có "allow_simulation": true)
sudo -u vpbgw vpbgw routes preview khach1 --send
sudo -u vpbgw vpbgw deliveries list

# Đổi mẫu / bỏ mẫu (quay về định dạng chuẩn) / đổi API key
sudo -u vpbgw vpbgw routes update --name khach1 --template /etc/vpb-gateway/formats/khach1-v2.json
sudo -u vpbgw vpbgw routes update --name khach1 --no-template
sudo -u vpbgw vpbgw routes update --name khach1 --secret-stdin
```

Mẫu được kiểm và lưu vào CSDL lúc chạy lệnh; sửa file mẫu xong phải chạy lại `routes update --template` thì mới có hiệu lực. Ví dụ có sẵn trong thư mục [`formats/`](../formats).

## Cấu trúc mẫu

```json
{
  "content_type": "json",
  "headers": { "Authorization": "Bearer {{secret}}" },
  "query": { "token": "{{secret}}" },
  "body": { "order_id": "{{order_id}}", "amount": "{{amount|int}}" },
  "sign": { "header": "X-Signature", "algorithm": "sha256", "encoding": "hex", "message": "{{timestamp}}.{{body}}", "prefix": "sha256=" },
  "success": { "path": "status", "equals": "ok" },
  "allow_simulation": false,
  "vpg_headers": false,
  "note": "ghi chú tuỳ ý"
}
```

| Khoá | Bắt buộc | Ý nghĩa |
|---|---|---|
| `body` | có | Nội dung gửi. Object/mảng JSON lồng tuỳ ý; chuỗi chứa `{{...}}` được thay. |
| `content_type` | không | `json` (mặc định) hoặc `form` (`application/x-www-form-urlencoded`, `body` phải là object phẳng). |
| `headers` | không | Header thêm vào. Không được đặt `Host`, `Content-Length`, `Content-Type`. |
| `query` | không | Tham số thêm vào URL (`?token=...`). |
| `sign` | không | Ký nội dung vào một header, xem bên dưới. |
| `success` | không | Ngoài HTTP 2xx, kiểm thêm JSON trả về: `path` là đường dẫn dạng `a.b.0`, `equals` là một giá trị hoặc danh sách giá trị chấp nhận. Không khớp thì gửi lại như lỗi. |
| `allow_simulation` | không | Mặc định `false`: giao dịch mô phỏng (`simulate`, `preview --send`) **không được gửi** tới tuyến có mẫu, tránh web khách xác nhận nhầm đơn thật. Chỉ bật khi mẫu có `{{simulated}}` hoặc webhook là môi trường thử. |
| `vpg_headers` | không | `true` thì gửi kèm `X-VPG-Event-Id`, `X-VPG-Timestamp`, `X-VPG-Signature` như định dạng chuẩn. |
| `note`, `version` | không | Ghi chú; `version` hiện chỉ có `1`. |

## Biến

| Biến | Ví dụ | Ghi chú |
|---|---|---|
| `{{order_id}}` | `123` | Mã đơn sau tiền tố (chuỗi) |
| `{{code}}` | `DH123` | Tiền tố + mã đơn |
| `{{codes}}` | `["DH123"]` | Mọi mã tìm thấy trong nội dung |
| `{{amount}}` | `50000` | Số tiền (số nguyên, VND) |
| `{{currency}}` | `VND` | |
| `{{direction}}` | `in` | `in` tiền vào, `out` tiền ra |
| `{{content}}` | `DH123 thanh toan` | Nội dung chuyển khoản |
| `{{account}}` | `XXXXXX6789` | Tài khoản nhận (như ngân hàng hiển thị) |
| `{{bank_time}}` | `2026-11-09T19:46:00+07:00` | Thời gian ngân hàng ghi |
| `{{received_at}}` | `2026-11-09T12:46:48Z` | Lúc gateway nhận |
| `{{uid}}` | `9f2c…:1` | Mã duy nhất của giao dịch, **dùng để chống ghi có hai lần** |
| `{{id}}` | `42` | Số thứ tự giao dịch trong gateway |
| `{{event_id}}` | `evt_…` | Mã lần sự kiện (giữ nguyên khi gửi lại) |
| `{{raw}}` | `VPB:…` | Dòng gốc từ ngân hàng |
| `{{assigned_manually}}` | `false` | Giao dịch được gán tay qua API unmatched |
| `{{simulated}}` | `false` | Giao dịch mô phỏng |
| `{{type}}`, `{{route}}` | | Loại sự kiện, tên tuyến |
| `{{secret}}` | | Secret của tuyến: tự sinh, hoặc API key của web khách nếu đặt bằng `--secret-stdin` |
| `{{timestamp}}` | `1762692408` | Giây Unix lúc gửi (tính lại mỗi lần gửi) |
| `{{body}}` | | Chỉ dùng trong `sign.message`: nội dung đã dựng |

**Giữ kiểu dữ liệu:** chuỗi chỉ gồm đúng một biến (`"{{amount}}"`) giữ nguyên kiểu (số vẫn là số trong JSON). Biến nằm giữa chữ (`"Thanh toán {{code}}"`) thì thành chuỗi.

## Bộ lọc

Viết sau biến bằng dấu `|`, nối được nhiều cái: `{{amount|str}}`, `{{code|lower}}`, `{{bank_time|date:%d/%m/%Y}}`.

| Bộ lọc | Việc |
|---|---|
| `int`, `float`, `str`, `bool` | Đổi kiểu (`"{{order_id|int}}"` → số `123`) |
| `upper`, `lower` | Chữ hoa / thường |
| `abs` | Giá trị tuyệt đối |
| `date:ĐỊNH_DẠNG` | Định dạng thời gian kiểu `strftime` (`%Y-%m-%d %H:%M:%S`, `%d/%m/%Y`…); `date:unix` ra giây Unix. Giờ giữ theo múi giờ gốc (+07:00 với `bank_time`). |
| `default:GIÁ_TRỊ` | Dùng giá trị này khi biến rỗng |
| `json` | Đổi thành chuỗi JSON (vd. `{{codes|json}}` → `"[\"DH123\"]"`) |

## Chữ ký (`sign`)

| Khoá | Mặc định | Ý nghĩa |
|---|---|---|
| `header` | (bắt buộc) | Tên header chứa chữ ký |
| `mode` | `hmac` | `hmac` = HMAC với khoá là `{{secret}}`; `hash` = băm thường (khi web khách tự nối secret vào `message`) |
| `algorithm` | `sha256` | `sha256`, `sha512`, `sha1`, `md5` |
| `encoding` | `hex` | `hex` hoặc `base64` |
| `message` | `{{timestamp}}.{{body}}` | Chuỗi được ký; dùng được mọi biến và `{{body}}` |
| `prefix` | rỗng | Chữ thêm trước chữ ký, vd. `sha256=` |

Ví dụ web khách kiểm `md5(order_id + amount + secret)`:

```json
"sign": { "header": "X-Checksum", "mode": "hash", "algorithm": "md5", "message": "{{order_id}}{{amount}}{{secret}}" }
```

## Lấy yêu cầu từ khách

Cần một trong các thứ sau (không cần mã nguồn web của khách):

1. Tài liệu API của đầu nhận (nhiều web đã có sẵn cho cổng thanh toán cũ).
2. Một request mẫu họ đang nhận (che dữ liệu thật): URL, header, body.
3. Cách họ xác thực (API key, Bearer, chữ ký…) và họ trả gì khi nhận thành công.

Viết mẫu → `routes preview` so với request mẫu → gửi thử bằng môi trường thử của khách (`allow_simulation`) hoặc một giao dịch thật nhỏ.

## Lưu ý an toàn

- Web khách vẫn phải đối chiếu số tiền và mã đơn, và chống ghi có hai lần bằng `{{uid}}` hoặc `{{event_id}}`: gateway gửi **ít nhất một lần**, có thể gửi lặp khi mạng lỗi.
- Đừng viết thẳng API key vào file mẫu; dùng `{{secret}}` và `--secret-stdin` để key được mã hoá trong CSDL.
- Lỗi mẫu (mẫu hỏng, chặn mô phỏng) làm lần gửi đó thất bại ngay, không thử lại; xem `vpbgw deliveries list`.
