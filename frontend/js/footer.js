import { root } from "./catalog-ui.js";

const details = {
  about:["Giới thiệu thương hiệu","Mira Fashion mang đến thời trang nữ trẻ trung cho mọi khoảnh khắc."],
  returns:["Hỗ trợ đổi trả","Vui lòng liên hệ 0123456789 và cung cấp mã đơn hàng để được hướng dẫn."],
  sizes:["Hướng dẫn mua hàng & chọn size","Chọn màu, kích cỡ và số lượng trên trang sản phẩm, sau đó kiểm tra giỏ hàng và thông tin giao hàng trước khi đặt."],
  privacy:["Chính sách bảo mật","Thông tin cá nhân được dùng để xử lý đơn hàng và hỗ trợ khách hàng. Liên hệ cửa hàng nếu bạn cần cập nhật thông tin."],
  terms:["Điều khoản dịch vụ","Vui lòng kiểm tra sản phẩm, thông tin giao hàng và tổng tiền trước khi xác nhận đơn."],
  faq:["Câu hỏi thường gặp","Bạn có thể theo dõi đơn hàng trong mục Đơn hàng của tôi hoặc gọi 0123456789 để được hỗ trợ."]
};
const topic=(key,label=details[key][0])=>`<button type="button" data-topic="${key}">${label}</button>`;
const svg=(body)=>`<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">${body}</svg>`;
const icons={
  facebook:svg('<circle cx="12" cy="12" r="10"/><path d="M14 6h-2a2 2 0 0 0-2 2v10m-2-6h6"/>'),
  x:svg('<path d="M4 3h4l12 18h-4zM20 3 4 21"/>'),
  phone:svg('<path d="M4 3h4l2 5-3 2q2 5 7 7l2-3 5 2v4q-1 2-5 1C9 19 5 15 3 8q-1-4 1-5Z"/>'),
  mail:svg('<rect x="2" y="4" width="20" height="16" rx="3"/><path d="m3 6 9 7 9-7"/>'),
  link:svg('<path d="m10 14 4-4m-6 1-3 3a4 4 0 0 0 6 6l3-3m-4-10 3-3a4 4 0 0 1 6 6l-3 3"/>'),
  truck:svg('<path d="M2 17V5h13v12H8m7-9h4l3 5v4h-2m-18 0h2"/><circle cx="6" cy="17" r="2"/><circle cx="18" cy="17" r="2"/>'),
  cash:svg('<rect x="2" y="5" width="20" height="14" rx="2"/><circle cx="12" cy="12" r="3"/><path d="M5 12h1m12 0h1"/>'),
  shield:svg('<path d="m12 2 9 4v5q-1 7-9 11-8-4-9-11V6zM8 12l3 3 5-6"/>')
};

export function renderFooter(footer) {
  const home=new URL("index.html",root);
  const pages=new URL("pages/",root);
  const share=encodeURIComponent(home.href);
  footer.classList.add("mira");
  footer.innerHTML=`<div class="mf-wrap">
    <div class="mf-top"><div><h2>Đăng ký nhận bản tin</h2><p>Nhận tin về bộ sưu tập mới và ưu đãi từ Mira.</p></div>
      <form class="mf-news"><input type="email" required maxlength="254" aria-label="Địa chỉ email nhận bản tin" placeholder="Nhập địa chỉ email của bạn..."><button type="submit">Đăng ký</button></form>
      <div class="mf-social"><h2>Kết nối với Mira</h2><div>
        <a href="https://www.facebook.com/sharer/sharer.php?u=${share}" target="_blank" rel="noopener noreferrer" aria-label="Chia sẻ Facebook">${icons.facebook}</a>
        <a href="https://twitter.com/intent/tweet?url=${share}" target="_blank" rel="noopener noreferrer" aria-label="Chia sẻ X">${icons.x}</a>
        <a href="tel:0123456789" aria-label="Gọi điện">${icons.phone}</a><a href="mailto:cskh@mirafashion.vn" aria-label="Gửi email">${icons.mail}</a>
        <button type="button" class="mf-copy-link" aria-label="Sao chép liên kết">${icons.link}</button>
      </div></div></div>
    <p class="mf-status" role="status"></p>
    <div class="mf-grid">
      <div><a class="mf-brand" href="${home}"><img src="${new URL("assets/images/mira-logo.png?v=original-logo",root)}" alt="">MIRA FASHION</a><p>Thời trang của riêng bạn · Phong cách trẻ trung cho mọi khoảnh khắc.</p>
        <address>Hotline: <a href="tel:0123456789">0123 456 789</a><br>Email: <a href="mailto:cskh@mirafashion.vn">cskh@mirafashion.vn</a><br>Địa chỉ: 123 Đường Thời Trang, Hai Bà Trưng, Hà Nội</address></div>
      <nav aria-label="Về Mira Fashion"><h2>Về Mira Fashion</h2><ul><li>${topic("about")}</li><li><a href="${pages}products.html">Tất cả sản phẩm</a></li><li><a href="${pages}dam_nu.html">Bộ sưu tập đầm nữ</a></li><li><a href="${pages}register.html">Đăng ký thành viên</a></li><li><a href="mailto:cskh@mirafashion.vn">Liên hệ hợp tác</a></li></ul></nav>
      <nav aria-label="Hỗ trợ khách hàng"><h2>Hỗ trợ khách hàng</h2><ul><li>${topic("returns")}</li><li>${topic("sizes")}</li><li>${topic("privacy")}</li><li><a href="${pages}orders.html">Tra cứu trạng thái đơn hàng</a></li><li>${topic("faq")}</li></ul></nav>
      <div><h2>Phương thức thanh toán</h2><div class="mf-pay"><span>${icons.truck} COD</span><span>${icons.cash} Tiền mặt</span></div><p>Thanh toán khi nhận hàng<br>Hỗ trợ: <a href="tel:0123456789">0123 456 789</a></p></div>
    </div><div class="mf-bottom"><span>© ${new Date().getFullYear()} Mira Fashion. Bản quyền thuộc Nhóm 8.</span><div>${icons.shield}${topic("terms")}<span>│</span>${topic("privacy")}</div></div>
  </div><dialog aria-labelledby="mf-title"><h2 id="mf-title"></h2><p></p><form method="dialog"><button>Đóng</button></form></dialog>`;
  const status=footer.querySelector(".mf-status");
  const dialog=footer.querySelector("dialog");
  footer.querySelectorAll("[data-topic]").forEach(button=>button.onclick=()=>{
    const [heading,body]=details[button.dataset.topic];dialog.querySelector("h2").textContent=heading;
    dialog.querySelector("p").textContent=body;dialog.showModal();
  });
  footer.querySelector(".mf-copy-link").onclick=async()=>{
    try {await navigator.clipboard.writeText(home.href);status.textContent="Đã sao chép liên kết Mira Fashion.";}
    catch {status.textContent="Liên kết cửa hàng: "+home.href;}
  };
  footer.querySelector(".mf-news").onsubmit=event=>{
    event.preventDefault();
    const email=event.currentTarget.querySelector("input").value.trim();
    status.textContent="Hãy xác nhận yêu cầu đăng ký trong ứng dụng email của bạn.";
    location.href="mailto:cskh@mirafashion.vn?subject="+encodeURIComponent("Đăng ký nhận bản tin Mira Fashion")+"&body="+encodeURIComponent("Tôi muốn nhận bản tin qua "+email);
  };
}
