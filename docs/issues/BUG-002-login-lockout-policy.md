# BUG-002 — Khóa đăng nhập sau hai lần sai và giữ khóa khoảng ba phút

Trạng thái: tái hiện trên EShop revision `85af3ba875c88283615e22cb108f13e2fccaf0e9`. Đã đăng [GitHub Issue #2](https://github.com/vhthawng/software-testing-hw05/issues/2), đang mở, chưa sửa.

Yêu cầu FR-02 trong README: bộ đếm tăng đúng 1 mỗi lần sai; khóa sau 3 lần sai liên tiếp, thời gian khóa 30 giây.

## Probe thực tế, tách khỏi smoke k6

Dùng một tài khoản mới chuyên dụng, không dùng tài khoản trong bộ CSV mua hàng:

| Hành động | HTTP | DB / quan sát |
| --- | ---: | --- |
| Sai mật khẩu lần 1 | 401 | login_attempts = 2 |
| Sai mật khẩu lần 2 | 401 | login_attempts = 4; locked_until được đặt |
| Đúng mật khẩu ngay sau lần sai thứ 2 | 403 | Đã bị khóa sớm |
| Đúng mật khẩu sau khoảng 31 giây | 403 | Chưa mở khóa theo thời gian đặc tả |
| Đúng mật khẩu sau khoảng 181 giây | 200 | Có token; bộ đếm reset về 0, locked_until null |

`locked_until` ghi trong DB là `2026-11-29T16:26:30.725Z`, tương ứng khoảng 180 giây sau lần sai thứ hai. Các probe quan sát được trạng thái còn khóa ở 31 giây và đã mở ở 181 giây; không suy rằng đã lấy mẫu đúng thời điểm chuyển trạng thái 180 giây.

Code đối chiếu: `server.js` tăng `login_attempts + 2` và đặt `Date.now() + 180000`. Hai giá trị này phù hợp với hành vi thực nghiệm, lệch FR-02.

## Evidence

- [Response, thời gian thực và trạng thái DB từng bước](../../evidence/phase3/functional-probes/probe-results.json).
- Probe không được trộn vào 50 request của smoke hoặc HTTP error rate của smoke.
- Tài khoản tự mở khóa và đã đăng nhập đúng; không sửa trực tiếp lockout để làm đẹp kết quả.
- Chưa sửa SUT; chưa tạo screenshot hoặc GitHub Issue trong phase này.
