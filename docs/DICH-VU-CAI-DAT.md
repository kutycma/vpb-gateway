# Dịch vụ cài đặt VPBank Gateway

Mã nguồn VPBank Gateway miễn phí cho mọi người tự cài. Nếu bạn bán hàng online, làm website, chạy shop game/nạp thẻ… mà không có thời gian hoặc không rành Linux, mình cài đặt giúp và theo dõi để hệ thống luôn chạy.

**Liên hệ báo giá:** Zalo **0848892333 (NK Quang)**: <https://zalo.me/0848892333>

## Gói dịch vụ

### 1. Cài đặt trọn gói (một lần)

- Tư vấn chọn VPS phù hợp (hoặc dùng VPS bạn đang có).
- Cài VPBank Gateway, cấu hình Firebase, bảo mật máy chủ cơ bản (firewall, user riêng, quyền thư mục).
- Hướng dẫn bạn bật **Chia sẻ biến động số dư** trong VPBank NEO; **bạn tự nhập PIN**, mình không cần mật khẩu ngân hàng.
- Tạo tuyến webhook theo mã đơn của bạn (`DH`, `NAP`…), thử giao dịch giả và một giao dịch thật nhỏ.
- Bật báo giao dịch qua Telegram (nếu muốn).
- Bàn giao: tài liệu vận hành ngắn, secret/token để bạn tự giữ.

### 2. Nối với website / phần mềm bán hàng

- **Web đã có sẵn đầu nhận thanh toán (của cổng cũ hoặc tự viết)? Không cần sửa code.** Bạn gửi tài liệu API hoặc một request mẫu web đang nhận, mình cấu hình gateway gửi đúng định dạng đó: tên trường, dạng JSON hay form, API key, Bearer, chữ ký riêng. Không cần xem mã nguồn web của bạn.
- Chưa có đầu nhận thì viết mới (PHP, Laravel, Node.js, Go, Python…), kiểm chữ ký, tự xác nhận đơn.
- Hỗ trợ WordPress/WooCommerce, WHMCS và website tự viết; nền tảng khác báo trước để đánh giá.
- Thêm API đối soát và xử lý giao dịch khách chuyển sai nội dung.

### 3. Bảo trì theo tháng

- Theo dõi dịch vụ, cảnh báo khi mất thông báo đẩy hoặc webhook lỗi.
- Cập nhật khi VPBank thay đổi ứng dụng/giao diện (giao diện không chính thức nên có thể thay đổi bất cứ lúc nào).
- Sao lưu dữ liệu, cập nhật bản vá bảo mật cho máy chủ.
- Hỗ trợ qua Zalo trong giờ hành chính.

Giá tuỳ theo VPS, số tài khoản, số website cần nối và mức bảo trì. Nhắn Zalo để được báo giá cụ thể.

## Quy trình làm việc

1. Nhắn Zalo **0848892333**: mô tả bạn bán gì, website dùng nền tảng nào, đã có VPS chưa.
2. Nhận báo giá và thời gian làm.
3. Bạn cấp quyền truy cập VPS (SSH) tạm thời; mình cài đặt từ xa.
4. Cùng thử giao dịch thật; bạn tự đổi mật khẩu/khóa SSH sau khi bàn giao.

## Cam kết bảo mật

- **Không bao giờ hỏi mật khẩu đăng nhập ngân hàng, mã OTP hay Smart OTP.** VPBank Gateway không cần những thứ đó.
- PIN chia sẻ biến động do bạn tự nhập lúc đăng ký; mình không lưu.
- Toàn bộ dữ liệu giao dịch nằm trên VPS của bạn, không đi qua máy chủ của mình.
- Sau bàn giao bạn có thể thu hồi mọi quyền truy cập.

## Lưu ý

VPBank Gateway là dự án cá nhân, **không phải sản phẩm của VPBank** và dùng giao diện không chính thức của ứng dụng VPBank NEO. Ngân hàng có thể thay đổi hoặc chặn bất cứ lúc nào; dịch vụ cài đặt và bảo trì không bảo đảm ngân hàng luôn cho phép hoạt động. Website của bạn luôn phải đối chiếu số tiền và mã đơn trước khi giao hàng.
