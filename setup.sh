#!/usr/bin/env bash
# Cài VPBank Gateway một lệnh trên Ubuntu/Debian:
#   curl -fsSL https://raw.githubusercontent.com/kutycma/vpb-gateway/main/setup.sh | sudo bash
# Chạy lại lệnh này để cập nhật bản mới; cấu hình, đăng ký và tuyến đã có được giữ nguyên.
#
# Chạy không hỏi (tự động hoá): đặt sẵn biến môi trường rồi `sudo -E bash setup.sh`
#   VPG_KEY, VPG_PIN                       KEY/PIN chia sẻ biến động số dư (VPBank NEO)
#   VPG_ROUTE_NAME, VPG_ROUTE_PREFIX       tên tuyến, tiền tố mã đơn (mặc định shop, DH)
#   VPG_WEBHOOK                            URL webhook của web (bỏ trống = chưa tạo tuyến)
#   VPG_TEMPLATE                           file mẫu định dạng (docs/TEMPLATES.md), tuỳ chọn
#   VPG_ROUTE_SECRET                       API key/secret do web cấp, tuỳ chọn
#   VPG_TG_TOKEN, VPG_TG_CHAT              Telegram báo giao dịch, tuỳ chọn
#   VPG_FIREBASE_PROJECT_ID/_APP_ID/_API_KEY/_SENDER_ID   nếu không muốn tự lấy
#   VPG_NONINTERACTIVE=1                   không hỏi gì, thiếu thì bỏ qua bước đó
set -euo pipefail

REPO_URL="${VPG_REPO:-https://github.com/kutycma/vpb-gateway.git}"
BRANCH="${VPG_BRANCH:-main}"
SRC="${VPG_SRC:-/opt/vpb-gateway-src}"
ETC=/etc/vpb-gateway
STATE=/var/lib/vpb-gateway/state.json
VPBGW=/usr/local/bin/vpbgw

say()  { printf '\n\033[1;32m==> %s\033[0m\n' "$*"; }
warn() { printf '\033[1;33m[!] %s\033[0m\n' "$*" >&2; }
die()  { printf '\033[1;31m[x] %s\033[0m\n' "$*" >&2; exit 1; }

INTERACTIVE=0
if [ "${VPG_NONINTERACTIVE:-0}" != 1 ] && { exec 3</dev/tty; } 2>/dev/null; then INTERACTIVE=1; fi

# ask BIẾN "Câu hỏi" [mặc định] [secret]
ask() {
    local var="$1" prompt="$2" def="${3:-}" secret="${4:-}" val="${!1:-}"
    if [ -z "$val" ] && [ "$INTERACTIVE" = 1 ]; then
        if [ -n "$def" ]; then prompt="$prompt [$def]"; fi
        if [ -n "$secret" ]; then read -r -s -p "$prompt: " val <&3; echo; else read -r -p "$prompt: " val <&3; fi
    fi
    printf -v "$var" '%s' "${val:-$def}"
}

as_vpbgw() { runuser -u vpbgw -- "$VPBGW" "$@"; }

[ "$(id -u)" = 0 ] || die "Cần chạy bằng root: curl -fsSL .../setup.sh | sudo bash"
. /etc/os-release 2>/dev/null || die "Không nhận ra hệ điều hành"
case "${ID:-}${ID_LIKE:-}" in *ubuntu*|*debian*) ;; *) die "Chỉ hỗ trợ Ubuntu/Debian (máy này: ${PRETTY_NAME:-?})";; esac

say "1/7 Cài gói hệ thống"
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq git curl ca-certificates sqlite3 python3 python3-venv >/dev/null

say "2/7 Chọn Python 3.11+"
PY=""
for c in python3.13 python3.12 python3.11 python3; do
    if command -v "$c" >/dev/null && "$c" -c 'import sys; sys.exit(sys.version_info < (3,11))'; then PY="$(command -v "$c")"; break; fi
done
if [ -z "$PY" ]; then
    [ "${ID:-}" = ubuntu ] || die "Cần Python 3.11+ (Debian 12 trở lên đã có sẵn)"
    warn "Python hệ thống quá cũ; cài python3.12 từ PPA deadsnakes"
    apt-get install -y -qq software-properties-common >/dev/null
    add-apt-repository -y ppa:deadsnakes/ppa >/dev/null
    apt-get update -qq
    apt-get install -y -qq python3.12 python3.12-venv >/dev/null
    PY="$(command -v python3.12)"
fi
"$PY" -m venv --help >/dev/null 2>&1 || apt-get install -y -qq "$(basename "$PY")-venv" >/dev/null
echo "Dùng $PY ($("$PY" --version))"

say "3/7 Tải mã nguồn vào $SRC"
if [ -d "$SRC/.git" ]; then
    git -C "$SRC" fetch -q origin "$BRANCH"
    git -C "$SRC" checkout -q "$BRANCH"
    git -C "$SRC" merge -q --ff-only "origin/$BRANCH" || die "$SRC có thay đổi cục bộ; xử lý tay rồi chạy lại"
else
    git clone -q --branch "$BRANCH" "$REPO_URL" "$SRC"
fi
echo "Phiên bản: $(git -C "$SRC" log -1 --format='%h %s')"

say "4/7 Cài phần mềm"
WAS_ACTIVE=0; systemctl is-active -q vpb-gateway 2>/dev/null && WAS_ACTIVE=1
(cd "$SRC" && PYTHON="$PY" sh deploy/install.sh >/tmp/vpb-gateway-install.log 2>&1) || { tail -30 /tmp/vpb-gateway-install.log; die "Cài thất bại, log: /tmp/vpb-gateway-install.log"; }
echo "Xong (log: /tmp/vpb-gateway-install.log)"

say "5/7 Cấu hình Firebase và Telegram"
fb_ok() { grep -Eq '^VPG_FIREBASE_SENDER_ID=.+' "$ETC/firebase.env" && grep -Eq '^VPG_FIREBASE_API_KEY=.+' "$ETC/firebase.env"; }
write_fb() {
    umask 027
    printf 'VPG_FIREBASE_PROJECT_ID=%s\nVPG_FIREBASE_APP_ID=%s\nVPG_FIREBASE_API_KEY=%s\nVPG_FIREBASE_SENDER_ID=%s\n' "$1" "$2" "$3" "$4" > "$ETC/firebase.env"
    chown root:vpbgw "$ETC/firebase.env"; chmod 0640 "$ETC/firebase.env"
}
if [ -n "${VPG_FIREBASE_SENDER_ID:-}" ]; then
    write_fb "${VPG_FIREBASE_PROJECT_ID:-}" "${VPG_FIREBASE_APP_ID:-}" "${VPG_FIREBASE_API_KEY:-}" "$VPG_FIREBASE_SENDER_ID"
elif ! fb_ok; then
    echo "Đọc cấu hình Firebase công khai từ trang web VPBank NEO..."
    if FB="$("$PY" "$SRC/deploy/firebase_config.py")"; then
        # shellcheck disable=SC2086
        write_fb $FB
        echo "Đã ghi $ETC/firebase.env"
    else
        warn "Không tự đọc được. Mở https://neo.vpbank.com.vn/assets/js/main.js, tìm messagingSenderId."
        ask FBP "projectId"; ask FBA "appId"; ask FBK "apiKey"; ask FBS "messagingSenderId"
        [ -n "$FBS" ] && write_fb "$FBP" "$FBA" "$FBK" "$FBS" || warn "Bỏ qua; điền sau vào $ETC/firebase.env"
    fi
else
    echo "Đã có $ETC/firebase.env, giữ nguyên"
fi

if grep -q '^bot_token = ""' "$ETC/config.toml"; then
    ask VPG_TG_TOKEN "Telegram bot token để báo giao dịch (Enter để bỏ qua)"
    if [ -n "$VPG_TG_TOKEN" ]; then
        ask VPG_TG_CHAT "Telegram chat_id"
        "$PY" - "$ETC/config.toml" "$VPG_TG_TOKEN" "$VPG_TG_CHAT" <<'PYEOF'
import json, sys
path, token, chat = sys.argv[1:]
text = open(path, encoding='utf-8').read()
text = text.replace('bot_token = ""', 'bot_token = ' + json.dumps(token), 1).replace('chat_id = ""', 'chat_id = ' + json.dumps(chat), 1)
open(path, 'w', encoding='utf-8').write(text)
PYEOF
        echo "Đã bật Telegram"
    fi
fi

say "6/7 Đăng ký với VPBank"
if [ -s "$STATE" ] && grep -q '"auth_key"' "$STATE"; then
    echo "Đã đăng ký từ trước, giữ nguyên (đăng ký lại: sudo -u vpbgw vpbgw register --key ...)"
else
    echo "Trong VPBank NEO: tạo Chia sẻ biến động số dư để lấy KEY và PIN."
    ask VPG_KEY "KEY chia sẻ biến động (Enter để làm sau)"
    if [ -n "$VPG_KEY" ]; then
        ask VPG_PIN "PIN (không hiện khi gõ)" "" secret
        if printf '%s\n' "$VPG_PIN" | as_vpbgw register --key "$VPG_KEY" --pin-stdin; then
            echo "Đăng ký thành công"
        else
            warn "Đăng ký thất bại; kiểm KEY/PIN rồi chạy: sudo -u vpbgw vpbgw register --key KEY"
        fi
    else
        warn "Chưa đăng ký; chạy sau: sudo -u vpbgw vpbgw register --key KEY"
    fi
    unset VPG_PIN
fi

say "7/7 Tuyến webhook và khởi động"
ROUTES="$(as_vpbgw routes list 2>/dev/null || echo '[]')"
ask VPG_WEBHOOK "URL webhook của web nhận tiền (Enter để bỏ qua nếu đã có tuyến)"
if [ -n "$VPG_WEBHOOK" ]; then
    ask VPG_ROUTE_NAME "Tên tuyến" "shop"
    ask VPG_ROUTE_PREFIX "Tiền tố mã đơn trong nội dung chuyển khoản" "DH"
    if printf '%s' "$ROUTES" | grep -q "\"name\": *\"$VPG_ROUTE_NAME\""; then
        warn "Tuyến $VPG_ROUTE_NAME đã có; sửa bằng: sudo -u vpbgw vpbgw routes update --name $VPG_ROUTE_NAME ..."
    else
        ask VPG_TEMPLATE "File mẫu định dạng riêng (Enter = định dạng chuẩn)"
        ask VPG_ROUTE_SECRET "API key/secret web cấp (Enter = tự sinh)" "" secret
        ARGS=(routes add --name "$VPG_ROUTE_NAME" --prefix "$VPG_ROUTE_PREFIX" --webhook "$VPG_WEBHOOK")
        if [ -n "$VPG_TEMPLATE" ]; then
            [ -f "$VPG_TEMPLATE" ] || die "Không thấy file mẫu $VPG_TEMPLATE"
            install -D -m 0640 -o root -g vpbgw "$VPG_TEMPLATE" "$ETC/formats/$VPG_ROUTE_NAME.json"
            ARGS+=(--template "$ETC/formats/$VPG_ROUTE_NAME.json")
        fi
        OUT_FILE="/root/vpb-gateway-route-$VPG_ROUTE_NAME.json"
        if [ -n "$VPG_ROUTE_SECRET" ]; then
            printf '%s\n' "$VPG_ROUTE_SECRET" | as_vpbgw "${ARGS[@]}" --secret-stdin > "$OUT_FILE.tmp"
        else
            as_vpbgw "${ARGS[@]}" > "$OUT_FILE.tmp"
        fi
        mv "$OUT_FILE.tmp" "$OUT_FILE"; chmod 600 "$OUT_FILE"
        unset VPG_ROUTE_SECRET
        echo "Đã tạo tuyến. Secret và API key lưu tại $OUT_FILE (chỉ root đọc được)."
    fi
fi

systemctl enable -q vpb-gateway
if [ "$WAS_ACTIVE" = 1 ]; then systemctl restart vpb-gateway; else systemctl start vpb-gateway; fi
sleep 3
if systemctl is-active -q vpb-gateway; then echo "Dịch vụ đang chạy"; else warn "Dịch vụ chưa chạy; xem: journalctl -u vpb-gateway -n 50"; fi

say "Kiểm tra tổng thể (doctor)"
as_vpbgw doctor || warn "Còn mục FAIL ở trên; xem README phần Xử lý sự cố"

cat <<EOF

Hoàn tất.
  Xem log:          journalctl -u vpb-gateway -f
  Xem tuyến:        sudo -u vpbgw vpbgw routes list
  Xem trước webhook: sudo -u vpbgw vpbgw routes preview <tên tuyến>
  Thử gửi:          sudo -u vpbgw vpbgw simulate --content DH123 --amount 10000
  Cập nhật bản mới: chạy lại đúng lệnh cài
EOF
