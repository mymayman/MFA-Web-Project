(() => {
  'use strict';
  const data = window.MPAY_DEMO;
  const auth = window.MPAY_AUTH;
  const PASSWORD_MIN_LENGTH = 7;
  const PASSWORD_MAX_LENGTH = 128;
  const PASSWORD_ERROR = 'Mật khẩu phải có từ 7 đến 128 ký tự và không chứa ký tự NUL.';
  const PASSWORD_COMPLEXITY_ERROR = 'Mật khẩu phải có chữ hoa, chữ số (0–9) và ký tự đặc biệt.';
  function passwordError(value, minimum, requireComplexity = false) {
    const points = Array.from(value);
    const malformed = points.some(char => char.codePointAt(0) >= 0xD800 && char.codePointAt(0) <= 0xDFFF);
    if (points.length < minimum || points.length > PASSWORD_MAX_LENGTH || value.includes('\0') || malformed) return PASSWORD_ERROR;
    if (requireComplexity && !(/\p{Lu}/u.test(value) && /[0-9]/.test(value) && /[\p{P}\p{S}]/u.test(value))) return PASSWORD_COMPLEXITY_ERROR;
    return '';
  }
  function validateAuthPasswords(form) {
    const password = form.elements.namedItem('password');
    const confirm = form.elements.namedItem('confirm');
    const register = form.dataset.mode === 'register';
    const minimum = register ? PASSWORD_MIN_LENGTH : 1;
    // Let required report an empty field. Native maxlength counts UTF-16 and
    // can silently cut valid Unicode; enforce the code-point limit here.
    const message = password.value ? passwordError(password.value, minimum, register) : '';
    password.setCustomValidity(message);
    let confirmationMessage = '';
    if (confirm) {
      if (confirm.value) confirmationMessage = passwordError(confirm.value, PASSWORD_MIN_LENGTH, true);
      if (!confirmationMessage && confirm.value && confirm.value !== password.value) confirmationMessage = 'Hai mật khẩu chưa trùng khớp.';
      confirm.setCustomValidity(confirmationMessage);
    }
    return message || confirmationMessage;
  }
  const state = { user: null, balance: data.balance, transactions: data.transactions.map(item => ({ ...item })), hidden: false, filter: 'all', search: '' };
  let renderSerial = 0;
  function resetWalletState() {
    state.balance = data.balance;
    state.transactions = data.transactions.map(item => ({ ...item }));
    state.hidden = false;
    state.filter = 'all';
    state.search = '';
  }
  function initials() {
    return escape((state.user?.display_name || 'M P').split(' ').slice(-2).map(word => word[0]).join(''));
  }
  const app = document.querySelector('#app');
  const modal = document.querySelector('#modal');
  const money = value => new Intl.NumberFormat('vi-VN', { style: 'currency', currency: 'VND' }).format(value);
  const escape = value => String(value).replace(/[&<>"']/g, char => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[char]));
  const dateLabel = value => new Intl.DateTimeFormat('vi-VN', { day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit', timeZone: 'Asia/Ho_Chi_Minh' }).format(new Date(value));
  const paths = {
    home: '<path d="m3 10 9-7 9 7v10a1 1 0 0 1-1 1h-5v-7H9v7H4a1 1 0 0 1-1-1z"/>',
    transfer: '<path d="M4 7h15m-5-5 5 5-5 5M20 17H5m5-5-5 5 5 5"/>',
    receive: '<path d="M12 3v12m-5-5 5 5 5-5M4 16v5h16v-5"/>',
    plus: '<path d="M12 4v16M4 12h16"/>',
    qr: '<path d="M3 3h6v6H3zM15 3h6v6h-6zM3 15h6v6H3zM15 15h2v2h-2zM21 14v7h-6M12 3v7M3 12h7m2 0h5v2M12 17v4M19 12h2"/>',
    history: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    user: '<circle cx="12" cy="8" r="4"/><path d="M4 21v-2a8 8 0 0 1 16 0v2"/>',
    shield: '<path d="m12 3 8 3v6c0 5-8 9-8 9s-8-4-8-9V6z"/><path d="m8 12 3 3 5-6"/>',
    bell: '<path d="M18 8a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9M10 21h4"/>',
    arrow: '<path d="M5 12h14m-5-5 5 5-5 5"/>',
    chevron: '<path d="m9 5 7 7-7 7"/>',
    eye: '<path d="M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12"/><circle cx="12" cy="12" r="3"/>',
    lock: '<rect x="5" y="10" width="14" height="11" rx="3"/><path d="M8 10V7a4 4 0 0 1 8 0v3M12 14v3"/>',
    logout: '<path d="M9 3H4v18h5M10 12h11m-5-5 5 5-5 5"/>',
    phone: '<rect x="6" y="2" width="12" height="20" rx="3"/><path d="M10 18h4"/>',
    bolt: '<path d="m13 2-9 12h7l-1 8 10-13h-8z"/>',
    drop: '<path d="M12 2S5 10 5 15a7 7 0 0 0 14 0c0-5-7-13-7-13"/>',
    wifi: '<path d="M2 8a16 16 0 0 1 20 0M5 12a11 11 0 0 1 14 0M8 16a6 6 0 0 1 8 0"/><circle cx="12" cy="20" r=".6"/>',
    bag: '<path d="M4 7h16l1 14H3zM8 7V6a4 4 0 0 1 8 0v1"/>',
    car: '<path d="m5 4-3 9v7h3v-3h14v3h3v-7l-3-9zM2 12h20M6 14v1m12-1v1"/>',
    play: '<rect x="3" y="4" width="18" height="16" rx="4"/><path d="m10 8 6 4-6 4z"/>',
    grid: '<rect x="3" y="3" width="6" height="6" rx="1"/><rect x="15" y="3" width="6" height="6" rx="1"/><rect x="3" y="15" width="6" height="6" rx="1"/><rect x="15" y="15" width="6" height="6" rx="1"/>',
    help: '<circle cx="12" cy="12" r="9"/><path d="M9 9a3 3 0 0 1 6 0c0 2-3 2-3 5M12 17v1"/>',
    check: '<path d="m5 12 4 4L19 6"/>',
    close: '<path d="m6 6 12 12M6 18 18 6"/>',
    search: '<circle cx="10" cy="10" r="6"/><path d="m15 15 6 6"/>',
    leaf: '<path d="M4 20C0 8 11 2 21 3c1 10-5 21-17 17Zm0 0L16 8"/>',
    download: '<path d="M12 3v12m-5-5 5 5 5-5M4 17v4h16v-4"/>'
  };
  const icon = (name, cls = '') => `<svg class="icon ${cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${paths[name] || paths.grid}</svg>`;
  const brand = `<a class="brand" href="#dashboard" aria-label="M-PAY, trang chủ"><span class="brand-mark">M<span>•</span></span><span>M-PAY<span class="brand-dot">.</span></span></a>`;
  const navItems = [['dashboard', 'home', 'Trang chủ'], ['transfer', 'transfer', 'Chuyển tiền'], ['history', 'history', 'Giao dịch'], ['security', 'shield', 'Hồ sơ & bảo mật']];
  let toastTimer;
  let lastFocus;
  let enrollmentTimer;
  let mfaModalGeneration = 0;
  let enrollmentOpen = false;
  let cancelEnrollment = Promise.resolve();
  let setupPending = Promise.resolve();
  function toast(message) {
    const target = document.querySelector('#toast');
    clearTimeout(toastTimer);
    target.textContent = message;
    target.classList.add('visible');
    toastTimer = setTimeout(() => target.classList.remove('visible'), 4500);
  }
  function openModal(title, body) {
    lastFocus = document.activeElement;
    modal.innerHTML = `<div class="modal-head"><h2 id="modal-title">${title}</h2><button class="icon-button" data-action="close-modal" aria-label="Đóng">${icon('close')}</button></div>${body}`;
    modal.showModal();
  }
  modal.addEventListener('close', () => {
    ++mfaModalGeneration;
    clearTimeout(enrollmentTimer);
    modal.querySelectorAll('input').forEach(input => { input.value = ''; });
    modal.querySelectorAll('.mfa-enrollment-qr').forEach(image => image.removeAttribute('src'));
    modal.innerHTML = '';
    if (enrollmentOpen) {
      enrollmentOpen = false;
      // Serialize cancellation before another setup so an old dialog cannot
      // cancel a newly created enrollment in this tab.
      cancelEnrollment = setupPending.catch(() => {}).then(() => auth.mfaCancel()).catch(error => { if (![401, 403].includes(error.status)) toast(error.message); });
    }
    if (lastFocus?.isConnected) lastFocus.focus();
  });
  modal.addEventListener('click', event => { if (event.target === modal) { const box = modal.getBoundingClientRect(); if (event.clientX < box.left || event.clientX > box.right || event.clientY < box.top || event.clientY > box.bottom) modal.close(); } });
  function navigation(route, mobile = false) {
    const item = (id, symbol, text) => `<a href="#${id}" ${route === id ? 'aria-current="page"' : ''}>${icon(symbol)}<span>${text}</span></a>`;
    const items = mobile ? navItems.map(([id, symbol, text]) => item(id, symbol, text)).join('') :
      item('dashboard', 'home', 'Trang chủ') + item('transfer', 'transfer', 'Chuyển tiền') +
      `<button data-action="topup">${icon('plus')}<span>Nạp tiền</span></button><button data-action="receive">${icon('receive')}<span>Nhận tiền</span></button><button data-action="service" data-name="Tiện ích thanh toán">${icon('bag')}<span>Tiện ích</span></button>` +
      item('history', 'history', 'Lịch sử giao dịch') + item('security', 'shield', 'Hồ sơ & bảo mật');
    return `<nav class="${mobile ? 'mobile-nav' : 'navigation'}" aria-label="${mobile ? 'Điều hướng di động' : 'Điều hướng chính'}">${items}</nav>`;
  }
  function shell(route, content) {
    return `<div class="workspace"><aside class="sidebar">${brand}<p class="nav-caption">VÍ CỦA BẠN</p>${navigation(route)}<div class="sidebar-bottom"><a class="sidebar-note" href="#security">${icon('shield')}<div><strong>Khám phá bảo mật MFA</strong><p>Xác thực hai lớp với TOTP</p></div>${icon('chevron')}</a><button class="support" data-action="support">${icon('help')} Trung tâm hỗ trợ</button><button class="logout" data-action="logout">${icon('logout')} Đăng xuất</button><small>M-PAY © 2026 · Phiên bản nghiên cứu</small></div></aside><div class="page page-${route}"><header class="topbar"><div class="mobile-brand">${brand}</div><div class="breadcrumb">M-PAY <span>/</span> <strong>${navItems.find(item => item[0] === route)?.[2]}</strong></div><div class="topbar-right"><span class="demo-pill"><i></i> VÍ MÔ PHỎNG</span><button class="icon-button notification" data-action="notifications" aria-label="Thông báo">${icon('bell')}<span></span></button><a class="account-menu" href="#security" aria-label="Hồ sơ tài khoản"><span class="avatar small">${initials()}</span>${icon('chevron')}</a></div></header><main id="main" tabindex="-1">${content}<div class="demo-banner">${icon('shield')}<span><strong>Không gian mô phỏng.</strong> Số dư, QR nhận tiền và giao dịch là dữ liệu giả lập. Tài khoản được lưu tại máy chủ.</span></div><footer class="page-footer"><span>Một chiếc ví. Nhiều điều dễ dàng.</span><span>${icon('lock')} M-PAY · Trải nghiệm nghiên cứu</span></footer></main></div>${navigation(route, true)}</div>`;
  }
  function heading(eyebrow, title, subtitle, extra = '') {
    return `<div class="page-heading"><div><p class="eyebrow">${eyebrow}</p><h1>${title}</h1><p class="muted">${subtitle}</p></div>${extra}</div>`;
  }
  const isIncome = item => ['receive', 'topup'].includes(item.type);
  function transactionRows(items) {
    if (!items.length) return `<div class="empty">${icon('search')}<h3>Chưa tìm thấy giao dịch</h3><p>Thử từ khóa hoặc bộ lọc khác nhé.</p></div>`;
    return items.map(item => `<button class="transaction-row" data-action="detail" data-id="${escape(item.id)}"><span class="transaction-icon ${isIncome(item) ? 'green' : item.type === 'payment' ? 'orange' : 'blue'}">${icon(item.type === 'receive' ? 'receive' : item.type === 'topup' ? 'plus' : item.type === 'payment' ? 'bag' : 'transfer')}</span><span class="transaction-info"><strong>${escape(item.name)}</strong><small>${dateLabel(item.date)} <span class="transaction-note">· ${escape(item.note)}</span></small></span><span class="transaction-amount ${isIncome(item) ? 'income' : ''}"><strong>${isIncome(item) ? '+' : '−'}${money(item.amount)}</strong><small>Thành công</small></span>${icon('chevron', 'row-chevron')}</button>`).join('');
  }
  function contacts() {
    return `<div class="contacts">${data.contacts.map(person => `<a href="#transfer?to=${person.id}" class="contact"><span class="avatar ${person.color}">${person.initials}</span><span>${person.name.split(' ').slice(-2).join(' ')}</span></a>`).join('')}<button class="contact" data-action="new-contact"><span class="avatar add-contact">${icon('plus')}</span><span>Người mới</span></button></div>`;
  }
  function dashboard() {
    const income = state.transactions.filter(isIncome).reduce((sum, item) => sum + item.amount, 0);
    const spent = state.transactions.filter(item => !isIncome(item)).reduce((sum, item) => sum + item.amount, 0);
    return heading('Chào ngày mới,', `${escape(state.user.display_name.split(' ').slice(-2).join(' '))} <span class="hello-sun">☀</span>`, 'Quản lý chi tiêu và thanh toán tiện lợi cùng M-PAY.', '<span class="date-chip">06 tháng 11, 2026 <span>· Dữ liệu mẫu</span></span>') + `<div class="dashboard-top"><section class="wallet-card" aria-label="Số dư ví demo"><div class="wallet-top"><span>${icon('home')} VÍ M-PAY</span><span class="wallet-badge">VÍ MÔ PHỎNG</span></div><div class="balance-label">Số dư khả dụng <button class="balance-toggle" data-action="balance" aria-label="${state.hidden ? 'Hiện' : 'Ẩn'} số dư" aria-pressed="${state.hidden}">${icon('eye')}</button></div><div class="balance">${state.hidden ? '••••••••' : money(state.balance)}</div><p class="wallet-id">${data.user.walletId} <span>VND</span></p><div class="wallet-actions"><button data-action="topup">Nạp tiền</button><a href="#transfer">Chuyển tiền</a><button data-action="receive">Nhận tiền</button></div></section><section class="promo-card"><div class="promo-copy"><span class="mini-label">NHẸ MỘT CHẠM</span><h2>Thanh toán<br>mọi dịch vụ<br>nhanh chóng</h2><p>Tiện ích cho từng ngày.</p><button class="lime-link" data-action="service" data-name="Thanh toán tiện ích">Khám phá ngay ${icon('arrow')}</button></div><div class="promo-device-scene" aria-hidden="true"><span class="device-halo"></span><div class="promo-device"><span class="device-notch"></span><span class="device-brand"><b>M</b> M-PAY</span><span class="device-check">${icon('check')}</span><span class="device-caption">Nhẹ một chạm</span><span class="device-bottom"></span></div><span class="device-spark spark-one">✦</span><span class="device-spark spark-two">✧</span></div></section></div><section class="quick-actions panel" aria-label="Thao tác nhanh"><a href="#transfer"><span class="quick-icon blue">${icon('transfer')}</span><span>Chuyển tiền</span></a><button data-action="receive"><span class="quick-icon green">${icon('receive')}</span><span>Nhận tiền</span></button><button data-action="service" data-name="Điện thoại"><span class="quick-icon blue">${icon('phone')}</span><span>Nạp điện thoại</span></button><button data-action="service" data-name="Thanh toán hóa đơn"><span class="quick-icon blue">${icon('bag')}</span><span>Thanh toán hóa đơn</span></button><button data-action="qr"><span class="quick-icon blue">${icon('qr')}</span><span>Mã QR</span></button><button data-action="service" data-name="Tất cả tiện ích"><span class="quick-icon blue">${icon('plus')}</span><span>Thêm</span></button></section><div class="dashboard-columns"><div class="main-column"><section class="panel services-panel"><div class="section-heading"><h2>Tiện ích mỗi ngày</h2><span class="section-label">Tất cả trong một ví</span></div><div class="services">${data.services.map(service => `<button data-action="service" data-name="${escape(service.name)}"><span class="service-icon ${service.color}">${icon(service.icon)}</span><span>${service.name}</span></button>`).join('')}</div></section><section class="panel recent-panel"><div class="section-heading"><h2>Giao dịch gần đây</h2><a href="#history" class="text-link">Xem tất cả ${icon('arrow')}</a></div>${transactionRows(state.transactions.slice(0, 4))}</section></div><div class="side-column"><section class="panel offers-panel"><div class="section-heading"><h2>Dành riêng cho bạn</h2><span class="section-label">M-PAY DEMO</span></div><button class="gift-banner" data-action="service" data-name="Khám phá tiện ích M-PAY"><span class="gift-art" aria-hidden="true"><span class="gift-lid"></span><span class="gift-box"></span><span class="gift-bow"></span></span><span class="gift-copy"><strong>Thêm tiện ích,<br>thêm niềm vui</strong><small>Khám phá không gian ví mô phỏng</small></span>${icon('arrow')}</button><button class="offer-shortcut" data-action="qr"><span class="service-icon blue">${icon('qr')}</span><span><strong>QR cá nhân của bạn</strong><small>Nhận tiền · Bản minh họa</small></span>${icon('chevron')}</button></section><section class="panel"><div class="section-heading"><h2>Gửi đến người quen</h2></div>${contacts()}</section><section class="panel overview"><div class="section-heading"><h2>Dòng tiền của bạn</h2><span class="month">11/2026 · Mẫu</span></div><div class="flow-row"><span class="flow-icon green">${icon('receive')}</span><div><small>Tiền vào</small><strong>${money(income)}</strong></div><span class="trend green-text">↗</span></div><div class="flow-row"><span class="flow-icon blue">${icon('transfer')}</span><div><small>Tiền ra</small><strong>${money(spent)}</strong></div><span class="trend blue-text">↗</span></div><div class="flow-bars" aria-hidden="true"><span style="width:${Math.round(income / (income + spent) * 100)}%"></span></div><p class="muted tiny">Tổng hợp giao dịch trong phiên demo.</p></section><a class="security-card" href="#security"><span class="security-illustration">${icon('shield')}</span><div><span class="mini-label">AN TÂM TRẢI NGHIỆM</span><h3>Thêm một lớp bảo vệ</h3><p>Khám phá xác thực hai yếu tố TOTP.</p><span class="text-link">Tìm hiểu MFA ${icon('arrow')}</span></div></a></div></div>`;
  }
  function transferPage(params) {
    const chosen = data.contacts.some(person => person.id === params.get('to')) ? params.get('to') : '';
    return heading('GỬI MỘT CHÚT QUAN TÂM', 'Chuyển tiền', 'Nhanh gọn từng thao tác, rõ ràng từng giao dịch.') + `<div class="form-layout"><section class="panel form-panel"><div class="steps"><span class="active">1 <b>Thông tin</b></span><i></i><span>2 <b>Xác nhận</b></span><i></i><span>3 <b>Hoàn tất</b></span></div><form id="transfer-form"><h2>Bạn muốn gửi đến ai?</h2><label for="recipient">Người nhận demo</label><select id="recipient" name="recipient" required><option value="">Chọn người nhận</option>${data.contacts.map(person => `<option value="${person.id}" ${chosen === person.id ? 'selected' : ''}>${person.name} · ${person.phone}</option>`).join('')}</select><label for="amount">Số tiền chuyển (VND)</label><div class="amount-input"><input id="amount" name="amount" type="number" inputmode="numeric" min="1000" max="${state.balance}" step="1" placeholder="Nhập số tiền" required><span>₫</span></div><div class="amount-presets">${[50000, 100000, 200000, 500000].map(amount => `<button type="button" data-action="preset" data-amount="${amount}">${money(amount)}</button>`).join('')}</div><p class="field-hint">Số dư demo: <strong>${money(state.balance)}</strong> · Tối thiểu 1.000 ₫</p><label for="note">Lời nhắn <span class="muted">(không bắt buộc)</span></label><input id="note" name="note" maxlength="100" placeholder="Gửi kèm một lời nhắn dễ thương"><div class="form-summary"><span>Phí chuyển tiền mô phỏng</span><strong>Miễn phí</strong></div><p id="transfer-error" class="form-error" role="alert"></p><button class="button primary full" type="submit">Tiếp tục ${icon('arrow')}</button></form></section><aside><section class="panel"><h2>Người nhận gần đây</h2>${contacts()}</section><div class="info-note">${icon('shield')}<div><strong>Chuyển tiền trong không gian demo</strong><p>Chỉ có người nhận giả lập. Không gửi tiền ra ngoài, không yêu cầu OTP thật và không lưu dữ liệu sau khi tải lại trang.</p></div></div></aside></div>`;
  }
  function filteredTransactions() {
    const query = state.search.toLocaleLowerCase('vi');
    return state.transactions.filter(item => (state.filter === 'all' || item.type === state.filter) && `${item.name} ${item.note} ${item.id}`.toLocaleLowerCase('vi').includes(query));
  }
  function historyPage() {
    return heading('MỌI CHUYỂN ĐỘNG, MỘT NƠI', 'Lịch sử giao dịch', 'Theo dõi những khoản thu chi trong ví mô phỏng.', `<button class="button secondary" data-action="export">${icon('download')} Xuất CSV demo</button>`) + `<section class="panel history-panel"><div class="history-tools"><label class="search-field">${icon('search')}<input id="history-search" type="search" value="${escape(state.search)}" placeholder="Tìm tên, lời nhắn hoặc mã giao dịch" aria-label="Tìm giao dịch"></label><label class="filter-field"><span>Loại giao dịch</span><select id="history-filter">${[['all', 'Tất cả'], ['transfer', 'Chuyển tiền'], ['receive', 'Nhận tiền'], ['topup', 'Nạp tiền'], ['payment', 'Thanh toán']].map(([value, label]) => `<option value="${value}" ${value === state.filter ? 'selected' : ''}>${label}</option>`).join('')}</select></label></div><div class="list-caption"><span>GIAO DỊCH MÔ PHỎNG</span><span id="result-count">${filteredTransactions().length} giao dịch</span></div><div id="transaction-list">${transactionRows(filteredTransactions())}</div><p class="history-footnote">Các giao dịch chỉ được lưu trong phiên đang mở. Tải lại trang sẽ khôi phục dữ liệu mẫu.</p></section>`;
  }
  function securityPage(mfaStatus) {
    const enabled = mfaStatus?.enabled === true;
    const available = typeof mfaStatus?.enabled === 'boolean';
    return heading('KHÔNG GIAN RIÊNG CỦA BẠN', 'Hồ sơ & bảo mật', 'Thông tin tài khoản và xác thực đa yếu tố.') + `<div class="profile-layout"><section class="panel profile-card"><span class="avatar large">${initials()}</span><h2>${escape(state.user.display_name)}</h2><span class="status-chip">Tài khoản đang hoạt động</span><dl class="profile-details"><div><dt>Email</dt><dd>${escape(state.user.email)}</dd></div><div><dt>Mã tài khoản</dt><dd>${escape(state.user.id)}</dd></div></dl><p class="muted tiny">Hồ sơ được tải từ máy chủ. Ví và các giao dịch bên cạnh vẫn chỉ là mô phỏng.</p><button class="button secondary full" data-action="reset">Đặt lại phiên demo</button><button class="button secondary full gap-top" data-action="logout">${icon('logout')} Đăng xuất</button></section><div><section class="panel security-panel"><div class="section-heading"><h2>Bảo mật tài khoản</h2>${icon('shield')}</div><div class="security-setting"><span class="setting-icon blue">${icon('lock')}</span><div><h3>Mật khẩu</h3><p>Mật khẩu được băm Argon2id; xác thực qua máy chủ.</p></div><button class="text-link" data-action="password-info">Chi tiết</button></div><div class="security-setting"><span class="setting-icon green">${icon('shield')}</span><div><h3>Xác thực hai yếu tố (TOTP)</h3><p>${!available ? 'Chưa tải được trạng thái từ máy chủ. Hãy thử lại.' : enabled ? 'Đăng nhập cần mật khẩu và mã từ ứng dụng Authenticator.' : 'Thêm một bước xác minh sau mật khẩu.'}</p><span id="mfa-status" class="status-chip ${enabled ? '' : 'neutral'}">${!available ? 'Chưa xác định' : enabled ? 'Đã bật MFA' : 'Chưa bật MFA'}</span></div></div><div class="mfa-explainer"><h3>Một mã nhỏ. Thêm một lớp an tâm.</h3><p>Liên kết Google Authenticator hoặc Microsoft Authenticator. Ứng dụng tạo mã 6 chữ số, thay đổi mỗi 30 giây để xác minh đăng nhập.</p><button class="button ${enabled ? 'secondary' : 'primary'}" data-action="${!available ? 'mfa-refresh' : enabled ? 'mfa-disable' : 'mfa-setup'}">${icon('shield')} ${!available ? 'Tải lại trạng thái' : enabled ? 'Tắt MFA' : 'Liên kết Authenticator'}</button></div></section><div class="info-note">${icon('help')}<div><strong>Bảo vệ đăng nhập bằng MFA</strong><p>MFA được xác minh phía máy chủ. Số dư và giao dịch vẫn là mô phỏng; chưa có OTP giao dịch hoặc mã khôi phục khi mất Authenticator.</p></div></div></div></div>`;
  }
  function authPage(register) {
    return `<div class="auth-layout ${register ? 'is-register' : 'is-login'}"><aside class="auth-story">${brand}<div class="auth-story-content"><span class="auth-tag">MỘT CHẠM, NHIỀU TIỆN ÍCH</span><h1>Nhẹ chi tiêu.<br>Trọn trải nghiệm<span>.</span></h1><p>Một không gian để quản lý chi tiêu,<br>kết nối và khám phá bảo mật.</p><div class="auth-art" aria-hidden="true"><span class="auth-orbit"></span><div class="promo-device auth-device"><span class="device-notch"></span><span class="device-brand"><b>M</b> M-PAY</span><span class="device-check">${icon('check')}</span><span class="device-caption">Ví của bạn, mỗi ngày</span><span class="device-bottom"></span></div><div class="auth-wallet"><span class="mini-label">SỐ DƯ VÍ MÔ PHỎNG</span><strong>8.250.000 ₫</strong><span>M-PAY · Nhẹ một chạm</span><div class="auth-card-lines"></div></div><div class="auth-floating">${icon('shield')} Khám phá bảo mật đa lớp</div><span class="auth-coin">✦</span></div><div class="auth-benefits"><span>${icon('check')} Thuần trải nghiệm</span><span>${icon('shield')} Tìm hiểu xác thực MFA</span></div></div><p class="auth-copyright">M-PAY © 2026 · Không gian nghiên cứu, không dùng tiền thật</p></aside><div class="auth-main"><div class="auth-top"><span class="demo-pill"><i></i> VÍ MÔ PHỎNG</span><a href="#dashboard" class="text-link">Mở ví sau đăng nhập ${icon('arrow')}</a></div><main id="main" class="auth-form-wrap" tabindex="-1"><div class="auth-mobile-brand">${brand}</div><span class="eyebrow">CHÀO MỪNG ĐẾN M-PAY</span><h1>${register ? 'Bắt đầu hành trình mới' : 'Rất vui gặp lại bạn'}</h1><p class="muted">${register ? 'Tạo tài khoản nghiên cứu M-PAY.' : 'Đăng nhập để tiếp tục trải nghiệm ví mô phỏng.'}</p><div class="auth-demo-notice">${icon('shield')}<span>Tài khoản dành cho nghiên cứu. Số dư, QR nhận tiền và giao dịch trong ví chỉ là mô phỏng, không dùng tiền thật.</span></div><form id="auth-form" novalidate data-mode="${register ? 'register' : 'login'}">${register ? '<label for="fullname">Tên hiển thị</label><input id="fullname" name="fullname" autocomplete="nickname" maxlength="60" placeholder="Ví dụ: Minh Anh" required>' : ''}<label for="email">Email</label><input id="email" name="email" type="email" autocomplete="username" maxlength="254" placeholder="minhanh@example.test" required><label for="password">Mật khẩu</label><div class="password-field"><input id="password" name="password" type="password" autocomplete="${register ? 'new-password' : 'current-password'}" minlength="${register ? PASSWORD_MIN_LENGTH : 1}" placeholder="${register ? '7–128 ký tự; có chữ hoa, số và ký tự đặc biệt' : 'Nhập mật khẩu của bạn'}" required><button type="button" class="icon-button" data-action="password-toggle" data-for="password" aria-label="Hiện mật khẩu" aria-pressed="false">${icon('eye')}</button></div>${register ? '<label for="confirm-password">Nhập lại mật khẩu</label><input id="confirm-password" name="confirm" type="password" autocomplete="new-password" minlength="7" placeholder="Nhập lại mật khẩu" required><label class="checkbox-label"><input type="checkbox" required> Tôi hiểu ví và các giao dịch chỉ phục vụ nghiên cứu, không dùng tiền thật.</label>' : '<div class="forgot-row"><span>Phiên đăng nhập được quản lý phía máy chủ</span><button type="button" class="text-link" data-action="forgot">Quên mật khẩu?</button></div>'}<p id="auth-error" class="form-error" role="alert"></p><button type="submit" class="button primary full">${register ? 'Đăng ký tài khoản' : 'Đăng nhập'} ${icon('arrow')}</button></form><p class="auth-switch">${register ? 'Đã có tài khoản?' : 'Lần đầu đến với M-PAY?'} <a class="text-link" href="#${register ? 'login' : 'register'}">${register ? 'Đăng nhập' : 'Đăng ký ngay'}</a></p></main><p class="auth-bottom">${icon('lock')} Phiên đăng nhập được bảo vệ · Giao dịch mô phỏng</p></div></div>`;
  }
  function otpInput(id = 'otp') {
    return `<label for="${id}">Mã xác thực 6 chữ số</label><input class="otp-input" id="${id}" name="otp" type="text" inputmode="numeric" pattern="[0-9]{6}" minlength="6" maxlength="6" autocomplete="one-time-code" placeholder="••••••" title="Nhập đúng 6 chữ số từ 0 đến 9" required>`;
  }
  function otpPage() {
    // Reuse the login layout; only the form content changes for step two.
    const template = document.createElement('template');
    template.innerHTML = authPage(false);
    template.content.querySelector('#main').innerHTML = `<div class="auth-mobile-brand">${brand}</div><span class="eyebrow">XÁC THỰC HAI YẾU TỐ</span><h1>Xác minh đăng nhập</h1><p class="muted">Mở ứng dụng Authenticator đã liên kết với M-PAY và nhập mã hiện tại.</p><div class="auth-demo-notice">${icon('shield')}<span>Mật khẩu đã được kiểm tra. Bạn cần hoàn tất MFA để đăng nhập. Thử thách có thời hạn 5 phút.</span></div><form id="mfa-login-form">${otpInput('login-otp')}<p class="field-hint">Mỗi mã chỉ dùng một lần. Nếu vừa dùng mã để bật MFA, hãy đợi mã mới.</p><p class="form-error" role="alert"></p><button class="button primary full" type="submit">Xác minh đăng nhập ${icon('arrow')}</button></form><p class="auth-switch"><button class="text-link" data-action="mfa-cancel-login">Hủy và quay lại đăng nhập</button></p>`;
    return template.innerHTML;
  }
  async function render() {
    const serial = ++renderSerial;
    if (modal.open) modal.close();
    const [path, query = ''] = location.hash.slice(1).split('?');
    const route = ['dashboard', 'transfer', 'history', 'security', 'login', 'register', 'otp'].includes(path) ? path : 'dashboard';
    let mfaStatus;
    if (['login', 'register', 'otp'].includes(route)) {
      let challenge;
      try { challenge = await auth.mfaChallenge(); }
      catch (error) { if (serial !== renderSerial) return; toast(error.message); }
      if (serial !== renderSerial) return;
      if (challenge?.mfa_required && route !== 'otp') { location.replace('#otp'); return; }
      if (route === 'otp') {
        if (!challenge?.mfa_required) {
          const user = await auth.currentUser().catch(() => null);
          if (serial !== renderSerial) return;
          location.replace(user ? '#dashboard' : '#login');
          if (!user) toast('Thử thách MFA không còn hiệu lực. Vui lòng đăng nhập lại.');
          return;
        }
        state.user = null;
      }
    } else {
      if (!state.user) app.innerHTML = '<main id="main" tabindex="-1"><p class="muted">Đang kiểm tra phiên đăng nhập…</p></main>';
      let user;
      try { user = await auth.currentUser(); }
      catch (error) { if (serial !== renderSerial) return; toast(error.message); }
      if (serial !== renderSerial) return;
      if (!user) {
        state.user = null;
        resetWalletState();
        const challenge = await auth.mfaChallenge().catch(() => null);
        if (serial !== renderSerial) return;
        if (challenge?.mfa_required) { location.replace('#otp'); return; }
        app.innerHTML = authPage(false);
        location.replace('#login');
        return;
      }
      if (state.user && state.user.id !== user.id) resetWalletState();
      state.user = user;
      if (route === 'security') {
        try { mfaStatus = await auth.mfaStatus(); }
        catch (error) {
          if (serial !== renderSerial) return;
          toast(error.message);
          if (error.status === 401) { state.user = null; location.replace('#login'); return; }
        }
        if (serial !== renderSerial) return;
      }
    }
    const titles = { dashboard: 'Trang chủ', transfer: 'Chuyển tiền', history: 'Lịch sử giao dịch', security: 'Hồ sơ & bảo mật', login: 'Đăng nhập', register: 'Đăng ký', otp: 'Xác minh MFA' };
    document.title = `${titles[route]} · M-PAY`;
    if (route === 'otp') app.innerHTML = otpPage();
    else if (['login', 'register'].includes(route)) app.innerHTML = authPage(route === 'register');
    else app.innerHTML = shell(route, route === 'transfer' ? transferPage(new URLSearchParams(query)) : route === 'history' ? historyPage() : route === 'security' ? securityPage(mfaStatus) : dashboard());
    window.scrollTo(0, 0);
    document.querySelector('#main').focus({ preventScroll: true });
  }
  function receiveModal() {
    if (!state.user) { location.hash = 'login'; return; }
    // Minh họa có chủ đích: không phải QR mã hóa hay QR thanh toán hợp lệ.
    const cells = Array.from({ length: 225 }, (_, i) => {
      const x = i % 15, y = Math.floor(i / 15);
      return (x * 3 + y * 7 + x * y) % 5 < 2 ? `<rect x="${x * 6 + 5}" y="${y * 6 + 5}" width="5" height="5" rx="1"/>` : '';
    }).join('');
    openModal('Nhận tiền · QR minh họa', `<div class="receive-content"><span class="avatar">${initials()}</span><h3>${escape(state.user.display_name)}</h3><p class="muted">${data.user.walletId}</p><div class="demo-qr"><svg viewBox="0 0 100 100" role="img" aria-label="Họa tiết minh họa, không phải mã QR thanh toán">${cells}<rect x="25" y="40" width="50" height="20" rx="3" fill="white"/><text x="50" y="53" text-anchor="middle" font-size="10" fill="#135ce8" font-weight="bold">DEMO</text></svg></div><strong>QR minh họa — không thể thanh toán</strong><p class="muted">Không mã hóa tài khoản hay thông tin ngân hàng. Chức năng nhận tiền thật chưa được tích hợp.</p><button class="button primary full" data-action="close-modal">Đã hiểu</button></div>`);
  }
  function reauthPassword() {
    return '<label for="mfa-password">Mật khẩu hiện tại</label><input id="mfa-password" name="password" type="password" autocomplete="current-password" required>';
  }
  function showEnrollment(result) {
    // Only display a local image payload, never an external QR service or URI.
    if (typeof result.qr_data_url !== 'string' || !/^data:image\/svg\+xml;base64,[A-Za-z0-9+/=]+$/.test(result.qr_data_url)) {
      throw new Error('Không thể hiển thị QR liên kết. Vui lòng thử lại.');
    }
    openModal('Liên kết Authenticator', `<p>Mở Google Authenticator hoặc Microsoft Authenticator, thêm tài khoản bằng cách quét QR bên dưới.</p><img class="mfa-enrollment-qr" alt="QR liên kết Authenticator với tài khoản M-PAY"><p class="field-hint">QR là thông tin bí mật. Không chia sẻ hoặc lưu ảnh. Liên kết hết hạn sau 5 phút.</p><form id="mfa-confirm-form">${otpInput('enrollment-otp')}<p class="field-hint">MFA chỉ được bật khi mã đầu tiên được máy chủ xác nhận.</p><p class="form-error" role="alert"></p><button class="button primary full" type="submit">Xác nhận bật MFA</button></form>`);
    modal.querySelector('.mfa-enrollment-qr').src = result.qr_data_url;
    clearTimeout(enrollmentTimer);
    // The server enforces expiry independently of this presentation timer.
    enrollmentTimer = setTimeout(() => {
      if (enrollmentOpen && modal.open) { modal.close(); toast('Liên kết Authenticator đã hết hạn. Hãy bắt đầu lại.'); }
    }, Math.min(300000, Math.max(0, result.expires_at * 1000 - Date.now())));
    modal.querySelector('[name="otp"]').focus();
  }
  function addTransaction(type, amount, name, note) {
    state.balance += ['receive', 'topup'].includes(type) ? amount : -amount;
    state.transactions.unshift({ id: `MPDEMO${state.transactions.length + 1}`, type, amount, name, note, date: new Date().toISOString(), status: 'success' });
  }
  document.addEventListener('click', async event => {
    if (event.target.closest('.skip-link')) { event.preventDefault(); document.querySelector('#main')?.focus(); return; }
    const button = event.target.closest('[data-action]');
    if (!button) return;
    switch (button.dataset.action) {
      case 'logout': {
        ++renderSerial;
        button.disabled = true;
        try {
          await auth.logout();
          state.user = null;
          resetWalletState();
          location.replace('#login');
          toast('Đã đăng xuất và thu hồi phiên trên máy chủ.');
        } catch (error) {
          toast(error.message);
          button.disabled = false;
          if ([401, 403].includes(error.status)) render();
        }
        break;
      }
      case 'close-modal': modal.close(); break;
      case 'balance': { state.hidden = !state.hidden; const scroll = window.scrollY; await render(); window.scrollTo(0, scroll); document.querySelector('[data-action="balance"]')?.focus({ preventScroll: true }); break; }
      case 'receive': case 'qr': receiveModal(); break;
      case 'topup': openModal('Nạp tiền mô phỏng', `<p class="muted">Thêm số dư giả lập vào phiên demo. Không kết nối ngân hàng hoặc thẻ.</p><form id="topup-form"><label for="topup-amount">Số tiền demo (VND)</label><input id="topup-amount" name="amount" type="number" inputmode="numeric" min="10000" max="10000000" step="1" value="500000" required><p class="field-hint">Từ 10.000 ₫ đến 10.000.000 ₫ mỗi lần mô phỏng.</p><button class="button primary full" type="submit">Xác nhận nạp tiền demo</button></form>`); break;
      case 'preset': { const input = document.querySelector('#amount'); input.value = button.dataset.amount; input.focus(); break; }
      case 'password-toggle': { const input = document.getElementById(button.dataset.for); input.type = input.type === 'password' ? 'text' : 'password'; button.setAttribute('aria-pressed', String(input.type === 'text')); button.setAttribute('aria-label', `${input.type === 'text' ? 'Ẩn' : 'Hiện'} mật khẩu`); break; }
      case 'new-contact': location.hash = 'transfer'; toast('Chọn một trong bốn người nhận mẫu. Chưa tích hợp danh bạ mới.'); break;
      case 'service': openModal(escape(button.dataset.name), `<div class="info-note">${icon('grid')}<div><strong>Tiện ích đang ở chế độ giới thiệu</strong><p>Chưa kết nối nhà cung cấp hoặc API thanh toán. Bạn có thể trải nghiệm chuyển tiền và nạp tiền giả lập trong ví.</p></div></div><button class="button primary full" data-action="close-modal">Đã hiểu</button>`); break;
      case 'detail': { const item = state.transactions.find(row => row.id === button.dataset.id); if (!item) return; openModal('Chi tiết giao dịch demo', `<div class="detail-amount ${isIncome(item) ? 'income' : ''}">${isIncome(item) ? '+' : '−'}${money(item.amount)}</div><div class="detail-status">${icon('check')} Thành công · Mô phỏng</div><dl class="detail-list"><div><dt>Đối tác</dt><dd>${escape(item.name)}</dd></div><div><dt>Mã giao dịch</dt><dd>${escape(item.id)}</dd></div><div><dt>Thời gian</dt><dd>${dateLabel(item.date)}</dd></div><div><dt>Lời nhắn</dt><dd>${escape(item.note || 'Không có')}</dd></div></dl><button class="button secondary full" data-action="close-modal">Đóng chi tiết</button>`); break; }
      case 'mfa-setup': {
        button.disabled = true;
        await cancelEnrollment;
        if (button.isConnected) openModal('Bật xác thực hai yếu tố', `<p>Nhập lại mật khẩu để bắt đầu liên kết ứng dụng Authenticator.</p><form id="mfa-setup-form">${reauthPassword()}<p class="form-error" role="alert"></p><button class="button primary full" type="submit">Tiếp tục liên kết</button></form>`);
        button.disabled = false;
        break;
      }
      case 'mfa-disable': openModal('Tắt xác thực hai yếu tố?', `<p>Nhập lại mật khẩu và một mã Authenticator mới chưa sử dụng để xác nhận. Các phiên khác sẽ bị đăng xuất.</p><form id="mfa-disable-form">${reauthPassword()}${otpInput('disable-otp')}<p class="form-error" role="alert"></p><button class="button primary full" type="submit">Xác nhận tắt MFA</button></form>`); break;
      case 'mfa-refresh': render(); break;
      case 'mfa-cancel-login': {
        button.disabled = true;
        try { await auth.logout(); state.user = null; resetWalletState(); location.replace('#login'); toast('Đã hủy thử thách đăng nhập.'); }
        catch (error) { toast(error.message); button.disabled = false; }
        break;
      }
      case 'reset': openModal('Đặt lại phiên demo?', '<p>Số dư và giao dịch phát sinh sẽ trở về dữ liệu mẫu. Cấu hình MFA trên máy chủ được giữ nguyên.</p><button class="button primary full" data-action="confirm-reset">Đặt lại dữ liệu mẫu</button><button class="button secondary full gap-top" data-action="close-modal">Giữ phiên hiện tại</button>'); break;
      case 'confirm-reset': resetWalletState(); render(); toast('Đã khôi phục dữ liệu demo ban đầu.'); break;
      case 'export': exportCSV(); break;
      case 'notifications': toast('Bạn đang dùng M-PAY demo. Chưa có thông báo từ máy chủ.'); break;
      case 'support': openModal('Trung tâm hỗ trợ M-PAY', '<p>Đây là ứng dụng mô phỏng phục vụ nghiên cứu MFA. Dữ liệu ví được đặt lại khi tải lại trang; tài khoản và cấu hình MFA được lưu trên máy chủ.</p><p>Bạn có thể thử chuyển tiền giữa các liên hệ mẫu, nạp số dư demo và xem lịch sử.</p><a class="button primary full" href="#security" data-action="close-modal">Xem hồ sơ & bảo mật</a>'); break;
      case 'password-info': toast('Mật khẩu được băm Argon2id. Chưa hỗ trợ đổi mật khẩu trong sprint này.'); break;
      case 'forgot': toast('Chưa tích hợp khôi phục mật khẩu hoặc xác minh email.'); break;
    }
  });
  document.addEventListener('submit', async event => {
    const form = event.target;
    if (['mfa-setup-form', 'mfa-confirm-form', 'mfa-disable-form', 'mfa-login-form'].includes(form.id)) {
      event.preventDefault();
      if (!form.reportValidity() || form.getAttribute('aria-busy') === 'true') return;
      await submitMfa(form);
      return;
    }
    if (!['auth-form', 'transfer-form', 'topup-form'].includes(form.id)) return;
    event.preventDefault();
    if (form.id === 'auth-form') {
      const message = validateAuthPasswords(form);
      form.querySelector('#auth-error').textContent = message;
    }
    if (!form.reportValidity()) return;
    const fields = new FormData(form);
    if (form.id === 'auth-form') {
      const register = form.dataset.mode === 'register';
      const errorBox = form.querySelector('#auth-error');
      const submit = form.querySelector('[type="submit"]');
      submit.disabled = true;
      form.setAttribute('aria-busy', 'true');
      const originalMarkup = submit.innerHTML;
      submit.textContent = 'Đang xử lý…';
      try {
        if (register) {
          const result = await auth.register({ display_name: fields.get('fullname'), email: fields.get('email'), password: fields.get('password') });
          form.reset();
          location.hash = 'login';
          toast(result.message);
        } else {
          const result = await auth.login({ email: fields.get('email'), password: fields.get('password') });
          resetWalletState();
          form.reset();
          if (result.mfa_required) {
            state.user = null;
            location.hash = 'otp';
          } else {
            state.user = result.user;
            location.hash = 'dashboard';
            toast('Đã đăng nhập. Các số dư và giao dịch trong ví vẫn là mô phỏng.');
          }
        }
      } catch (error) {
        if (errorBox.isConnected) errorBox.textContent = error.message;
      } finally {
        form.querySelectorAll('input[type="password"], input[name="password"], input[name="confirm"]').forEach(input => { input.value = ''; });
        fields.delete('password'); fields.delete('confirm');
        submit.disabled = false;
        submit.innerHTML = originalMarkup;
        form.removeAttribute('aria-busy');
      }
    } else if (form.id === 'transfer-form') {
      const person = data.contacts.find(item => item.id === fields.get('recipient'));
      const amount = Number(fields.get('amount'));
      const note = String(fields.get('note')).trim();
      if (!person || !Number.isSafeInteger(amount) || amount < 1000 || amount > state.balance) { document.querySelector('#transfer-error').textContent = 'Hãy chọn người nhận và số tiền nguyên hợp lệ trong số dư demo.'; return; }
      openModal('Kiểm tra trước khi gửi', `<div class="detail-amount">${money(amount)}</div><dl class="detail-list"><div><dt>Người nhận</dt><dd>${escape(person.name)}</dd></div><div><dt>Số điện thoại mẫu</dt><dd>${person.phone}</dd></div><div><dt>Lời nhắn</dt><dd>${escape(note || 'Không có')}</dd></div><div><dt>Phí demo</dt><dd>Miễn phí</dd></div></dl><p class="field-hint">Chỉ thay đổi dữ liệu giả lập trong bộ nhớ, không tạo giao dịch trên máy chủ. MFA bảo vệ đăng nhập, chưa áp dụng OTP giao dịch.</p><form id="confirm-transfer"><button class="button primary full" type="submit">Xác nhận chuyển tiền demo</button><button type="button" class="button secondary full gap-top" data-action="close-modal">Quay lại chỉnh sửa</button></form>`);
      document.querySelector('#confirm-transfer').addEventListener('submit', confirmEvent => {
        confirmEvent.preventDefault();
        if (amount > state.balance) { toast('Số dư demo không đủ.'); return; }
        addTransaction('transfer', amount, person.name, note);
        state.search = '';
        state.filter = 'all';
        modal.close();
        location.hash = 'history';
        toast(`Đã mô phỏng gửi ${money(amount)} đến ${person.name}.`);
      }, { once: true });
    } else if (form.id === 'topup-form') {
      const amount = Number(fields.get('amount'));
      if (!Number.isSafeInteger(amount) || amount < 10000 || amount > 10000000 || !Number.isSafeInteger(state.balance + amount)) return;
      addTransaction('topup', amount, 'Nạp tiền vào ví', 'Nguồn tiền mô phỏng');
      render(); toast(`Đã thêm ${money(amount)} vào số dư demo.`);
    }
  });
  async function submitMfa(form) {
    const fields = new FormData(form);
    const submit = form.querySelector('[type="submit"]');
    const errorBox = form.querySelector('.form-error');
    const originalMarkup = submit.innerHTML;
    const generation = mfaModalGeneration;
    submit.disabled = true;
    submit.textContent = 'Đang xác minh…';
    form.setAttribute('aria-busy', 'true');
    errorBox.textContent = '';
    try {
      if (form.id === 'mfa-setup-form') {
        enrollmentOpen = true;
        setupPending = auth.mfaSetup({ password: fields.get('password') });
        const result = await setupPending;
        if (generation === mfaModalGeneration && form.isConnected) showEnrollment(result);
      } else if (form.id === 'mfa-login-form') {
        const result = await auth.mfaVerify({ otp: fields.get('otp') });
        state.user = result.user;
        resetWalletState();
        form.reset();
        location.replace('#dashboard');
        toast('Đã xác minh MFA và đăng nhập. Ví và giao dịch vẫn là mô phỏng.');
      } else {
        const result = form.id === 'mfa-confirm-form'
          ? await auth.mfaConfirm({ otp: fields.get('otp') })
          : await auth.mfaDisable({ password: fields.get('password'), otp: fields.get('otp') });
        enrollmentOpen = false;
        state.user = result.user;
        modal.close();
        await render();
        toast(result.message || (form.id === 'mfa-confirm-form' ? 'Đã bật xác thực hai yếu tố.' : 'Đã tắt xác thực hai yếu tố.'));
      }
    } catch (error) {
      if (form.isConnected) {
        errorBox.textContent = error.message + (error.status === 429 && error.retryAfter ? ` Thử lại sau ${error.retryAfter} giây.` : '');
        if (error.status === 410) {
          form.dataset.expired = 'true';
          modal.querySelector('.mfa-enrollment-qr')?.removeAttribute('src');
        }
      }
    } finally {
      form.querySelectorAll('input').forEach(input => { input.value = ''; });
      fields.delete('password'); fields.delete('otp');
      submit.disabled = form.dataset.expired === 'true';
      submit.innerHTML = originalMarkup;
      form.removeAttribute('aria-busy');
    }
  }
  function refreshHistory() {
    document.querySelector('#transaction-list').innerHTML = transactionRows(filteredTransactions());
    document.querySelector('#result-count').textContent = `${filteredTransactions().length} giao dịch`;
  }
  function onAuthEdit(event) {
    const form = event.target.closest('#auth-form');
    if (form) {
      const message = validateAuthPasswords(form);
      // reportValidity may blur an edited field and trigger change. Keep its
      // current error; clear stale messages on real edits or valid autofill.
      if (event.type === 'input' || !message) form.querySelector('#auth-error').textContent = '';
    }
  }
  document.addEventListener('input', onAuthEdit);
  document.addEventListener('change', onAuthEdit);
  document.addEventListener('input', event => {
    const form = event.target.closest('#mfa-setup-form, #mfa-confirm-form, #mfa-disable-form, #mfa-login-form');
    if (form && form.dataset.expired !== 'true') form.querySelector('.form-error').textContent = '';
  });
  document.addEventListener('input', event => { if (event.target.id === 'history-search') { state.search = event.target.value; refreshHistory(); } });
  document.addEventListener('change', event => { if (event.target.id === 'history-filter') { state.filter = event.target.value; refreshHistory(); } });
  function exportCSV() {
    const safeCell = value => {
      const text = String(value);
      const safe = /^(?:\s*[=+@-]|[\t\r])/.test(text) ? "'" + text : text;
      return `"${safe.replace(/"/g, '""')}"`;
    };
    const rows = [['MÃ DEMO', 'Đối tác', 'Loại', 'Số tiền VND', 'Thời gian', 'Lời nhắn'], ...filteredTransactions().map(item => [item.id, item.name, item.type, item.amount, dateLabel(item.date), item.note])];
    const url = URL.createObjectURL(new Blob(['\uFEFF' + rows.map(row => row.map(safeCell).join(',')).join('\r\n')], { type: 'text/csv;charset=utf-8;' }));
    const link = document.createElement('a'); link.href = url; link.download = 'mpay-giao-dich-demo.csv'; document.body.append(link); link.click(); link.remove(); setTimeout(() => URL.revokeObjectURL(url), 1000);
    toast('Đã xuất các giao dịch demo theo bộ lọc hiện tại.');
  }
  window.addEventListener('hashchange', render);
  window.addEventListener('pageshow', event => { if (event.persisted) render(); });
  render();
})();
