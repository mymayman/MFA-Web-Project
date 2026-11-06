# M-PAY — Ví điện tử mô phỏng tích hợp MFA

Nghiên cứu và triển khai xác thực mật khẩu + TOTP trong ứng dụng ví điện tử mô phỏng **không dùng tiền thật**.

## Kiến trúc
- Frontend **tự xây dựng bằng HTML/CSS/JavaScript thuần**, không React, npm, CDN hay API dịch vụ bên ngoài.
- Backend **tự triển khai trên Python FastAPI**, dùng SQLite + SQLAlchemy.
- FastAPI phục vụ cả API và frontend trên cùng địa chỉ.
- Các chức năng đăng ký, đăng nhập, OTP và giao dịch chưa có ở Sprint 1.

**Lưu ý:** FastAPI/SQLAlchemy là thư viện Python cài trên máy, không phải API đám mây; ứng dụng vẫn cần cài dependencies từ pip.

## Chạy trên Windows 10
Yêu cầu Python 3.11+ và Git. Mở PowerShell trong thư mục dự án:

```powershell
cd backend
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
python -m pytest -q
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Mở:
- Giao diện M-PAY: http://127.0.0.1:8000/
- Kiểm tra API: http://127.0.0.1:8000/api/health
- API docs: http://127.0.0.1:8000/docs

Không cần cài Node.js, npm, React hoặc chạy terminal frontend riêng.

## Bảo mật & phạm vi
Biểu mẫu đăng nhập/đăng ký đang bị vô hiệu hóa cho đến khi có xác thực thật ở backend. Không sử dụng mật khẩu thật hoặc dữ liệu tài chính thật. Không commit `.env`, secrets hoặc database.

Xem [PROJECT_CONTEXT.md](PROJECT_CONTEXT.md), [TASKS.md](TASKS.md) và [AGENTS.md](AGENTS.md).
