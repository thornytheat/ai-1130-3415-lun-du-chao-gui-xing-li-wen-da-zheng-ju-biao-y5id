# 轮渡超规行李问答证据表 · 业务规格

继承行李尺寸但重新解析航段，按班型、舱位和服务日过滤规则，再逐段出具核验。

客运码头问询员使用 `result.decision` 处理携带大件行李的轮渡换乘追问。最终交付为逐航段标明容量限制证据的旅客处置回单。

有效请求的业务拒绝在结果体保留原因与交接动作。格式错误返回 422。输入时间使用样例所列业务日序或相对分钟，窗口结束点采用各阶段声明的比较方式。运行凭证按规范化 UTF-8 JSON 计算摘要，可用 `verify` 核对。

## 决策阶段

### voyage_turn

新路线替换上次航段，行李尺寸只在行李未明确更换时沿用。

输入字段 `turns`。
  
对账字段 `voyage.route`、`voyage.long_cm`、`voyage.volume`。

### baggage_rules

先按轮渡班型、航段和服务日筛选可用证据，保留各排除原因。

输入字段 `voyage`、`deck_book`、`vehicle`。
  
对账字段 `applicable.0.ref`、`applicable.1.ref`、`out_of_scope.0.reason`。

### deck_retrieval

按原有换乘次序找权威版本，为每段保留同版本的有效容量和引用。

输入字段 `voyage`、`applicable`。
  
对账字段 `leg_sources.0.leg`、`leg_sources.1.version`、`leg_sources.1.sources.0.ref`。

### leg_matrix

对每段同时核验最长边与舱容。阈值冲突时拒绝自行选择宽松版本。

输入字段 `leg_sources`、`voyage`。
  
对账字段 `matrix.0.status`、`matrix.1.status`、`matrix.1.cites.0.ref`。

### traveler_slip

全程每段均有有效许可时发携运回单，否则保留核验矩阵并转人工换乘。

输入字段 `matrix`、`deck_book`、`desk`。
  
对账字段 `decision`、`handoff.review_legs`、`handoff.desk`。

## 原船停航改乘回单

原船停航时在行李问询页面逐段出具改乘回单。输入时间使用相对分钟，窗口结束点按各阶段声明的方式比较（截载为“当前时刻早于截载时刻”才可乘，相等即已截载）。回单按规范化 UTF-8 JSON 计算摘要，闸口用 `gate-check` 按当下通告复核。

### disruption_intake

只有原船停航才受理改乘，按原订航段次序登记并标出受影响航段。

输入字段 `booking`、`suspended`、`sailing_options`、`capacity_notices`、`party_size`、`now_minute`、`desk`。

对账字段 `booking_legs.0.disrupted`、`booking_legs.1.original_sailing`、`disruption_refs.0`。

### sailing_options

只保留当前时刻仍未截载的班次；每班取最高版次容量通告，最高版次未确认（含无通告）的最快班次不得选用，逐班保留排除原因。

输入字段 `case`、`booking_legs`、`sailing_options`、`capacity_notices`。

对账字段 `option_rows.0.open_options.0.sailing`、`option_rows.0.excluded.0.reason`、`option_rows.1.excluded.0.sailing`。

### connection_check

换乘船早于上一段抵港开船不算联程；相等时刻视为可联程，逐段保留联程判定与原因。

输入字段 `booking_legs`、`option_rows`。

对账字段 `connection_rows.1.broken_connections.0.sailing`、`connection_rows.0.prior_arrive_at`、`connection_rows.1.connectable_options.0.sailing`。

### capacity_gate

容量不足的班次必须拒绝登船，哪怕同航线另有够用的通告；推荐取最早且名额不少于旅客人数的班次。

输入字段 `case`、`booking_legs`、`connection_rows`。

对账字段 `capacity_rows.1.denied_sailings.0`、`capacity_rows.0.recommended_sailing`、`capacity_rows.1.capacity_checks.0.status`。

### rebooking_slip

每个受影响航段都有可乘班次时发改乘回单并引用容量通告编号与版次；任一段无班可乘则保留核验矩阵并转人工换乘。

输入字段 `case`、`booking_legs`、`capacity_rows`。

对账字段 `decision`、`rebooking_slips.1.boarding_sailing`、`rebooking_slips.1.notice_ref`、`handoff.review_legs`。

### gate_check（闸口核验）

持回单到闸口时按当下通告复核可乘班次。回单引用的容量通告被换版、换号或撤回即作废；并依次复核班次停航、班次撤出、截载时刻、确认状态与当下名额。任一航段不放行则整体拒绝登船。

输入字段 `receipt`、`capacity_notices`、`sailing_options`、`suspended`、`party_size`、`gate_minute`。

对账字段 `gate_decision`、`leg_checks.0.status`、`voided_legs`、`boardable_legs`。
