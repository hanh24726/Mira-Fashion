# Bảng tài khoản

Migration 008 đổi tên bảng users thành accounts để giữ nguyên mã tài khoản, email đăng nhập, mật khẩu đã băm, vai trò, trạng thái khóa và ngày đăng ký. Các khóa ngoại InnoDB tiếp tục tham chiếu bảng đã đổi tên.

Trước khi triển khai phiên bản dùng accounts, sao lưu database, kiểm tra đã áp dụng migrations 001–007, rồi chạy 008_rename_accounts.sql một lần trên database đích. Thực hiện trong thời gian bảo trì vì phiên bản cũ sử dụng tên users. Sau đó triển khai backend mới.

Email là tên đăng nhập. Mật khẩu được lưu dưới dạng hash và không được trả về giao diện.

Backend hiện hỗ trợ cả bảng users và accounts trong thời gian chuyển đổi.
Sau khi đổi tên bảng, khởi động lại backend hoặc triển khai lại Vercel để nhận tên mới.
