# Mira Fashion

Xem [Hướng dẫn GitHub, Vercel và VNPAY Sandbox](docs/deploy-vercel.md).

Website bán thời trang nữ dùng HTML, CSS, JavaScript, FastAPI và MySQL. FastAPI phục vụ giao diện và API trên cùng cổng **8000**.

## Chạy trên máy hiện tại

1. Bật dịch vụ MySQL chứa database `clothes_store`. Dự án trên máy này đã có dữ liệu và đã áp dụng migration nghiệp vụ.
2. Mở PowerShell và chạy:

   ```powershell
   cd E:\Clothes_Store
   .\run.ps1
   ```

3. Khi terminal hiện `Uvicorn running on http://127.0.0.1:8000`, mở [trang chủ](http://127.0.0.1:8000/). Giữ terminal mở trong khi dùng website. Nhấn **Ctrl+C** để dừng.

| Trang | Địa chỉ |
|---|---|
| Trang chủ có banner | [Mở trang chủ](http://127.0.0.1:8000/index.html) |
| Đăng nhập và đăng ký | [Mở tài khoản](http://127.0.0.1:8000/pages/account.html) |
| Web quản trị | [Mở trang đăng nhập quản trị](http://127.0.0.1:8000/admin/) rồi đăng nhập bằng tài khoản quản trị |
| Tài liệu API | [Mở Swagger](http://127.0.0.1:8000/docs) |

Web khách hàng mở tại `/`, web quản trị mở tại `/admin/`. Hai khu vực dùng chung FastAPI và MySQL trên cổng 8000, nhưng có trang đăng nhập và luồng điều hướng riêng. Đăng nhập quản trị thành công chuyển đến `/admin/dashboard.html`; đăng xuất quay về trang đăng nhập quản trị.

Trang giỏ hàng chuyển sang [trang nhập thông tin đặt hàng](http://127.0.0.1:8000/pages/checkout.html) khi bấm **Mua hàng**. Hồ sơ khách hàng có giới tính, tuổi và địa chỉ, được lưu trong bảng `user_profiles` của migration `002_customer_profiles.sql` (đã áp dụng trên máy hiện tại).

Trong giỏ hàng, tích chọn sản phẩm trước khi bấm **Mua hàng**. Tổng tiền, mã giảm giá và đơn hàng chỉ tính các sản phẩm được chọn; sản phẩm bỏ chọn vẫn ở lại giỏ. Nút **Chọn tất cả** và **Xóa đã chọn** nằm ở thanh cuối giỏ hàng.

Khách hàng đăng nhập được chuyển thẳng đến trang sản phẩm. Menu quản trị chỉ dành cho desktop và cao hết màn hình. Trong mục **Khuyến mãi**, quản trị viên đặt giới hạn **số đơn hàng được sử dụng mã**. Khách hàng lưu mã một lần, có thể áp dụng lại trên nhiều đơn hàng khi mã còn hiệu lực và còn lượt sử dụng chung. Mỗi đơn thành công chiếm một lượt; hủy đơn trả lại lượt đó. Thao tác bỏ áp dụng chỉ đổi đơn hiện tại, không xóa mã đã lưu trong tài khoản. Migration `003_promotion_claims.sql` đã được áp dụng trên database `clothes_store` của máy này. Với database khác, chạy `database/migrations/003_promotion_claims.sql` sau migrations 001 và 002. Logo trên header lấy từ `frontend/assets/images/mira-logo.png`.

**Cập nhật đánh giá:** cần sao lưu database rồi áp dụng `database/migrations/004_order_item_reviews.sql` một lần trước khi chạy phiên bản backend này. Migration giữ các đánh giá cũ và thêm liên kết đến từng sản phẩm trong đơn hàng. Khách chỉ viết đánh giá trong chi tiết đơn **Hoàn tất**; mỗi sản phẩm thuộc một đơn chỉ được đánh giá một lần, nhưng đơn mua sau có lượt mới. Migration 004 hiện chưa được áp dụng trên database của máy này; cần áp dụng trước khi dùng chức năng đánh giá theo từng đơn hàng.

**Đánh giá do cửa hàng tạo:** `backend.scripts.seed_product_reviews` đã thêm một đánh giá 5 sao “áo đẹp” và một đánh giá 4 sao “Đồ phù hợp” cho mỗi sản phẩm trong `clothes_store`. Hai tài khoản Mira Fashion dùng để ghi dữ liệu này bị khóa đăng nhập; chúng không gắn với đơn hàng của khách. Chạy lại `python -m backend.scripts.seed_product_reviews --apply` sẽ không tạo trùng. Đánh giá khách hàng có sẵn được giữ nguyên.

Xem [ảnh chụp tất cả trang và mục con](docs/screenshots/README.md) để góp ý giao diện.

### Quên mật khẩu quản trị

Trên máy có quyền truy cập MySQL của dự án, chạy từ thư mục gốc:

```powershell
.\crawler\env\Scripts\python.exe -m backend.scripts.reset_admin_password
```

Nhập email quản trị và mật khẩu mới khi được hỏi. Mật khẩu được nhập ẩn; lệnh giữ nguyên tài khoản và dữ liệu liên quan, đồng thời đăng xuất các phiên cũ. Không cần xóa tài khoản hoặc chạy lại `create_first_admin`.

## Khi chỉnh sửa mã nguồn

Chạy `.\run.ps1 -Reload` để tự nạp lại khi sửa Python trong `backend/app/`. Khi sửa HTML, CSS hoặc JavaScript trong `frontend/`, tải lại trang bằng **Ctrl+F5**.

Nếu PowerShell chặn tệp `.ps1`, gọi Python trực tiếp từ thư mục gốc:

```powershell
.\crawler\env\Scripts\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

## Các lỗi thường gặp

- **Cổng 8000 đang được sử dụng** (`WinError 10048`). Nếu website đã chạy, `run.ps1` sẽ in địa chỉ. Mở [website](http://127.0.0.1:8000/) để sử dụng. Khi cần khởi động lại, nhấn **Ctrl+C** ở terminal đang chạy dự án rồi gọi `./run.ps1` lần nữa.
- **Thiếu môi trường Python**. Nếu chưa có `crawler\env\Scripts\python.exe`, chạy `py -3 -m venv crawler\env` từ thư mục gốc. Cài thư viện web bằng `.\crawler\env\Scripts\python.exe -m pip install -r backend\requirements.txt`, rồi chạy lại website.
- **Giao diện mở được nhưng danh sách sản phẩm báo lỗi**. Kiểm tra dịch vụ MySQL và mở [API sản phẩm](http://127.0.0.1:8000/api/products?limit=1). Backend đọc cấu hình kết nối từ `backend/.env`. Dùng `backend/.env.example` để đối chiếu tên biến. Khởi động website hằng ngày chỉ cần chạy máy chủ, không cần chạy crawler, import hoặc migration.
- **Chưa có quản trị viên**. Tạo tài khoản đầu tiên bằng `.\crawler\env\Scripts\python.exe -m backend.scripts.create_first_admin`.
