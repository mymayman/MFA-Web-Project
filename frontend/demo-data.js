/* Toàn bộ dữ liệu giả lập. Không chứa tài khoản, khóa TOTP hay tiền thật. */
window.MPAY_DEMO = {
  user: { name: 'Nguyễn Minh Anh', shortName: 'Minh Anh', initials: 'MA', phone: '0900 000 001', email: 'minhanh@example.test', walletId: 'MP-DEMO-001' },
  balance: 8250000,
  contacts: [
    { id: 'linh', name: 'Trần Khánh Linh', initials: 'KL', phone: '0900 000 002', color: 'pink' },
    { id: 'nam', name: 'Lê Hoàng Nam', initials: 'HN', phone: '0900 000 003', color: 'blue' },
    { id: 'ha', name: 'Phạm Thu Hà', initials: 'TH', phone: '0900 000 004', color: 'green' },
    { id: 'huy', name: 'Đỗ Quang Huy', initials: 'QH', phone: '0900 000 005', color: 'orange' }
  ],
  transactions: [
    { id: 'MP0008', name: 'Trần Khánh Linh', type: 'receive', amount: 500000, date: '2026-11-06T10:42:00+07:00', note: 'Gửi bạn tiền ăn cuối tuần', status: 'success' },
    { id: 'MP0007', name: 'The Coffee Corner', type: 'payment', amount: 65000, date: '2026-11-06T08:30:00+07:00', note: 'Một chút năng lượng buổi sáng', status: 'success' },
    { id: 'MP0006', name: 'Lê Hoàng Nam', type: 'transfer', amount: 250000, date: '2026-11-05T19:15:00+07:00', note: 'Chia tiền bữa tối', status: 'success' },
    { id: 'MP0005', name: 'Nạp tiền vào ví', type: 'topup', amount: 2000000, date: '2026-11-05T09:00:00+07:00', note: 'Nguồn tiền mô phỏng', status: 'success' },
    { id: 'MP0004', name: 'Điện thoại trả trước', type: 'payment', amount: 100000, date: '2026-11-04T12:20:00+07:00', note: 'Thanh toán tiện ích demo', status: 'success' },
    { id: 'MP0003', name: 'Phạm Thu Hà', type: 'receive', amount: 350000, date: '2026-11-03T16:45:00+07:00', note: 'Tiền sách của mình nhé', status: 'success' },
    { id: 'MP0002', name: 'Đỗ Quang Huy', type: 'transfer', amount: 180000, date: '2026-11-02T11:10:00+07:00', note: 'Cảm ơn bạn', status: 'success' },
    { id: 'MP0001', name: 'Siêu thị An Nhiên', type: 'payment', amount: 420000, date: '2026-11-01T17:25:00+07:00', note: 'Mua sắm cuối tuần', status: 'success' }
  ],
  services: [
    { name: 'Điện thoại', icon: 'phone', color: 'blue' },
    { name: 'Tiền điện', icon: 'bolt', color: 'orange' },
    { name: 'Tiền nước', icon: 'drop', color: 'blue' },
    { name: 'Internet', icon: 'wifi', color: 'purple' },
    { name: 'Mua sắm', icon: 'bag', color: 'pink' },
    { name: 'Di chuyển', icon: 'car', color: 'green' },
    { name: 'Giải trí', icon: 'play', color: 'purple' },
    { name: 'Xem thêm', icon: 'grid', color: 'blue' }
  ]
};
