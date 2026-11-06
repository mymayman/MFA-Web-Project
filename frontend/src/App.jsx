import { useState } from 'react';

export default function App() {
  const [mode, setMode] = useState('login');
  const isLogin = mode === 'login';

  function onSubmit(event) {
    event.preventDefault();
    // Intentionally no mock authentication or session creation.
  }

  return (
    <main className="shell">
      <section className="hero" aria-label="Giới thiệu M-PAY">
        <div className="brand"><span className="brand-icon">M</span> M-PAY</div>
        <div className="hero-content">
          <div className="tag">BẢO MẬT TÀI KHOẢN VỚI MFA</div>
          <h1>Ví điện tử an toàn, giao dịch an tâm.</h1>
          <p>Quản lý số dư và chuyển tiền mô phỏng. M-PAY sẽ tích hợp xác thực đa yếu tố TOTP để bảo vệ tài khoản và giao dịch.</p>
          <div className="features"><span>✓ Xác thực đa yếu tố</span><span>✓ Nhật ký bảo mật</span><span>✓ Giao dịch mô phỏng</span></div>
        </div>
        <div className="hero-foot">M-PAY • Dự án nghiên cứu và thực nghiệm bảo mật</div>
      </section>
      <section className="auth-section">
        <div className="auth-card">
          <div className="eyebrow">CHÀO MỪNG ĐẾN VỚI M-PAY</div>
          <h2>{isLogin ? 'Đăng nhập tài khoản' : 'Tạo tài khoản mới'}</h2>
          <p className="muted">{isLogin ? 'Quản lý ví mô phỏng của bạn.' : 'Bắt đầu trải nghiệm ví điện tử M-PAY.'}</p>
          <div className="tabs" role="tablist" aria-label="Hình thức truy cập">
            <button role="tab" aria-selected={isLogin} className={isLogin ? 'active' : ''} onClick={() => setMode('login')}>Đăng nhập</button>
            <button role="tab" aria-selected={!isLogin} className={!isLogin ? 'active' : ''} onClick={() => setMode('register')}>Đăng ký</button>
          </div>
          <form onSubmit={onSubmit}>
            {!isLogin && <label>Họ và tên<input type="text" name="name" autoComplete="name" placeholder="Nguyễn Văn A" required /></label>}
            <label>Email<input type="email" name="email" autoComplete="email" placeholder="email@example.com" required /></label>
            <label>Mật khẩu<input type="password" name="password" autoComplete={isLogin ? 'current-password' : 'new-password'} placeholder="Nhập mật khẩu" minLength={12} required /></label>
            <button type="submit" className="submit" disabled>{isLogin ? 'Đăng nhập' : 'Tạo tài khoản'} — sắp ra mắt</button>
          </form>
          <p className="notice" role="status">Đây là giao diện Sprint 1. Xác thực và tạo tài khoản chưa được triển khai; nút gửi đang bị vô hiệu hóa.</p>
          <div className="disclaimer">Chỉ sử dụng dữ liệu giả lập • Không nạp tiền thật</div>
        </div>
      </section>
    </main>
  );
}
