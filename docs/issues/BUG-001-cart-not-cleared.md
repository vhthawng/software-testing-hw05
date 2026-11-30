# BUG-001 — Backend giữ nguyên giỏ sau checkout thành công

Trạng thái: tái hiện trên EShop revision `85af3ba875c88283615e22cb108f13e2fccaf0e9`. Đã đăng [GitHub Issue #1](https://github.com/vhthawng/software-testing-hw05/issues/1), đang mở, chưa sửa.

Yêu cầu: FR-08 trong README SUT — giỏ hàng phải được xóa sau thanh toán thành công.

## Các bước tái hiện

1. Đăng ký và đăng nhập bằng khách hàng mới.
2. Đọc sản phẩm, POST `/api/cart` với sản phẩm và quantity 1.
3. POST `/api/checkout` với items, tổng tiền và địa chỉ hợp lệ.
4. GET `/api/orders/my-orders`, xác nhận đúng order ID vừa tạo, owner và tổng tiền.
5. GET `/api/cart` bằng cùng token.

Mong đợi: giỏ trả mảng rỗng. Thực tế: vẫn còn sản phẩm quantity 1; HTTP vẫn 200.

## Bằng chứng

- Run thật: `smoke-20261129-2323`, 1 VU, 5 iteration.
- Cả 5 đơn đã tạo/xác minh thành công, nhưng cả 5 lần `cart_after` thất bại.
- HTTP error 0/50; lỗi này không phải HTTP failure hoặc script error.
- [Raw đầy đủ](../../results/smoke-20261129-2323/raw.ndjson).
- [Phân tích](../../results/smoke-20261129-2323/analysis.json).
- [Probe riêng với response giỏ/đơn thực tế](../../evidence/phase3/functional-probes/probe-results.json).

Nguyên nhân phù hợp code đã đọc: handler checkout insert order nhưng không xóa `userCarts[userId]`. Đây là đối chiếu source hỗ trợ quan sát, chưa có sửa code SUT.

Ảnh/GitHub Issue chưa được tạo trong phase này; file này là nội dung tái hiện và liên kết evidence để dùng khi lập issue. Không dùng ảnh giả lập thay bằng chứng.

## Xác nhận lại trong Phase 5 Load

Run `load-20261130-0008`, ngày 30/11/2026, khởi tạo 3.029 workflow và tạo/xác minh 3.029 đơn. Cả 3.029 lần kiểm tra giỏ sau checkout đều thất bại `cart_not_cleared`, trong khi 30.290 HTTP request không có HTTP failure. k6 exit 99, chỉ threshold `business_correct_rate` thất bại. [Báo cáo Phase 5](../phase5-report.md) và [raw đầy đủ nén lossless](../../results/load-20261130-0008/raw.ndjson.gz). Chưa sửa source SUT.

## Xác nhận lại trong Phase 6 Stress

Run `stress-20261130-phase6`, ngày 30/11/2026: tạo/xác minh 11.240 đơn, cả 11.240 lần kiểm tra giỏ sau checkout thất bại `cart_not_cleared`; HTTP error 0/112.400. Lỗi này được tách khỏi read SLO vượt ngưỡng và dropped iterations tại tải cao. [Báo cáo Phase 6](../phase6-report.md), [raw đầy đủ](../../results/stress-20261130-phase6/raw.ndjson.gz). Source SUT chưa sửa.
