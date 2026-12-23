import { renderFooter } from "./footer.js?v=logo";
import {sortSizes} from "./size-order.js";
import {mountCartIndicator} from "./cart-indicator.js?v=api-health";
import {accountRequest, categories, products, product} from "./services/api.js?v=api-health";
import {root, catalog, params, price, el, link, catalogURL, categoryIcon, categoryMenu, flatten, breadcrumbs,
  failure, cards, pagination, picture} from "./catalog-ui.js";

const page = document.body.dataset.page;
const $ = selector => document.querySelector(selector);
const tree = ["home","account","cart","checkout","orders","register","management","admin-accounts"].includes(page) ? Promise.resolve([]) : categories();
const slug = text => text.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase()
  .replace(/đ/g, "d").replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");

function header() {
  const brand = element => {
    const mark=el("img");
    mark.src=new URL("assets/images/mira-logo-256.webp?v=1",root);
    mark.alt="";
    mark.className="brand-mark";
    element.append(mark,el("span","Mira Fashion"));
    return element;
  };
  const logo = brand(link("", new URL("index.html", root), "wordmark"));
  const nav = el("nav", undefined, "topnav");
  nav.setAttribute("aria-label", "Điều hướng chính");
  if (page === "management" || page === "admin-accounts") {
    const badge = el("span", "Khu vực quản trị", "admin-header-badge");
    const adminBrand=brand(el("span",undefined,"wordmark"));
    const account=el("span","Tài khoản quản trị","admin-header-account");
    const logout=el("button","Đăng xuất","button admin-logout");
    logout.type="button";
    logout.onclick=async()=>{
      logout.disabled=true;
      try {
        await accountRequest("auth/logout","POST");
        location.assign(new URL("admin/index.html",root));
      } catch(error) {
        logout.disabled=false;
        alert(error.message);
      }
    };
    $("#masthead").append(adminBrand, badge, account, logout);
    return;
  }
  if (page === "register") {
    $("#masthead").append(logo);
    return;
  }
  if (!["home", "account", "cart", "checkout", "orders"].includes(page)) {
    const menu = el(page === "catalog" ? "aside" : "details", undefined, "sidebar");
    if (page === "catalog") {
      menu.append(el("h2", "Danh mục", "sidebar-title"));
    } else {
      const desktop = matchMedia("(min-width: 761px)");
      menu.open = desktop.matches;
      desktop.addEventListener("change", () => { menu.open = desktop.matches; });
      menu.append(el("summary", "Danh mục"));
    }
    const panel = el("nav", "Đang tải danh mục…", "menu-panel");
    panel.setAttribute("aria-label", "Danh mục sản phẩm");
    menu.append(panel);
    const layout = el("div", undefined, "store-layout");
    const main = $("#main");
    main.before(layout);
    layout.append(menu, main);
    tree.then(nodes => panel.replaceChildren(nodes.length ? categoryMenu(nodes, params.get("category_id")) : el("p", "Chưa có danh mục.")))
      .catch(error => failure(panel, error));
  }
  for (const [label, path] of [
    ["Tài khoản", "account"], ["Giỏ hàng", "cart"]
  ]) {
    const item = link("", new URL("pages/" + path + ".html", root), "nav-icon " + path);
    item.title = label;
    item.setAttribute("aria-label", label);
    const img = el("img");
    img.src = new URL("assets/icons/" + path + ".svg", root);
    img.alt = "";
    item.append(img);
    if (path==="cart") mountCartIndicator(item);
    nav.append(item);
  }
  const form = el("form", undefined, "searchbar");
  form.setAttribute("role", "search");
  form.action = catalog;
  const input = el("input");
  input.name = "search";
  input.type = "search";
  input.maxLength = 200;
  input.placeholder = "Tìm sản phẩm";
  input.setAttribute("aria-label", "Tìm sản phẩm");
  input.value = params.get("search") || "";
  form.append(input, el("button", "Tìm"));
  const searchMessage = el("span", "", "search-message");
  searchMessage.setAttribute("role", "status");
  form.append(searchMessage);
  input.oninput = () => { searchMessage.textContent = ""; };
  form.onsubmit = event => {
    event.preventDefault();
    if (!input.value.trim()) {
      searchMessage.textContent = "Vui lòng nhập từ khóa tìm kiếm.";
      input.focus();
      return;
    }
    location.assign(catalogURL({search: input.value.trim()}));
  };
  $("#masthead").append(logo, form, nav);
}
async function home() {
  const departments = $("#departments");
  tree.then(async nodes => {
    if (!nodes.length) {
      departments.replaceChildren(el("p", "Chưa có danh mục."));
      return;
    }
    const categoryCards = await Promise.all(nodes.map(async node => {
      const card = link("", catalogURL({category_id: node.id}), "department-card");
      const image = el("div", undefined, "department-image");
      const fallback = el("span", categoryIcon(node.name), "department-fallback");
      fallback.setAttribute("aria-hidden", "true");
      image.append(fallback);
      card.append(image, el("span", node.name));
      try {
        const result = await products({category_id: node.id, limit: 12});
        const featured = result.products.find(item => /^https?:\/\//i.test(item.image_url || ""));
        if (featured) {
          const photo = el("img");
          photo.alt = "";
          photo.loading = "lazy";
          photo.onload = () => { fallback.hidden = true; };
          photo.onerror = () => photo.remove();
          photo.src = featured.image_url;
          image.append(photo);
        }
      } catch {
        // Keep the category accessible if a preview image cannot be loaded.
      }
      return card;
    }));
    departments.replaceChildren(...categoryCards);
  }).catch(error => failure(departments, error));
  const data = await products({limit: 8, sort: "newest"});
  $("#results").replaceChildren(data.products.length ? cards(data.products) : el("p", "Chưa có sản phẩm."));
}
async function legacy() {
  const nodes = await tree;
  const node = nodes.find(item => slug(item.name) === document.body.dataset.category);
  if (!node) throw new Error("Danh mục này hiện chưa có trong catalog.");
  location.replace(catalogURL({category_id: node.id}, true));
}
async function listing() {
  const form = $("#filters");
  const fields = form.elements;
  for (const key of ["search", "sort"]) {
    if (params.has(key)) fields[key].value = params.get(key);
  }
  const id = params.get("category_id");
  if (id) fields.category_id.add(new Option("Danh mục đã chọn", id, true, true));
  form.onsubmit = event => {
    event.preventDefault();
    const values = Object.fromEntries(new FormData(form));
    if (form.reportValidity()) {
      const url=catalogURL(values);
      url.searchParams.delete("min_price");url.searchParams.delete("max_price");
      location.assign(url);
    }
  };
  breadcrumbs([], null);
  tree.then(nodes => {
    const entries = flatten(nodes);
    const selected = entries.find(({node}) => String(node.id) === id);
    const rootCategory = selected?.path[0];
    fields.category_id.replaceChildren(new Option(rootCategory ? "Tất cả " + rootCategory.name : "Tất cả danh mục", rootCategory?.id || ""));
    const visibleCategories = rootCategory ? flatten(rootCategory.children) : entries;
    for (const {node, path} of visibleCategories) {
      fields.category_id.add(new Option("— ".repeat(path.length - 1) + node.name, node.id));
    }
    if (id && !selected) fields.category_id.add(new Option("Danh mục không tồn tại", id));
    fields.category_id.value = id || "";
    const title = selected?.node.name || (id ? "Danh mục không tồn tại" : "Sản phẩm nổi bật");
    $("#title").textContent = title;
    document.title = title + " · Mira Fashion";
    breadcrumbs(selected?.path || [], null);
    const children = selected?.node.children || [];
    $("#children").replaceChildren(...children.map(n => link(n.name, catalogURL({category_id:n.id}))));
  }).catch(error => failure($("#children"), error));
  const data = await products(params);
  const result = $("#results");
  if (data.total_pages && data.page > data.total_pages) {
    location.replace(catalogURL({page: data.total_pages}));
    return;
  }
  if (!data.products.length) {
    result.replaceChildren(el("p", "Không tìm thấy sản phẩm phù hợp.", "notice"), link("Xem tất cả sản phẩm", catalog));
    return;
  }
  result.replaceChildren(cards(data.products));
  if (data.total_pages > 1) result.append(pagination(data.page, data.total_pages));
}
function choices(title, values) {
  const field = el("fieldset");
  field.append(el("legend", title));
  for (const [index, value] of (values || []).entries()) {
    const label = el("label");
    const input = el("input");
    input.type = "radio";
    input.name = title;
    input.value = value;
    input.checked = index === 0;
    label.append(input, el("span", value));
    field.append(label);
  }
  return field;
}
async function detail() {
  const id = params.get("id");
  if (!/^[1-9]\d*$/.test(id || "")) throw new Error("Đường dẫn thiếu mã sản phẩm hợp lệ.");
  const p = await product(id);
  document.title = p.name + " · Mira Fashion";
  const info = el("div", undefined, "detail-info");
  if (p.brand) info.append(el("p", p.brand, "meta"));
  info.append(el("h1", p.name), el("p", price(p.price), "detail-price"));
  const group = link("Xem danh mục sản phẩm", catalogURL({category_id:p.category_id}));
  const categoryLine = el("p", undefined, "detail-category");
  categoryLine.append("Danh mục ", group);
  info.append(categoryLine);
  if (p.colors?.length) info.append(choices("Màu", p.colors));
  if (p.sizes?.length) info.append(choices("Size", sortSizes(p.sizes)));
  info.append(el("p", "Mã sản phẩm " + p.id, "meta"));
  breadcrumbs([], p.name);
  $("#detail").className = "detail";
  const photo = el("div", undefined, "detail-gallery");
  photo.append(picture(p, true));
  const purchasePanel = el("aside", undefined, "purchase-panel");
  $("#detail").replaceChildren(photo, info, purchasePanel);
  const {purchase} = await import("./shopping.js?v=api-health");
  purchase(p, info, purchasePanel).catch(error => purchasePanel.append(el("p", error.message)));
  let entries;
  try { entries = flatten(await tree); }
  catch { return; } // Keep product details usable while the header reports the category error.
  const selected = entries.find(({node}) => node.id === p.category_id);
  if (selected) group.textContent = selected.node.name;
  breadcrumbs(selected?.path || [], p.name);
}
if (document.querySelector("#masthead")) header();
const footer = document.querySelector('.site-footer');
if (footer && !['management','admin-accounts'].includes(page)) renderFooter(footer);
const views = {catalog: [listing, "#results"], legacy: [legacy, "#legacy"], detail: [detail, "#detail"]};
if (views[page]) {
  const [render, target] = views[page];
  render().catch(error => failure($(target), error));
}
