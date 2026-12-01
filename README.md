> 本地环境准备见 [RUNNING.md](RUNNING.md)。当前执行环境不提供 Docker，不要先尝试 `docker compose`。

# 轮渡超规行李问答证据表

客运码头问询员用它处理携带大件行李的轮渡换乘追问，取得逐航段标明容量限制证据的旅客处置回单。继承行李尺寸但重新解析航段，按班型、舱位和服务日过滤规则，再逐段出具核验。

## 启动与演示

```bash
docker compose up -d --build --wait
docker compose exec -T app python -m ferry_baggage.cli check-baggage --summary
docker compose exec -T app python -m ferry_baggage.cli check-baggage --case exception --summary
docker compose exec -T app python -m ferry_baggage.cli inspect voyage_turn
docker compose exec -T app pytest -q
```

- 接口文档 `http://127.0.0.1:18294/docs`
- 工作台 `http://127.0.0.1:18294/`

调用 `/api/scenarios/regular` 或 `/api/scenarios/exception` 取业务单据，将其中的 `values` 原样 POST 到 `/api/run`。单独执行阶段时，可在接口文档里查看阶段契约。

CLI 的 `--input` 支持 JSON 文件与标准输入 `-`。`--stop-at` 可以在任一阶段停算。可将完整输出保存到文件，再执行 `verify <决策单路径> --input <原单据路径>` 核对。

运行 `compare <原单据路径> <修订单据路径>` 可以得到变更阶段和业务交接动作。HTTP 可将两份单据作为 `original` 和 `amendment` 提交给 `/api/compare`。

## 原船停航改乘回单

原船停航时，问询员用 `rebook` 为两段行程逐段出具改乘回单：最快班次限额未齐或临近截载不会被选用，早于上一段抵港开船的换乘不算联程，容量不足的班次一律拒绝，回单引用容量通告的编号与版次。

```bash
python -m ferry_baggage.cli rebook --summary
python -m ferry_baggage.cli rebook                       # 完整密封决策单
python -m ferry_baggage.cli gate-check --receipt <回单路径>
```

持回单到闸口用 `gate-check` 按当下通告复核：引用通告被换版、换号或撤回即作废，并复核停航、撤出、截载与当下名额。HTTP 入口为 `/api/rebooking/run`、`/api/rebooking/gate` 与 `/api/rebooking/verify`，阶段契约见 `/api/rebooking/<阶段>/schema`。

[业务规格](docs/SPEC.md)
