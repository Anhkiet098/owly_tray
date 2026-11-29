# Owly Tray — AirDrop trên thanh Top Bar cho Ubuntu GNOME

Biểu tượng AirDrop gọn nhẹ trên thanh top bar cho **Ubuntu GNOME** (và các bản phân phối dựa trên Debian/Ubuntu), đóng vai trò giao diện điều khiển trực quan cho [Owly](https://github.com/t4t5/owly).

* Chạy trực tiếp bằng `/usr/bin/python3` hệ thống (`GTK 3` + `AyatanaAppIndicator3` / `AppIndicator3`), không cần `venv` hay biên dịch thêm.
* Hỗ trợ song ngữ **Tiếng Việt / English** (tự nhận theo ngôn ngữ hệ thống hoặc đổi nóng trong **Cài đặt**).

<p align="center">
  <img src="assets/screenshot-tray.png" alt="Giao diện Owly AirDrop trên thanh top bar Ubuntu GNOME" width="340" />
</p>

---

## Tính năng chính

* **Bật / Tắt nhận AirDrop chỉ với 1 click:** Tự động quản lý `owly radio up` + `owly receive`; khi tắt hoặc thoát app sẽ tự nhả radio để Wi-Fi kết nối lại sạch sẽ.
* **Thông báo trực quan theo thời gian thực:**
  * Hiện thông báo khi bắt đầu nhận (nêu rõ thiết bị gửi & số lượng tệp).
  * Hiện thông báo khi bên gửi bấm hủy hoặc ngắt kết nối giữa chừng.
  * Gom gọn thành 1 thông báo khi nhận nhiều ảnh/tệp cùng lúc; **bấm trực tiếp vào thông báo** để mở GNOME Files và bôi chọn đúng các tệp vừa nhận.
* **Gửi tệp sang iPhone / iPad / Mac:** Chọn một hoặc nhiều tệp, có nút **Quét...** (`owly browse`) để tìm thiết bị gần đó. Nếu AirDrop đang tắt, app tự bật radio để gửi rồi tự tắt để trả lại Wi-Fi.
* **Cài đặt linh hoạt:** Đổi thư mục nhận (mặc định `~/Downloads/AirDrop`), đổi tên thiết bị hiển thị, bật/tắt tự động chấp nhận (`--accept`), đổi ngôn ngữ EN/VI, bật/tắt tự khởi động cùng Ubuntu.
* **Xem nhật ký trực tiếp:** Xem log `owly` theo thời gian thực (`~/.cache/owly-tray/owly-tray.log`) và chạy `owly doctor` ngay trong giao diện.

---

## Kiểm tra tương thích trước khi cài

> **Quan trọng:** Không phải mọi card Wi-Fi trên Linux đều hỗ trợ AirDrop/AWDL.  
> Trước khi cài, bạn nên vào trang chính thức của Owly tại **https://github.com/t4t5/owly** (mục **Supported hardware**) để kiểm tra xem card Wi-Fi trên máy bạn có được hỗ trợ hay không và chạy ở chế độ **Shared** hay **Exclusive**.

* **Shared mode:** Giữ kết nối Wi-Fi bình thường trong lúc bật AirDrop.
* **Exclusive mode** *(ví dụ các card Intel như AX200 / AX201 / AX211)*: Wi-Fi sẽ **tạm ngắt** trong lúc bật AirDrop và tự kết nối lại ngay khi bạn tắt AirDrop.

---

## Hướng dẫn cài đặt (Ubuntu 22.04+ / Debian 12+)

### Bước 1: Cài đặt Owly

> Dự án này được phát triển và kiểm thử với **Owly phiên bản [v0.4.3](https://github.com/t4t5/owly/releases/tag/v0.4.3)**. Bạn có thể tải bản `v0.4.3` hoặc phiên bản mới hơn từ trang [Releases của Owly](https://github.com/t4t5/owly/releases).

1. Tải file `.deb` tương ứng (ví dụ `owly_0.4.3-1_amd64.deb`) từ [v0.4.3](https://github.com/t4t5/owly/releases/tag/v0.4.3).
2. Mở terminal tại thư mục chứa file vừa tải và cài đặt:
   ```bash
   sudo apt install ./owly_*_amd64.deb     # Debian 12, Ubuntu 22.04 and newer
   ```
3. Kiểm tra card Wi-Fi đã sẵn sàng chưa:
   ```bash
   owly doctor
   ```
   Nếu kết quả hiện `ready` là máy bạn có thể sử dụng được.

### Bước 2: Cài đặt Owly Tray

#### Cách 1: Cài nhanh bằng gói `.deb` (Khuyên dùng)

1. Tải file `owly-tray_*_all.deb` mới nhất từ trang [Releases của Owly Tray](https://github.com/Anhkiet098/owly_tray/releases).
2. Cài đặt bằng `apt` (tự động cài đủ mọi thư viện GTK/AppIndicator còn thiếu, đăng ký lệnh `/usr/bin/owly-tray`, menu ứng dụng và tự khởi động):
   ```bash
   sudo apt install ./owly-tray_*_all.deb
   ```

#### Cách 2: Cài từ mã nguồn (GitHub)

```bash
# Đảm bảo đủ thư viện hệ thống
sudo apt update
sudo apt install python3-gi gir1.2-gtk-3.0 gir1.2-ayatanaappindicator3-0.1 iproute2 xdg-utils

# Tải mã nguồn và cài đặt cho user hiện tại
git clone https://github.com/Anhkiet098/owly_tray.git
cd owly_tray
./install.sh
```

> **Lưu ý cho GNOME thuần:** Nếu biểu tượng không hiện trên thanh top bar (thường gặp nếu bạn đã tắt AppIndicators), hãy bật lại extension:
> ```bash
> gnome-extensions enable ubuntu-appindicators@ubuntu.com
> ```

### Bước 3: Khởi chạy

Chạy ngay từ terminal:

```bash
owly-tray start
```

Hoặc tìm và mở **Owly AirDrop** từ menu ứng dụng Ubuntu. Biểu tượng AirDrop sẽ xuất hiện trên thanh top bar.

> **Lưu ý:** Nếu bạn vừa chuyển từ bản cài nguồn (`~/.local/bin/owly-tray`) sang bản `.deb` (`/usr/bin/owly-tray`) trong cùng một cửa sổ terminal, hãy chạy `hash -r` (hoặc mở tab terminal mới) để Bash cập nhật đường dẫn lệnh mới.

---

## Hướng dẫn sử dụng nhanh

### Nhận tệp từ iPhone / iPad / Mac
1. Bấm biểu tượng **Owly AirDrop** trên thanh top bar → tick **Nhận AirDrop (Everyone)** (icon chuyển màu xanh dương có chấm xanh lá).
2. Trên iPhone, chọn ảnh/tệp → bấm **Chia sẻ (Share)** → **AirDrop** → chọn tên máy Ubuntu của bạn.
3. Khi nhận xong, **bấm trực tiếp vào thông báo** để mở thư mục trong Files và chọn sẵn các tệp vừa nhận.
4. Dùng xong, bỏ tick **Nhận AirDrop** để tắt radio và khôi phục Wi-Fi (nếu dùng chế độ Exclusive).

### Gửi tệp sang iPhone / iPad / Mac
1. Trên iPhone: mở **Trung tâm điều khiển** → **AirDrop** → chọn **Mọi người trong 10 phút (Everyone for 10 Minutes)** và giữ màn hình sáng.
2. Trên Ubuntu: bấm biểu tượng trên top bar → **Gửi tệp...** → chọn một hoặc nhiều tệp.
3. Bấm **Quét...** để tìm thiết bị gần đó (hoặc để trống ô tên để tự gửi tới máy đầu tiên tìm thấy) → bấm **Gửi**, sau đó bấm **Chấp nhận** trên iPhone.

### Lệnh điều khiển CLI

```bash
owly-tray start       # Khởi động nền (tự tách khỏi terminal)
owly-tray stop        # Tắt gọn (tự nhả radio / khôi phục Wi-Fi)
owly-tray restart     # Khởi động lại
owly-tray status      # Kiểm tra trạng thái & PID đang chạy
owly-tray --version   # Xem phiên bản
```

---

## Gỡ cài đặt

* **Nếu cài bằng `.deb`:**
  ```bash
  owly-tray stop
  sudo apt remove owly-tray
  ```
* **Nếu cài từ mã nguồn (`./install.sh`):**
  ```bash
  cd owly_tray
  owly-tray stop
  ./uninstall.sh
  ```

Nếu muốn xóa luôn file cấu hình và nhật ký cá nhân:

```bash
rm -rf ~/.config/owly-tray ~/.cache/owly-tray
```

---

## Tự đóng gói file `.deb`

```bash
cd owly_tray
./packaging/build-deb.sh
# File đầu ra: dist/owly-tray_<version>-1_all.deb
```

---

## Kiến trúc & Tài liệu kỹ thuật

### Cấu trúc dự án

```text
owly_tray/
├── bin/owly-tray              # Executable entrypoint (dev & /usr/bin)
├── owly_tray/
│   ├── __init__.py            # Metadata & version
│   ├── main.py                # Entrypoint, CLI controls, lockfile & signals
│   ├── preflight.py           # Startup dependency & GNOME tray checks
│   ├── paths.py               # Resource discovery (dev vs /usr/share)
│   ├── config.py              # Config, browse parser & XDG autostart override
│   ├── i18n.py                # Bilingual EN/VI localization
│   ├── logging_utils.py       # Rolling memory + file log
│   ├── notifications.py       # Session D-Bus notifications & Files reveal
│   ├── owly_service.py        # Pure Python backend wrapping `owly` CLI
│   └── ui/
│       ├── indicator.py       # AyatanaAppIndicator3 / AppIndicator3 compat
│       ├── dialogs.py         # Send, Settings, Accept prompt & Log viewer
│       └── app.py             # Top bar menu & state coordinator
├── icons/                     # Monochrome symbolic & active/busy SVG icons
├── packaging/
│   └── build-deb.sh           # Script đóng gói Debian (.deb)
├── ARCHITECTURE.md            # Tài liệu kỹ thuật chi tiết
├── install.sh
└── uninstall.sh
```

Xem chi tiết kiến trúc, luồng hoạt động (D-Bus, AWDL radio lease, nhận/gửi thời gian thực, xử lý GNOME Wayland và cấu trúc gói `.deb`) tại [ARCHITECTURE.md](ARCHITECTURE.md).
