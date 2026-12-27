# مرز معماری و دامنه عملیات LEADORA

**وضعیت:** طراحی مصوب مالک؛ نسخه توسعه‌ای  
**تاریخ:** 2026-12-27  
**مخزن:** gavad54/LEADORA  
**شاخه:** feat/leadora-operations-platform-2026-12-27

## مأموریت محصول

LEADORA زیرساخت عملیاتی مستقل برای فروش، مشتری‌یابی، سفارش، موجودی، تأمین، توزیع، خدمات پس از فروش و هماهنگی تولید شرکت‌هاست. هدف آن کاهش اصطکاک عملیات روزمره، ایجاد داده قابل اتکا و خودکارسازی کنترل‌شده گردش کار است؛ نه تبدیل‌شدن به سیستم حسابداری، بازارگاه عمومی یا شبکه اجتماعی.

## نقشه مرز پنج محصول

| محصول | مالکیت دامنه | آنچه LEADORA انجام نمی‌دهد |
|---|---|---|
| ARVAND | تجارت بین‌الملل و تخصص‌های مرتبط | تجارت بین‌الملل، گمرک و عملیات صادرات/واردات را به‌عنوان محصول موازی نمی‌سازد |
| ARMIN MARKET | بازارگاه مستقل و تجارت الکترونیکی | بازارگاه عمومی خریدار/فروشنده یا checkout عمومی نمی‌سازد |
| ARIA | خدمات عمومی، شبکه اجتماعی و کسب‌وکارهای عمومی | شبکه اجتماعی، پیام‌رسان عمومی یا دایرکتوری عمومی مصرف‌کننده نمی‌سازد |
| LEADORA | عملیات توزیع، فروش و فرایندهای مرتبط | حسابداری/ERP مالی، مالیات، بودجه، payroll، تجارت بین‌الملل یا بازارگاه عمومی را مالک نمی‌شود |
| ARIANA | حسابداری، مالی، مالیات، بودجه و ERP | منطق مالی/دفترکل را در LEADORA تکرار نمی‌کند |

هیچ محصولی به پایگاه داده، نشست کاربر، دسترسی مدیر یا منطق حیاتی محصول دیگر دسترسی مستقیم ندارد. اتصال احتمالی آینده فقط از API قراردادی و احراز هویت سرویس‌به‌سرویس با حداقل دسترسی، پس از طراحی و مجوز جداگانه، مجاز است.

## اصول معماری

1. **Tenant-first:** تمام رکوردهای تجاری به tenant تعلق دارند؛ هر endpoint از هویت احراز‌شده tenant را استخراج می‌کند و tenant_id ورودی کاربر را به‌عنوان مجوز نمی‌پذیرد.
2. **Modular monolith در فاز فعلی:** ماژول‌های مستقل در یک برنامه FastAPI، با قرارداد روشن و بدون تقسیم زودهنگام به microservice. استخراج سرویس فقط با شواهد مقیاس و تصمیم معماری جدید.
3. **API-first و UI فارسی RTL:** هر قابلیت از API مستند و تست‌پذیر آغاز می‌شود؛ UI صرفاً از API مجاز استفاده می‌کند.
4. **Append-only evidence:** قیمت‌های مشاهده‌شده، تأییدها، تغییر وضعیت‌ها، تماس‌های رضایت‌مند و رویدادهای حساس تاریخچه قابل ممیزی دارند.
5. **Explicit state machines:** سفارش، پرونده خدمات و دستورکار تولید فقط از انتقال‌های مجاز وضعیت عبور می‌کنند.
6. **Idempotency:** retry یک درخواست حساس نباید سفارش، خرید، پیگیری یا رویداد تکراری بسازد.
7. **Approval by policy:** AI پیشنهاد می‌دهد؛ policy guard مجوز می‌دهد یا veto می‌کند؛ انسان استثناها و اقدامات دارای اثر بیرونی را تأیید می‌کند.
8. **Evidence-based AI:** منبع، زمان، scope و شناسه شواهد همراه هر پیشنهاد است؛ داده ناقص/کهن با برچسب مشخص نمایش داده می‌شود.
9. **Fail closed:** نبود tenant context، نقش، consent، منبع معتبر یا policy به رد/ارجاع منجر می‌شود؛ نه حدس و اجرای خودکار.
10. **Free-first:** قابلیت‌های هسته با کتابخانه‌های موجود و زیرساخت فعلی پیاده می‌شوند؛ provider پولی بدون تأیید مالک فعال نمی‌شود.

## نگاشت ده فرصت

| فرصت | ماژول/قابلیت |
|---|---|
| دستیار عملیاتی | event orchestration، task queue، AI Commander و approval queue |
| مدیریت موجودی و قیمت | stock alerts، price versioning و price observations منبع‌دار |
| بانک تأمین‌کنندگان | B2B supplier registry و evidence verification |
| مشتریان ازدست‌رفته | customer success، consent-aware follow-up و retention metrics |
| کاتالوگ | catalog item، versioned attributes و digital catalog |
| خدمات پس از فروش | case management، warranty policy، SLA و audit |
| استعلام/پیش‌فاکتور | quote/offer drafts، pricing policy و customer confirmation |
| هماهنگی تولید | lightweight production orders، routing، work stages و quality gate |
| آرشیو اسناد | private operational document vault و retention controls |
| ارزیابی خدمات محلی | محدود به provider directory برای خدمات B2B عملیاتی، با evidence و moderation |

## مدل داده پیشنهادی

جداول جدید باید با پیشوند/نام‌گذاری سازگار پروژه و ستون‌های مشترک tenant، creator، timestamps و status طراحی شوند. نام‌های دقیق جداول پس از بررسی migration/DDL موجود تعیین می‌شود تا schema تکراری ساخته نشود.

- CustomerSuccess: touchpoints, followups, consent snapshots, retention rules.
- SalesCatalog: catalog items, immutable price versions, offers, offer items, customer confirmations.
- SupplierIntelligence: supplier profiles, verification evidence, price observations, sourcing requests.
- AfterSales: cases, case events, warranty policy references, SLA events.
- Production: work orders, stages, material requirements, quality checks.
- OperationalDocuments: metadata, tenant-scoped storage key, checksum, retention state, access audit.
- ServiceProviders: provider profiles, evidence, verified interactions, moderation reports.
- Operations AI: agent registry, workflow tasks, policy snapshots, evidence references, approval decisions, dead-letter events.

## طبقه‌بندی داده و دسترسی

- **عمومی/منبع عمومی:** فقط داده‌ای که قانوناً عمومی و مجاز است؛ منبع و زمان مشاهده ثبت می‌شود.
- **داخلی tenant:** مشتری، قیمت اختصاصی، سفارش، تأمین، پرونده خدمت، دستورکار و سند عملیاتی؛ فقط اعضای همان tenant.
- **محرمانه:** اطلاعات تماس خصوصی، قراردادها، اسناد و پیوست‌ها؛ نیازمند scope و permission جداگانه، عدم cache عمومی و audit دسترسی.
- **ممنوع در LEADORA:** داده ورود/نشست محصولات دیگر، اطلاعات حسابداری/مالیاتی متعلق به ARIANA، داده خصوصی کاربران پلتفرم‌های دیگر و اطلاعات به‌دست‌آمده از scraping غیرمجاز.

## مرزهای خودکارسازی

| سطح | رفتار | نمونه |
|---|---|---|
| خودکار مجاز | کار داخلی، برگشت‌پذیر و کم‌ریسک | dedup، برچسب‌گذاری، یادآوری داخلی، محاسبه KPI عملیاتی |
| پیشنهاد/پیش‌نویس | تصمیم تجاری یا تماس بیرونی | draft offer، draft outreach، پیشنهاد خرید/تأمین، پیشنهاد route |
| نیازمند تأیید انسانی | تعهد، اثر بیرونی یا استثنا | تأیید سفارش، خرید، ارسال پیام، تغییر قیمت خارج policy، پذیرش مرجوعی |
| ممنوع برای AI | اقدام غیرمجاز/پرخطر یا خارج دامنه | انتقال پول، تغییر حسابداری/مالیات، دورزدن رضایت یا دسترسی، حذف سند دارای legal hold |

## الزامات امنیت و پایداری

- tenant isolation برای list/read/create/update/delete/export/download/job/event/AI.
- RBAC با deny-by-default و مجوز مستقل برای عملیات حساس.
- اعتبارسنجی ورودی با Pydantic؛ کنترل SSRF برای URLهای واردشده؛ allowlist نوع/اندازه فایل؛ جلوگیری از path traversal.
- secrets فقط در تنظیمات امن میزبان؛ هرگز در repo، log، prompt یا خروجی خطا.
- audit log برای تغییر وضعیت، approval، export، download، moderation و تنظیمات policy.
- idempotency key، bounded retry، dead-letter، timeout و rate limit.
- backup و restore قابل آزمون؛ آزمون روی محیط جداگانه و بدون لمس Production.
- PWA cache فقط برای assetهای عمومی؛ عدم cache اطلاعات خصوصی، مشتری، سفارش و سند.
- health/metrics بدون افشای شناسه حساس یا secret.
- CI، dependency audit، CodeQL، browser tests و Docker build قبل از ادعای تکمیل.

## وضعیت اتصال‌ها

OpenStreetMap/Overpass و منابع عمومی موجود فقط با محدودیت نرخ و شرایط استفاده مجاز قابل استفاده‌اند. هیچ اتصال زنده به نقشه‌های تجاری، پیامک، ایمیل، courier، درگاه پرداخت، CRM خارجی یا LLM تجاری فعال فرض نمی‌شود. هر provider جدید باید adapter، secret handling، sandbox test، idempotency، monitoring و consent/approval لازم را داشته باشد.

## عدم تغییرات مجاز در این فاز

- عدم merge خودکار PR #54 یا PR جدید.
- عدم deploy به Railway یا تغییر متغیر/secret/volume.
- عدم migration یا حذف/بازنویسی داده تولید.
- عدم خرید یا فعال‌سازی سرویس پولی.
- عدم انتشار APK یا release فروشگاهی.
- عدم اتصال مستقیم به سرویس‌ها/DB/نشست محصولات دیگر.

## معیار پذیرش

هر قابلیت فقط با آزمون red-green ثبت‌شده، تست tenant isolation، تست نقش/approval، تست failure/retry، UI/browser test، CI سبز روی SHA دقیق و evidence در progress ledger قابل قبول است. CI سبز به‌تنهایی مجوز production نیست.
