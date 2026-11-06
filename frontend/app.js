"use strict";

// UI-only navigation. Never treat frontend state as proof of authentication.
const loginTab = document.getElementById("login-tab");
const registerTab = document.getElementById("register-tab");
const nameField = document.getElementById("name-field");
const nameInput = document.getElementById("full-name");
const passwordInput = document.getElementById("password");
const title = document.getElementById("auth-title");
const description = document.getElementById("auth-description");
const submitButton = document.getElementById("submit-button");

function setMode(mode) {
  const login = mode === "login";
  loginTab.classList.toggle("active", login);
  registerTab.classList.toggle("active", !login);
  loginTab.setAttribute("aria-pressed", String(login));
  registerTab.setAttribute("aria-pressed", String(!login));
  nameField.hidden = login;
  nameInput.disabled = login;
  title.textContent = login ? "Đăng nhập tài khoản" : "Tạo tài khoản mới";
  description.textContent = login ? "Quản lý ví mô phỏng của bạn." : "Bắt đầu trải nghiệm ví điện tử M-PAY.";
  passwordInput.autocomplete = login ? "current-password" : "new-password";
  submitButton.textContent = login ? "Đăng nhập — sắp ra mắt" : "Tạo tài khoản — sắp ra mắt";
}

loginTab.addEventListener("click", () => setMode("login"));
registerTab.addEventListener("click", () => setMode("register"));
document.getElementById("auth-form").addEventListener("submit", (event) => {
  event.preventDefault(); // No mock authentication, credentials never leave this page.
});
