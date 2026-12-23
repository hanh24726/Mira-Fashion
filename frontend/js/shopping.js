import {vnDate,vnDateTime} from "./vn-time.js";
import {accountRequest as api} from "./services/api.js?v=api-health";
import {cards,el,link,picture,price,root} from "./catalog-ui.js";
import {action,button,errorAt,orderInfo,output,pager,states} from "./forms.js?v=vn-time";
import {cartAdded} from "./cart-indicator.js?v=api-health";

export async function purchase(p, info, panel) {
  const area = el("section",undefined,"purchase");
  panel.append(area);
  area.append(el("h2", "Đặt mua"));
  area.append(el("p", p.name, "purchase-name"));
  area.append(el("p", price(p.price), "purchase-price"));
  const status = el("p","Đang kiểm tra tồn kho…");
  status.setAttribute("role","status");
  const quantity = el("input");
  quantity.type = "number";
  quantity.min = "1";
  quantity.max = "9999";
  quantity.value = "1";
  quantity.setAttribute("aria-label", "Số lượng");
  const quantityLabel = el("label", "Số lượng", "quantity-control");
  quantityLabel.append(quantity);
  const subtotal = el("p", undefined, "purchase-subtotal");
  area.append(quantityLabel, subtotal, status);
  let availability;
  let adding=false;
  const addToCart = async goToCart => {
    if (adding) return;
    adding=true;
    buy.disabled=buyNow.disabled=true;
    try {
      await addSelectedToCart(goToCart);
    } finally {
      adding=false;
      buy.disabled=buyNow.disabled=false;
    }
  };
  const addSelectedToCart = async goToCart => {
    try {
      await api("account");
    } catch (error) {
      if (error.status === 401) {
        location.assign(new URL("pages/account.html", root));
        return;
      }
      throw error;
    }
    const v = selected();
    if (!availability?.active || !v) {
      output(status, "Sản phẩm hiện chưa thể đặt mua.");
      return;
    }
    const count = Number(quantity.value);
    if (!Number.isInteger(count) || count < 1 || count > v.stock) {
      output(status, "Số lượng sản phẩm không đủ trong kho.");
      return;
    }
    const result = await api("cart/items","POST",{variant_id:v.variant_id,quantity:count});
    resetKey();
    if (goToCart) {
      location.assign(new URL("pages/cart.html", root));
      return;
    }
    cartAdded(result.cart_count);
    output(status,result.message);
    status.append(link("Xem giỏ hàng",new URL("pages/cart.html",root)));
  };
  const buy = button("Thêm vào giỏ", () => addToCart(false), status);
  const buyNow = button("Mua ngay", () => addToCart(true), status);
  buyNow.classList.add("primary");
  area.append(buyNow, buy);
  function selected() {
    const color = info.querySelector('input[name="Màu"]:checked')?.value;
    const size = info.querySelector('input[name="Size"]:checked')?.value;
    return availability?.variants.find(v=>v.color===color && v.size===size);
  }
  try {
    availability = await api("products/" + p.id + "/availability");
    function alignVariant(changed) {
      const variants=availability.variants || [];
      const color=info.querySelector('input[name="Màu"]:checked')?.value;
      const size=info.querySelector('input[name="Size"]:checked')?.value;
      if (variants.some(v=>v.color===color && v.size===size && Number(v.stock)>0)) return;
      const matching=variants.filter(v=>!changed ||
        (changed.name==="Màu" ? v.color===color : changed.name==="Size" ? v.size===size : true));
      const variant=matching.find(v=>Number(v.stock)>0) || matching[0];
      if (!variant) return;
      for (const input of info.querySelectorAll('input[type="radio"]')) {
        input.checked=input.value===(input.name==="Màu"?variant.color:variant.size);
      }
    }
    function refresh() {
      const v = selected();
      const count = Number(quantity.value);
      subtotal.textContent = "Tạm tính " + price(p.price * (Number.isInteger(count) && count > 0 ? count : 1));
      status.textContent = !availability.active ? "Sản phẩm đang ngừng bán." :
        !v ? "Chưa có tồn kho đã xác nhận cho lựa chọn này." : v.stock ? "Còn " + v.stock + " sản phẩm." : "Đã hết hàng.";
    }
    info.onchange = event=>{alignVariant(event.target);refresh();};
    quantity.oninput = refresh;
    alignVariant();
    refresh();
  } catch { status.textContent = "Chưa xác minh được tồn kho."; }
  const reviews = el("section",undefined,"reviews");
  document.querySelector("#detail").append(reviews);
  async function load(page=1) {
    const [rows,summary] = await Promise.all([api("products/" + p.id + "/reviews?page=" + page),api("products/" + p.id + "/reviews/summary")]);
    reviews.replaceChildren(el("h3","Đánh giá sản phẩm"));
    const score=el("div",undefined,"review-summary");
    const scoreMain=el("div",undefined,"review-score-main");
    scoreMain.append(el("strong",Number(summary.average).toFixed(1)+"/5"),el("span","★".repeat(Math.round(Number(summary.average)))+"☆".repeat(5-Math.round(Number(summary.average)))),el("small",summary.count+" đánh giá"));
    const histogram=el("div",undefined,"review-histogram");
    for (let n=5;n>=1;n--) {
      const line=el("div",undefined,"review-bar-line");
      const bar=el("span",undefined,"review-bar");
      const fill=el("i");
      fill.style.width=(summary.count?100*Number(summary.ratings[String(n)]||0)/Number(summary.count):0)+"%";
      bar.append(fill);
      line.append(el("span",n+" ★"),bar,el("small",summary.ratings[String(n)]||0));
      histogram.append(line);
    }
    score.append(scoreMain,histogram);
    reviews.append(score);
    for (const r of rows) {
      const card=el("article",undefined,"review-card");
      card.append(el("span",(r.reviewer||"K").slice(0,1).toUpperCase(),"review-avatar"),el("strong",r.reviewer||"Khách hàng"),el("span","★".repeat(r.rating)+"☆".repeat(5-r.rating),"review-stars"),el("small",vnDate(r.created_at)),el("p",r.comment || "Không có nhận xét."));
      reviews.append(card);
    }
    if (!rows.length) reviews.append(el("p","Chưa có đánh giá trên trang này."));
    pager(reviews,page,rows.length===30,load,reviews);
  }
  try { await load(); } catch { reviews.textContent = "Chưa tải được đánh giá."; }
}
const message = document.querySelector("#message");
const page = document.body.dataset.page;
function resetKey() { sessionStorage.removeItem("checkout-request"); }
const CART_UNSELECTED="cart-unselected-variants";
let checkoutVariantIds=[];
function unselectedVariants() {
  try { return new Set(JSON.parse(sessionStorage.getItem(CART_UNSELECTED)||"[]").map(Number)); }
  catch { return new Set(); }
}
function saveUnselected(values) {
  sessionStorage.setItem(CART_UNSELECTED,JSON.stringify([...values]));
  resetKey();
}
async function cartRecommendations() {
  const recommendations=document.querySelector("#cart-recommendations");
  if (recommendations.dataset.loaded) return;
  recommendations.dataset.loaded="1";
  try {
    const picks=await api("products?limit=6");
    if (picks.products?.length) {
      recommendations.replaceChildren(el("h2","Có thể bạn cũng thích"),cards(picks.products));
      recommendations.hidden=false;
    }
  } catch { /* Suggestions are optional; cart still works without them. */ }
}
async function cart() {
  const data = await api("cart");
  const unselected=unselectedVariants();
  const valid=new Set(data.items.map(row=>Number(row.variant_id)));
  for (const id of unselected) if (!valid.has(id)) unselected.delete(id);
  sessionStorage.setItem(CART_UNSELECTED,JSON.stringify([...unselected]));
  const chosen=data.items.filter(row=>!unselected.has(Number(row.variant_id)));
  const chosenSubtotal=chosen.reduce((sum,row)=>sum+Number(row.price)*Number(row.quantity),0);
  const setAll=checked=>{
    for (const row of data.items) {
      if (checked) unselected.delete(Number(row.variant_id));
      else unselected.add(Number(row.variant_id));
    }
    saveUnselected(unselected);cart().catch(error=>errorAt(message,error));
  };
  const allCheckbox=label=>{
    const holder=el("label",undefined,"cart-select-all");
    const check=el("input");
    check.type="checkbox";check.checked=chosen.length===data.items.length;
    check.indeterminate=chosen.length>0 && chosen.length<data.items.length;
    check.setAttribute("aria-label",label);
    check.onchange=()=>setAll(check.checked);
    holder.append(check,el("span",label));
    return holder;
  };
  const host = document.querySelector("#items");
  const totalHost = document.querySelector("#cart-total");
  const empty = data.items.length === 0;
  document.querySelector("#main > h1").hidden = empty;
  document.querySelector("#main .cart-bottom").hidden = empty;
  message.hidden = empty;
  host.replaceChildren();
  totalHost.replaceChildren();
  output(message,data.items.length + " sản phẩm trong giỏ hàng");
  document.querySelector("#checkout").hidden = empty || !chosen.length;
  if (empty) {
    const panel = el("section",undefined,"cart-empty");
    const illustration = el("img");
    illustration.src = new URL("assets/icons/empty-cart.svg",root);
    illustration.alt = "";
    panel.append(illustration,el("h2","Giỏ hàng của bạn còn trống"),
      link("MUA NGAY",new URL("pages/products.html",root),"button primary cart-empty-cta"));
    host.append(panel);
    await cartRecommendations();
    return;
  }
  if (data.items.length) {
    const heading = el("div",undefined,"cart-heading");
    heading.append(allCheckbox("Sản phẩm"),el("span","Đơn giá"),el("span","Số lượng"),el("span","Số tiền"),el("span","Thao tác"));
    host.append(heading);
  }
  for (const row of data.items) {
    const box = el("div",undefined,"cart-item");
    const select=el("input");
    select.type="checkbox";select.className="cart-item-select";
    select.checked=!unselected.has(Number(row.variant_id));
    select.setAttribute("aria-label","Chọn sản phẩm " + row.name);
    select.onchange=()=>{
      if (select.checked) unselected.delete(Number(row.variant_id));
      else unselected.add(Number(row.variant_id));
      saveUnselected(unselected);cart().catch(error=>errorAt(message,error));
    };
    const destination=new URL("pages/product-detail.html?id="+row.product_id,root);
    const product = link("",destination,"cart-product");
    product.append(picture(row));
    const info = el("div",undefined,"cart-product-info");
    const copy=el("div",undefined,"cart-product-copy");
    const meta=el("div",undefined,"cart-product-meta");
    const detailLink=link("Xem chi tiết ↗",destination,"cart-detail-link");
    detailLink.target="_blank";detailLink.rel="noopener";
    meta.append(el("span","Phân loại: " + row.color + " / " + row.size,"cart-variant"),detailLink);
    copy.append(link(row.name,destination,"cart-name"),meta);
    info.append(product,copy);
    const quantity = el("input");
    Object.assign(quantity,{type:"number",min:1,max:Math.min(9999,row.stock),required:true,value:row.quantity});
    quantity.setAttribute("aria-label","Số lượng " + row.name);
    const quantityBox = el("div",undefined,"cart-quantity");
    const decrement = el("button","−","cart-step");
    const increment = el("button","+","cart-step");
    for (const control of [decrement,increment]) control.type="button";
    decrement.setAttribute("aria-label","Giảm số lượng " + row.name);
    increment.setAttribute("aria-label","Tăng số lượng " + row.name);
    const amount = el("strong",price(row.price * row.quantity),"cart-line-total");
    const sync = () => {
      const value = Number(quantity.value);
      const valid = Number.isInteger(value) && value >= 1 && value <= Math.min(9999,row.stock);
      decrement.disabled = !valid;
      increment.disabled = !valid || value >= Math.min(9999,row.stock);
      amount.textContent = valid ? price(row.price * value) : "Số lượng không hợp lệ";
    };
    let saved=row.quantity;
    let busy=false;
    const save=async value=>{
      if (busy) return;
      if (value===0) {
        if (!confirm("Bạn chắc chắn muốn bỏ sản phẩm này")) {quantity.value=saved;sync();return;}
        busy=true;
        try {await api("cart/items/"+row.variant_id,"DELETE");resetKey();await cart();}
        catch(error) {output(message,error.message);busy=false;}
        return;
      }
      if (!Number.isInteger(value) || value<1 || value>Math.min(9999,row.stock)) {quantity.value=saved;sync();return;}
      busy=true;decrement.disabled=increment.disabled=true;
      try {await api("cart/items/"+row.variant_id,"PATCH",{quantity:value});saved=value;resetKey();await cart();}
      catch(error) {quantity.value=saved;sync();output(message,error.message);busy=false;}
    };
    decrement.onclick = () => save(saved-1);
    increment.onclick = () => save(saved+1);
    quantity.onchange = () => save(Number(quantity.value));
    quantityBox.append(decrement,quantity,increment);
    const actions = el("div",undefined,"cart-actions");
    actions.append(button("Xóa",async()=>{
      await api("cart/items/"+row.variant_id,"DELETE"); resetKey(); await cart();
    },message));
    box.append(select,info,el("span",price(row.price),"cart-unit-price"),quantityBox,amount,actions);
    host.append(box);
    sync();
  }
  const actions=document.querySelector("#cart-selection-actions");
  actions.replaceChildren(allCheckbox("Chọn tất cả ("+data.items.length+")"));
  const removeSelected=el("button","Xóa đã chọn","button cart-remove-selected");
  removeSelected.type="button";removeSelected.disabled=!chosen.length;
  removeSelected.onclick=async()=>{
    removeSelected.disabled=true;
    try {
      for (const row of chosen) await api("cart/items/"+row.variant_id,"DELETE");
      resetKey();await cart();
    } catch(error) {output(message,error.message);removeSelected.disabled=false;}
  };
  actions.append(removeSelected);
  const total = el("div",undefined,"cart-total");
  total.append(el("span","Tổng cộng ("+chosen.length+" sản phẩm)"),el("strong",price(chosenSubtotal)));
  totalHost.append(total);
  await cartVoucher(chosenSubtotal);
  await cartRecommendations();
}
async function cartVoucher(subtotal) {
  const host=document.querySelector("#cart-voucher");
  host.replaceChildren(el("h2","Mã giảm giá"));
  if (!subtotal) {host.append(el("p","Chọn sản phẩm để dùng mã giảm giá."));return;}
  try {
    const promos=await api("promotions");
    let current=sessionStorage.getItem("selected-promotion")||"";
    const eligible=p=>Number(p.minimum)<=subtotal && Number(p.usage_limit)>Number(p.used_count);
    if (current && !promos.some(p=>p.code===current && eligible(p))) {
      sessionStorage.removeItem("selected-promotion");
      current="";
    }
    const chosen=promos.find(p=>p.code===current);
    const totalHost=document.querySelector("#cart-total");
    totalHost.querySelector(".cart-after-discount")?.remove();
    if (chosen) {
      const discount=Math.min(subtotal,chosen.kind==="percent"?Math.floor(subtotal*Number(chosen.amount)/100):Number(chosen.amount));
      const payable=el("small","Sau áp mã: " + price(subtotal-discount) + " · Tiết kiệm " + price(discount),"cart-after-discount");
      totalHost.append(payable);
    }
    const open=button("Đổi mã giảm giá",async()=>{
      const dialog=el("dialog",undefined,"cart-voucher-dialog");
      const title=el("h2","Chọn mã giảm giá");
      const list=el("div",undefined,"cart-voucher-options");
      const empty=el("label",undefined,"cart-voucher-option");
      const noCode=el("input");
      noCode.type="radio";noCode.name="cart-promotion";noCode.value="";noCode.checked=!current;
      empty.append(el("span","Không dùng mã giảm giá"),noCode);
      list.append(empty);
      for (const promo of promos) {
        const option=el("label",undefined,"cart-voucher-option");
        const details=el("span",undefined,"cart-voucher-option-info");
        details.append(el("strong",promo.code),
          el("span",promo.kind==="percent"?"Giảm "+promo.amount+"%":"Giảm "+price(promo.amount)),
          el("small","Đơn từ "+price(promo.minimum)+" · Còn "+Math.max(0,Number(promo.usage_limit)-Number(promo.used_count))+" lượt"));
        const radio=el("input");
        radio.type="radio";radio.name="cart-promotion";radio.value=promo.code;
        radio.checked=current===promo.code;
        radio.disabled=!eligible(promo);
        if (radio.disabled) option.classList.add("unavailable");
        option.append(details,radio);list.append(option);
      }
      const status=el("p",undefined,"cart-voucher-status");
      status.setAttribute("role","status");
      const actions=el("div",undefined,"cart-voucher-dialog-actions");
      const back=el("button","TRỞ LẠI","button");
      back.type="button";back.onclick=()=>dialog.close();
      const confirm=el("button","ĐỒNG Ý","button primary");
      confirm.type="button";
      confirm.onclick=async()=>{
        confirm.disabled=true;
        try {
          const code=dialog.querySelector('input[name="cart-promotion"]:checked')?.value||"";
          const selected=promos.find(p=>p.code===code);
          if (selected && !selected.saved) await api("promotions/"+selected.id+"/claim","POST");
          if (code) sessionStorage.setItem("selected-promotion",code);
          else sessionStorage.removeItem("selected-promotion");
          resetKey();
          dialog.close();
          await cartVoucher(subtotal);
        } catch(error) {
          status.textContent=error.message;
          confirm.disabled=false;
        }
      };
      actions.append(back,confirm);
      dialog.append(title,list,status,actions);
      document.body.append(dialog);
      dialog.onclose=()=>dialog.remove();
      dialog.showModal();
    },message);
    host.append(open);
  } catch(error) {host.append(el("p","Chưa tải được mã giảm giá."));}
}
async function checkoutPage() {
  const data = await api("cart");
  const unselected=unselectedVariants();
  const selectedItems=data.items.filter(row=>!unselected.has(Number(row.variant_id)));
  checkoutVariantIds=selectedItems.map(row=>Number(row.variant_id));
  if (!selectedItems.length) {
    output(message,data.items.length?"Vui lòng chọn sản phẩm trong giỏ hàng.":"Giỏ hàng đang trống.");
    document.querySelector("#checkout-form").hidden = true;
    document.querySelector(".checkout-summary").hidden = true;
    return;
  }
  const host = document.querySelector("#checkout-items");
  for (const row of selectedItems) {
    const line = el("p",undefined,"checkout-line");
    line.append(el("span",row.name + " × " + row.quantity),el("strong",price(row.price * row.quantity)));
    host.append(line);
  }
  const subtotal=selectedItems.reduce((sum,row)=>sum+Number(row.price)*Number(row.quantity),0);
  document.querySelector("#checkout-total").textContent = price(subtotal);
  const profileTask = api("account").then(profile=>{
    const form = document.querySelector("#checkout-form");
    for (const key of ["name","phone","address"]) {
      if (!form.elements[key].value.trim()) form.elements[key].value = profile[key] || "";
    }
  }).catch(()=>{}); // The checkout request reports an expired session.
  void voucherWallet(subtotal);
  void profileTask;
}
async function voucherWallet(subtotal) {
  const host=document.querySelector("#voucher-wallet");
  const field=document.querySelector('#checkout-form [name="promotion"]');
  field.value=sessionStorage.getItem("selected-promotion")||"";
  async function clearSelection() {
    field.value="";
    sessionStorage.removeItem("selected-promotion");
    document.querySelector("#checkout-discount-row").hidden=true;
    document.querySelector("#checkout-payable-row").hidden=true;
    resetKey();
    await render();
    message.replaceChildren();
  }
  async function render() {
    const promos=await api("promotions");
    const selected=promos.find(p=>p.code===field.value && p.saved && subtotal>=Number(p.minimum) && Number(p.used_count)<Number(p.usage_limit));
    if (!selected && field.value) {
      field.value="";
      sessionStorage.removeItem("selected-promotion");
      document.querySelector("#checkout-discount-row").hidden=true;
      document.querySelector("#checkout-payable-row").hidden=true;
    }
    if (selected) {
      const discount=Math.min(subtotal,selected.kind==="percent"?Math.floor(subtotal*Number(selected.amount)/100):Number(selected.amount));
      document.querySelector("#checkout-discount").textContent="−"+price(discount);
      document.querySelector("#checkout-payable").textContent=price(subtotal-discount);
      document.querySelector("#checkout-discount-row").hidden=false;
      document.querySelector("#checkout-payable-row").hidden=false;
    }
    const heading=el("div",undefined,"voucher-heading");
    heading.append(el("h2","Kho mã giảm giá"));
    host.replaceChildren(heading);
    if (!promos.length) { host.append(el("p","Hiện chưa có mã giảm giá.")); return; }
    for (const promo of promos) {
      const remaining=Math.max(0,Number(promo.usage_limit)-Number(promo.used_count));
      const card=el("label",undefined,"voucher-card");
      if (field.value===promo.code) card.classList.add("selected");
      const offer=el("strong",promo.kind==="percent"?"GIẢM "+promo.amount+"%":"GIẢM "+price(promo.amount),"voucher-offer");
      const body=el("div",undefined,"voucher-info");
      body.append(el("strong",promo.code),el("span","Đơn từ "+price(promo.minimum)),
        el("small","Còn "+remaining+"/"+promo.usage_limit+" lượt · HSD "+vnDate(promo.ends_at)));
      const check=el("input");
      check.type="checkbox";
      check.checked=field.value===promo.code;
      check.disabled=subtotal<Number(promo.minimum) || remaining===0;
      check.setAttribute("aria-label","Áp dụng mã " + promo.code);
      check.onchange=async()=>{
        check.disabled=true;
        try {
          if (!check.checked) {
            await clearSelection();
            return;
          }
          if (!promo.saved) await api("promotions/"+promo.id+"/claim","POST");
          field.value=promo.code;
          sessionStorage.setItem("selected-promotion",promo.code);
          resetKey();
          await render();
          message.replaceChildren();
        } catch(error) {
          check.checked=!check.checked;
          check.disabled=false;
          output(message,error.message);
        }
      };
      card.append(offer,body,check);host.append(card);
    }
  }
  try { await render(); } catch(error) { host.replaceChildren(el("p","Chưa tải được kho mã giảm giá.")); }
}
async function orders(page=1,status="") {
  const query = new URLSearchParams({page});
  if (status) query.set("status",status);
  const rows = await api("orders?"+query);
  const host = document.querySelector("#orders");
  output(message,rows.length ? "" : "Chưa có đơn hàng phù hợp.");
  host.replaceChildren();
  const filters = document.querySelector("#order-filters");
  filters.replaceChildren();
  for (const [value,label] of [["","Tất cả"],["pending","Chờ xác nhận"],["approved","Đã xác nhận"],
    ["shipping","Đang giao"],["completed","Hoàn tất"],["cancelled","Đã hủy"]]) {
    const tab = button(label,()=>orders(1,value),message);
    tab.classList.toggle("active",value===status);
    filters.append(tab);
  }
  for (const row of rows) {
    const card = link("","?id="+row.id,"order-card");
    const head = el("div",undefined,"order-card-head");
    head.append(el("strong","Mira Fashion · Đơn #"+row.id),el("span",states[row.status],"order-status"));
    card.append(head);
    for (const item of row.items || []) {
      const line = el("div",undefined,"order-card-item");
      line.append(picture(item));
      const details = el("div");
      details.append(el("strong",item.name),el("small",item.color+" / "+item.size+" · Số lượng: "+item.quantity));
      line.append(details,el("span",price(item.unit_price * item.quantity)));
      card.append(line);
    }
    const total = el("div",undefined,"order-card-total");
    total.append(el("span","Tổng thanh toán"),el("strong",price(row.total)),el("span","Xem chi tiết →"));
    card.append(total);
    host.append(card);
  }
  pager(host,page,rows.length===30,next=>orders(next,status),message);
}
function customerOrderInfo(row) {
  const box = el("article",undefined,"customer-order");
  const main = el("div",undefined,"customer-order-main");
  const side = el("aside",undefined,"customer-order-side");
  const timeline = el("section",undefined,"order-timeline");
  timeline.append(el("h2","Lộ trình đơn hàng"));
  const stages = row.status === "cancelled" ? [["pending","Đã đặt hàng"],["cancelled","Đã hủy"]] :
    [["pending","Đã đặt hàng"],["approved","Đã xác nhận"],["shipping","Đang giao"],["completed","Đã giao"]];
  const progress = el("div",undefined,"order-progress");
  const reached = stages.findIndex(([key])=>key===row.status);
  for (const [index,[key,label]] of stages.entries()) {
    const step = el("div",undefined,"order-step"+(index<=reached?" done":""));
    step.append(el("span",index<=reached?"✓":"○","order-dot"),el("strong",label));
    const event = (row.history || []).find(h=>h.status===key);
    if (event) step.append(el("small",vnDateTime(event.created_at)));
    progress.append(step);
  }
  timeline.append(progress);
  main.append(timeline);
  const products = el("section",undefined,"order-products");
  products.append(el("h2","Sản phẩm trong đơn"));
  for (const item of row.items) {
    const line = el("div",undefined,"order-product-line");
    line.append(picture(item));
    const details = el("div");
    details.append(el("strong",item.name),el("small",item.color+" / "+item.size+" · Số lượng: "+item.quantity),
      el("small","Đơn giá: "+price(item.unit_price)));
    line.append(details,el("strong",price(item.unit_price*item.quantity)));
    products.append(line);
  }
  for (const [label,value] of [["Tiền hàng",row.subtotal],["Giảm giá",row.discount ? -row.discount : 0],["Tổng thanh toán",row.total]]) {
    const line = el("p",undefined,"order-money"+(label==="Tổng thanh toán"?" final":""));
    line.append(el("span",label),el("strong",price(value)));
    products.append(line);
  }
  main.append(products);
    side.append(el("h2","Thông tin giao hàng"),el("p",row.recipient),el("p",row.phone),el("p",row.address),
      el("h2","Thanh toán"),el("p",row.method==="vnpay"
        ? "VNPAY · "+(row.payment_status==="paid"?"Đã thanh toán":"Chưa thanh toán")
        : "Thanh toán khi nhận hàng (COD)"));
  if (row.customer_note) side.append(el("h2","Ghi chú"),el("p",row.customer_note));
  box.append(main,side);
  return box;
}
async function order(id) {
  const row = await api("orders/"+encodeURIComponent(id));
  document.querySelector("#main > h1").hidden = true;
  const host = document.querySelector("#order");
  const box = customerOrderInfo(row);
  host.replaceChildren(link("← Danh sách đơn hàng","orders.html","checkout-back"),
    el("h1","Chi tiết đơn hàng #"+row.id),box);
  message.replaceChildren();
    if (row.method==="vnpay" && row.status==="pending" && row.payment_status==="unpaid") {
      box.append(button("Thanh toán VNPAY",async()=>{
        const payment=await api("vnpay/orders/"+row.id,"POST",{});
        location.assign(payment.payment_url);
      },message));
    }
    if (["pending","approved"].includes(row.status) && !(row.method==="vnpay" && row.payment_status==="paid")) box.append(button("Hủy đơn",async()=>{
    if (!confirm("Bạn có chắc chắn muốn hủy đơn hàng #"+row.id+"?")) return;
    await api("orders/"+row.id+"/cancel","POST",{}); await order(row.id);
  },message));
  if (row.status === "completed") {
    const reviewArea=el("section",undefined,"order-review-list");
    reviewArea.append(el("h2","Đánh giá sản phẩm trong đơn hàng"));
    host.append(reviewArea);
    for (const item of row.items) {
      const form = el("form",undefined,"order-review");
      const product=el("div",undefined,"order-review-product");
      product.append(picture(item),el("strong",item.name));
      form.append(product);
      if (item.review_id) {form.append(el("p","Bạn đã đánh giá sản phẩm trong lần mua này."));reviewArea.append(form);continue;}
      const stars=el("div",undefined,"rating-picker");
      stars.setAttribute("role","radiogroup");
      stars.setAttribute("aria-label","Điểm đánh giá");
      for (let n=1;n<=5;n++) {
        const label=el("label");const radio=el("input");
        radio.type="radio";radio.name="rating";radio.value=String(n);radio.required=true;
        label.append(radio,el("span","★"));stars.append(label);
      }
      const comment=el("textarea");comment.maxLength=2000;comment.rows=4;comment.placeholder="Chia sẻ cảm nhận của bạn về sản phẩm…";
      const note=el("label","Nhận xét của bạn");note.append(comment);
      form.append(stars,note,el("button","Gửi đánh giá","button primary"));
      form.onsubmit=action(async()=>{
        const rating=form.querySelector('input[name="rating"]:checked');
        if (!rating) {output(message,"Vui lòng chọn số sao.");return;}
        const result=await api("products/"+item.product_id+"/reviews","POST",{order_item_id:item.id,rating:Number(rating.value),comment:comment.value});
        output(message,result.message); await order(row.id);
      },message);
      reviewArea.append(form);
    }
  }
}
if (page === "cart") {
  cart().catch(e=>errorAt(message,e));
}
if (page === "checkout") {
  const submitButton=document.querySelector('button[form="checkout-form"]');
  submitButton.disabled=true;
  checkoutPage().then(()=>{
    submitButton.disabled=!checkoutVariantIds.length;
  }).catch(e=>errorAt(message,e));
  let vnpayAvailable=false;
  api("vnpay/config").then(config=>{
    const note=document.querySelector("#vnpay-availability");
    vnpayAvailable=config.available;
    note.textContent=config.available?"":"VNPAY chưa được cấu hình.";
  }).catch(()=>{document.querySelector("#vnpay-availability").textContent="Chưa thể kết nối VNPAY.";});
  document.querySelector("#checkout-form").onsubmit=action(async event=>{
    if (!checkoutVariantIds.length) throw new Error("Giỏ hàng chưa sẵn sàng.");
    const submit=document.querySelector('button[form="checkout-form"]');
    submit.disabled=true;
    submit.textContent="Đang đặt hàng…";
    try {
    const data=Object.fromEntries(new FormData(event.target));
    if (data.method==="vnpay" && !vnpayAvailable) {
      throw new Error("VNPAY chưa được cấu hình. Vui lòng chọn COD hoặc liên hệ cửa hàng.");
    }
    if (!data.name.trim() || !data.phone.trim() || !data.address.trim()) {
      throw new Error("Vui lòng nhập đầy đủ thông tin nhận hàng.");
    }
    if (!event.target.reportValidity()) return;
    data.request_key=sessionStorage.getItem("checkout-request") ||
      (crypto.randomUUID ? crypto.randomUUID() : Array.from(crypto.getRandomValues(new Uint8Array(16)),b=>b.toString(16).padStart(2,"0")).join(""));
    data.variant_ids=checkoutVariantIds;
    sessionStorage.setItem("checkout-request",data.request_key);
    const result=await api("orders","POST",data);
    resetKey(); sessionStorage.removeItem("selected-promotion");sessionStorage.removeItem(CART_UNSELECTED);
    if (data.method==="vnpay") {
      try {
        const payment=await api("vnpay/orders/"+result.id,"POST",{});
        location.assign(payment.payment_url);
      } catch {
        location.assign("orders.html?id="+result.id);
      }
      return;
    }
    location.assign("orders.html?id="+result.id);
    } finally {
      submit.disabled=false;
      submit.textContent="Xác nhận đặt hàng";
    }
  },message);
}
if (page === "orders") {
  const id=new URLSearchParams(location.search).get("id");
  (id ? order(id) : orders()).catch(e=>errorAt(message,e));
}
