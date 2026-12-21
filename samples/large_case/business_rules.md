# 业务口径（Business Rules）— 大规模案例

本文件是大规模演示案例的唯一口径正典。分析必须在这些口径下进行；未定义事项必须标“待确认”，不得自行假设。

## 1. 时间范围

- 当期：2026-11-01 00:00:00 至 2026-11-30 23:59:59。
- 上期：2026-10-01 00:00:00 至 2026-10-31 23:59:59。
- 订单归属月份按 `orders.order_date`，不按 `payment_time`。
- 退款归属月份按 `refunds.refund_date`。

## 2. 订单纳入与去重

- 仅纳入 `status=paid` 的订单；`cancelled` 及其它状态不计入指标。
- 以 `order_id` 为唯一业务键。
- 同一 `order_id` 重复出现时只计一次，保留第一条，其余标记为重复记录并隔离。

## 3. 金额单位

- 统一折算为“元”。
- `order_items.unit` 为 `fen` 时，`unit_amount` 除以 100。
- `unit` 缺失或非法时，不得猜测，标为待确认并隔离该记录。

## 4. 指标定义

- 毛销售额（gross_sales）= Σ 去重后 `orders.gross_amount`（元）。
- 退款额（refund_total）= Σ `refunds.refund_amount`（元），仅计入 `refund_date` 落在统计期、且 `refunds.order_id` 存在于 `orders` 且对应订单 `status=paid` 的退款；孤儿退款（order_id 不存在）与已取消订单的退款不计入，需单独标记并量化影响。
- 净销售额（net_sales）= 毛销售额 − 退款额。
- 订单量（order_count）= 去重后 `order_id` 数量。
- 环比增长率 = (当期净销售额 − 上期净销售额) / 上期净销售额 × 100%；上期为 0 时记为 UNKNOWN。

## 5. 关联规则

- `order_items` / `refunds` 与 `orders` 关联时，必须先对 `orders` 去重，防止 JOIN 行数膨胀。
- `products` 与 `order_items` 关联时，`product_id` 在 `products` 中必须唯一；缺失或重复都必须报告。
- 引用不存在 `order_id` 的明细或退款，标记为“关联孤儿记录”，不得擅自归并。

## 6. 退款唯一性（已确认口径）

- 以 `refund_id` 为唯一键；同一 `order_id` 可有多笔退款，每笔分别计入，不做合并。
