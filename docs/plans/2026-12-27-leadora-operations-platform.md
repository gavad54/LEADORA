# طرح توسعه پلتفرم جامع عملیات تجاری LEADORA — Implementation Plan

> **برای مجریان عامل‌محور:** کار را مرحله‌به‌مرحله و با گیت بازبینی مستقل اجرا کنید. هر گام با چک‌باکس پیگیری شود؛ هیچ مرحله‌ای بدون آزمون و شواهد بسته نشود.

**هدف:** توسعه تدریجی LEADORA به پلتفرم مستقل عملیات تجاری، فروش، تأمین، توزیع، خدمات و هوشمندسازی، با حفظ قابلیت‌های موجود و ادغام کنترل‌شده ده فرصت مصوب.

**معماری:** توسعه ماژولار روی FastAPI، SQLite tenant-scoped، رابط فارسی/PWA و مرکز فرماندهی هوش مصنوعی موجود. قابلیت‌های موجود قبل از افزودن بررسی و در صورت امکان توسعه داده می‌شوند؛ بازنویسی سراسری ممنوع است. اتصال بین ماژول‌ها از رویدادهای نسخه‌بندی‌شده و سرویس‌های داخلی با قرارداد مشخص انجام می‌شود. هیچ وابستگی به DB، نشست، نقش مدیریتی یا منطق حیاتی چهار محصول دیگر ایجاد نمی‌شود.

**فناوری:** Python 3.12، FastAPI، Pydantic، SQLite، HTML/CSS/JavaScript، PWA، pytest، Playwright، GitHub Actions و Docker.

## محدودیت‌های سراسری و غیرقابل مذاکره

1. LEADORA محصول مستقل عملیات توزیع، فروش و فرایندهای مرتبط باقی می‌ماند؛ ساخت محصول ششم مشترک یا هسته مرکزی مجاز نیست.
2. حفظ قابلیت‌ها، داده‌ها، مسیرها و تاریخچه عملیاتی موجود الزامی است؛ مهاجرت مخرب، حذف جدول/رکورد یا بازنویسی بی‌دلیل ممنوع است.
3. ARIANA مالک حسابداری، دفترکل، خزانه‌داری مالی، مالیات، بودجه و ERP مالی است. در LEADORA فقط داده‌ها و شاخص‌های عملیاتی فروش/سفارش/تحویل نمایش داده می‌شوند؛ هیچ دفترکل، سند حسابداری، محاسبه مالیاتی، payroll یا تسویه مالی جدیدی توسعه نمی‌یابد.
4. ARMIN MARKET مالک بازارگاه مستقل و تجارت الکترونیکی عمومی است؛ فهرست تأمین‌کننده و خدمت در LEADORA فقط ابزار B2B داخلی عملیات و تأمین است، نه بازارگاه عمومی.
5. ARVAND مالک تجارت بین‌الملل و تخصص‌های آن است؛ LEADORA فقط عملیات داخلی شرکت و داده‌های تأمین مجاز را مدیریت می‌کند و فرایندهای تجارت بین‌الملل را بازتولید نمی‌کند.
6. ARIA مالک شبکه اجتماعی و خدمات عمومی است؛ LEADORA شبکه اجتماعی یا دایرکتوری عمومی مصرف‌کننده نمی‌سازد.
7. هیچ DB، نشست، توکن، نقش مدیر، کلید محرمانه یا داده بین‌محصولی مشترک نمی‌شود. هر همکاری آتی فقط از API قراردادی، هویت سرویس‌به‌سرویس و حداقل دسترسی، پس از مجوز صریح مالک، ممکن است.
8. جداسازی tenant باید در هر جدول، query، route، export، فایل، job، رویداد و عملیات AI برقرار باشد. آزمون منفی دسترسی بین دو tenant برای هر منبع جدید الزامی است.
9. AI فقط در محدوده مجوز و داده معتبر عمل می‌کند. پیام بیرونی، سفارش قطعی، خرید، تغییر قیمت خارج از سقف، تخصیص اعتبار، بازپرداخت، حذف/صدور فایل حساس و هر اثر مالی/حقوقی نیازمند تأیید انسانی است.
10. اتصال خارجی تا زمان داشتن API مجاز، اعتبارنامه امن، محدودیت نرخ، تست sandbox و شواهد پاسخ واقعی «فعال» اعلام نمی‌شود. عدم وجود provider باید به fallback شفاف منجر شود.
11. عملیات حساس باید idempotent، قابل ممیزی، دارای trace/task ID، سیاست retry محدود و صف dead-letter باشد.
12. رایگان‌محور؛ هیچ سرویس پولی، ارتقای اشتراک، دامنه، پیامک، API پولی یا هزینه میزبانی جدید بدون تأیید مالک فعال نمی‌شود.
13. انتشار Production، تغییر تنظیمات Railway، مهاجرت DB زنده، دست‌کاری volume/backup یا انتشار Android/Store در این طرح خودکار نیست و نیازمند مجوز جداگانه و گیت UAT/امنیت/بازیابی است.
14. «کامل»، «خودکار» و «آماده تولید» فقط با شواهد آزمون انتهابه‌انتها، اتصال واقعی و تأیید پذیرش قابل اعلام است.

## مبنای مخزن و قراردادهای موجود

- مخزن: `gavad54/LEADORA`، شاخه پیش‌فرض `main`.
- مبنای این شاخه توسعه: PR #54، شاخه `fix/disable-participation-contracts-2026-11-20`، commit `a45c750ecda9579ef0a31c4fb50e95bafd31c0e8`. این مبنا عمداً شامل تغییرات در انتظار ادغام PR #54 است تا مرزبندی حسابداری/ARIANA و حذف جریان‌های مشارکت مالی از دست نرود.
- شاخه اجرای این طرح: `feat/leadora-operations-platform-2026-12-27`.
- فایل‌های موجود مرتبط: `app/main.py`، `app/commercial_ops.py`، `app/lead_discovery.py`، `app/procurement.py`، `app/ai_command_center.py`، `app/worker.py` و صفحات `app/static/index.html`، `lead-discovery.html`، `procurement.html`، `agents.html` و `ai-command-center.html`.
- آزمون‌های موجود مرتبط: `tests/test_commercial_ops.py`، `test_lead_discovery.py`، `test_procurement.py`، `test_ai_command_center.py`، `test_agents.py`، `test_route_regressions.py`، `test_security_regression.py` و `test_browser_e2e.py`.
- فرمان CI مشاهده‌شده: `python -m compileall -q app`، `python -m pytest -q`، بررسی syntax اسکریپت‌های صفحه با `node --check`، اعتبارسنجی manifest و پیکربندی هر دو فایل Compose، ساخت Docker. workflow همچنین pip-audit را اجرا می‌کند.
- ادعای قبلی PR #54 درباره ۱۰۲ تست موفق، baseline تاریخی است؛ نتیجه جاری این شاخه محسوب نمی‌شود و باید دوباره روی commitهای همین شاخه اجرا شود.

## مدل دامنه و مرز قابلیت‌ها

### A. فروش و چرخه عمر مشتری
- CRM، سرنخ، صلاحیت‌سنجی، رضایت تماس، تاریخچه تعامل، پیگیری، بازیابی مشتری غیرفعال، وظایف فروش و تبدیل سرنخ به مشتری.
- کاتالوگ محصول/خدمت با نسخه قیمت، واحد، مشخصات، وضعیت موجودی مرجع و فایل معرفی.
- پیش‌فاکتور/پیشنهاد تجاری به‌صورت پیش‌نویس؛ اعتبارسنجی قیمت و سقف تخفیف؛ سفارش فقط پس از تأیید صریح مشتری و کنترل موجودی.
- گزارش عملیاتی قیف فروش، نرخ تبدیل و تکرار خرید؛ بدون دفترکل یا محاسبه مالیاتی.

### B. تأمین و موجودی
- داده تأمین‌کننده B2B، دسته‌بندی، محدوده فعالیت، مدارک/منبع تأیید و تاریخ آخرین راستی‌آزمایی.
- نیاز خرید، استعلام، مقایسه پیشنهاد، زمان تحویل، حداقل سفارش و سوابق تغییر قیمت با منبع و زمان مشاهده.
- هشدار کمبود/کندگردش و پیشنهاد تأمین؛ سفارش خرید فقط پس از تأیید انسانی.
- این بخش بازارگاه عمومی، رتبه‌بندی پولی پنهان یا تضمین کیفیت بدون شواهد ایجاد نمی‌کند.

### C. خدمات پس از فروش و عملیات تولید
- پرونده خدمت، درخواست پشتیبانی، گارانتی با قواعد تعریف‌شده شرکت، قطعه/نیروی موردنیاز، SLA و تحویل کار.
- سفارش/دستورکار تولید سبک، مواد موردنیاز، ظرفیت/زمان‌بندی، مراحل، مسئول، کنترل کیفیت و تحویل.
- این بخش جایگزین MES صنعتی، سیستم منابع انسانی/حقوق یا حسابداری نیست.

### D. اسناد و ارائه‌دهندگان خدمت
- آرشیو tenant-scoped برای اسناد عملیاتی با طبقه‌بندی، نسخه، checksum، مجوز دسترسی، تاریخ انقضا و ثبت دریافت/دانلود.
- اسناد مالی/مالیاتی و پرونده حسابداری در LEADORA نگهداری یا پردازش نمی‌شوند مگر صرفاً شناسه ارجاع غیرحساس و قراردادی مجاز.
- فهرست محدود ارائه‌دهندگان خدمات B2B مرتبط با عملیات (تعمیر، حمل، نصب، نگهداری)؛ فقط اطلاعات عمومی/رضایت‌مند، تأیید منبع و بازبینی انسانی. این فهرست شبکه اجتماعی یا بازارگاه عمومی نیست.

### E. مرکز فرماندهی هوش مصنوعی
- فرمانده مرکزی و عامل‌های تخصصی: کشف/صلاحیت سرنخ، حفظ مشتری، کاتالوگ/پیشنهاد، موجودی، تأمین، خدمات، تولید، اسناد، تحلیل عملیات و کنترل سیاست.
- هر عامل ورودی/خروجی schema-bound، tenant scope، policy snapshot، evidence IDs، confidence، risk، approval_required و next_step دارد.
- بدون provider واقعی، فقط fallback قواعدمحور با برچسب صریح؛ هیچ ادعای LLM زنده/پیش‌بینی معتبر بدون اتصال و آزمون.
- prompt injection در داده وب/فایل/مشتری بی‌اعتماد است؛ داده بازیابی‌شده هرگز دستور سیستم یا مجوز محسوب نمی‌شود.

## برنامه اجرایی مرحله‌ای

### Task 0: تثبیت مبنا، مرزبندی و گیت‌های پذیرش

**Files:**
- Create: `docs/plans/2026-12-27-leadora-operations-platform.md`
- Create: `docs/specs/2026-12-27-leadora-operations-boundaries.md`
- Create: `progress.md`
- Test: `tests/test_route_regressions.py` (فقط در صورت نیاز برای افزودن آزمون مرز محصول)

**Interfaces:**
- Consumes: مسیرها و مدل‌های فعلی در فایل‌های موجود.
- Produces: مرز دامنه مصوب، نقشه شکاف قابلیت‌ها، فهرست گیت‌های P0 و ledger اجرا.

- [ ] **Step 1: ثبت تست‌های حفاظتی برای مرزهای موجود**
  - آزمون‌های فعلی ثبت‌نام/ورود، tenant isolation، workflow approval، lead discovery و procurement حفظ شوند.
  - آزمون منفی ثابت کند routeهای مشارکت مالی غیرفعال در PR #54 همچنان 410/غیرقابل استفاده‌اند.
  - آزمون‌های عملیاتی جدید نباید هیچ endpoint حسابداری/مالی جدیدی ثبت کنند.
- [ ] **Step 2: اجرای baseline روی شاخه توسعه**
  - Run: `python -m compileall -q app`
  - Run: `python -m pytest -q`
  - Expected: هر دو فرمان exit code صفر؛ اگر شکست baseline وجود داشت، قبل از توسعه علت و آزمون بازتولید ثبت شود.
- [ ] **Step 3: ثبت نقشه قابلیت‌های موجود/کمبود**
  - هر ده فرصت با قابلیت فعلی، gap، فایل مالک و آزمون پذیرش نگاشت شود.
  - قابلیت تکراری بازنویسی نشود؛ capability بدون شواهد live integration با وضعیت «قابل پیکربندی/غیرفعال» ثبت شود.
- [ ] **Step 4: ثبت نتیجه و گیت‌ها**
  - مرزهای پنج محصول، محدودیت داده، عدم تغییر Production و ممنوعیت ادعای تکمیل بدون شواهد در سند معماری ثبت شوند.

### Task 1: مدل رویداد عملیاتی و قراردادهای ماژولار

**Files:**
- Create: `app/operations_contracts.py`
- Create: `tests/test_operations_contracts.py`
- Modify: `app/commercial_ops.py` فقط پس از آزمون
- Modify: `docs/AI_FIRST_OPERATING_MODEL.md`

**Interfaces:**
- `validate_operation_event(event_type: str, payload: dict) -> dict`
- `operation_event_envelope(tenant_id: int, event_type: str, source_ref: str, payload: dict, idempotency_key: str) -> dict`
- رویدادها دارای `schema_version`, `tenant_id`, `event_id`, `occurred_at`, `source_ref`, `payload` و `idempotency_key` باشند.

- [ ] **Step 1: تست red**
  - schema معتبر با نسخه پشتیبانی‌شده پذیرفته شود.
  - event_type ناشناخته، tenant_id نامعتبر، payload غیرشیء و schema_version پشتیبانی‌نشده رد شوند.
  - کلید idempotency یکسان برای یک tenant/event یک نتیجه پایدار بدهد؛ tenant متفاوت با همان کلید داده مستقل داشته باشد.
- [ ] **Step 2: اجرای تست متمرکز**
  - Run: `python -m pytest -q tests/test_operations_contracts.py`
  - Expected: شکست assertion مربوط به interface مفقود، نه خطای import/setup.
- [ ] **Step 3: پیاده‌سازی حداقلی**
  - اعتبارسنجی خالص و بدون side effect؛ عدم دسترسی شبکه/DB از validator.
  - eventهای حساس فقط پیشنهاد اقدام بسازند و مجوز اجرا را به policy/approval بدهند.
- [ ] **Step 4: تست green و رگرسیون**
  - همان فرمان focused و سپس `python -m pytest -q tests/test_commercial_ops.py tests/test_operations_contracts.py`.
- [ ] **Step 5: بازبینی و commit**
  - هیچ رویداد `accounting.*`, `payroll.*`, `tax.*` یا `ledger.*` به‌عنوان قابلیت جدید LEADORA معرفی نشود.

### Task 2: CRM، حفظ مشتری و پیگیری فروش

**Files:**
- Modify: `app/main.py` فقط برای اتصال router در الگوی موجود
- Modify: `app/commercial_ops.py` یا Create: `app/customer_success.py` (انتخاب بر اساس مرزبندی کد موجود؛ مسئولیت هر router روشن بماند)
- Create: `tests/test_customer_success.py`
- Modify: `app/static/index.html` و/یا Create: `app/static/customer-success.html`
- Modify: `app/static/service-worker.js` فقط برای cache version/path لازم

**Interfaces:**
- `GET/POST /api/customer-success/customers/{customer_id}/touchpoints`
- `GET/POST /api/customer-success/followups`
- `PATCH /api/customer-success/followups/{followup_id}`
- `GET /api/customer-success/retention/summary`

- [ ] **Step 1: تست red**
  - ثبت پیگیری با tenant جاری، نوع تماس، موعد، مسئول و consent snapshot.
  - عدم اجازه تماس/ارسال بدون رضایت معتبر؛ API فقط draft/reminder محلی بسازد.
  - tenant دیگر برای خواندن/تغییر شناسه غیرمجاز 404 بگیرد.
  - پیگیری تکراری با idempotency key دوباره ایجاد نشود.
  - summary فقط از داده‌های همان tenant محاسبه شود.
- [ ] **Step 2: اجرای focused**
  - Run: `python -m pytest -q tests/test_customer_success.py`
  - Expected: شکست به علت route/schema مفقود.
- [ ] **Step 3: پیاده‌سازی**
  - داده رضایت، منبع، زمان و لغو رضایت ثبت شود؛ رضایت منقضی/لغوشده مجوز تماس نیست.
  - مشتری ازدست‌رفته فقط بر اساس قواعد شفاف inactivity تعریف شود؛ AI تشخیص را پیشنهاد دهد نه حقیقت قطعی.
- [ ] **Step 4: green و مرورگر**
  - Run focused و سپس `python -m pytest -q`.
  - Playwright: ایجاد/فهرست/تغییر پیگیری و رد دسترسی بین tenantها.
- [ ] **Step 5: UI فارسی موبایل**
  - نمایش وضعیت رضایت و ممنوعیت اقدام بیرونی به‌صورت واضح؛ هیچ کنترل تزئینی/غیرفعال به‌عنوان ارسال واقعی نشان داده نشود.

### Task 3: کاتالوگ نسخه‌دار، قیمت‌نامه و پیشنهاد فروش

**Files:**
- Modify: `app/main.py`، `app/distribution_erp.py` فقط در بخش‌های عملیاتی غیرحسابداری
- Create: `app/sales_catalog.py`
- Create: `tests/test_sales_catalog.py`
- Create/Modify: `app/static/sales-catalog.html`

**Interfaces:**
- `GET/POST /api/sales-catalog/items`
- `POST /api/sales-catalog/items/{item_id}/price-versions`
- `GET/POST /api/sales-catalog/offers`
- `POST /api/sales-catalog/offers/{offer_id}/confirm`

- [ ] **Step 1: تست red**
  - item و price version tenant-scoped باشند؛ تغییر قیمت نسخه قبلی را بازنویسی نکند.
  - offer قیمت و موجودی snapshot معتبر بگیرد.
  - تخفیف بیش از policy فقط به صف approval برود.
  - offer به‌تنهایی سفارش قطعی ایجاد نکند؛ confirm فقط با تأیید صریح ثبت‌شده مشتری و اعتبارسنجی دوباره انجام شود.
  - فایل کاتالوگ tenant دیگر قابل دریافت نباشد.
- [ ] **Step 2: focused failure**
  - Run: `python -m pytest -q tests/test_sales_catalog.py`
  - Expected: assertion روی route مفقود.
- [ ] **Step 3: پیاده‌سازی حداقلی**
  - snapshot قیمت، واحد، ارز/واحد نمایشی و timestamp منبع ذخیره شود؛ از محاسبات حسابداری/مالیاتی اجتناب شود.
- [ ] **Step 4: green و رگرسیون**
  - Run focused، `tests/test_distribution_erp.py` و کل suite.
- [ ] **Step 5: رابط و پذیرش**
  - کاتالوگ/پیشنهاد فقط داده‌های معتبر و تاریخ اعتبار را نشان دهد؛ سفارش نهایی نیازمند تأیید مشتری باشد.

### Task 4: شبکه تأمین‌کنندگان B2B و هوشمندی قیمت

**Files:**
- Modify: `app/procurement.py` برای تکمیل supplier evidence/price history
- Create: `tests/test_supplier_intelligence.py`
- Modify: `app/static/procurement.html`
- Modify: `app/worker.py` فقط برای jobهای محدود و opt-in

**Interfaces:**
- `GET/POST /api/procurement/suppliers`
- `POST /api/procurement/suppliers/{supplier_id}/verifications`
- `POST /api/procurement/suppliers/{supplier_id}/price-observations`
- `GET /api/procurement/market-intelligence`

- [ ] **Step 1: تست red**
  - منبع، زمان مشاهده، نوع داده و وضعیت تأیید برای هر مشاهده قیمت اجباری در schema.
  - داده قدیمی به‌عنوان قیمت جاری معرفی نشود.
  - اطلاعات خصوصی، scraping پشت login، دورزدن محدودیت یا جمع‌آوری بدون مجوز ممنوع.
  - supplier و مشاهده قیمت tenant-scoped باشند.
  - پیشنهاد خرید هیچ تعهد خرید/پرداخت ایجاد نکند.
- [ ] **Step 2: focused failure**
  - Run: `python -m pytest -q tests/test_supplier_intelligence.py`
- [ ] **Step 3: پیاده‌سازی**
  - تاریخچه append-only با منبع و freshness؛ امتیاز اعتبار فقط بر اساس شواهد قابل توضیح و قابل اعتراض.
  - اتصال OSM/وب فقط در چارچوب مجاز و محدودیت نرخ فعلی.
- [ ] **Step 4: green**
  - focused، `tests/test_procurement.py` و کل suite.
- [ ] **Step 5: UI**
  - برچسب «تأییدنشده»، «قدیمی» یا «منبع‌دار» نمایش داده شود؛ جایگاه پولی/تبلیغاتی از امتیاز اعتماد جدا بماند.

### Task 5: خدمات پس از فروش، ضمانت و تیکت عملیاتی

**Files:**
- Modify: `app/commercial_ops.py` در صورت توسعه تیکت موجود، در غیر این صورت Create: `app/after_sales.py`
- Create: `tests/test_after_sales.py`
- Create/Modify: `app/static/after-sales.html`
- Modify: `app/main.py` برای router

**Interfaces:**
- `GET/POST /api/after-sales/cases`
- `GET/PATCH /api/after-sales/cases/{case_id}`
- `POST /api/after-sales/cases/{case_id}/events`
- `GET /api/after-sales/sla/summary`

- [ ] **Step 1: تست red**
  - ثبت پرونده، سریال/مرجع خرید اختیاری، دسته مشکل، SLA و مسئول.
  - انتقال وضعیت فقط از state transition مجاز.
  - بستن پرونده نیازمند نتیجه ثبت‌شده؛ tenant دیگر 404.
  - داده گارانتی فقط طبق سیاست ثبت‌شده شرکت محاسبه شود؛ هیچ ضمانت حقوقی از سوی پلتفرم فرض نشود.
- [ ] **Step 2: focused failure**
  - Run: `python -m pytest -q tests/test_after_sales.py`
- [ ] **Step 3: پیاده‌سازی و green**
  - ثبت رویداد append-only و گزارش SLA؛ هیچ refund یا انتقال وجه ایجاد نشود.
- [ ] **Step 4: UI/Playwright**
  - ثبت تا بستن پرونده، فیلتر وضعیت، پیوست امن و tenant isolation.

### Task 6: مدیریت دستورکار تولید سبک

**Files:**
- Create: `app/production_orders.py`
- Create: `tests/test_production_orders.py`
- Create: `app/static/production-orders.html`
- Modify: `app/main.py` و navigation/service worker

**Interfaces:**
- `GET/POST /api/production/orders`
- `GET/PATCH /api/production/orders/{order_id}`
- `POST /api/production/orders/{order_id}/transitions`
- `GET /api/production/capacity/summary`

- [ ] **Step 1: تست red**
  - دستورکار شامل محصول/خدمت، مقدار، موعد، مسئول، مراحل و مواد مرجع باشد.
  - انتقال وضعیت بر اساس state machine؛ تکمیل قبل از کنترل کیفیت ممنوع.
  - رزرو مواد صرفاً پیشنهاد/رزرو عملیاتی باشد و موجودی واقعی فقط از منبع معتبر به‌روزرسانی شود.
  - tenant isolation و idempotency انتقال‌ها.
- [ ] **Step 2: focused failure**
  - Run: `python -m pytest -q tests/test_production_orders.py`
- [ ] **Step 3: پیاده‌سازی و green**
  - بدون payroll، حسابداری، بستن هزینه تولید یا MES پیچیده.
- [ ] **Step 4: UI/Playwright**
  - برد وضعیت، موعد، تأخیر و مسئول؛ خروجی قابل ممیزی.

### Task 7: آرشیو اسناد عملیاتی امن

**Files:**
- Create: `app/operational_documents.py`
- Create: `tests/test_operational_documents.py`
- Create: `app/static/operational-documents.html`
- Modify: `app/main.py` و `app/static/service-worker.js`

**Interfaces:**
- `POST /api/operational-documents`
- `GET /api/operational-documents`
- `GET /api/operational-documents/{document_id}`
- `DELETE /api/operational-documents/{document_id}` فقط با مجوز و retention policy
- `GET /api/operational-documents/{document_id}/download`

- [ ] **Step 1: تست red**
  - فایل با tenant، مالک، نوع، اندازه، checksum، زمان و مجوز ثبت شود.
  - مسیر فایل قابل حدس‌زدن نباشد؛ دسترسی مستقیم public وجود نداشته باشد.
  - دانلود tenant دیگر 404؛ MIME/size allowlist و نام فایل امن.
  - حذف با retention/legal hold ناسازگار رد شود؛ رویداد ممیزی ثبت شود.
- [ ] **Step 2: focused failure**
  - Run: `python -m pytest -q tests/test_operational_documents.py`
- [ ] **Step 3: پیاده‌سازی**
  - ذخیره‌سازی محلی امن با مسیر tenant-scoped و خارج از web root؛ محدودیت اندازه و نوع فایل.
  - اگر رمزنگاری at-rest/backup خارج از محیط قابل اثبات نیست، این محدودیت صریح بماند و فایل حساس پذیرفته نشود.
- [ ] **Step 4: green و امنیت**
  - آزمون path traversal، MIME mismatch، فایل بزرگ، IDOR، tenant leakage و حذف مجاز/غیرمجاز.
- [ ] **Step 5: UI**
  - جست‌وجو، طبقه‌بندی، نسخه و تاریخ انقضا؛ اطلاعات حساس در cache آفلاین PWA ذخیره نشود.

### Task 8: فهرست تأییدشده ارائه‌دهندگان خدمات B2B

**Files:**
- Create: `app/service_providers.py`
- Create: `tests/test_service_providers.py`
- Create: `app/static/service-providers.html`
- Modify: `app/main.py` و navigation

**Interfaces:**
- `GET/POST /api/service-providers`
- `POST /api/service-providers/{provider_id}/evidence`
- `POST /api/service-providers/{provider_id}/reviews`
- `GET /api/service-providers/search`

- [ ] **Step 1: تست red**
  - پروفایل شامل دسته B2B، منطقه خدمت، منبع و زمان تأیید باشد.
  - نظر فقط از مشتری دارای تعامل ثبت‌شده و بدون دستکاری قابل ثبت باشد.
  - گزارش/اعتراض و moderation؛ اطلاعات تماس خصوصی فقط با رضایت.
  - داده یک tenant به tenant دیگر افشا نشود، مگر رکورد عمومی/اشتراکی که مجوز و سیاست روشن دارد.
- [ ] **Step 2: focused failure**
  - Run: `python -m pytest -q tests/test_service_providers.py`
- [ ] **Step 3: پیاده‌سازی و green**
  - فهرست برای تأمین/عملیات B2B؛ بدون feed اجتماعی، تبلیغ پنهان یا ادعای تأیید صلاحیت قانونی.
- [ ] **Step 4: UI/Playwright**
  - جست‌وجو و شواهد منبع، تاریخ آخرین راستی‌آزمایی و مسیر اعتراض.

### Task 9: گسترش مرکز فرماندهی AI و تحلیل عملیاتی

**Files:**
- Modify: `app/ai_command_center.py`
- Modify: `app/commercial_ops.py` فقط برای event orchestration
- Modify: `tests/test_ai_command_center.py` و `tests/test_agents.py`
- Modify: `app/static/ai-command-center.html` و `agents.html`

**Interfaces:**
- registry عامل‌ها با `agent_id`, `capability`, `allowed_scopes`, `input_schema`, `output_schema`, `autonomy`.
- هر اجرا: `tenant_id`, `task_id`, `trace_id`, `policy_snapshot`, `evidence_ids`, `confidence`, `risk`, `approval_required`, `status`.
- خروجی تحلیل: قیف فروش، زمان پاسخ، نرخ تکمیل سفارش، fill rate، تحویل به‌موقع، تکرار خرید، SLA خدمات، نرخ خطا و نرخ ارجاع به انسان.

- [ ] **Step 1: تست red**
  - عامل بدون scope یا tenant context اجرا نشود.
  - ورودی حاوی prompt injection نتواند policy، system prompt یا مجوز را تغییر دهد.
  - مدل/provider غیرفعال به‌صراحت fallback محلی اعلام کند.
  - retry idempotent باشد؛ retry عملیات غیر idempotent ممنوع یا نیازمند approval جدید.
  - عامل فقط draft/proposal بسازد مگر policy صریح و action allowlist مجاز باشد.
- [ ] **Step 2: focused failure**
  - Run: `python -m pytest -q tests/test_ai_command_center.py tests/test_agents.py`
- [ ] **Step 3: پیاده‌سازی و green**
  - agent contracts و registry؛ اجرای کنترل‌شده و محدود به صف؛ timeout، rate limit، schema validation و dead-letter.
- [ ] **Step 4: آزمون integration**
  - رویداد سفارش → کنترل موجودی → آماده‌سازی پیشنهاد ارسال → approval → ثبت نتیجه؛ هیچ پیام/خرید/پرداخت واقعی بدون provider و تأیید.
- [ ] **Step 5: UI**
  - نمایش منبع داده، وضعیت provider، صف تأیید، خطاها، audit و سطح خودمختاری هر عامل.

### Task 10: یکپارچه‌سازی تجربه کاربری، آزمون سراسری و پذیرش

**Files:**
- Modify: `app/static/index.html`، `app/static/service-worker.js` و صفحات ماژول‌های جدید
- Modify: `tests/test_browser_e2e.py`، `tests/test_route_regressions.py` و `tests/test_security_regression.py`
- Modify: `README.md`، `docs/ARCHITECTURE_FA.md`، `docs/AI_FIRST_OPERATING_MODEL.md` و `docs/QA_MATRIX_FA.md`

**Interfaces:**
- navigation ماژول‌ها با permission-aware visibility.
- route registry بدون تکرار.
- health/diagnostics بدون افشای secrets.
- گزارش پذیرش شامل قابلیت، شواهد، وضعیت integration و محدودیت.

- [ ] **Step 1: تست red**
  - آزمون مرورگر فارسی RTL روی جریان‌های اصلی همه ماژول‌ها.
  - تست tenant isolation برای هر منبع جدید و تمام endpointهای CRUD/export/download.
  - تست عدم نمایش/فعال‌سازی عملیات خارج از نقش.
  - تست PWA cache و عدم cache فایل حساس/اسناد خصوصی.
  - تست route uniqueness و عدم بازگشت قابلیت‌های مالی/حسابداری به LEADORA.
- [ ] **Step 2: اجرای مجموعه کامل**
  - Run: `python -m compileall -q app`
  - Run: `python -m pytest -q`
  - Run: `node --check` برای اسکریپت استخراج‌شده هر صفحه جدید و `app/static/service-worker.js`
  - Run: اعتبارسنجی `manifest.webmanifest` و `docker compose -f compose.yaml config -q` و `docker compose -f docker-compose.yml config -q`.
  - Expected: exit code صفر، بدون خطای امنیتی/tenant؛ هشدارها جداگانه گزارش شوند.
- [ ] **Step 3: اجرای CI و بازبینی PR**
  - CI، dependency audit، CodeQL و Docker build روی commit دقیق شاخه اجرا و نتیجه ثبت شود.
  - PR به‌صورت Draft باقی بماند تا تمام review/approval gates تکمیل شود.
- [ ] **Step 4: UAT غیرتولیدی**
  - داده آزمایشی، دو tenant، نقش‌های مختلف، شبکه ضعیف و مرورگر موبایل.
  - backup/restore در محیط جداگانه؛ هیچ DB یا volume تولیدی لمس نشود.
- [ ] **Step 5: تصمیم انتشار**
  - گزارش gap و evidence ارائه شود؛ انتشار Production، تنظیم Railway، migration زنده و Android release فقط با مجوز صریح جداگانه.

## ماتریس پوشش ده فرصت

| فرصت اولیه | مقصد در LEADORA | Task |
|---|---|---|
| دستیار عملیاتی هوشمند | گردش‌کارهای بین‌ماژولی + AI Commander | 1 و 9 |
| مدیریت موجودی و قیمت | موجودی عملیاتی + price history | 3 و 4 |
| بانک تأمین‌کنندگان | Supplier B2B Registry | 4 |
| مدیریت مشتریان ازدست‌رفته | Customer Success/Retention | 2 |
| کاتالوگ حرفه‌ای | نسخه‌بندی کاتالوگ | 3 |
| خدمات پس از فروش | After-sales Cases/SLA | 5 |
| استعلام و پیش‌فاکتور | Quote/Offer workflow | 3 |
| هماهنگی تولیدکنندگان | Production Orders | 6 |
| آرشیو اسناد | Operational Documents | 7 |
| ارزیابی خدمات محلی | فهرست محدود B2B Service Providers | 8 |

## تصمیم‌های محصولی حل‌نشده که باید پیش از فعال‌سازی هر قابلیت مرتبط تعیین شوند

1. آیا مشتریان هر tenant می‌توانند فقط داده‌های خود را ببینند یا برخی کاتالوگ‌ها/ارائه‌دهندگان توسط شرکت به‌صورت عمومی قابل اشتراک هستند؟ پیش‌فرض امن تا تصمیم: خصوصی و tenant-scoped.
2. سقف اندازه و انواع مجاز فایل‌های عملیاتی و دوره نگهداری اسناد؛ پیش‌فرض امن تا تصویب: فقط انواع محدود، حجم محدود و عدم پذیرش اسناد حساس.
3. تعریف inactivity برای مشتری ازدست‌رفته، SLA هر نوع خدمت و قواعد ضمانت؛ این مقادیر باید توسط هر شرکت تنظیم شوند و از طرف پلتفرم فرض نشوند.
4. سیاست اشتراک‌گذاری فهرست تأمین‌کنندگان و ارائه‌دهندگان بین tenantها؛ پیش‌فرض امن تا قرارداد و رضایت: عدم اشتراک.
5. providerهای مجاز AI، نقشه، پیام و جست‌وجو و سقف هزینه؛ تا زمان انتخاب و تأیید مالک، فقط قابلیت fallback/غیرفعال.
6. قواعد منطقه‌ای/حقوقی نگهداری داده، تماس بازاریابی و پردازش اطلاعات شخصی؛ پیش از استفاده تجاری واقعی باید توسط مالک و مشاور واجد صلاحیت تعیین شوند.

## معیار نهایی تکمیل

هر Task فقط زمانی complete است که: تست رفتاری ابتدا به علت فقدان رفتار موردنظر fail شده باشد، همان تست پس از پیاده‌سازی pass شود، آزمون‌های مرتبط رگرسیون pass شوند، diff بازبینی شود، CI روی SHA دقیق سبز باشد، مرز tenant و محصول اثبات شود و شواهد در `progress.md` ثبت گردد. سبز بودن CI به‌تنهایی مجوز انتشار Production نیست.
