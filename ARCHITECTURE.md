# Kiến Trúc & Cơ Chế Hoạt Động — Owly Tray

Tài liệu kỹ thuật mô tả toàn bộ cách hệ thống **Owly Tray** vận hành từ mức khái niệm cơ bản đến các chi tiết tích hợp sâu với **Ubuntu GNOME (Wayland)**, **D-Bus**, **GTK 3** và **Owly CLI**.

---

## 1. Tổng quan hệ thống (Mức cơ bản)

**Owly Tray** không tự cài đặt lại giao thức mạng AirDrop/AWDL mà đóng vai trò là **lớp giao diện điều khiển trên thanh top bar (System Tray / AppIndicator)** bao bọc quanh bộ công cụ [Owly](https://github.com/t4t5/owly).

Toàn bộ hệ thống AirDrop trên máy Linux gồm 3 lớp tách biệt:

```mermaid
flowchart TD
    User["Người dùng (GNOME Top Bar)"] --> Tray["owly-tray (User-space Python + GTK 3)"]
    Tray -- "Subprocess CLI (radio / receive / browse / send / doctor)" --> CLI["/usr/bin/owly (CLI)"]
    Tray -- "Session D-Bus" --> DBusUI["GNOME Shell (StatusNotifier / Notifications / Nautilus)"]
    CLI -- "System D-Bus (io.github.t4t5.Owly)" --> Daemon["owlyd (System Service - root)"]
    Daemon -- "Cấp lease & tạo interface" --> AWDL["Interface ảo awdl0 (IPv6 fe80::)"]
    AWDL <-- "AWDL / mDNS / HTTPS AirDrop" --> Phone["iPhone / iPad / Mac"]
```

### Nguyên tắc tách quyền (Privilege Separation)
* **`owlyd`** chạy dưới quyền `root` (systemd service), chịu trách nhiệm điều khiển card Wi-Fi vật lý (ví dụ Intel AX201 `iwlwifi`) để tạo interface mạng ảo `awdl0`. PolicyKit (`io.github.t4t5.Owly.policy`) cho phép người dùng đang ngồi trực tiếp tại màn hình (`allow_active=yes`) mượn radio mà không cần gõ mật khẩu `sudo`.
* **`owly` CLI** và **`owly-tray`** chạy hoàn toàn bằng quyền **user thường**, chỉ giao tiếp qua `awdl0` giống một card mạng bình thường và qua session D-Bus của GNOME.
* **Cơ chế Lease:** `awdl0` **không tồn tại thường trực**. Nó chỉ được `owlyd` tạo ra khi có tiến trình chạy `owly radio up` giữ lease, và tự hủy để trả Wi-Fi về cho NetworkManager ngay khi lease kết thúc hoặc tiến trình bị tắt.

### Vì sao chạy thẳng `/usr/bin/python3` hệ thống?
Ứng dụng giao tiếp với desktop Ubuntu qua `PyGObject` (`Gtk 3`, `Gio`, `GLib`, `AyatanaAppIndicator3`). Các thư viện này gắn trực tiếp với `/usr/bin/python3` của hệ điều hành:
* Không cần biên dịch C extension (`pycairo`, `PyGObject`) hay tải thêm ~100 MB runtime như Qt/PyInstaller.
* Tránh bị vỡ môi trường khi người dùng cài `conda`, `pyenv`, `mise` hoặc `uv` đè lên `python3` trong `PATH`.
* Phù hợp tuyệt đối cho việc đóng gói chuẩn `.deb` sau này (dung lượng gói chỉ ~20 KB).

---

## 2. Cấu trúc mã nguồn & phân tầng

Dự án được chia thành 3 tầng độc lập để dễ bảo trì và kiểm thử tự động:

```text
owly-tray/
├── bin/owly-tray              # Entrypoint thực thi (dùng chung cho dev & /usr/bin)
├── owly_tray/
│   ├── __init__.py            # Metadata (APP_ID, APP_TITLE, __version__)
│   ├── main.py                # CLI (run/start/stop/restart/status), lockfile, signal
│   ├── preflight.py           # Kiểm tra dependency & GNOME AppIndicator extension
│   ├── paths.py               # Tự dò tài nguyên (dev / /usr/share / ~/.local/share)
│   ├── config.py              # Đọc/ghi config.json, parser browse, autostart .desktop
│   ├── i18n.py                # Bản địa hóa song ngữ EN / VI
│   ├── logging_utils.py       # Bộ ghi log xoay vòng (RAM + ~/.cache/owly-tray)
│   ├── notifications.py       # Session D-Bus Notifications & GNOME Files reveal
│   ├── owly_service.py        # Tầng Backend thuần Python (KHÔNG import GTK)
│   └── ui/
│       ├── indicator.py       # Wrapper tương thích AyatanaAppIndicator3 / AppIndicator3
│       ├── dialogs.py         # Hộp thoại Gửi tệp, Cài đặt, Xác nhận nhận, Xem log
│       └── app.py             # Điều phối menu top bar, trạng thái & sự kiện
├── icons/                     # Bộ icon SVG (symbolic idle, active, busy, app icon)
├── packaging/
│   └── build-deb.sh           # Script đóng gói Debian (.deb)
└── tests/test_core.py         # Unit test chạy bằng unittest (không cần màn hình GUI)
```

| Tầng | Module chính | Nguyên tắc thiết kế |
| :--- | :--- | :--- |
| **Hạ tầng & Khởi động** | `main.py`, `preflight.py`, `paths.py`, `config.py`, `i18n.py`, `logging_utils.py` | Kiểm soát vòng đời tiến trình, cấu hình bền vững và phát hiện lỗi sớm trước khi dựng UI. |
| **Backend (`OwlyService`)** | `owly_service.py` | **Không chứa bất kỳ import GTK nào.** Giao tiếp với UI thông qua callback thuần Python → dễ viết unit test mà không cần X11/Wayland. |
| **Desktop & UI** | `notifications.py`, `ui/indicator.py`, `ui/dialogs.py`, `ui/app.py` | Mọi thao tác chạm vào widget GTK đều được đẩy về main thread qua `GLib.idle_add`. |

---

## 3. Các luồng hoạt động chính (Mức trung cấp)

### 3.1. Vòng đời khởi động, Khóa đơn tiến trình & CLI điều khiển

Khi chạy `owly-tray` (từ menu app, autostart hoặc terminal), `owly_tray/main.py` đi qua chuỗi bước cố định:

1. **Phân tích lệnh CLI (`argparse`):**
   * `owly-tray` (hoặc `run`): chạy trực tiếp vòng lặp GTK ở foreground.
   * `owly-tray start`: nếu có `systemd-run`, khởi chạy tiến trình trong một transient systemd user unit (`systemd-run --user --collect`) để tách hoàn toàn khỏi terminal và sống bền vững sau khi đóng shell; nếu không có thì fallback sang `Popen(..., start_new_session=True)`. Sau đó đợi tối đa 4 giây xác nhận lockfile đã được giữ.
   * `owly-tray stop`: đọc PID từ lockfile và gửi `SIGINT` (chờ tối đa 5 giây để nhả radio sạch trước khi fallback `SIGTERM`).
   * `owly-tray status` / `restart`: kiểm tra trạng thái lock hoặc khởi động lại.
2. **Preflight checks (`preflight.py`):**
   * Kiểm tra `gi` (`PyGObject`), `Gtk 3.0`, và `AyatanaAppIndicator3` hoặc `AppIndicator3`. Nếu thiếu sẽ in đúng lệnh `sudo apt install ...` ra `stderr` và thoát gọn.
   * Kiểm tra sự tồn tại của lệnh `owly` trong `PATH`. Nếu thiếu sẽ hiện hộp thoại lỗi GTK rõ ràng cho người dùng desktop.
   * Trên nền kiểm tra thêm `gnome-extensions list --enabled` (nếu đang ở GNOME) để cảnh báo sớm nếu chưa bật extension AppIndicator.
3. **Single-Instance Lock (`fcntl.flock`):**
   * Mở và khóa độc quyền không chặn (`LOCK_EX | LOCK_NB`) file `$XDG_RUNTIME_DIR/owly-tray-<uid>.lock`.
   * Nếu đã có một bản đang chạy, app gửi thông báo *"Owly AirDrop đã chạy sẵn trên thanh top bar"* rồi thoát ngay thay vì tạo icon thứ hai.

### 3.2. Quản lý Radio Lease & Chế độ Exclusive vs Shared

Ngay lúc khởi động, `OwlyTrayApp` chạy ngầm `owly doctor` để tự nhận diện card Wi-Fi đang chạy ở chế độ nào:
* **Shared mode** (ví dụ một số card MediaTek/Realtek): Wi-Fi vẫn giữ kết nối khi bật AirDrop.
* **Exclusive mode** (toàn bộ card Intel như AX200/AX201/AX211): khi `owly radio up` giữ lease, Wi-Fi thường tạm ngắt để nhường card cho AWDL (trên kênh 6).

Khi bất kỳ tính năng nào cần dùng AirDrop, `OwlyService.ensure_radio_up()` thực hiện:
1. Kiểm tra nếu `radio_proc` đang sống **và** `is_awdl0_ready()` là `True` → dùng luôn, không khởi động lại.
2. Nếu chưa có, chạy `owly radio up` trong session riêng (`start_new_session=True`) kèm một thread giám sát `stdout` và mã thoát. Nếu `radio_proc` chết đột ngột khi đang bật nhận AirDrop, callback `on_radio_dropped` sẽ tự tắt `owly receive`, trả UI về trạng thái tắt và báo lỗi ngay cho người dùng.
3. Polling mỗi `200ms` (tối đa 12 giây) cho đến khi thỏa đồng thời 2 điều kiện:
   * `/sys/class/net/awdl0` tồn tại.
   * `ip -6 addr show dev awdl0 scope link` đã có địa chỉ IPv6 link-local `fe80::` (điều kiện bắt buộc để mDNS/AirDrop hoạt động).
4. **Dừng an toàn (`stop_process_gracefully`):** Luôn gửi `SIGINT` trước (chờ tối đa 3s) để `owly` chủ động đóng lease với `owlyd` và NetworkManager nối lại Wi-Fi ngay lập tức; chỉ leo thang sang `SIGTERM` → `SIGKILL` nếu tiến trình bị treo.

### 3.3. Luồng nhận AirDrop theo sự kiện thời gian thực

```mermaid
sequenceDiagram
    participant iPhone
    participant Receive as "owly receive (subprocess)"
    participant Service as "OwlyService (worker thread)"
    participant UI as "OwlyTrayApp (GTK main thread)"
    participant GNOME as "GNOME Notifications & Files"

    iPhone->>Receive: POST /Ask (thông tin người gửi & danh sách tệp)
    Receive-->>Service: '"Alice" ("iPhone") wants to send:'
    Receive-->>Service: '"IMG_001.jpg" public.jpeg ...' (N dòng)
    Note over Service: Gom danh sách tệp (debounce 180ms)
    Service->>UI: on_transfer_started("Alice (iPhone)", items)
    UI->>GNOME: Thông báo "Đang nhận AirDrop từ Alice (iPhone)" + đổi icon sang busy

    alt Nhận thành công
        iPhone->>Receive: POST /Upload (luồng CPIO/gzip)
        Receive-->>Service: '/path/to/AirDrop/IMG_001.jpg' (N dòng)
        Note over Service: Gom lô tệp đã lưu (debounce 350ms)
        Service->>UI: on_files_received("Alice (iPhone)", paths)
        UI->>GNOME: 1 thông báo gom gọn (kèm action "Mở trong Files")
        GNOME-->>UI: ActionInvoked (khi người dùng bấm thông báo)
        UI->>GNOME: FileManager1.ShowItems(uris) → mở Nautilus & bôi chọn tệp
    else Người gửi bấm Cancel giữa chừng
        iPhone--xReceive: TCP RST (ngắt kết nối)
        Receive-->>Service: 'transfer failed: Connection reset by peer (os error 104)'
        Service->>UI: on_transfer_cancelled("Alice (iPhone)", is_cancel=True)
        UI->>GNOME: Thông báo "Đã hủy nhận AirDrop" + trả icon về active
    end
```

**Xử lý 2 chế độ nhận (`--accept`):**
* **Tự động chấp nhận (mặc định bật):** Truyền `--accept` cho `owly receive`. Ngay khi nhận được header `wants to send:`, bộ đếm 180ms thu thập đủ danh sách tệp trong lô rồi báo `on_transfer_started`.
* **Hỏi xác nhận thủ công (tắt `--accept`):** `owly receive` sẽ in `accept? [y/N] ` **không có ký tự xuống dòng (`\n`)** và chờ nhập vào `stdin`. Vì vậy thread giám sát đọc trực tiếp bằng `os.read(fd, 1024)` thay vì `for line in proc.stdout:` để bắt chuỗi `accept? [y/N]` tức thì, bật hộp thoại GTK hỏi **Chấp nhận / Từ chối** rồi ghi `y\n` hoặc `n\n` vào `proc.stdin`.

### 3.4. Luồng quét thiết bị & gửi tệp

1. Người dùng chọn **Gửi tệp...** → mở `Gtk.FileChooserNative` (hỗ trợ chọn nhiều tệp và chạy qua XDG Desktop Portal chuẩn Wayland).
2. Mở hộp thoại nhập **Thiết bị nhận** (điền sẵn `last_target` từ lần gửi trước; nếu để trống, `owly send` sẽ tự gửi tới thiết bị đầu tiên tìm thấy).
3. Nếu bấm **Quét...**:
   * `OwlyService.browse(seconds=8)` tự đảm bảo `awdl0` đang bật rồi chạy `owly browse --seconds 8`.
   * Output thô của `owly browse` có dạng `de:f0:a5:a7:01:39 "Alice" ([fe80::...]:8770)`. Hàm `parse_browse_line()` trích riêng tên thiết bị trong dấu ngoặc kép (`Alice`, hoặc MAC nếu không có tên) để hiển thị thành nút chọn nhanh và truyền chính xác vào cờ `--to`.
   * Nếu người dùng bấm **Hủy**, `stop_radio_if_unused()` lập tức trả lại Wi-Fi (nếu chế độ nhận AirDrop đang tắt).
4. Khi bấm **Gửi**:
   * `OwlyService.send_files()` bật radio (nếu chưa bật), chạy `owly send [--to ...] [--name ...] <files...>`, ghi log từng dòng và gửi thông báo kết quả.
   * Trong khối `finally`, `stop_radio_if_unused()` đảm bảo luôn tự tắt radio để Wi-Fi kết nối lại nếu người dùng chỉ gửi lẻ mà không bật chế độ nhận AirDrop.

---

## 4. Chi tiết kỹ thuật nâng cao (Tích hợp Ubuntu GNOME & Wayland)

### 4.1. Bản đồ trạng thái giao diện

```mermaid
stateDiagram-v2
    [*] --> Idle
    Idle --> BusyStarting : Bật Nhận AirDrop
    BusyStarting --> ReceiveReady : awdl0 & owly receive sẵn sàng
    BusyStarting --> Idle : Lỗi khởi động
    ReceiveReady --> ReceivingTransfer : wants to send
    ReceivingTransfer --> ReceiveReady : Lưu xong hoặc bên gửi hủy
    ReceiveReady --> BusyStopping : Tắt Nhận AirDrop
    ReceivingTransfer --> BusyStopping : Tắt Nhận AirDrop
    BusyStopping --> Idle : Đã nhả lease & trả Wi-Fi
    Idle --> BusySending : Gửi tệp (mượn radio tạm)
    BusySending --> Idle : Gửi xong / lỗi (trả Wi-Fi)
    ReceiveReady --> BusySending : Gửi tệp (dùng chung awdl0)
    BusySending --> ReceiveReady : Gửi xong / lỗi (giữ nguyên nhận)
```

Mỗi trạng thái được phản ánh đồng bộ lên cả **nhãn đầu menu** lẫn **icon trên thanh top bar**:
* `owly-idle-symbolic.svg`: trắng/đơn sắc (tắt).
* `owly-active.svg`: xanh dương + chấm xanh lá (đang bật nhận AirDrop).
* `owly-busy.svg`: màu vàng hổ phách (đang bật/tắt radio, đang nhận hoặc đang gửi).

### 4.2. Tương thích AppIndicator & bẫy GNOME Symbolic Icon

* **Fallback thư viện khay hệ thống (`ui/indicator.py`):** Ưu tiên nạp `AyatanaAppIndicator3` (Ubuntu/Debian hiện đại), tự động fallback sang `AppIndicator3` trên các bản distro cũ hơn, đồng thời chuẩn hóa qua lớp `TrayIndicator`.
* **Quy chuẩn SVG Symbolic trên GNOME:** Khi tên file kết thúc bằng `-symbolic.svg`, GNOME Shell/GTK ép CSS `fill: <foreground-color> !important` lên mọi thẻ `<path>` để tự đổi màu theo thanh top bar sáng/tối. Nếu vẽ vòng cung bằng `fill="none"` + `stroke`, phần rỗng bên trong đường cung sẽ bị tô đặc thành khối bán nguyệt. Do đó toàn bộ 3 icon top bar trong `icons/` được dựng bằng **filled vector path khép kín (stroke-to-path)** không dùng `stroke`, bảo đảm hiển thị sắc nét trên mọi độ phân giải và theme.

### 4.3. Thông báo tương tác D-Bus & chọn tệp trong Files (`notifications.py`)

Thay vì gọi lệnh ngoài `notify-send` (khó bắt sự kiện click mà không để tiến trình chờ ngầm), ứng dụng nói chuyện trực tiếp với Session D-Bus trong vòng lặp GLib sẵn có:

1. **Gửi thông báo:** Gọi method `org.freedesktop.Notifications.Notify` với:
   * `hints = {"desktop-entry": "owly-tray", "urgency": ...}` → giúp GNOME Shell nhận diện đúng ứng dụng **Owly AirDrop** và hiển thị icon ứng dụng trên tiêu đề thông báo thay vì icon bánh răng mặc định.
   * `actions = ["default", "Mở trong Files", "show", "Mở trong Files"]`:
     * Key `"default"` giúp **bấm vào bất kỳ đâu trên banner thông báo** đều kích hoạt hành động.
     * Key `"show"` hiển thị thêm nút hành động rõ ràng (kể cả khi mở lại từ trung tâm thông báo GNOME).
2. **Bắt sự kiện click:** Đăng ký signal `ActionInvoked(notif_id, action_key)` để tra callback theo `notif_id`, và `NotificationClosed(notif_id, reason)` để dọn bộ nhớ khi thông báo bị đóng.
3. **Mở đúng vị trí tệp trong Files:** Gọi `org.freedesktop.FileManager1.ShowItems([uri1, uri2, ...], "")` → GNOME Files (Nautilus) mở (hoặc focus) thư mục và **bôi chọn chính xác** 1 hoặc nhiều tệp vừa nhận (fallback sang `xdg-open` thư mục cha nếu môi trường không có `FileManager1`).

### 4.4. An toàn đa luồng GTK & xử lý tín hiệu Unix

* **Thread safety:** GTK 3 không an toàn đa luồng. Mọi tác vụ I/O (`owly radio up`, `owly browse`, `owly send`, `owly doctor`, đọc `stdout` của `owly receive`) đều chạy trên `threading.Thread(daemon=True)` và bảo vệ biến chia sẻ bằng `threading.RLock()`. Mọi cập nhật giao diện đều gửi về main thread qua `GLib.idle_add(...)`.
* **Chống đệ quy toggle (`_updating_ui`):** Khi code cập nhật trạng thái tick bằng `receive_item.set_active(...)`, GTK phát lại signal `toggled`. Cờ `_updating_ui` chặn vòng lặp vô hạn này.
* **Tín hiệu thoát trên PyGObject mới:** Ubuntu 26.04 đánh dấu `GLib.unix_signal_add` là deprecated và chuyển sang `GLibUnix.signal_add`. `main.py` tự ưu tiên `GLibUnix.signal_add` và fallback về `GLib.unix_signal_add` trên bản Ubuntu cũ hơn để không sinh cảnh báo và luôn dọn sạch `owly radio` khi nhận `SIGINT`/`SIGTERM`.

### 4.5. Đa ngôn ngữ đổi nóng & dò đường dẫn đa môi trường

* **Song ngữ EN/VI (`i18n.py`):** Mặc định `language = "auto"` tự đọc `LC_ALL` / `LC_MESSAGES` / `LANGUAGE` / `LANG`. Khi người dùng đổi ngôn ngữ trong **Settings**, app gọi `set_language(...)` rồi dựng lại `Gtk.Menu` (`_build_menu()` + `_update_ui()`) — đổi ngôn ngữ tức thì không cần khởi động lại. Unit test `test_en_and_vi_have_identical_keys` tự động khóa chặt tập key giữa bảng dịch Anh và Việt không bao giờ lệch nhau.
* **Định vị tài nguyên (`paths.py`):** Hàm `find_icons_dir()` tự dò lần lượt: biến môi trường `OWLY_TRAY_DATA_DIR` → thư mục repo dev → `/usr/share/owly-tray/icons` → `/usr/local/share/owly-tray/icons` → `~/.local/share/owly-tray/icons`. Tương tự, `get_exec_command()` ưu tiên `/usr/bin/owly-tray` rồi mới tới `~/.local/bin/owly-tray` và `bin/owly-tray`, giúp cùng một mã nguồn chạy không cần sửa đổi cả khi phát triển lẫn khi đóng gói `.deb`.

---

## 5. Đóng gói Debian (`.deb`) & Quy chuẩn XDG

Script `packaging/build-deb.sh` đọc tự động `__version__` từ `owly_tray/__init__.py`, dựng cây cài đặt sạch trong thư mục tạm, chuẩn hóa toàn bộ quyền thư mục về `0755`, xác thực `.desktop` bằng `desktop-file-validate` rồi đóng gói bằng `dpkg-deb --build --root-owner-group` ra `dist/owly-tray_<version>-1_all.deb`.

### Bố cục cài đặt trong gói `.deb`

| Đường dẫn hệ thống | Quyền | Vai trò |
| :--- | :--- | :--- |
| `/usr/bin/owly-tray` | `0755` | Entrypoint thực thi toàn hệ thống (`#!/usr/bin/python3`). |
| `/usr/lib/python3/dist-packages/owly_tray/` | `0644` | Package Python độc lập phiên bản Python (dùng chung cho Python 3.10–3.14 trên Ubuntu 22.04/24.04/26.04 và Debian 12+). |
| `/usr/share/owly-tray/icons/*.svg` | `0644` | Bộ icon top bar được `paths.find_icons_dir()` tự động nhận diện. |
| `/usr/share/icons/hicolor/scalable/apps/owly-tray.svg` | `0644` | Icon ứng dụng chuẩn Freedesktop `hicolor`. |
| `/usr/share/applications/owly-tray.desktop` | `0644` | Launcher trong menu ứng dụng GNOME (`Exec=/usr/bin/owly-tray`, `Icon=owly-tray`). |
| `/etc/xdg/autostart/owly-tray.desktop` | `0644` | Autostart toàn hệ thống (khai báo trong `DEBIAN/conffiles`). |
| `/usr/share/doc/owly-tray/` | `0644` | Tài liệu `README.md` và `ARCHITECTURE.md`. |

### Các quyết định kỹ thuật quan trọng khi đóng gói
* **`Architecture: all`:** Toàn bộ mã nguồn là Python thuần + SVG nên một file `.deb` duy nhất (~30 KB) cài được trên cả `amd64`, `arm64`, v.v.
* **`Recommends: owly` thay vì `Depends: owly`:** Tránh chặn người dùng đã tự biên dịch/cài `owly` từ mã nguồn (không qua dpkg). Nếu thiếu binary `owly` lúc chạy, `preflight.py` sẽ hiển thị hộp thoại báo lỗi kèm link tải rõ ràng.
* **Maintainer scripts (`postinst`, `prerm`, `postrm`):** Tự biên dịch bytecode `.pyc` khi cài, dọn sạch `__pycache__` khi gỡ/nâng cấp để không để lại rác trên `/usr/lib`, và cập nhật `update-desktop-database` + `gtk-update-icon-cache`.
* **Ghi đè Autostart chuẩn XDG không cần quyền root (`config.py`):** Khi cài qua `.deb`, file `/etc/xdg/autostart/owly-tray.desktop` bật tự khởi động mặc định cho mọi user. Nếu user bỏ chọn *"Tự khởi động cùng Ubuntu"* trong **Settings**, `set_autostart_enabled(False)` sẽ tạo file ghi đè `~/.config/autostart/owly-tray.desktop` chứa `Hidden=true` và `X-GNOME-Autostart-enabled=false` — tắt autostart đúng đặc tả Freedesktop mà không cần `sudo`.

---

## 6. Tệp dữ liệu, Vận hành & Gỡ lỗi

### Đường dẫn quan trọng trên máy người dùng

| Thành phần | Đường dẫn | Mục đích |
| :--- | :--- | :--- |
| Cấu hình người dùng | `~/.config/owly-tray/config.json` | Lưu thư mục nhận, tên thiết bị, `auto_accept`, `last_target`, `language`. |
| Nhật ký hoạt động | `~/.cache/owly-tray/owly-tray.log` | Ghi toàn bộ log `owly` + trạng thái app (tự làm sạch khi vượt 1 MB). |
| Khóa đơn tiến trình | `$XDG_RUNTIME_DIR/owly-tray-<uid>.lock` | Chống mở trùng nhiều icon; lưu PID để `owly-tray stop/status` sử dụng. |
| Launcher menu app | `/usr/share/applications/owly-tray.desktop` *(hoặc `~/.local/share/applications/`)* | Biểu tượng trong GNOME App Grid. |
| Tự khởi động | `/etc/xdg/autostart/owly-tray.desktop` & `~/.config/autostart/owly-tray.desktop` | Tự mở biểu tượng top bar khi đăng nhập Ubuntu (user file có thể ghi đè `Hidden=true`). |

### Lệnh kiểm tra & gỡ lỗi nhanh

```bash
# Kiểm tra bộ unit test lõi (parser, i18n, paths, preflight)
/usr/bin/python3 -m unittest discover -s tests -v

# Điều khiển tiến trình tray từ terminal
owly-tray status
owly-tray restart
owly-tray stop

# Kiểm tra đăng ký icon trên GNOME StatusNotifierWatcher
busctl --user get-property org.kde.StatusNotifierWatcher \
  /StatusNotifierWatcher org.kde.StatusNotifierWatcher RegisteredStatusNotifierItems

# Xem log hệ thống của GNOME launcher hoặc daemon radio
journalctl --user -n 30 --no-pager | grep -i owly
journalctl -u owlyd -n 30 --no-pager
owly doctor
```
