import {accountRequest} from "./services/api.js?v=checkout-speed";
import {root} from "./catalog-ui.js";

let badge;
let requestVersion=0;
let toastTimer;

function updateBadge(count, animate=false) {
  if (!badge) return;
  badge.textContent=count>99?"99+":String(count);
  badge.hidden=count===0;
  badge.parentElement?.setAttribute("aria-label","Giỏ hàng, "+count+" sản phẩm");
  if (animate && count>0) {
    badge.classList.remove("cart-count-pop");
    void badge.offsetWidth;
    badge.classList.add("cart-count-pop");
  }
}

export function mountCartIndicator(anchor) {
  if (!document.querySelector("#cart-feedback-style")) {
    const style=document.createElement("link");
    style.id="cart-feedback-style";
    style.rel="stylesheet";
    style.href=new URL("css/cart-feedback.css",root);
    document.head.append(style);
  }
  badge=document.createElement("span");
  badge.className="cart-count";
  badge.hidden=true;
  badge.setAttribute("aria-hidden","true");
  anchor.append(badge);
  refreshCartIndicator();
}

async function refreshCartIndicator(animate=false) {
  const version=++requestVersion;
  try {
    const cart=await accountRequest("cart");
    if (!badge || version!==requestVersion) return;
    const count=cart.items.reduce((sum,item)=>sum+Number(item.quantity),0);
    updateBadge(count,animate);
  } catch {
    // Guests have no cart until they sign in.
  }
}

export function cartAdded(count) {
  if (Number.isInteger(count)) {
    ++requestVersion;
    updateBadge(count,true);
  } else refreshCartIndicator(true);
  let toast=document.querySelector("#cart-added-toast");
  if (!toast) {
    toast=document.createElement("div");
    toast.id="cart-added-toast";
    toast.className="cart-added-toast";
    toast.setAttribute("role","status");
    document.body.append(toast);
  }
  toast.textContent="✓ Đã thêm sản phẩm vào giỏ hàng";
  toast.classList.remove("is-visible");
  void toast.offsetWidth;
  toast.classList.add("is-visible");
  clearTimeout(toastTimer);
  toastTimer=setTimeout(()=>toast.classList.remove("is-visible"),3000);
}
