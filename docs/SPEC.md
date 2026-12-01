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
