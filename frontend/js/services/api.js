const base = new URL("/api/", location.origin);

async function read(path, params = {}) {
  const url = new URL(path, base);
  url.search = new URLSearchParams(params);
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 12000);
  try {
    const response = await fetch(url, {signal: controller.signal});
    if (!response.ok) {
      if (response.status === 404) throw new Error("Không tìm thấy sản phẩm.");
      if (response.status === 422) throw new Error("Thông số tìm kiếm hoặc bộ lọc chưa hợp lệ.");
      throw new Error("Máy chủ chưa thể trả dữ liệu. Vui lòng thử lại.");
    }
    return await response.json();
  } catch (error) {
    if (error.name === "AbortError" || error instanceof TypeError) {
      throw new Error("Chưa kết nối được máy chủ catalog. Vui lòng thử lại.");
    }
    throw error;
  } finally {
    clearTimeout(timeout);
  }
}

export const categories = () => read("categories");
export const products = params => read("products", params);
export const product = id => read("products/" + encodeURIComponent(id));

export async function accountRequest(path, method = "GET", body) {
  let response;
  try {
    response = await fetch(new URL(path, base), {
      method, credentials: "include", cache: "no-store",
      headers: method === "GET" ? {} : {"Content-Type": "application/json", "X-Store-Request": "1"},
      body: body === undefined ? undefined : JSON.stringify(body),
      signal: AbortSignal.timeout(path === "orders" && method === "POST" ? 45000 : 15000)
    });
  } catch (error) {
    if (path === "orders" && method === "POST") {
      throw new Error("Máy chủ phản hồi chậm. Vui lòng kiểm tra đơn hàng hoặc thử xác nhận lại.");
    }
    throw new Error("Chưa kết nối được máy chủ. Vui lòng thử lại.");
  }
  const result = await response.json().catch(() => ({}));
  if (!response.ok) {
    const error = new Error(typeof result.detail === "string" ? result.detail : "Dịch vụ tài khoản chưa sẵn sàng.");
    error.status = response.status;
    throw error;
  }
  return result;
}
