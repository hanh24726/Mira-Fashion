export const root = new URL("../", import.meta.url);
export const catalog = new URL("pages/products.html", root);
export const params = new URLSearchParams(location.search);
export const price = value => new Intl.NumberFormat("vi-VN", {style: "currency", currency: "VND"}).format(value);
export const el = (tag, text, className) => {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (className) node.className = className;
  return node;
};
export function link(text, href, cls) {
  const a = el("a", text, cls);
  a.href = href;
  return a;
}
export function catalogURL(changes = {}, preserve = document.body.dataset.page === "catalog") {
  const url = new URL(catalog);
  const query = preserve ? new URLSearchParams(params) : new URLSearchParams();
  query.delete("page");
  for (const [name, value] of Object.entries(changes)) {
    if (value === "" || value == null) query.delete(name);
    else query.set(name, value);
  }
  url.search = query;
  return url;
}
export function failure(node, error) {
  const box = el("div", undefined, "notice");
  const retry = el("button", "Thử lại", "button");
  retry.type = "button";
  retry.onclick = () => location.reload();
  box.append(el("p", error.message || "Không thể tải nội dung."), retry);
  node.replaceChildren(box);
}
export function flatten(nodes, parents = []) {
  return nodes.flatMap(node => {
    const path = [...parents, node];
    return [{node, path}, ...flatten(node.children, path)];
  });
}
export function categoryIcon(name) {
  const label = name.toLocaleLowerCase("vi");
  if (label.includes("đầm")) return "👗";
  if (label.includes("chân váy")) return "🩰";
  if (label.includes("quần")) return "👖";
  if (label.includes("vest") || label.includes("khoác")) return "🧥";
  if (label.includes("crop")) return "✨";
  if (label.includes("áo")) return "👚";
  return "✦";
}
export function categoryMenu(nodes, selectedId = null, depth = 0) {
  const list = el("ul");
  for (const node of nodes) {
    const item = el("li");
    const categoryLink = link("", catalogURL({category_id: node.id}));
    if (String(node.id) === String(selectedId)) categoryLink.setAttribute("aria-current", "page");
    if (depth === 0) {
      const icon = el("span", categoryIcon(node.name), "category-icon");
      icon.setAttribute("aria-hidden", "true");
      categoryLink.append(icon);
    }
    categoryLink.append(el("span", node.name));
    item.append(categoryLink);
    if (node.children.length) {
      const toggle = el("button", "›", "category-toggle");
      toggle.type = "button";
      toggle.setAttribute("aria-label", "Danh mục con của " + node.name);
      toggle.setAttribute("aria-expanded", "false");
      const nested = categoryMenu(node.children, selectedId, depth + 1);
      nested.hidden = !flatten(node.children).some(({node: child}) => String(child.id) === String(selectedId));
      toggle.setAttribute("aria-expanded", String(!nested.hidden));
      toggle.textContent = nested.hidden ? "›" : "⌄";
      toggle.onclick = () => {
        nested.hidden = !nested.hidden;
        toggle.setAttribute("aria-expanded", String(!nested.hidden));
        toggle.textContent = nested.hidden ? "›" : "⌄";
      };
      item.append(toggle, nested);
    }
    list.append(item);
  }
  return list;
}
export function breadcrumbs(path, current) {
  const nav = document.querySelector("#crumbs");
  nav.replaceChildren(link("Trang chủ", new URL("index.html", root)), link("Sản phẩm", catalog));
  for (const node of path) nav.append(link(node.name, catalogURL({category_id: node.id})));
  if (current) nav.append(el("span", current));
  nav.lastElementChild.setAttribute("aria-current", "page");
}
export function picture(p, eager = false) {
  const box = el("div", undefined, "picture");
  const fallback = el("span", "Chưa có ảnh", "placeholder");
  box.append(fallback);
  if (!/^https?:\/\//i.test(p.image_url || "")) return box;
  const img = el("img");
  img.alt = p.name;
  img.loading = eager ? "eager" : "lazy";
  img.onerror = () => { img.remove(); fallback.hidden = false; };
  img.onload = () => { fallback.hidden = true; };
  img.src = p.image_url;
  box.append(img);
  return box;
}
export function cards(rows) {
  const grid = el("div", undefined, "products");
  for (const p of rows) {
    const href = new URL("pages/product-detail.html", root);
    href.searchParams.set("id", p.id);
    const card = link("", href, "card");
    card.append(picture(p));
    if (p.brand) card.append(el("small", p.brand));
    card.append(el("h3", p.name), el("strong", price(p.price)));
    if (p.review_count) card.append(el("span", "★ " + Number(p.review_average).toFixed(1) + " (" + p.review_count + ")", "card-rating"));
    grid.append(card);
  }
  return grid;
}
export function pagination(page, total) {
  const nav = el("nav", undefined, "pagination");
  nav.setAttribute("aria-label", "Phân trang");
  if (page > 1) nav.append(link("← Trước", catalogURL({page: page - 1})));
  nav.append(el("span", "Trang " + page + " / " + total));
  if (page < total) nav.append(link("Sau →", catalogURL({page: page + 1})));
  return nav;
}
