# Thanh toán VNPAY

Luồng sử dụng VNPAY PAY 2.1.0. Khách chọn VNPAY khi đặt hàng, được chuyển đến cổng thanh toán và có thể xem trạng thái trong chi tiết đơn hàng. COD vẫn hoạt động như trước.

## Cấu hình

1. Sao lưu cơ sở dữ liệu và chạy một lần `database/migrations/007_vnpay.sql` trên database đang dùng. Migration bổ sung cột cho bảng payments.
2. Đăng ký merchant với VNPAY để nhận TMN Code và Hash Secret. Thêm các biến trong `backend/.env` theo `backend/.env.example`, giữ nguyên cấu hình MySQL hiện có. Khởi động lại backend.
3. Dùng URL sandbox trong ví dụ để thử. Khi triển khai thật, dùng URL và thông tin merchant production do VNPAY cấp, đặt RETURN_URL thành `https://<domain>/api/vnpay/return`.
4. Đăng ký IPN `https://<domain>/api/vnpay/ipn` với VNPAY. Địa chỉ phải truy cập được từ máy chủ VNPAY. Địa chỉ localhost chỉ dùng cho trình duyệt và không nhận IPN từ bên ngoài.

Chỉ IPN đã xác minh chữ ký và số tiền được phép cập nhật trạng thái thanh toán. Return URL chuyển khách về chi tiết đơn. Đơn VNPAY chưa thanh toán không thể được duyệt. Đơn đã thanh toán không thể hủy qua nút hủy vì cần xử lý hoàn tiền riêng với cửa hàng. Đơn chưa thanh toán giữ tồn kho cho đến khi hủy. Nếu thanh toán thất bại hoặc hết phiên, khách có thể hủy đơn và đặt lại. Nếu tiền về sau khi đơn đã hủy, cửa hàng cần đối soát và hoàn tiền thủ công.

Không đưa Hash Secret vào mã JavaScript hoặc commit lên Git. Kiểm tra một giao dịch sandbox và IPN trước khi bật production.
