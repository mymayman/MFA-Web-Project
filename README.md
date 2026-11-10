# MFA Web Project · M-PAY

Ví điện tử mô phỏng phục vụ nghiên cứu xác thực đa yếu tố cho ứng dụng Web.
Frontend HTML/CSS/JavaScript thuần; backend Python Flask; database SQLite.

Đăng ký, đăng nhập và MFA TOTP đã kết nối backend. Số dư, chuyển/nạp tiền,
lịch sử và QR nhận tiền vẫn chỉ là mô phỏng trong bộ nhớ trình duyệt.
QR liên kết Authenticator là QR TOTP thật; không có API thanh toán hoặc ví thật.

## Chạy trên Windows

Yêu cầu Python 3.11 trở lên. Từ thư mục gốc dự án, chạy PowerShell:

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
$env:MPAY_TOTP_KEY_FILE = Join-Path $env:LOCALAPPDATA 'MPAY\secrets\totp.key'
# Chỉ tạo khóa một lần. Lệnh từ chối ghi đè khóa đã tồn tại.
if (-not (Test-Path -LiteralPath $env:MPAY_TOTP_KEY_FILE)) {
    .\.venv\Scripts\python.exe -m app.totp_crypto --create-key "$env:MPAY_TOTP_KEY_FILE"
}
.\.venv\Scripts\python.exe -m flask --app app init-db
.\.venv\Scripts\python.exe -m flask --app app --no-debug run --host 127.0.0.1 --port 5000
```

Mở **http://127.0.0.1:5000**. Nhấn `Ctrl+C` để dừng server.
Nếu `.venv` đã có và dependencies đã cài, bỏ qua hai lệnh tạo/cài môi trường.
Không cần activate môi trường, Node.js, npm hoặc build frontend.
Mỗi cửa sổ terminal mới cần đặt lại `MPAY_TOTP_KEY_FILE` tới **cùng file khóa**.
Không sinh khóa mới cho database đã có MFA. Khóa phải nằm ngoài repository và
toàn thư mục chứa database, chứa đúng 32 byte nhị phân; không phải chuỗi mật khẩu.
Helper cấp ACL Windows chỉ cho tài khoản tạo khóa trước khi ghi dữ liệu; trên
Unix dùng mode 600. Khi chạy bằng tài khoản dịch vụ, cấp quyền đọc phù hợp cho
tài khoản đó. Không đặt khóa trong `.env` của repository hoặc in nội dung khóa.

Flask phục vụ cả giao diện và API cùng origin. Mở file HTML trực tiếp hoặc
dùng `python -m http.server` không cung cấp xác thực; dashboard sẽ không mở
được nếu không kiểm tra được phiên từ Flask. Không có chế độ bỏ qua đăng nhập.

## Thử luồng tài khoản

1. Mở màn hình đăng ký, nhập tên hiển thị và email dành cho nghiên cứu.
2. Mật khẩu dài 7–128 ký tự, có chữ hoa, số và ký tự đặc biệt; nhập lại trùng khớp. Mật khẩu không bị cắt,
   trim hoặc đổi cách viết. Không tái sử dụng mật khẩu từ dịch vụ khác.
3. Đăng ký mới thành công trả HTTP 201. Trùng email trả
   HTTP 409 và thông báo “Email đã được sử dụng.” Không
   tạo thêm user, thay mật khẩu hoặc đăng nhập vào tài khoản cũ.
4. Đăng nhập bằng thông tin đã đăng ký. Nếu đã bật MFA, mật khẩu đúng mới chỉ
   mở màn OTP; nhập mã Authenticator hợp lệ để mở dashboard.
5. Dùng nút **Đăng xuất** ở sidebar hoặc Hồ sơ & bảo mật. Cookie bị xóa và
   phiên bị thu hồi phía server; sao chép cookie cũ cũng không dùng lại được.

Email được trim và chuyển về chữ thường, kiểm tra cấu trúc ASCII. Tên hiển thị
được chuẩn hóa Unicode NFC và khoảng trắng, dài 1–60 ký tự. Chưa xác minh
quyền sở hữu email. Không có tài khoản mặc định hoặc mật khẩu được seed.

Đăng ký và hồ sơ không sử dụng số điện thoại. Mỗi màn hình chỉ giữ liên kết
văn bản chuyển đăng nhập/đăng ký ở phía dưới, không có nút chuyển trang lặp lại.

Chữ hoa gồm cả chữ Việt viết hoa; chữ số là `0–9`; ký tự đặc biệt là dấu câu
hoặc ký hiệu Unicode (ví dụ `!`, `@`, `#`). Khoảng trắng không thay thế ký tự
đặc biệt. Không bắt buộc thêm chữ thường. Tài khoản cũ vẫn đăng nhập bằng
mật khẩu hiện tại; quy tắc độ phức tạp mới chỉ áp dụng khi đăng ký.

Độ dài mật khẩu được tính theo Unicode code point ở cả JavaScript và Python,
không phải số byte hay số đơn vị UTF-16. Không chuẩn hóa Unicode của mật khẩu;
trường nhập lại phải giống chính xác. Ký tự NUL và surrogate đơn lẻ không hợp lệ.
Ô mật khẩu không dùng `maxlength` native vì có thể cắt emoji; JavaScript báo
lỗi khi vượt 128 code point, giữ nguyên dữ liệu nhập. `required` và validation
các trường khác vẫn được kiểm tra bằng `reportValidity()`.

## Phiên và bảo vệ yêu cầu

- Mật khẩu băm Argon2id: 64 MiB, 3 vòng, parallelism 4; không lưu mật khẩu rõ.
- Cookie `mpay_session` chỉ chứa chuỗi ngẫu nhiên 256 bit. SQLite giữ digest
  SHA-256 của mã phiên và dữ liệu phiên. Không dùng Flask cookie session để
  lưu danh tính, không lưu token/mật khẩu trong localStorage/sessionStorage.
- Cookie host-only, `HttpOnly`, `SameSite=Lax`, `Secure` khi request là HTTPS.
- Đổi cả mã phiên và CSRF sau đăng nhập, khi tạo challenge, hoàn tất MFA và
  bật/tắt MFA; thu hồi phiên cũ để chống fixation.
- Hết hạn khi không hoạt động 30 phút hoặc sau tối đa 8 giờ. Tài khoản bị
  ngừng hoạt động sẽ không tiếp tục dùng được phiên đang có.
- Đăng ký, đăng nhập và đăng xuất đều yêu cầu `X-CSRF-Token` gắn với phiên.
  Kiểm tra Origin nếu có, chặn yêu cầu cross-site; không bật CORS.
- Giới hạn SQLite dùng chung giữa các worker: 5 lần đăng nhập/email và
  30 lần/IP trong 15 phút, tính cả lần đúng; 10 lần đăng ký/IP trong 15 phút.
  Bị giới hạn trả HTTP 429 và `Retry-After`. Không tin `X-Forwarded-For`.
- Lỗi đăng nhập không phân biệt email chưa tồn tại, tài khoản ngừng hoạt động
  hay mật khẩu sai. Tài khoản không tồn tại vẫn thực hiện kiểm tra hash giả.
- Giới hạn body 8 KiB; truy vấn SQL tham số hóa; phản hồi không cache và có
  CSP, chống framing và MIME sniffing.

Các quyết định tham khảo [Flask Security](https://flask.palletsprojects.com/en/stable/web-security/),
[argon2-cffi](https://argon2-cffi.readthedocs.io/en/stable/howto.html) và
[OWASP Session Management](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html).

## SQLite và schema

Database chạy cục bộ: `backend/instance/mpay.sqlite3`, được `.gitignore` bỏ qua.
Các bảng: `users`, `auth_sessions`, `rate_limits`, `user_totp`,
`totp_enrollments`, `mfa_challenges`. User có UUID duy nhất, email
duy nhất, trạng thái hoạt động và thời điểm tạo UTC.

Factory và lệnh `init-db` dùng cùng cơ chế khởi tạo nguyên tử, đánh phiên bản
bằng `PRAGMA user_version = 3`. Migration 1→2→3 dùng transaction nguyên tử,
không xóa hoặc đổi hash mật khẩu, user, session hay rate counter cũ.
Cột phone và chỉ mục lịch sử được giữ để bảo
toàn dữ liệu cũ, không còn được chức năng tài khoản thu thập hoặc trả qua API.
Tài khoản mới để phone=NULL. Không hạ schema hoặc xóa dữ liệu cũ. Chạy lại
không xóa dữ liệu. Database có phiên
bản mới hơn, hoặc đã có bảng mà chưa được đánh phiên bản, sẽ bị từ chối để
rà soát migration trước. Không xóa database để xử lý lỗi schema.

Có thể dọn metadata phiên hết hạn và bộ đếm cũ từ thư mục `backend`:

```powershell
.\.venv\Scripts\python.exe -m flask --app app prune-auth
```

Lệnh này không xóa tài khoản. Không commit `.env`, database, cookie, mật khẩu
hoặc khóa bí mật. Bảo vệ quyền truy cập file database và bản sao lưu khi vận hành.
Lệnh cũng dọn enrollment/challenge MFA đã hết hạn. Khi bật/tắt MFA, việc thu hồi
session là hành vi bảo mật chủ động, khác với migration vốn giữ nguyên session.

## API xác thực

| Endpoint | Chức năng |
| --- | --- |
| `GET /api/auth/csrf` | Cấp token CSRF gắn với phiên ẩn danh/đã đăng nhập |
| `POST /api/auth/register` | Đăng ký: 201 thành công; 400 dữ liệu sai; 409 trùng email |
| `POST /api/auth/login` | 200: đăng nhập không MFA; 202: chỉ tạo challenge MFA và CSRF mới |
| `GET /api/auth/me` | Hồ sơ tài khoản của phiên hiện tại; khách nhận 401 |
| `POST /api/auth/logout` | Thu hồi phiên và xóa cookie |
| `GET /api/dashboard` | Endpoint được bảo vệ; chỉ trả danh tính và chế độ ví demo |
| `GET /dashboard` | Trang được bảo vệ; khách chuyển về `/#login` |

Các POST sử dụng JSON và header CSRF. API không trả hash mật khẩu hoặc mã
phiên. CSRF chỉ trả trong JSON cho cùng origin, không đưa vào URL.
Đăng ký nhận `display_name`, `email`, `password`.

## MFA TOTP — Sprint 3

Trong **Hồ sơ & bảo mật**, chọn bật MFA, nhập lại mật khẩu, dùng Google
Authenticator hoặc Microsoft Authenticator quét QR và nhập mã hiện tại.
Enrollment hết hạn sau 5 phút; MFA chỉ bật sau khi backend xác nhận mã đầu tiên.
Đóng hộp thoại sẽ hủy enrollment trong session hiện tại. Đặt lại ví demo không
thay đổi MFA. Để tắt MFA phải nhập lại mật khẩu và một OTP mới chưa sử dụng.

TOTP dùng PyOTP theo RFC 6238, SHA-1, 6 chữ số, chu kỳ 30 giây, chấp nhận
lệch ±1 bước thời gian. Đồng bộ giờ hệ điều hành/máy chủ. OTP là chuỗi đúng
6 chữ số ASCII, kể cả số 0 đầu; không trim hoặc chuyển sang kiểu số.
Mã dùng để kích hoạt/đăng nhập không dùng lại được để tắt MFA: chờ mã mới.

Secret CSPRNG 160 bit được mã hóa AES-256-GCM, nonce ngẫu nhiên 12 byte,
AAD gắn với user ID và định dạng. Khóa đọc từ file bên ngoài SQLite/Git.
Khởi động từ chối khóa thiếu/sai định dạng; ciphertext không giải mã được cũng
chặn khởi động, không chuyển tài khoản thành đăng nhập bằng mật khẩu đơn thuần.
Sao lưu database và khóa ở nơi được bảo vệ riêng biệt; giữ đúng khóa khi phục hồi.
Không xóa database/credential hoặc sinh khóa thay thế để xử lý lỗi giải mã.

Challenge đăng nhập hết hạn sau 5 phút và giữ `auth_sessions.user_id=NULL`.
`/api/auth/me`, `/api/dashboard`, `/dashboard` và mọi API yêu cầu đăng nhập
đều từ chối phiên chờ. Chỉ khi OTP đúng, backend mới cập nhật time-step,
tiêu thụ challenge và tạo session/CSRF đã xác thực trong cùng transaction.

`last_accepted_step` ngăn replay trên toàn tài khoản, kể cả giữa các challenge.
SQLite `BEGIN IMMEDIATE` và update có điều kiện bảo đảm hai request cùng mã
chỉ một request thành công. Khi bật/tắt, tăng `auth_version`, thu hồi session,
challenge và enrollment cũ rồi cấp session hiện tại mới. Kiểm tra lại trạng thái
dưới khóa ghi ngăn login đang chạy đồng thời bỏ qua MFA.

Giới hạn: 5 lần/challenge hoặc enrollment; 5 lần thử OTP/tài khoản và 30/IP
trong 15 phút. Xác thực lại mật khẩu có giới hạn riêng 5/tài khoản, 30/IP
trong 15 phút. Tính cả dữ liệu sai định dạng và lần thành công. Tạo challenge
mới không xóa bộ đếm tài khoản. Trả 429 kèm `Retry-After` khi bị giới hạn.
Quy tắc mật khẩu và giới hạn đăng nhập hiện có được giữ nguyên.

| Endpoint | Dữ liệu/điều kiện |
| --- | --- |
| `GET /api/auth/mfa/status` | Session đã đăng nhập đầy đủ; trả `enabled`, `enabled_at` |
| `POST /api/auth/mfa/setup` | Session đầy đủ + `{password}`; trả ảnh QR inline và hạn enrollment |
| `POST /api/auth/mfa/confirm` | Session gắn enrollment + `{otp}`; bật MFA, đổi session/CSRF |
| `GET /api/auth/mfa/challenge` | Chỉ trả `mfa_required` và hạn challenge, không trả danh tính |
| `POST /api/auth/mfa/verify` | Session chờ + `{otp}`; tạo session đầy đủ khi đúng |
| `POST /api/auth/mfa/disable` | Session đầy đủ + `{password, otp}`; tắt và thu hồi phiên cũ |
| `POST /api/auth/mfa/cancel` | Hủy enrollment/challenge hiện tại; giữ session đầy đủ nếu có |

Mọi POST MFA yêu cầu CSRF và cùng origin. Logout cũng hủy được session chờ.
OTP sai trả 401, sai định dạng 400, enrollment/challenge hết hạn 410,
CSRF sai 403. QR tạo cục bộ bằng `qrcode`, không gọi dịch vụ OTP/QR ngoài.
Secret, provisioning URI, OTP không được log; QR chỉ tồn tại tạm trên giao diện.
Không đưa secret, OTP hoặc session token vào localStorage, sessionStorage hay URL.

Tham khảo [PyOTP](https://pyauth.github.io/pyotp/),
[AES-GCM](https://cryptography.io/en/stable/hazmat/primitives/aead/) và
[OWASP MFA](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html).

## Kiểm thử

Từ thư mục `backend`:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

Kiểm thử dùng SQLite tạm, không đụng database chạy thật. Bao gồm kiểm tra hash,
chuẩn hóa/trùng input, mật khẩu sai, quyền truy cập, cookie, fixation, CSRF,
thu hồi và hết hạn phiên, tài khoản inactive, rate limit đồng thời và an toàn
khởi tạo schema. Giao diện cũng được kiểm tra bằng Chrome ở 320–1440 px với
Flask thật và database tạm.

Kiểm thử hồi quy mật khẩu trên Chrome (Node.js và Chrome phải có sẵn), chạy
từ thư mục gốc dự án:

```powershell
& 'C:\Program Files\nodejs\node.exe' backend/tests/browser_password_validation.cjs
& 'C:\Program Files\nodejs\node.exe' backend/tests/browser_mfa.cjs
```

Có thể đặt `MPAY_CHROME_PATH` nếu Chrome nằm ở vị trí khác. Kiểm thử khởi
chạy server và SQLite tạm, không dùng tài khoản hoặc database đang chạy thật.
Các suite tự tạo khóa tạm ngoài thư mục database; không dùng khóa vận hành.
Pytest bổ sung enrollment, challenge, OTP/replay/expiry/rate limit, CSRF,
concurrent verification, session bypass, mã hóa và migration bảo toàn dữ liệu.
Browser MFA kiểm tra QR hiển thị, bật/tắt, login hai bước, reload/reset,
route guard, ví hiện có và responsive. Kiểm tra URI/QR tự động không thay thế
việc quét trên Google/Microsoft Authenticator ở thiết bị thật.

Kết quả Sprint 3 ngày 10/11/2026: **147 pytest đạt, 1 bỏ qua** (kiểm tra mode
Unix trên Windows); cả hai suite Chrome đạt. Kiểm tra ví gồm nạp/chuyển tiền
demo, số dư, lịch sử/lọc/tìm kiếm/chi tiết/CSV và QR nhận tiền đúng chủ.
Database vận hành đã được sao lưu trước migration 2→3; toàn bộ 10 tài khoản,
7 session và 13 bộ đếm cũ được bảo toàn, integrity/foreign-key checks đạt.

Sau khi sửa mã Python, dừng server cũ bằng `Ctrl+C` rồi chạy lại lệnh Flask.
Server đang chạy không tự đọc lại mã nếu không bật reloader. Tránh chạy nhiều
server M-PAY trùng cổng, vì có thể tiếp tục nhận thông báo validation cũ.

## Cấu hình HTTPS và phạm vi còn thiếu

Server Flask ở lệnh trên chỉ phục vụ phát triển cục bộ. Khi triển khai cần
WSGI server, HTTPS và cấu hình host/proxy được tin cậy; không bật debugger.
Đặt `MPAY_COOKIE_SECURE=1` để bắt buộc cookie Secure và cấu hình
`MPAY_TRUSTED_HOSTS` bằng danh sách hostname được phép, phân cách bởi dấu phẩy.
Mặc định chỉ nhận `localhost`, `127.0.0.1` và `[::1]`. Không tự động tin cậy các header
proxy; phải cấu hình theo proxy thực tế trước khi triển khai HTTPS qua proxy.

Chưa triển khai mã khôi phục hoặc quy trình khôi phục khi mất Authenticator,
đổi/quên mật khẩu, xác minh email, audit log bảo mật đầy đủ hoặc database
tài chính. Không có đường bỏ qua OTP khi mất Authenticator. Chưa xác minh
triển khai HTTPS/WSGI thực tế hoặc quét QR bằng ứng dụng trên thiết bị thật.
QR nhận tiền vẫn chỉ minh họa; MFA hiện bảo vệ đăng nhập, không xác thực
giao dịch tài chính mô phỏng.

Frontend giữ sáu màn hình và các tiện ích demo. Dữ liệu mẫu tập trung tại
`frontend/demo-data.js`; thay đổi số dư/giao dịch chỉ tồn tại trong tab đang mở,
được đặt lại khi tải lại hoặc đăng xuất và không trở thành giao dịch thật.

Đọc `AGENTS.md`, `PROJECT_CONTEXT.md` và `TASKS.md` trước khi mở rộng phạm vi.
