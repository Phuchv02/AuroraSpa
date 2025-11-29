-- SQLite
select * from LichHen
select * from KhungGio
select * from auth_user

select * from NhanVien
select * from DanhMucDichVu

DM001

DELETE FROM LICHHEN
UPDATE NhanVien SET ScheduledScore = 0


-- Thêm khung giờ
INSERT INTO KhungGio (MaKhungGio, GioBatDau, GioKetThuc) VALUES
('KG001', '08:00:00', '10:00:00'),  -- Sáng
('KG002', '10:00:00', '12:00:00'),  -- Trưa
('KG003', '13:00:00', '15:00:00'),  -- Chiều
('KG004', '15:00:00', '17:00:00'),  -- Tối
('KG005', '18:00:00', '20:00:00');  -- Tối


-- Liên kết Nhân viên - Danh mục
UPDATE NhanVien SET DanhMucDichVu_id = 'DM001' WHERE MaNhanVien = 'NV001';
UPDATE NhanVien SET DanhMucDichVu_id = 'DM001' WHERE MaNhanVien = 'NV002';
UPDATE NhanVien SET DanhMucDichVu_id = 'DM002' WHERE MaNhanVien = 'NV003';
UPDATE NhanVien SET DanhMucDichVu_id = 'DM002' WHERE MaNhanVien = 'NV004';
UPDATE NhanVien SET DanhMucDichVu_id = 'DM003' WHERE MaNhanVien = 'NV005';
UPDATE NhanVien SET DanhMucDichVu_id = 'DM004' WHERE MaNhanVien = 'NV006';




Done:
- Add model KhungGio + update logic xử lý KhungGio
- Thêm liên kết Nhân viên - Danh mục
- Thêm liên kết Nhân Viên - Lịch Hẹn
- Thêm column schedule_score trong Nhân Viên để hỗ trợ phân công lịch hẹn

- Xử lý logic kiểm tra lich còn trống để hỗ trợ đặt lịch
- Xử lý logic đặt lịch và chia việc cho Nhân viên theo trọng số workload
- Cập nhật logic + UI page Lịch hẹn Admin (Thêm cột Nhân viên)
- Cancel Appointment (Trong vòng 24h, decrease schedule_score)
- Assign DanhMuc cho NhanVien (page Admin)

Need update:
X - Check form edit LichHen (page Admin)


Lưu ý:
- insert data từ file script sql (Khung Giờ, Liên kết NhanVien-DanhMuc)