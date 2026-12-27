# اجرای طرح توسعه LEADORA

طرح: `docs/plans/2026-12-27-leadora-operations-platform.md`  
مرز معماری: `docs/specs/2026-12-27-leadora-operations-boundaries.md`  
شاخه: `feat/leadora-operations-platform-2026-12-27`  
مبنای شاخه: `a45c750ecda9579ef0a31c4fb50e95bafd31c0e8` (head شاخه PR #54، برای حفظ تغییرات مرزبندی در انتظار ادغام)

## وضعیت کارها

- Task 0: اسناد طرح و مرزبندی ایجاد شدند؛ آزمون baseline روی SHA جدید هنوز باید اجرا و ثبت شود.
- Task 1: قرارداد پایه رویدادهای عملیاتی پیاده‌سازی شد؛ تست قرمز اولیه در CI با ModuleNotFoundError شکست خورد (ماژول هنوز وجود نداشت)، سپس app/operations_contracts.py اضافه شد. اجرای CI روی commit جدید در صف/در حال اجراست؛ تا سبزشدن، Task 1 بسته نیست.
- Task 2: شروع نشده.
- Task 3: شروع نشده.
- Task 4: شروع نشده.
- Task 5: شروع نشده.
- Task 6: شروع نشده.
- Task 7: شروع نشده.
- Task 8: شروع نشده.
- Task 9: شروع نشده.
- Task 10: شروع نشده.

## شواهد و تصمیمات

- 2026-12-27: مخزن `gavad54/LEADORA` و دسترسی push تأیید شد.
- 2026-12-27: PR #54 در زمان بررسی باز و Draft بود؛ head آن `a45c750ecda9579ef0a31c4fb50e95bafd31c0e8` بود. شاخه توسعه از همین head ساخته شد تا اصلاحات مرزبندی حسابداری/ARIANA حذف نشوند.
- 2026-12-27: طرح اجرایی و سند مرزبندی در دو commit مستنداتی جدا ثبت شدند.
- CI روی commit مستندات c2cf79e موفق شد. CI روی تست اولیه f592743 با شکست واقعی در collection به‌علت نبود app.operations_contracts متوقف شد. ماژول در commit 76edb52 اضافه شد؛ اجرای تازه GitHub Actions با run ID 52076218447 در حال اجرا/انتظار است و هنوز نتیجه نهایی ندارد.
- 2026-12-27: app/operations_contracts.py پیاده‌سازی شد؛ اعتبارسنجی schema v1، allowlist رویدادهای LEADORA، tenant_id مثبت، timestamp timezone-aware، payload JSON و event_id پایدار مبتنی بر tenant/type/source/idempotency key را فراهم می‌کند.
- هیچ تغییری در Production، Railway، secrets، volume یا داده زنده انجام نشده است.
- هیچ هزینه یا سرویس پولی ایجاد نشده است.

## قالب ثبت TDD برای هر رفتار

- Red command:
- Red exit/assertion:
- Green command:
- Green exit/assertion:
- Regression/integration:
- CI run + exact SHA:
- Review evidence:
- Remaining limitations:
