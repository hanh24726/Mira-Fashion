import {accountRequest} from "./services/api.js?v=checkout-speed";

const form = document.querySelector("#admin-login");
const message = document.querySelector("#login-message");
const passwordInput=form.elements.password;
const passwordToggle=form.querySelector(".password-toggle");
passwordToggle.onclick=()=>{
  const visible=passwordInput.type==="text";
  passwordInput.type=visible?"password":"text";
  passwordToggle.classList.toggle("is-visible",!visible);
  passwordToggle.setAttribute("aria-pressed",String(!visible));
  passwordToggle.setAttribute("aria-label",visible?"Hiện mật khẩu":"Ẩn mật khẩu");
};
form.onsubmit = async event => {
  event.preventDefault();
  const email = form.elements.email.value.trim();
  const password = form.elements.password.value;
  if (!email || !password) {
    message.textContent = "Vui lòng nhập đầy đủ email và mật khẩu.";
    return;
  }
  if (!form.elements.email.checkValidity()) {
    message.textContent = "Email chưa hợp lệ.";
    return;
  }
  const submit = form.querySelector('button[type="submit"]');
  submit.disabled = true;
  message.textContent = "";
  try {
    await accountRequest("auth/login", "POST", {email,password});
    const user = await accountRequest("account");
    if (user.role !== "admin") {
      await accountRequest("auth/logout", "POST");
      throw new Error("Tài khoản này không có quyền quản trị.");
    }
    location.assign("dashboard.html");
  } catch (error) {
    message.textContent = error.message;
    submit.disabled = false;
  }
};
