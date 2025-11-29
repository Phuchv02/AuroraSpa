from django.shortcuts import render
from django.core.paginator import Paginator
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from .forms import RegisterForm
from django.utils.timezone import localtime
from aurora.models import Blog, DichVu, KhachHang, DiemTichLuy, LichSuTichDiem, FAQ, DanhMucDichVu

from datetime import datetime, timedelta
import json
from django.http import JsonResponse #JAVA
from django.views import View #JAVA
from .models import DichVu, KhachHang, LichHen, KhungGio, NhanVien  # JAVA
from .forms import DatLichForm #ĐẶT LỊCH
from django.views.decorators.cache import never_cache

### LICH HEN
## 1. Lưu lịch hẹn
def save_appointment(request):
    if request.method == 'POST':
        try:
            data = json.loads(request.body)

            # Lấy thông tin từ request
            HoTen = data.get('hoten')
            Email = data.get('email')
            DienThoai = data.get('sdt')
            MaDanhMuc = data.get('danhmuc')
            MaDichVu = data.get('dichvu')
            NgayHen = data.get('ngay')  # định dạng "YYYY-MM-DD"
            MaKhungGio = data.get('gio')
            MaGiamGia = data.get('magiamgia', '')

            # Kiểm tra bắt buộc
            if not all([HoTen, Email, DienThoai, MaDichVu, NgayHen, MaKhungGio]):
                return JsonResponse({'success': False, 'error': 'Thiếu dữ liệu bắt buộc'})

            # Lấy dịch vụ, danh mục, khung giờ
            dich_vu = DichVu.objects.get(MaDichVu=MaDichVu)
            danh_muc = DanhMucDichVu.objects.get(MaDanhMuc=MaDanhMuc) if MaDanhMuc else None
            khung_gio = KhungGio.objects.get(MaKhungGio=MaKhungGio)

            # Assign nhân viên
            nhan_viens = NhanVien.objects.filter(DanhMucDichVu=danh_muc)

            if not nhan_viens.exists():
                return JsonResponse({'success': False, 'error': 'Hiện tại không có nhân viên cho dịch vụ này'})

            # Lấy các nhân viên đã có lịch trong khung giờ
            booked_nvs = LichHen.objects.filter(
                NgayHen=datetime.strptime(NgayHen, "%Y-%m-%d").date(),
                KhungGio=khung_gio,
                DanhMucDichVu=danh_muc
            ).values_list('NhanVien', flat=True)

            # Lọc ra những nhân viên còn trống
            available_nvs = nhan_viens.exclude(MaNhanVien__in=booked_nvs).order_by('ScheduledScore')

            if not available_nvs.exists():
                return JsonResponse({'success': False, 'error': 'Khung giờ này kín lịch, vui lòng chọn khung giờ khác'})

            # Chọn nhân viên có ScheduledScore nhỏ nhất
            assigned_nv = available_nvs.first()

            # Tăng ScheduledScore của NV được chọn (để chia đều)
            assigned_nv.ScheduledScore += 1
            assigned_nv.save()        

            # Lưu lịch hẹn
            lich_hen = LichHen.objects.create(
                user=request.user,
                HoTen=HoTen,
                Email=Email,
                DienThoai=DienThoai,
                DanhMucDichVu=danh_muc,
                DichVu=dich_vu,
                KhungGio=khung_gio,
                NgayHen=datetime.strptime(NgayHen, "%Y-%m-%d").date(),
                MaGiamGia=MaGiamGia,
                NhanVien=assigned_nv
            )

            return JsonResponse({'success': True, 'message': 'Đặt lịch thành công!', 'MaLichHen': lich_hen.MaLichHen})

        except DichVu.DoesNotExist:
            return JsonResponse({'success': False, 'error': 'Dịch vụ không tồn tại'})
        except DanhMucDichVu.DoesNotExist:
            return JsonResponse({'success': False, 'error': 'Danh mục không tồn tại'})
        except Exception as e:
            return JsonResponse({'success': False, 'error': str(e)})

    return JsonResponse({'success': False, 'error': 'Invalid request'})


## 2. Lấy khung giờ còn trống
# ALL_TIME_SLOTS = ["08:00 - 10:00", "10:00 - 12:00", "13:00 - 15:00", "15:00 - 17:00", "17:00 - 19:00", "19:00 - 21:00"]

def available_time_slots(request):
    available_slots = []
    selected_date = request.GET.get('date')
    selected_ma_danh_muc = request.GET.get('ma_danh_muc')

    if not selected_date:
        return JsonResponse({'error': 'Chưa chọn ngày'}, status=400)

    if not selected_ma_danh_muc:
        return JsonResponse({'error': 'Chưa chọn dịch vụ'}, status=400)

    MAX_SLOT = NhanVien.objects.filter(DanhMucDichVu=selected_ma_danh_muc).count()
    
    if MAX_SLOT == 0:
        return JsonResponse({'available_times': []})

    # Duyệt tất cả khung giờ
    for kg in KhungGio.objects.all():
        # Đếm số lịch hẹn trong ngày + danh mục + khung giờ này
        booking_count = LichHen.objects.filter(
            NgayHen=selected_date,
            KhungGio=kg,
            DanhMucDichVu_id=selected_ma_danh_muc
        ).count()

        # Nếu chưa đạt max → còn trống
        if booking_count < MAX_SLOT:
            available_slots.append({
                'id': kg.MaKhungGio,
                'display': f"{kg.GioBatDau.strftime('%H:%M')} - {kg.GioKetThuc.strftime('%H:%M')}",
                "max_slot": MAX_SLOT,
                'remain': MAX_SLOT - booking_count,
            })

    return JsonResponse({'available_times': available_slots})


## 3. Lấy dịch vụ theo danh mục (AJAX)
def get_service_by_category(request):
    ma_danh_muc = request.GET.get('ma_danh_muc')
    dich_vu_list = DichVu.objects.filter(MaDanhMuc=ma_danh_muc)

    data = [
        {
            'ma_dich_vu': dv.MaDichVu,
            'ten_dich_vu': dv.TenDichVu
        }
        for dv in dich_vu_list
    ]
    return JsonResponse({'dich_vu_list': data})

## 4. Hủy lịch hẹn
def api_cancel_appointment(request, ma_lichhen):
    if request.method == 'POST':
        try:
            data = json.loads(request.body)

            # Lấy thông tin từ request
            MaLichHen = ma_lichhen
            LyDoHuy = data.get('ly_do_huy')

            # Kiểm tra lý do
            if not LyDoHuy:
                return JsonResponse({
                    'success': False,
                    'message': 'Vui lòng nhập lý do hủy!'
                })

            # Tìm lịch hẹn
            lichHen = LichHen.objects.get(MaLichHen=MaLichHen)

            # ✅ Không được hủy khi đã hoàn thành
            if lichHen.TrangThai == 'Finished':
                return JsonResponse({
                    'success': False,
                    'message': 'Lịch hẹn đã hoàn thành, không thể hủy!'
                })
            
            # ✅ Không được hủy khi còn lại trong 24h
            lich_datetime = datetime.combine(lichHen.NgayHen, lichHen.KhungGio.GioBatDau)
            now = datetime.now()

            if lich_datetime - now < timedelta(hours=24):
                return JsonResponse({
                    'success': False,
                    'message': 'Không thể hủy lịch hẹn còn lại dưới 24 giờ!'
                })

            if lichHen.NhanVien:
                lichHen.NhanVien.ScheduledScore = max(lichHen.NhanVien.ScheduledScore - 1, 0)
                lichHen.NhanVien.save()

            # ✅ Cập nhật trạng thái & lý do
            lichHen.TrangThai = 'Đã hủy'
            lichHen.LyDo = LyDoHuy
            lichHen.save()

            return JsonResponse({
                'success': True,
                'message': 'Hủy lịch hẹn thành công!'
            })

        except LichHen.DoesNotExist:
            return JsonResponse({
                'success': False,
                'message': 'Không tìm thấy lịch hẹn!'
            })

        except Exception as e:
            return JsonResponse({
                'success': False,
                'message': str(e)
            })


@login_required(login_url='login')
### 4. Đặt lịch hẹn
def datlichhen_view(request):
    khachhang, created = KhachHang.objects.get_or_create(user=request.user)

    form = DatLichForm()
    danh_muc_list = DanhMucDichVu.objects.all()
    dich_vu_list = DichVu.objects.all()

    return render(request, 'pages/datlichhen.html', {
        'form': form,
        'danh_muc_list': danh_muc_list,
        'dich_vu_list': dich_vu_list,
        'ma_khach_hang': KhachHang.objects.get(user=request.user).MaKhachHang
    })


### 5. Chi tiết lịch sử lịch hẹn
def api_chi_tiet_lich_hen(request, ma_lichhen):
    lich = LichHen.objects.select_related('DichVu').get(MaLichHen=ma_lichhen)
    data = {
        'ten_dichvu': lich.DichVu.TenDichVu,
        'mota_dichvu': lich.DichVu.MoTa,
        'ngayhen': lich.NgayHen.strftime("%d/%m/%Y"),
        'khunggio': f"{lich.KhungGio.GioBatDau.strftime('%H:%M')} - {lich.KhungGio.GioKetThuc.strftime('%H:%M')}",
        'trangthai': lich.TrangThai,
        'lydo': lich.LyDo,
        'thoigian_dat': lich.NgayHen.strftime("%Hh %d/%m/%Y"),
    }
    return JsonResponse(data)


@login_required
def lichsulichhen_view(request):
    appointments = LichHen.objects.filter(user=request.user).select_related('DichVu')
    return render(request, 'pages/lichsulichhen.html', {'appointments': appointments})


def register_view(request):
    if request.method == 'POST':
        form = RegisterForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)  # đăng nhập luôn sau khi tạo
            return redirect('home')
        else:
            print(form.errors)
            messages.error(request, "Thông tin chưa hợp lệ, vui lòng kiểm tra.")
    else:
        form = RegisterForm()

    return render(request, 'auth/register.html', {'form': form})

def login_view(request):
    if request.method == 'POST':
        u = request.POST.get('username')
        p = request.POST.get('password')
        user = authenticate(request, username=u, password=p)
        if user:
            login(request, user)
            return redirect('home')  # đổi sang trang chủ của bạn
        messages.error(request, "Sai tài khoản hoặc mật khẩu.")
    return render(request, 'auth/login.html')

def logout_view(request):
    logout(request)
    return redirect('home')
# Create your views here.
from django.http import HttpResponse

def home_view(request):
    dichvu_list = DichVu.objects.filter(TrangThaiHienThi=True).order_by('MaDichVu')[:10]

    # Lấy 10 bài blog hiển thị
    blog_list = Blog.objects.filter(TrangThaiHienThi=True).order_by('-NgayDang')[:10]

    return render(request, 'pages/home.html', {
        'dichvu_list': dichvu_list,
        'blog_list': blog_list,
    })

def blog_view(request):
    # Lấy các bài viết có trạng thái hiển thị
    posts_list = Blog.objects.filter(TrangThaiHienThi=True).order_by('-NgayDang')

    # Phân trang: 4 bài mỗi trang
    paginator = Paginator(posts_list, 4)

    # Lấy số trang hiện tại từ URL (?page=2)
    page_number = request.GET.get('page')

    # Lấy danh sách bài của trang hiện tại
    posts = paginator.get_page(page_number)

    return render(request, 'pages/blog.html', {'posts': posts})
def dichvu_view(request, madanhmuc=None):
    # Lấy toàn bộ danh mục
    danhmuc = DanhMucDichVu.objects.all()

    # Lấy các dịch vụ theo danh mục
    data = []
    for dm in danhmuc:
        dichvu = DichVu.objects.filter(MaDanhMuc=dm, TrangThaiHienThi=True)
        data.append({
            'danhmuc': dm,
            'dichvu': dichvu
        })

    return render(request, 'pages/dichvu.html', {'data': data})

def faq_view(request):
    faqs = FAQ.objects.filter(TrangThaiHienThi=True).order_by('NgayCapNhat')
    return render(request, 'pages/faq.html', {'faqs': faqs})

def lienhe_view(request):
    return render(request, 'pages/lienhe.html')

def chitietblog_view(request,pk):
    blog = get_object_or_404(Blog, MaBaiViet=pk)
    return render(request, 'pages/chitietblog.html', {'blog': blog})
def chitietdichvu_view(request, madanhmuc, madichvu):
    danhmuc = get_object_or_404(DanhMucDichVu, MaDanhMuc=madanhmuc)
    dichvu = get_object_or_404(DichVu, MaDichVu=madichvu, MaDanhMuc=danhmuc)

    return render(request, 'pages/chitietdichvu.html', {
        'dichvu': dichvu,
        'danhmuc': danhmuc,
    })
@login_required
def profile_view(request):
    khachhang = KhachHang.objects.filter(user=request.user).first()
    return render(request, 'pages/profile.html', {'khachhang': khachhang})


@login_required
def diem_view(request):
    # Lấy thông tin khách hàng theo user đang đăng nhập
    kh = get_object_or_404(KhachHang, user=request.user)

    # Lấy tổng điểm hiện có
    diem = DiemTichLuy.objects.get(MaKhachHang=kh)

    # Lịch sử tích điểm
    history = (
        LichSuTichDiem.objects
        .filter(MaKhachHang=kh)
        .order_by("-NgayGiaoDich")
    )

    # Tính điểm còn lại sau mỗi giao dịch để hiển thị như hình mẫu
    running_balance = diem.SoDiemHienTai
    rows = []
    for tx in history:
        rows.append({
            "date": localtime(tx.NgayGiaoDich),
            "detail": tx.ChiTietGiaoDich,
            "delta": tx.SoDiemThayDoi,
            "balance_after": running_balance
        })
        running_balance -= tx.SoDiemThayDoi

    context = {
        "kh": kh,
        "diem": diem,
        "rows": rows,
        "joined": request.user.date_joined,
    }

    return render(request, "pages/diem.html", context)

#THÊM AJAX VIEW
class LayDichVuView(View):
    def get(self, request):
        dm_id = request.GET.get('danh_muc')
        dv = DichVu.objects.filter(MaDanhMuc_id=dm_id).values('MaDichVu', 'TenDichVu')
        return JsonResponse(list(dv), safe=False)