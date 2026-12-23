import {vnDateTime} from "./vn-time.js";
import {el, link, root, price} from "./catalog-ui.js";
export const states = {pending:"Chờ duyệt",approved:"Đã duyệt",shipping:"Đang giao",completed:"Hoàn tất",cancelled:"Đã hủy"};
let noticeTimer;
export function adminNotice(message, failed=false) {
  let notice=document.querySelector("#admin-notice");
  if (!notice) {
    notice=el("div",undefined,"admin-toast");notice.id="admin-notice";
    document.body.append(notice);
  }
  notice.classList.toggle("is-error",failed);
  notice.setAttribute("role",failed?"alert":"status");
  notice.textContent=message;
  clearTimeout(noticeTimer);
  noticeTimer=setTimeout(()=>notice.remove(),3500);
}
export function output(host, message) {
  if (document.body.dataset.page==="management") {host.replaceChildren();adminNotice(message);return;}
  host.replaceChildren(el("p",message));
}
export function errorAt(host,error) {
  if (document.body.dataset.page==="management") {host.replaceChildren();adminNotice(error.message || "Thao tác thất bại.",true);return;}
  output(host,error.message);
  if (error.status === 401) host.append(link("Đăng nhập",new URL("pages/account.html",root)));
}
export function action(fn, host) {
  return async event => {
    event.preventDefault();
    const button = event.submitter || event.currentTarget;
    if (button.disabled) return;
    button.disabled = true;
    try { await fn(event); } catch (error) { errorAt(host,error); }
    finally { button.disabled = false; }
  };
}
export function button(label,fn,host) {
  const b = el("button",label,"button");
  b.type = "button";
  b.onclick = action(fn,host);
  return b;
}
export function orderInfo(order) {
  const box = el("article",undefined,"order-info");
  box.append(el("h2","Đơn #" + order.id),el("p",states[order.status]),
    el("p",order.recipient + " · " + order.phone + " · " + order.address));
  for (const i of order.items) box.append(el("p",i.name + " · " + i.color + " / " + i.size + " × " + i.quantity + " · " + price(i.unit_price)));
  box.append(el("p","Tạm tính " + price(order.subtotal) + " · Giảm " + price(order.discount)),
    el("strong","Tổng cộng " + price(order.total)),el("p","COD · " + (order.payment_status === "paid" ? "Đã thu tiền" : "Chưa thanh toán")));
  const log = el("ol");
  for (const h of order.history) log.append(el("li",vnDateTime(h.created_at) + " · " + states[h.status] + (h.reason ? " · " + h.reason : "")));
  box.append(el("h3","Lịch sử trạng thái"),log);
  return box;
}
export function pager(host,page,hasNext,load,message) {
  const nav = el("nav",undefined,"pagination");
  if (page>1) nav.append(button("← Trước",()=>load(page-1),message));
  if (hasNext) nav.append(button("Sau →",()=>load(page+1),message));
  host.append(nav);
}
