# M-PAY – Xác thực đa yếu tố cho ứng dụng web

**[Dùng thử M-PAY](https://at200139.pythonanywhere.com/)**

Nếu ai đó biết mật khẩu của bạn, họ có đăng nhập được vào ví không? Mình xây dựng M-PAY để tìm hiểu câu hỏi này trong chuyên đề *Nghiên cứu và triển khai cơ chế xác thực đa yếu tố cho ứng dụng Web*.

Mình chọn mô hình ví điện tử vì có thể dùng cùng một tài khoản để so sánh hai lần đăng nhập, trước và sau khi bật xác thực hai yếu tố. Ở lần thứ hai, ngoài mật khẩu, bạn cần nhập thêm mã gồm 6 chữ số từ ứng dụng Authenticator trên điện thoại. Mã này thay đổi sau mỗi 30 giây.

> M-PAY là ví mô phỏng. Số dư, giao dịch và mã QR nhận tiền chỉ dùng để minh họa. Khi dùng thử, bạn nên tạo tài khoản với email mẫu và mật khẩu riêng, tránh dùng lại mật khẩu cá nhân.

## Thử đăng nhập trước và sau khi bật MFA

1. Đăng ký một tài khoản thử nghiệm, chẳng hạn `minhanh@example.test`, rồi đăng nhập bằng mật khẩu.
2. Vào **Hồ sơ & bảo mật**, chọn **Bật xác thực hai yếu tố** và nhập lại mật khẩu.
3. Mở Google Authenticator trên điện thoại, quét mã QR hiện trên màn hình rồi nhập mã 6 chữ số để xác nhận liên kết.
4. Đăng xuất và đăng nhập lại. Lần này, sau khi nhập đúng mật khẩu, bạn sẽ thấy màn hình yêu cầu mã xác thực.

Nếu vừa dùng một mã để bật MFA, hãy đợi ứng dụng hiện mã mới rồi đăng nhập. M-PAY sẽ từ chối mã đã dùng, kể cả khi điện thoại vẫn còn hiển thị mã đó.

## Điều gì xảy ra sau khi nhập đúng mật khẩu?

Đây là phần mình tập trung kiểm tra trong đồ án. Với tài khoản đã bật MFA, máy chủ chỉ ghi nhận bước kiểm tra mật khẩu đã hoàn tất. Trong 5 phút tiếp theo, người dùng có thể nhập mã xác thực nhưng chưa được phép truy cập dữ liệu tài khoản.

Bạn có thể thử dừng ở màn hình nhập mã và mở lại trang ví trong một tab khác. Lúc này máy chủ vẫn phải từ chối yêu cầu lấy thông tin tài khoản. Chỉ khi mã hợp lệ, máy chủ mới cấp phiên đăng nhập mới.

## Công nghệ sử dụng

- **HTML, CSS và JavaScript** cho giao diện ví và các thao tác giao dịch mô phỏng.
- **Python và Flask** để xử lý đăng ký, đăng nhập, xác thực mã và quản lý phiên.
- **SQLite** để lưu tài khoản, phiên đăng nhập và thông tin liên kết MFA. Mật khẩu được băm bằng Argon2id. Khóa bí mật TOTP của từng tài khoản được mã hóa trước khi lưu.
- **PyOTP** để tạo và kiểm tra mã dùng một lần theo thời gian (TOTP).

Mã nguồn được chia thành hai phần. Thư mục [frontend](frontend/) chứa giao diện ví. Nếu muốn tìm hiểu cách xử lý đăng nhập và xác thực hai yếu tố, bạn có thể bắt đầu từ [auth.py](backend/app/auth.py) và [mfa.py](backend/app/mfa.py).
