import {vnDate} from "./vn-time.js";
import {accountRequest} from "./services/api.js?v=checkout-speed";
import {el} from "./catalog-ui.js";
import {adminNotice} from "./forms.js?v=vn-time";
const $ = selector => document.querySelector(selector);
const message = text => { $("#message").textContent = text; };
const handle = fn => async event => {
  event?.preventDefault();
  const trigger = event?.submitter || event?.currentTarget;
  if (trigger instanceof HTMLButtonElement) trigger.disabled = true;
  try { await fn(event); } catch (error) { message(error.message); }
  finally { if (trigger instanceof HTMLButtonElement) trigger.disabled = false; }
};
for (const input of document.querySelectorAll('#guest input[type="password"]')) {
  const toggle=document.createElement("button");
  toggle.type="button";toggle.className="password-toggle";
  toggle.innerHTML='<svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M2 12s3.6-6 10-6 10 6 10 6-3.6 6-10 6S2 12 2 12Z"/><circle cx="12" cy="12" r="3"/><path class="eye-slash" d="M3 3l18 18"/></svg>';
  toggle.setAttribute("aria-label","Hiện mật khẩu");
  toggle.setAttribute("aria-pressed","false");
  toggle.onclick=()=>{
    const visible=input.type==="text";
    input.type=visible?"password":"text";
    toggle.classList.toggle("is-visible",!visible);
    toggle.setAttribute("aria-pressed",String(!visible));
    toggle.setAttribute("aria-label",visible?"Hiện mật khẩu":"Ẩn mật khẩu");
  };
  input.after(toggle);
}
async function loadProfile() {
  let user;
  try { user = await accountRequest("account"); }
  catch (error) { if (error.status !== 401) throw error; }
  $("#guest").hidden = Boolean(user);
  $("#member").hidden = !user;
  if (user) {
    $("#email").textContent = user.email;
    $("#profile").elements.name.value = user.name;
    $("#profile").elements.phone.value = user.phone;
    $("#profile").elements.gender.value = user.gender || "";
    $("#profile").elements.age.value = user.age ?? "";
    $("#profile").elements.address.value = user.address || "";
  }
  message("");
}
function bindForm(id, path, method, refresh = false) {
  const form = $(id);
  form.onsubmit = handle(async () => {
    const body = Object.fromEntries(new FormData(form));
    if (id === "#profile") body.age = body.age ? Number(body.age) : null;
    if (id === "#login") {
      if (!body.email.trim() || !body.password) throw new Error("Vui lòng nhập đầy đủ email và mật khẩu.");
      if (!form.elements.email.checkValidity()) throw new Error("Email chưa hợp lệ.");
    }
    if ("confirm_password" in body && body.password !== body.confirm_password) {
      throw new Error("Mật khẩu xác nhận chưa khớp.");
    }
    const result = await accountRequest(path, method, body);
    form.reset();
    if (id === "#register") {
      location.assign("account.html?registered=1");
      return;
    }
    if (id === "#login") {
      const user=await accountRequest("account");
      location.assign(new URL(user.role==="admin"?"../admin/dashboard.html":"../pages/products.html",import.meta.url));
      return;
    }
    if (refresh) await loadProfile();
    message(result.message);
  });
}
if ($("#login")) {
  bindForm("#login", "auth/login", "POST", true);
  bindForm("#profile", "account", "PATCH", true);
  bindForm("#password", "account/password", "POST");
  $("#logout").onclick = handle(async () => {
    await accountRequest("auth/logout", "POST");
    await loadProfile();
  });
  loadProfile().catch(error => message(error.message));
}
if ($("#register")) {
  bindForm("#register", "auth/register", "POST");
}
if ($("#accounts")) {
  const form = $("#lookup");
  const detail = $("#account-detail");
  const rowsHost = $("#rows");
  const pager = $("#pages");
  let currentPage = 1;
  const date = value => vnDate(value);
  const customerCode = id => "KH"+String(id).padStart(3,"0");
  const badge = locked => el("span",locked ? "Đã khóa" : "Đang hoạt động","admin-status"+(locked?" off":""));
  const control = (label,callback) => {
    const element=el("button",label,"button");element.type="button";element.onclick=handle(callback);
    return element;
  };
  async function deleteCustomer(user) {
    if(!confirm("Bạn có chắc chắn muốn xóa tài khoản "+customerCode(user.id)+" · "+user.email+"?")) return;
    await accountRequest("admin/accounts/"+user.id,"DELETE");
    if (!detail.hidden) {
      sessionStorage.setItem("customerNotice","Đã xóa tài khoản khách hàng.");
      location.assign("accounts.html");return;
    }
    await list(currentPage);adminNotice("Đã xóa tài khoản khách hàng.");
  }
  function showList() {
    form.hidden=false;rowsHost.hidden=false;pager.hidden=false;detail.hidden=true;
    $("#admin-title").textContent="Quản lý tài khoản KH";
    $("#admin-subtitle").textContent="Danh sách, tìm kiếm và quản lý trạng thái tài khoản";
  }
  async function changeStatus(user) {
    const verb=user.locked?"Mở khóa":"Khóa";
    if (!confirm(verb+" tài khoản " + user.email + "?")) return;
    await accountRequest("admin/accounts/"+user.id,"PATCH",{locked:!user.locked});
    if (detail.hidden) await list(currentPage);
    else await showDetail(user.id);
    adminNotice("Đã cập nhật trạng thái tài khoản.");
  }
  async function showDetail(id) {
    const user = await accountRequest("admin/accounts/" + id);
    message("");
    form.hidden=true;rowsHost.hidden=true;pager.hidden=true;
    detail.hidden = false;
    $("#admin-title").textContent="Quản lý tài khoản KH";
    $("#admin-subtitle").textContent="Danh sách, tìm kiếm và quản lý trạng thái tài khoản";
    const grid=el("div",undefined,"admin-account-detail");
    const profile=el("section",undefined,"admin-card"),actions=el("section",undefined,"admin-card admin-detail-actions");
    const head=el("div",undefined,"admin-detail-head");
    const name=el("div");name.append(el("h2",user.name),el("small",user.email+" · "+customerCode(user.id)),badge(user.locked));
    head.append(name);profile.append(head);
    const fields=el("div",undefined,"admin-detail-fields");
    for (const [label,value] of [
      ["Mã khách hàng",customerCode(user.id)],["Họ tên",user.name],["Email",user.email],["Điện thoại",user.phone||"Chưa cập nhật"],
      ["Ngày đăng ký",date(user.created_at)],
      ["Giới tính",({female:"Nữ",male:"Nam",other:"Khác"})[user.gender]||"Chưa cập nhật"],
      ["Tuổi",user.age||"Chưa cập nhật"],["Địa chỉ",user.address||"Chưa cập nhật"]]) {
      const field=el("p");field.append(el("span",label),el("strong",String(value)));fields.append(field);
    }
    profile.append(fields);
    actions.append(el("h2","Quản lý tài khoản"),
      el("p",user.locked?"Tài khoản đang bị khóa và không thể đăng nhập.":"Khóa tài khoản sẽ thu hồi các phiên đăng nhập đang mở."),
      badge(user.locked),control(user.locked?"Mở khóa tài khoản":"Khóa tài khoản",()=>changeStatus(user)),
      control("Xóa",()=>deleteCustomer(user)),el("h2","Lịch sử trạng thái"));
    for(const entry of user.history||[]) actions.append(el("p",date(entry.created_at)+" · "+(entry.locked?"Đã khóa":"Đã mở khóa")));
    if(!user.history?.length) actions.append(el("p","Chưa có thay đổi trạng thái."));
    grid.append(profile,actions);detail.replaceChildren(grid);
  }
  async function list(page = 1) {
    currentPage=page;
    const query = new URLSearchParams({page, search: form.elements.search.value.trim()});
    const result = await accountRequest("admin/accounts?" + query);
    $("#accounts").hidden = false;
    message(result.total ? result.total + " tài khoản" : "Không tìm thấy tài khoản phù hợp.");
    const table=el("table",undefined,"admin-table"),head=el("thead"),header=el("tr"),body=el("tbody");
    for(const label of ["Mã KH","Khách hàng","Email","Điện thoại","Ngày đăng ký","Trạng thái","Thao tác"]) header.append(el("th",label));
    head.append(header);table.append(head);
    for(const user of result.accounts) {
      const row=el("tr"),person=el("td"),cell=el("div",undefined,"admin-customer-cell");
      const identity=el("strong",user.name);
      cell.append(identity);person.append(cell);
      const status=el("td");status.append(badge(user.locked));
      const actions=el("td",undefined,"admin-product-actions");
      const link=el("a","Xem chi tiết","button"),url=new URL(location.href);
      url.searchParams.set("account",user.id);link.href=url;
      const buttons=el("div",undefined,"customer-row-actions");
      const remove=control("Xóa",()=>deleteCustomer(user));
      remove.classList.add("customer-delete-button");
      buttons.append(link,remove,control(user.locked?"Mở khóa":"Khóa",()=>changeStatus(user)));actions.append(buttons);
      const email=el("td",user.email);email.title=user.email;
      row.append(el("td",customerCode(user.id)),person,email,el("td",user.phone||"—"),el("td",date(user.created_at)),status,actions);
      body.append(row);
    }
    table.append(body);rowsHost.replaceChildren(table);
    pager.replaceChildren();
    for (const [label, next] of [["Trước",page-1], ["Sau",page+1]]) {
      if (next < 1 || (next-1)*30 >= result.total) continue;
      pager.append(control(label,()=>list(next)));
    }
  }
  form.onsubmit = handle(() => { showList(); return list(1); });
  window.addEventListener("pageshow",event=>{
    if (event.persisted) {
      const id=new URLSearchParams(location.search).get("account");
      (id && /^\d+$/.test(id) ? showDetail(Number(id)) : list(currentPage)).catch(error=>adminNotice(error.message,true));
    }
  });
  accountRequest("account").then(user => {
    if (user.role !== "admin") throw new Error("Chức năng dành cho quản trị viên.");
    const notice=sessionStorage.getItem("customerNotice");
    if(notice) {sessionStorage.removeItem("customerNotice");adminNotice(notice);}
    return list().then(()=>{
      const id=new URLSearchParams(location.search).get("account");
      if (id && /^\d+$/.test(id)) return showDetail(Number(id));
    });
  }).catch(error => {
    if (error.status === 401 || error.message === "Chức năng dành cho quản trị viên.") location.replace("index.html");
    else message(error.message);
  });
}
