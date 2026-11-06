# M-PAY — Ví điện tử mô phỏng tích hợp MFA

M-PAY là dự án chuyên đề An toàn hệ thống: nghiên cứu và triển khai xác thực mật khẩu + TOTP cho website ví điện tử mô phỏng. **Không giao dịch bằng tiền thật.**

## Công nghệ
- React + Vite (frontend)
- Python FastAPI (backend)
- SQLite + SQLAlchemy (database)
- Sprint tiếp theo: Argon2id, TOTP, session bảo mật

## Yêu cầu
- Windows 10, PowerShell, Python 3.11+ và Node.js LTS (có npm).

## Chạy backend
Từ thư mục gốc repository:

```powershell
cd backend
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Mở http://127.0.0.1:8000/api/health và http://127.0.0.1:8000/docs.

Chạy test backend từ `backend` sau khi cài dependencies:

```powershell
python -m pytest -q
```

## Chạy frontend
Mở terminal PowerShell thứ hai, từ thư mục gốc repository:

```powershell
cd frontend
npm install
npm run dev
```

Mở http://localhost:5173. Xác minh build: `npm run build`.

## Giới hạn Sprint 1
Giao diện đăng nhập/đăng ký chỉ là bản dựng UI, nút submit bị khóa. Backend chưa có endpoint auth và chưa có chức năng chuyển tiền. Không sử dụng dữ liệu cá nhân, mật khẩu hay tiền thật.

## Cấu hình và bảo mật
Có thể sao chép `.env.example` thành `.env` theo môi trường khi cần. Không commit `.env` hay dữ liệu thật. Với bước tiếp theo, authentication và quản lý phiên phải được kiểm tra phía backend, không chỉ ẩn/hiện ở giao diện.

Xem thêm [PROJECT_CONTEXT.md](PROJECT_CONTEXT.md), [TASKS.md](TASKS.md) và [AGENTS.md](AGENTS.md).
