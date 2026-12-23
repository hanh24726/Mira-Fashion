# Đưa Mira Fashion lên GitHub và Vercel

## 1. Đưa mã nguồn lên GitHub

Tạo repository trống trên GitHub. Trong PowerShell tại thư mục dự án chạy

```powershell
cd E:\Clothes_Store
git --version
git init -b main
git status --short
git add .
git diff --cached --stat
git status --short
```

Kiểm tra danh sách trước khi commit. Không đưa `backend/.env`, mật khẩu, khóa VNPAY, bản sao lưu hay dữ liệu khách hàng lên Git. `.gitignore` đã loại các thư mục dữ liệu crawler, backups và file môi trường. Nếu từng commit bí mật, cần thu hồi/đổi khóa và xử lý lịch sử Git.

```powershell
git commit -m "Prepare Mira Fashion for deployment"
git remote add origin https://github.com/USERNAME/REPOSITORY.git
git push -u origin main
```

Thay USERNAME và REPOSITORY bằng thông tin GitHub. Nếu đã có Git, bỏ qua `git init`; kiểm tra `git remote -v` trước khi thêm remote. Nếu Git yêu cầu danh tính, đặt `git config user.name "Tên của bạn"` và `git config user.email "email của bạn"`.

## 2. Chuẩn bị MySQL trên mạng

Vercel cần MySQL có thể truy cập từ máy chủ Vercel. `127.0.0.1` trên Vercel không trỏ về máy của bạn. Chọn dịch vụ MySQL được quản lý, tạo database và tài khoản riêng có quyền cần thiết. Kiểm tra giới hạn kết nối, TLS và chính sách truy cập mạng của nhà cung cấp.

Với dữ liệu hiện có, sao lưu bằng công cụ MySQL rồi nhập vào database đích riêng tư. Kiểm tra bảng và migrations đã áp dụng. Chạy `007_vnpay.sql` một lần nếu chưa áp dụng. Không nhập lại migration đã chạy. Nếu tạo database hoàn toàn mới, dùng `database/schema.sql` cho catalog và chạy lần lượt các migration 001–007. Kiểm tra tên database trong schema.sql trước khi nhập, vì file dùng `clothes_store`. Cần nhập dữ liệu sản phẩm và tạo tài khoản quản trị.

Có thể tạo quản trị viên đầu tiên từ máy tin cậy đã cấu hình kết nối database đích bằng `python -m backend.scripts.create_first_admin`. Script chỉ tạo khi chưa có admin.

## 3. Triển khai trên Vercel

1. Vào Vercel, chọn **Add New → Project**, kết nối GitHub và chọn repository.
2. Đặt **Root Directory** là thư mục gốc chứa `main.py`, chọn preset **FastAPI**. Dự án đã có `requirements.txt` và entrypoint. Không đặt root thành frontend.
3. Trong **Settings → Environment Variables**, thêm các biến cho môi trường Production
   - `MYSQL_HOST`, `MYSQL_PORT`, `MYSQL_USER`, `MYSQL_PASSWORD`, `MYSQL_DATABASE` theo dịch vụ MySQL.
   - `MYSQL_SSL_CA_PEM` nếu nhà cung cấp yêu cầu CA. Dán chứng chỉ CA theo hướng dẫn nhà cung cấp.
   - Các biến VNPAY ở mục 4.
4. Chọn **Deploy**. Sau khi có tên miền, mở `https://TEN-MIEN/` cho khách và `https://TEN-MIEN/admin/` cho quản trị. Hai khu vực dùng cùng backend và cookie cùng tên miền. Quyền admin được kiểm tra tại API.
5. Thử đăng ký, đăng nhập, giỏ hàng, đặt COD và đăng nhập admin. Xem **Function Logs** nếu API báo lỗi kết nối. Sau khi sửa biến môi trường, redeploy.

Kiểm tra cả hai trang qua `https://TEN-MIEN/api/health`. Kết quả `200` với `status: ok` cho biết kết nối và các bảng chính đã sẵn sàng. Nếu trả `503`, kiểm tra biến MySQL, kết nối mạng và migrations. Vercel cần địa chỉ MySQL truy cập được từ Internet. Dùng cùng tên miền cho khách và admin để chia sẻ API và cookie đăng nhập.

Để cập nhật mã nguồn sau này dùng `git add .`, `git commit -m "Mô tả thay đổi"`, `git push`. Vercel có thể tự triển khai nhánh đã kết nối. Nên dùng database riêng cho Preview.

## 4. VNPAY Sandbox

1. Đăng ký môi trường thử nghiệm tại [VNPAY Sandbox](https://sandbox.vnpayment.vn/devreg/) và làm theo email xác nhận. Nếu cổng đăng ký thay đổi, xem [trang tài liệu VNPAY](https://developer.vnpay.vn/).
2. Lấy **TMN Code** và **Hash Secret** do VNPAY cấp. Thêm vào Vercel Environment Variables

```text
VNPAY_TMN_CODE=<TMN Code sandbox>
VNPAY_HASH_SECRET=<Hash Secret sandbox>
VNPAY_PAY_URL=https://sandbox.vnpayment.vn/paymentv2/vpcpay.html
VNPAY_RETURN_URL=https://TEN-MIEN/api/vnpay/return
```

3. Cấu hình URL IPN `https://TEN-MIEN/api/vnpay/ipn` trong cổng merchant theo hướng dẫn VNPAY. IPN phải truy cập được từ Internet. Chọn đúng domain production hoặc domain thử nghiệm cố định đã đăng ký. Redeploy sau khi đổi biến.
4. Đăng nhập khách, đặt đơn chọn VNPAY, thử bằng thông tin thẻ và OTP thử nghiệm trong tài liệu/email VNPAY. Kiểm tra chi tiết đơn và trạng thái thanh toán sau IPN. Thử cả giao dịch hủy. Xem log Vercel và lịch sử giao dịch trên cổng merchant nếu chưa cập nhật.

Chạy local có thể đặt các biến trong `backend/.env` và dùng RETURN_URL `http://127.0.0.1:8000/api/vnpay/return`. Để nhận IPN khi chạy local cần một URL HTTPS công khai chuyển tiếp về máy, hoặc dùng bản Vercel. Không gửi Hash Secret vào Git hoặc JavaScript.

Sandbox không thu tiền thật. Muốn nhận tiền thật cần đăng ký merchant production, hoàn tất yêu cầu của VNPAY và thay URL, khóa bằng thông tin production được cấp. Trước khi vận hành cần kiểm tra đối soát, hoàn tiền và xử lý đơn thanh toán bỏ dở.
