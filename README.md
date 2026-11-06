# MFA Web Project · M-PAY

Ví điện tử mô phỏng phục vụ nghiên cứu xác thực đa yếu tố cho ứng dụng Web.
Frontend HTML/CSS/JavaScript thuần; backend Python Flask; database SQLite.

Đăng ký và đăng nhập đã kết nối backend. Số dư, chuyển/nạp tiền, lịch sử,
QR và trạng thái MFA trên giao diện vẫn chỉ là mô phỏng trong bộ nhớ trình
duyệt. Không có bảng giao dịch tài chính, API thanh toán hoặc TOTP thật.

## Chạy trên Windows

Yêu cầu Python 3.11 trở lên. Từ thư mục gốc dự án, chạy PowerShell:

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m flask --app app init-db
.\.venv\Scripts\python.exe -m flask --app app --no-debug run --host 127.0.0.1 --port 5000
```

Mở **http://127.0.0.1:5000**. Nhấn `Ctrl+C` để dừng server.
Nếu `.venv` đã có và dependencies đã cài, bỏ qua hai lệnh tạo/cài môi trường.
Không cần activate môi trường, Node.js, npm hoặc build frontend.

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
4. Đăng nhập bằng thông tin đã đăng ký để mở dashboard.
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
- Đổi cả mã phiên và CSRF sau đăng nhập, thu hồi phiên cũ để chống fixation.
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
Ba bảng: `users`, `auth_sessions`, `rate_limits`. User có UUID duy nhất, email
duy nhất, trạng thái hoạt động và thời điểm tạo UTC.

Factory và lệnh `init-db` dùng cùng cơ chế khởi tạo nguyên tử, đánh phiên bản
bằng `PRAGMA user_version = 2`. Cột phone và chỉ mục lịch sử được giữ để bảo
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

## API xác thực

| Endpoint | Chức năng |
| --- | --- |
| `GET /api/auth/csrf` | Cấp token CSRF gắn với phiên ẩn danh/đã đăng nhập |
| `POST /api/auth/register` | Đăng ký: 201 thành công; 400 dữ liệu sai; 409 trùng email |
| `POST /api/auth/login` | Kiểm tra mật khẩu, đổi phiên và CSRF |
| `GET /api/auth/me` | Hồ sơ tài khoản của phiên hiện tại; khách nhận 401 |
| `POST /api/auth/logout` | Thu hồi phiên và xóa cookie |
| `GET /api/dashboard` | Endpoint được bảo vệ; chỉ trả danh tính và chế độ ví demo |
| `GET /dashboard` | Trang được bảo vệ; khách chuyển về `/#login` |

Các POST sử dụng JSON và header CSRF. API không trả hash mật khẩu hoặc mã
phiên. CSRF chỉ trả trong JSON cho cùng origin, không đưa vào URL.
Đăng ký nhận `display_name`, `email`, `password`.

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
```

Có thể đặt `MPAY_CHROME_PATH` nếu Chrome nằm ở vị trí khác. Kiểm thử khởi
chạy server và SQLite tạm, không dùng tài khoản hoặc database đang chạy thật.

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

Chưa triển khai TOTP, mã khôi phục, đổi/quên mật khẩu, xác minh email, audit log
bảo mật đầy đủ hoặc database tài chính. MFA trên giao diện và mã `123456`
chỉ minh họa, không phải lớp bảo vệ thật. QR không phải QR thanh toán.

Frontend giữ sáu màn hình và các tiện ích demo. Dữ liệu mẫu tập trung tại
`frontend/demo-data.js`; thay đổi số dư/giao dịch chỉ tồn tại trong tab đang mở,
được đặt lại khi tải lại hoặc đăng xuất và không trở thành giao dịch thật.

Đọc `AGENTS.md`, `PROJECT_CONTEXT.md` và `TASKS.md` trước khi mở rộng phạm vi.
