# 智慧停车管理系统

面向校园 / 园区停车场的 Web 管理系统。入口摄像头抓拍车头照片后自动识别车牌，判定本次是进场还是出场；出场按计费规则自动结算停车费并生成可追溯的停车记录。管理员在后台维护车辆档案、月卡、车位与计费规则，通过看板掌握车位占用与收入情况。

- 技术栈：Python 3.10 + Django 4.2 + MySQL 8.0 + Bootstrap 5 + 原生 JS（Ajax / fetch）+ ECharts 5 + openpyxl
- 车牌识别：hyperlpr3（ONNX 预训练模型，CPU 推理，不做模型训练）
- 运行要求：**离线可运行**，Bootstrap、ECharts 与识别权重均已本地化；通过 `http://127.0.0.1:8000` 访问以启用浏览器摄像头

---

## 一、功能清单

### 1. 用户认证
- 用户名 + 密码 + 图片验证码登录，验证码可点击刷新，5 分钟内有效且一次性使用
- 密码使用 Django 哈希加密存储，Session 管理登录状态，支持注销
- 未登录访问业务页面强制跳转登录页，登录页与验证码接口在白名单内

### 2. 角色与权限

| 角色 | 账号示例 | 权限 |
| --- | --- | --- |
| 管理员 | `admin / admin123` | 车位与计费规则配置、车辆与月卡管理、记录查询、异常处理、报表导出 |
| 收费员 | `cashier / cashier123` | 进场/出场抓拍识别、人工确认车牌、补录记录、查看记录 |

### 3. 车辆档案
- 列表展示车牌、车主、手机号、车型、月卡状态、车辆照片
- 新增/编辑共用一个弹窗表单，Ajax 提交；删除二次确认后异步执行；操作完成后局部刷新列表
- ModelForm 校验，车牌号符合中国车牌格式（含新能源 8 位牌），前端输入时即时提示
- 支持车牌 / 车主 / 手机号关键字搜索与分页，翻页保留搜索条件

### 4. 月卡管理
- 月卡关联车辆，记录生效日期、到期日期、金额、状态
- 日期字段使用日期选择控件；到期日期早于生效日期时返回字段级错误
- 支持 Excel 批量导入（列顺序：车牌号 / 生效日期 / 到期日期 / 金额），车牌已存在有效月卡时跳过并统计
- 有效期内月卡车辆出场免收停车费

### 5. 车辆进场
- 页面调用浏览器摄像头抓拍，Ajax 上传图片到后端识别
- 后端返回车牌号、识别置信度、车牌框、耗时、抓拍图 URL
- 判定规则：该车牌无未结束记录 → 进场，生成在场记录，抓拍图入库
- 同车牌 60 秒内重复请求幂等，不重复建单；已有在场记录再次进场记“重复入场”异常
- 车位已满时拒绝入场并记异常

### 6. 车辆出场与计费
- 出场识别后自动配对入场记录，计算停车时长与应收金额
- 计费规则：免费 15 分钟；首小时 5 元；之后 2 元/小时；按 15 分钟向上取整；单日封顶 30 元；跨天按自然日分别计算
- 出场记录保存时长、金额、计费明细文本、出口抓拍图、识别置信度
- 无入场记录直接出场时记“无入场记录”异常，允许人工补录入场时间后结算
- 识别置信度低于阈值或识别失败时，允许人工确认车牌后完成业务，记录标记为人工录入

### 7. 停车记录与台账
- 支持按车牌、状态、日期区间筛选，分页显示，翻页与导出均保留筛选条件
- 状态含在场 / 已收费 / 免费 / 月卡 / 异常，列表中显示中文状态
- 记录自动关联当前登录用户作为操作员，并关联车辆档案
- 支持按当前筛选条件导出 Excel；详情弹窗展示双抓拍图、计费明细与关联异常

### 8. 数据统计
- 独立看板页，数据全部来自数据库真实聚合查询（`annotate` / `Sum` / `Count`）
- 指标卡：今日入场、出场、在场车辆/总车位、占用率、今日收入、待处理异常、有效月卡车辆
- 图表：近 7 日收入趋势（折线）、车型分布（饼图）、24 小时进场分布（柱状）
- ECharts 本地引用，断网可正常显示，支持手动刷新与 60 秒自动刷新

### 9. 异常台账
- 异常类型：无入场记录、重复入场、超时未出场、识别低置信、车位已满
- 台账可查看并标记处理，记录处理人与处理时间
- 在场超过 24 小时的记录自动扫描生成“超时未出场”异常（幂等，不重复生成）

### 10. 操作日志
- 车辆/月卡增删改、进出场、补录、导入、规则修改、异常处理等关键动作均落库 `OperationLog`

---

## 二、数据表（7 张）

| 表 | 模型 | 关键内容 |
| --- | --- | --- |
| 车辆 | `Vehicle` | 车牌号（唯一）、车主、手机号、车型、照片、状态 |
| 月卡 | `MonthlyCard` | 关联车辆、生效日期、到期日期、金额、状态 |
| 停车记录 | `ParkingRecord` | 车牌、入场/出场时间、时长、金额、计费明细、状态、双抓拍图、置信度、来源、操作员 |
| 计费规则 | `BillingRule` | 免费时长、计费单位、首段单价、后续单价、日封顶、是否启用 |
| 车场 | `ParkingLot` | 名称、总车位、地址 |
| 异常 | `Anomaly` | 关联记录、车牌、异常类型、说明、处理状态、处理人、处理时间 |
| 操作日志 | `OperationLog` | 操作人、动作、对象、明细、时间 |

---

## 三、目录结构

```
tingchexitong/
├── manage.py
├── requirements.txt
├── parking/                    # 项目配置
│   ├── settings.py             # 数据库、静态/媒体、PARKING 业务参数
│   ├── urls.py
│   └── wsgi.py
├── core/                       # 业务应用
│   ├── models.py               # 7 张业务表
│   ├── forms.py                # ModelForm 校验（车牌、日期区间）
│   ├── views/                  # 视图（auth / vehicles / cards / parking / records / anomalies / dashboard / config）
│   ├── utils/
│   │   ├── plate.py            # 车牌识别封装（hyperlpr3，权重本地化）
│   │   ├── billing.py          # 计费纯函数（免费时长、进位、封顶、跨天）
│   │   ├── captcha.py          # 图片验证码绘制
│   │   └── response.py         # 统一 Ajax 返回结构
│   ├── management/commands/init_demo.py   # 初始化演示数据
│   └── tests.py                # 计费 / 表单 / 权限单元测试
├── templates/                  # 母版 + 子页面模板
│   ├── base.html
│   ├── login.html
│   ├── dashboard.html
│   ├── vehicle/  card/  parking/  record/  anomaly/
│   └── config.html
├── static/
│   ├── css/app.css
│   ├── js/ (app.js / vehicle.js / card.js / scan.js / dashboard.js)
│   └── vendor/ (bootstrap 5.3.3、echarts 5.5.0 本地文件)
├── media/                      # 抓拍图、车辆照片（运行后生成）
└── models/.hyperlpr3/          # 车牌识别 ONNX 权重（离线）
```

---

## 四、快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 配置数据库

默认使用 MySQL 8.0（`parking/settings.py` 中通过环境变量读取）：

```text
MYSQL_DATABASE=parking_db
MYSQL_USER=root
MYSQL_PASSWORD=你的密码
MYSQL_HOST=127.0.0.1
MYSQL_PORT=3307
```

先创建数据库：

```sql
CREATE DATABASE parking_db DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```

> 若暂时没有 MySQL，可用 SQLite 快速体验：设置环境变量 `USE_SQLITE=1`。

### 3. 迁移与初始化演示数据

```bash
python manage.py migrate
python manage.py init_demo          # 生成账号、车场、车辆、月卡、历史记录
```

### 4. 启动

```bash
python manage.py runserver 127.0.0.1:8000
```

浏览器访问 <http://127.0.0.1:8000/login/>，**必须使用 127.0.0.1 而不是 localhost / IP**，浏览器才允许调用摄像头。

> 摄像头抓拍需要真实车牌照片；识别引擎失效或低于置信度阈值时会自动引导人工确认车牌，业务不中断。

### 5. 运行测试

```bash
python manage.py test core
```

---

## 五、接口与交互约定

1. 所有 Ajax 接口统一返回 `{"status": true/false, "data": ..., "error": ...}`
2. 表单校验失败返回字段级错误 `{"errors": {"字段": ["消息"]}}`，前端在对应输入框下方显示
3. 新增/编辑使用弹窗 + Ajax，成功后局部刷新列表，不整页跳转
4. 业务错误统一走 HTTP 200 + `status=false`，前端不会拿到 500
5. 识别逻辑封装在 `core/utils/plate.py`，计费逻辑封装在 `core/utils/billing.py`（纯函数），视图层不写死规则
6. 识别阈值、免费时长、单价、封顶金额写入 `settings.PARKING` 与 `BillingRule` 数据表

主要路由：

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/login/` `/captcha/` `/logout/` | 登录、验证码、注销 |
| GET | `/dashboard/` `/api/dashboard/` | 看板页面 / 聚合数据 |
| GET | `/vehicles/` `/vehicles/table/` | 车辆列表 / 局部刷新片段 |
| POST | `/api/vehicles/save/` `/api/vehicles/delete/` | 车辆新增编辑 / 删除 |
| GET/POST | `/cards/` `/api/cards/save/` `/api/cards/import/` | 月卡管理 / 导入 |
| GET/POST | `/parking/entry/` `/api/parking/entry/` | 进场页面 / 识别接口 |
| GET/POST | `/parking/exit/` `/api/parking/exit/` | 出场页面 / 结算接口 |
| GET | `/records/` `/records/export/` | 记录台账 / 导出 Excel |
| GET/POST | `/anomalies/` `/api/anomalies/handle/` | 异常台账 / 标记处理 |
| GET/POST | `/config/` `/api/config/rule/` `/api/config/lot/` | 系统配置（仅管理员） |

---

## 六、计费规则说明

以默认规则（免费 15 分钟、首小时 5 元、后续 2 元/小时、15 分钟进位、单日封顶 30 元）为例：

| 停车时长 | 计算过程 | 应收 |
| --- | --- | --- |
| 15 分钟 | 免费时长内 | 0.00 元 |
| 16 分钟 | 1 分钟进位为 15 分钟，按首小时计 | 5.00 元 |
| 1 小时 45 分钟 | 扣除免费 15 分钟 → 90 分钟 → 首小时 5 + 后续 1 | 6.00 元 |
| 2 小时 15 分钟 | 扣除免费 15 分钟 → 120 分钟 → 首小时 5 + 后续 4 × 0.5 | 7.00 元 |
| 15 小时 | 首日金额超过封顶 | 30.00 元 |
| 20:00 入场、次日 02:00 出场 | 第一天 4 小时 + 第二天 2 小时分别计算 | 17.50 元 |

月卡车辆在有效期内出场直接记“月卡”状态，金额 0 元。

---

## 七、常见问题

- **无法打开摄像头**：请确认地址是 `http://127.0.0.1:8000`，并在浏览器地址栏允许摄像头权限。
- **识别不到车牌**：合成图或模糊照片识别率低，请使用真实车头照片；也可点击“人工录入”直接完成业务。
- **页面样式全丢**：确认 `static/vendor` 下 Bootstrap、ECharts 文件存在（已随仓库提交，无需联网）。
- **数据为空**：执行 `python manage.py init_demo` 生成演示数据，`--reset` 可清空业务数据后重建。

---

## 八、作者

- 姓名：方圣军
- 学号：24071120517
- 班级：人工智能 05
