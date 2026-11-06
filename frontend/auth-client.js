/* Same-origin password authentication. No tokens or passwords in web storage. */
window.MPAY_AUTH = (() => {
  'use strict';
  let csrfToken = '';
  let csrfPending;

  async function request(path, method = 'GET', body) {
    if (!['http:', 'https:'].includes(location.protocol)) {
      throw new Error('Hãy mở M-PAY qua server Flask để sử dụng đăng ký và đăng nhập.');
    }
    if (method !== 'GET' && !csrfToken) await csrf();
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 15000);
    let response;
    try {
      response = await fetch(path, {
        method, credentials: 'same-origin', cache: 'no-store', signal: controller.signal,
        headers: { Accept: 'application/json', ...(method !== 'GET' ? { 'Content-Type': 'application/json', 'X-CSRF-Token': csrfToken } : {}) },
        ...(body !== undefined ? { body: JSON.stringify(body) } : {})
      });
    } catch {
      throw new Error('Không kết nối được máy chủ. Vui lòng kiểm tra server Flask và thử lại.');
    } finally {
      clearTimeout(timeout);
    }
    const payload = await response.json().catch(() => ({}));
    if (!response.ok) {
      if (response.status === 401 || response.status === 403) csrfToken = '';
      const error = new Error(payload.message || 'Máy chủ không thể xử lý yêu cầu.');
      error.status = response.status;
      throw error;
    }
    if (payload.csrf_token) csrfToken = payload.csrf_token;
    return payload;
  }

  function csrf() {
    if (!csrfPending) csrfPending = request('/api/auth/csrf').finally(() => { csrfPending = null; });
    return csrfPending;
  }

  return {
    async currentUser() {
      try { return (await request('/api/auth/me')).user; }
      catch (error) { if (error.status === 401) return null; throw error; }
    },
    register: fields => request('/api/auth/register', 'POST', fields),
    login: fields => request('/api/auth/login', 'POST', fields),
    async logout() { await request('/api/auth/logout', 'POST', {}); csrfToken = ''; }
  };
})();
