# VPBank Gateway: tiền vào tài khoản là đơn hàng tự xác nhận

Phần mềm mã nguồn mở, **tự cài trên VPS của bạn**, biến thông báo biến động số dư của ứng dụng VPBank NEO thành **webhook có chữ ký HMAC** gửi tới website/ứng dụng bán hàng. Khách chuyển khoản với nội dung `DH123` → vài giây sau website của bạn nhận được giao dịch và tự xác nhận đơn 123.

- Miễn phí, giấy phép GPL-3.0. Không thu phí theo giao dịch, không qua máy chủ trung gian.
- Dữ liệu ngân hàng nằm trên máy của bạn (SQLite, quyền 0600).
- Phân tuyến theo tiền tố mã đơn (`DH`, `NAP`…), mỗi tuyến một webhook và khóa riêng.
- Chống trùng giao dịch, tự gửi lại khi website lỗi, API đối soát, xử lý giao dịch không khớp.
- Báo giao dịch qua Telegram (tuỳ chọn).
- Không cần mật khẩu đăng nhập ngân hàng: chỉ dùng KEY/PIN của tính năng **Chia sẻ biến động số dư** trong VPBank NEO.

> **Không muốn tự cài?** Có [dịch vụ cài đặt và bảo trì trọn gói](docs/DICH-VU-CAI-DAT.md): liên hệ Zalo **0848892333 (NK Quang)**.

**Tuyên bố miễn trừ:** Đây là dự án cá nhân, không liên kết với, được tài trợ hay được VPBank chứng thực. Dự án dựa trên push notification của ứng dụng VPBank và các giao diện không chính thức; có thể ngừng hoạt động hoặc vi phạm điều khoản của ngân hàng. Bạn tự chịu rủi ro khi sử dụng. Không có bảo hành. Không dùng webhook làm bằng chứng duy nhất mà không đối chiếu đơn hàng, số tiền và tài khoản nhận.

**English summary:** A personal, unofficial, self-hosted VPBank app push-notification gateway with HMAC-signed webhooks. Not affiliated with or endorsed by VPBank. Unofficial interfaces may break or violate bank terms. Use at your own risk, without warranty.

## Cách hoạt động

```
VPBank NEO ──(thông báo đẩy FCM)──► vpb-gateway trên VPS của bạn
                                     │ tải lịch sử, đọc nội dung "DH123..."
                                     │ lưu SQLite, chống trùng
                                     ▼
                       POST webhook (ký HMAC) ──► website của bạn xác nhận đơn 123
```

Gateway không biết đơn hàng hay số tiền cần thu; website của bạn tự đối chiếu số tiền sau khi kiểm chữ ký.

## Cần chuẩn bị

| Thứ cần có | Ghi chú |
|---|---|
| VPS Linux | Ubuntu 24.04 khuyên dùng (Python 3.12). 1 CPU, 512 MB RAM là đủ. |
| Tên miền (tuỳ chọn) | Chỉ cần nếu muốn gọi API/admin từ xa qua HTTPS. Webhook đi **ra** nên không bắt buộc. |
| Tài khoản VPBank | Bật **Chia sẻ biến động số dư** trong VPBank NEO để lấy KEY và PIN. |
| Cấu hình Firebase | 4 giá trị cấu hình web công khai của VPBank NEO (xem bước 2). Không đóng gói sẵn trong repo. |
| Website nhận webhook | Một endpoint HTTPS kiểm chữ ký, xem [docs/INTEGRATION.md](docs/INTEGRATION.md). |

## Cài đặt trên Ubuntu (khoảng 15 phút)

### 1. Tải mã và chạy bộ cài

```sh
sudo apt-get install -y git
git clone https://github.com/kutycma/vpb-gateway.git
cd vpb-gateway
sudo sh install.sh
```

Bộ cài tạo user riêng `vpbgw`, cài vào `/opt/vpb-gateway`, cấu hình ở `/etc/vpb-gateway`, dữ liệu ở `/var/lib/vpb-gateway` (quyền 0700), cài lệnh tắt `vpbgw` và timer sao lưu/dọn dữ liệu. Chạy lại không ghi đè cấu hình đang có. Đọc `deploy/install.sh` trước khi chạy nếu bạn muốn biết chính xác nó làm gì.

Ubuntu 22.04 mặc định Python 3.10: cần cài Python 3.11+ trước, bộ cài sẽ dừng nếu phiên bản quá cũ.

### 2. Điền cấu hình Firebase

```sh
sudo nano /etc/vpb-gateway/firebase.env
```

Điền `VPG_FIREBASE_PROJECT_ID`, `VPG_FIREBASE_APP_ID`, `VPG_FIREBASE_API_KEY`, `VPG_FIREBASE_SENDER_ID`: đây là cấu hình web công khai mà ứng dụng VPBank NEO dùng để nhận thông báo đẩy. Repo không kèm sẵn các giá trị này. Thiếu thì đăng ký và nhận thông báo đẩy sẽ báo lỗi `Missing Firebase settings`.

### 3. Tuỳ chỉnh cấu hình (tuỳ chọn)

```sh
sudo nano /etc/vpb-gateway/config.toml
```

Hay dùng nhất: `[telegram] bot_token`, `chat_id` để nhận tin mỗi giao dịch; `[vpbank] account_number` nếu chỉ theo dõi một số tài khoản.

### 4. Kiểm tra và đăng ký với ngân hàng

```sh
sudo -u vpbgw vpbgw doctor
```

Lần đầu báo `FAIL state` là bình thường vì chưa đăng ký. Trong VPBank NEO, tạo **Chia sẻ biến động số dư** để lấy KEY và PIN, rồi:

```sh
sudo -u vpbgw vpbgw register --key KEY_CUA_BAN
sudo -u vpbgw vpbgw doctor
```

PIN được hỏi ẩn, không nằm trong lịch sử lệnh. Giao dịch cũ có sẵn lúc đăng ký chỉ được ghi nhận, không gửi webhook.

### 5. Thêm tuyến webhook

```sh
sudo -u vpbgw vpbgw routes add --name shop --prefix DH --webhook https://shop-cua-ban.vn/api/vpbank
```

Lệnh in **một lần** `secret` (để website kiểm chữ ký) và `api_key` (để gọi API đối soát). Lưu vào nơi an toàn. Có thể thêm nhiều tuyến với tiền tố khác nhau; tiền tố trùng nhau (`DH` và `DHX`) bị từ chối.

Thử gửi một giao dịch giả tới website (không phải tiền thật, body có `simulated: true`):

```sh
sudo -u vpbgw vpbgw simulate --content DH123 --amount 10000
```

### 6. Bật dịch vụ

```sh
sudo systemctl enable --now vpb-gateway
sudo journalctl -u vpb-gateway -f
```

Dịch vụ chỉ nghe `127.0.0.1:8080`. Muốn gọi API từ xa, đặt Caddy/Nginx có HTTPS phía trước (mẫu `deploy/Caddyfile.example`) và giới hạn IP cho `/admin`.

### Cập nhật phiên bản mới

```sh
cd vpb-gateway && git pull && sudo sh install.sh && sudo systemctl restart vpb-gateway
```

## Lệnh hay dùng

| Lệnh | Việc |
|---|---|
| `vpbgw doctor` | Kiểm cấu hình, CSDL, kết nối ngân hàng, thông báo đẩy |
| `vpbgw routes list` / `add` / `update` / `disable` | Quản lý tuyến webhook |
| `vpbgw deliveries list` / `redeliver ID` | Xem và gửi lại webhook |
| `vpbgw tokens admin` / `tokens unmatched` | Tạo token cho API quản trị / API giao dịch không khớp |
| `vpbgw fetch-once --dry-run` | Tải lịch sử thử, không gửi gì |
| `vpbgw simulate --content DH1 --amount 1000` | Gửi webhook giả để thử website |

Chạy với `sudo -u vpbgw` như ví dụ trên.

## Tích hợp website

Xem [docs/INTEGRATION.md](docs/INTEGRATION.md): định dạng webhook, cách kiểm chữ ký (có mẫu PHP), chống ghi có hai lần, API đối soát, xử lý giao dịch không khớp. Tóm tắt: kiểm HMAC và độ lệch thời gian ≤ 300 giây, kiểm giao dịch thật (không `simulated`), chiều tiền vào, số tiền và mã đơn, ghi nhận theo `event_id` trước khi trả 2xx.

## Bảo mật

- Giữ bí mật `/var/lib/vpb-gateway` (state chứa KEY/PIN/AuthKey), `/etc/vpb-gateway/firebase.env`, secret webhook, token và bản sao lưu.
- Không mở API quản trị ra Internet khi chưa có HTTPS và giới hạn truy cập.
- Bản công khai không kèm trang web admin; `/admin/ui` trả 404, admin API vẫn dùng được bằng token.
- Báo lỗ hổng theo [SECURITY.md](SECURITY.md), không đăng thông tin tài khoản lên issue công khai.

## Kiểm thử

```sh
pip install -e '.[test]'
python -m pytest -q
```

Test dùng dữ liệu giả và HTTP mock, không cần tài khoản ngân hàng thật. Demo cục bộ: `python -m tests.demo`.

## Dịch vụ cài đặt và hỗ trợ

Mã nguồn miễn phí cho mọi người tự cài. Nếu bạn không rành Linux/VPS hoặc muốn có người theo dõi giúp, xem [docs/DICH-VU-CAI-DAT.md](docs/DICH-VU-CAI-DAT.md): cài đặt từ xa, nối với website, bảo trì khi ngân hàng thay đổi. Liên hệ Zalo **0848892333 (NK Quang)** để được báo giá.

## Giấy phép

SPDX: `GPL-3.0-only`. Toàn văn tại [LICENSE](LICENSE). Bạn được dùng, sửa và phân phối lại; bản phân phối lại phải giữ cùng giấy phép và công khai mã nguồn. Cần dùng theo điều khoản khác (đóng gói vào sản phẩm đóng mã), liên hệ tác giả.
