const base = new URL("/api/", location.origin);

async function jsonResponse(response) {
  const type = response.headers.get("content-type") || "";
  if (!type.includes("application/json")) {
    throw new Error("API không trả về dữ liệu JSON. Vui lòng kiểm tra địa chỉ triển khai FastAPI.");
  }
  const result = await response.json();
  if (!response.ok) {
    const error = new Error(typeof result.detail === "string" ? result.detail :
      response.status >= 500 ? "Dịch vụ dữ liệu tạm thời chưa sẵn sàng." : "Yêu cầu API chưa hợp lệ.");
    error.status = response.status;
    throw error;
  }
  return result;
}

async function read(path, params = {}) {
  const url = new URL(path, base);
  url.search = new URLSearchParams(params);
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 12000);
  try {
    const response = await fetch(url, {signal: controller.signal});
    return await jsonResponse(response);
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
  const controller = new AbortController();
  const timeout = setTimeout(()=>controller.abort(),path === "orders" && method === "POST" ? 45000 : 15000);
  try {
    response = await fetch(new URL(path, base), {
      method, credentials: "include", cache: "no-store",
      headers: method === "GET" ? {} : {"Content-Type": "application/json", "X-Store-Request": "1"},
      body: body === undefined ? undefined : JSON.stringify(body),
      signal: controller.signal
    });
  } catch (error) {
    if (path === "orders" && method === "POST") {
      throw new Error("Máy chủ phản hồi chậm. Vui lòng kiểm tra đơn hàng hoặc thử xác nhận lại.");
    }
    throw new Error("Chưa kết nối được máy chủ. Vui lòng thử lại.");
  } finally {
    clearTimeout(timeout);
  }
  return await jsonResponse(response);
}
