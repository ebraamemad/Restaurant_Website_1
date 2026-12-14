# Restaurant Ordering System

نظام طلب إلكتروني لمطعم مبني بـ FastAPI. يعرض قائمة المنتجات مع الإضافات
(Addons)، ويسمح للزبون بتكوين سلة وإرسال الطلب عبر واتساب، مع لوحة إدارة
 كاملة لإدارة الأقسام والمنتجات والإضافات والطلبات والإعدادات.

هذا المشروع كان في الأصل نظامًا لمحل فاكهة (Fruit Store) ثم تم تحويله
تدريجيًا إلى نظام مطعم. راجع `PROJECT_ARCHITECTURE.md` لتفاصيل البنية.

## المتطلبات

- Python 3.13.5 (انظر `.python-version`)
- PostgreSQL 14+ (طُوّر على PostgreSQL 17)

## الإعداد

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
alembic upgrade head
python -m app.seed_admin
uvicorn app.main:app --reload
```

## التشغيل باستخدام Docker

في التطوير المحلي، انسخ `.env.example` إلى `.env` واضبط بيانات PostgreSQL والأسرار.
لا يحتوي Docker image على `.env` ولا يشغّل migrations داخل عملية التطبيق، ولا
ينشئ حساب Admin تلقائيًا. خدمة `migrate` المنفصلة تُشغّل Alembic كـone-shot job
ويعتمد عليها `web`؛ لذلك لا يبدأ التطبيق إذا فشل الترحيل.
يُحفظ PostgreSQL في volume دائم، وملفات الرفع في volume منفصل.

```bash
docker compose up --build -d
docker compose run --rm --no-deps web python -m app.seed_admin
```

Compose لا ينشر المنفذ على المضيف. للوصول من المتصفح محليًا، أضف ربطًا مؤقتًا
`127.0.0.1:8000:8000` لخدمة `web` في التطوير فقط، ثم افتح
`http://127.0.0.1:8000`. لا تضف هذا الربط في الإنتاج؛ Coolify يوجّه الطلبات إلى
`web:8000` عبر شبكته الداخلية.

## النشر على Hostinger VPS باستخدام Coolify

الدليل التنفيذي المحدّث، بما يشمل الإعداد من الصفر والنسخ الاحتياطي والاستعادة،
موجود في [HOSTINGER_DEPLOYMENT.md](./HOSTINGER_DEPLOYMENT.md).

هذه الخطوات تجهّز النشر ولا تستبدل النسخ الاحتياطي أو خطة التراجع. لا تنفّذ
migration قبل أخذ نسخة احتياطية ومراجعة migration المعلّقة على قاعدة الهدف.

1. في Coolify 4.7.10 أضف المستودع `ebraamemad/Restaurant_Website_1` كـ
   **Docker Compose**، واختر branch `v2-development`، وBase Directory جذر
   المستودع وDocker Compose Location `compose.yaml`.
2. أضف متغيرات الإنتاج في إعدادات Coolify (لا ترفع `.env` ولا تضع الأسرار في
   Git أو Docker image). المطلوب:
   - `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`.
   - `APP_SECRET_KEY`, `ADMIN_USERNAME`, `ADMIN_PASSWORD`.
   - `TRUSTED_HOSTS` بقائمة أسماء النطاقات المسموحة مفصولة بفواصل، مثل
     `orders.example.com,www.orders.example.com`. يحتفظ Compose بالأسماء
     الموجودة ويضيف `189-105-38-153.sslip.io` تلقائيًا.
   - `FORWARDED_ALLOW_IPS` بعنوان IP/CIDR فعلي للـproxy على الشبكة المشتركة مع
     التطبيق. لا تستخدم `*` أو تخمّن العنوان؛ طريقة التحقق موضحة في دليل النشر.
   - `APP_NAME` اختياري؛ و`VAPID_SUBJECT`, `VAPID_PRIVATE_KEY`,
     `VAPID_PUBLIC_KEY` اختيارية إذا أُريد تفعيل Web Push.
   - `LOG_LEVEL`, `LOG_FORMAT`, إعدادات `ADMIN_LOGIN_*`,
     `COOKIE_SAMESITE`, `PUSH_SEND_TIMEOUT_SECONDS` و
     `PUSH_ALLOWED_ENDPOINT_HOSTS` اختيارية ولها defaults في Compose.
3. أنشئ كلمات مرور PostgreSQL من أحرف URL-safe (مثل hexadecimal) لأن Compose
   يبني `DATABASE_URL` من متغيرات `POSTGRES_*`. ولّد المفتاح السري مثلًا عبر:

   ```bash
   python -c "import secrets; print(secrets.token_hex(32))"
   ```

4. قاعدة PostgreSQL هي خدمة خاصة داخل Compose وليست منشورة على منفذ عام. حجم
   بياناتها محفوظ في `postgres_data`، والملفات المرفوعة في `restaurant_uploads`.
   خدمة `uploads_permissions` تهيئ ملكية volume الرفع للمستخدم غير root عند
   بدء المجموعة ولا تحذف الملفات. لا تحذف هذه volumes عند إعادة النشر. احتفظ
   بنسخ PostgreSQL خارج VPS أيضًا؛ الـvolume ليس نسخة احتياطية.
5. قبل تشغيل إصدار جديد، راجع migration وخذ نسخة احتياطية. Compose يشغّل خدمة
   `migrate` المنفصلة كـone-shot job قبل `web`؛ لا يشغّل التطبيق Alembic بنفسه.
   في التشغيل اليدوي المرحلي، بعد توفر image وتشغيل `db`:

   ```bash
   docker compose up --build migrate
   docker compose run --rm --no-deps migrate python -m alembic current
   ```

   Alembic يستخدم PostgreSQL advisory lock لمنع تشغيل migrations متزامنة من
   هذا المشروع. لا تشغّل الأمر يدويًا بالتوازي مع أي release/deploy آخر. فشل
   مهمة `migrate` يمنع Compose من بدء `web`. عند أول نشر فقط، أنشئ حساب الإدارة
   وإعدادات المطعم بعد migration وقبل فتح الموقع:

   ```bash
   docker compose run --rm --no-deps web python -m app.seed_admin
   ```

   تشغيل `seed_admin` لاحقًا لا يغيّر كلمة مرور Admin موجود. التشغيل الافتراضي
   عملية Uvicorn واحدة. اتصال قاعدة البيانات محدود إلى 5 اتصالات في pool و5
   اتصالات overflow لكل process؛ ابدأ بنسخة تطبيق واحدة على VPS ذي 1 vCPU.
   محددات الطلبات ومحاولات الدخول في الذاكرة، لذلك لا تتوسع أفقيًا دون تصميم
   تخزين مشترك لها.
6. للنسخ الاحتياطي بصيغة PostgreSQL المخصصة، أنشئ مجلدًا محميًا وانفّذ من
   الخادم:

   ```bash
   mkdir -p backups
   docker compose exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc' > "backups/restaurant-$(date -u +%Y%m%dT%H%M%SZ).dump"
   pg_restore --list backups/restaurant-YYYYMMDDTHHMMSSZ.dump
   ```

   خزّن نسخة خارج VPS واختبر الاستعادة دوريًا على قاعدة منفصلة. للاستعادة
   الطارئة فقط: أوقف `web` وخذ نسخة من الحالة الحالية، ثم راجع اسم قاعدة الهدف
   قبل تنفيذ الأمر التالي؛ `--clean` يحذف الكائنات الحالية قبل الاستبدال:

   ```bash
   docker compose stop web
   docker compose exec -T db sh -c 'pg_restore --exit-on-error --clean --if-exists --no-owner -U "$POSTGRES_USER" -d "$POSTGRES_DB"' < backups/restaurant-YYYYMMDDTHHMMSSZ.dump
   docker compose start web
   ```
7. التراجع إلى image أقدم آمن فقط إذا كان مخطط قاعدة البيانات متوافقًا معها.
   لا تعتبر `alembic downgrade` استعادةً للبيانات: بعض migrations تحذف بيانات
   أو جداول ولا يعيدها downgrade. عند عدم التوافق، أوقف الكتابة واستعد نسخة
   ما قبل migration إلى قاعدة منفصلة، تحقق منها، ثم وجّه التطبيق إليها وفق
   خطة صيانة.
8. وجّه DNS من النطاق إلى عنوان VPS، وتأكد من سماح الجدار الناري بمنفذي 80 و443.
   في Coolify أضف Domain لخدمة `web` على المنفذ الداخلي `8000` ودع proxy
   الافتراضي يصدر HTTPS. أبقِ `COOKIE_SECURE=true`. الموقع والـAPI من نفس
   الأصل ولا يحتاجان CORS مفتوحًا؛ `TRUSTED_HOSTS` يقيّد Host header.
9. تحقق من حالة الحاويات والسجلات، ثم اختبر `https://النطاق/health` و
   `/ready`، الصفحة الرئيسية، تسجيل الدخول، المنتجات والملفات الثابتة. `/ready`
   يفشل إذا تعذر PostgreSQL أو لم يكن Alembic revision عند head الخاص بالإصدار.

لإيقاف الحاويات:

```bash
docker compose down
```

ملف `.env` يحتوي على الأسرار المحلية ولا يُرفع إلى Git أبدًا. على الخادم
(Render أو VPS) اضبط نفس القيم كمتغيرات بيئة حقيقية —
`DATABASE_URL` من البيئة يتجاوز دائمًا ما في `.env`.

## لوحة الإدارة

```text
http://127.0.0.1:8000/admin/login
```

بيانات الدخول الافتراضية تأتي من `ADMIN_USERNAME` و`ADMIN_PASSWORD` في `.env`.

**قبل أي نشر حقيقي** راجع `SECURITY.md` — التطبيق بيرفض يشتغل في وضع
الإنتاج لو `APP_SECRET_KEY` أو `ADMIN_PASSWORD` قصروا أو لو
`COOKIE_SECURE=false`.

## واجهة الزبون

```text
http://127.0.0.1:8000/
```

## الفروع وقنوات الطلب (Phase 1)

كل طلب لازم يكون مربوط بفرع. إدارة الفروع من `/admin/branches`، وساعات
استقبال الطلبات من `/admin/settings`.

- `GET /api/branches` — الفروع المفعّلة بس (الافتراضي بيجي الأول).
- `GET /api/ordering-status` — استقبال الطلبات مفتوح ولا مقفول دلوقتي.
- `POST /orders` بقبول `branch_id` و`channel`:
  - `branch_id` اختياري في الطلب — لو مبعوتش، السيرفر بيرجعله الفرع
    الافتراضي. العمود `orders.branch_id` NOT NULL، فمفيش طلب بيتحفظ
    من غير فرع. الفرع المجهول أو المعطّل مرفوض بـ400.
  - `channel` قيمته `system` أو `whatsapp`. الاتنين بيخزنوا **نفس**
    صف الـ`Order`؛ الفرق إن `whatsapp` بيرجّع رابط تحويل بعد ما
    الطلب يبقى متحفظ فعلاً في الداتابيز، و`system` بيفتح صفحة تأكيد
    `/order/success`. السعر والتحقق من المنتجات بيبقى واحد في الاتنين.

ساعات استقبال الطلبات على مستوى المطعم كله (`ordering_open_time` /
`ordering_close_time`)، مش على مستوى الفرع. سيبها فاضية = مفتوح 24
ساعة. لو وقت الإغلاق أبكر من وقت الفتح، النظام بيفهم إن الراحة بتعدّي
نص الليل (18:00 → 02:00). ملاحظة: `working_hours` لسه نص للعرض بس،
مش بيتحقّق منه.

## WhatsApp للطلبات

الطلبات تستخدم WhatsApp Click to Chat فقط.

بعد حفظ الطلب في PostgreSQL، التطبيق ينشئ رسالة مفصلة ويرجع رابط `wa.me`
برقم واتساب المتجر المحفوظ في إعدادات المطعم. العميل يضغط إرسال الرسالة
بنفسه داخل واتساب. فتح الرابط أو مغادرته لا يغيّر حالة الطلب ولا يحذف الطلب.

مركز التسويق يدعم حملات Web Push فقط. لا توجد حملات واتساب جماعية تلقائية.

حملات التسويق لا تستخدم مزود WhatsApp أو إرسالًا تلقائيًا. تُرسل كإشعارات
Web Push إلى الاشتراكات النشطة فقط؛ ولا يعني قبول طلب الإرسال تأكيد وصول
الإشعار إلى جهاز العميل.

تاريخيًا، احتوت سلسلة Alembic على migration أضافت جداول وحقول إرسال
WhatsApp للحملات، ثم migration لاحقة أزالتها. تُحفظ ملفات migrations
القديمة لتبقى ترقية قواعد البيانات المنشأة بإصدارات سابقة ممكنة؛ لا يعني
وجودها أن التطبيق الحالي يعتمد على تلك الجداول أو يشغّل ذلك التكامل.

## تهجير قاعدة البيانات (Migrations)

```bash
.venv\Scripts\python.exe -m alembic upgrade head      # تطبيق كل التهجير
.venv\Scripts\python.exe -m alembic revision --autogenerate -m "description"
.venv\Scripts\python.exe -m alembic check              # هل الموديل بياخالف الداتابيز؟
```

الـhead الحالي هو `e9f3b7a1c2d4`، والسلسلة تتكون من 24 migration.

سلسلة التهجير أعيد تأسيسها عند `852de6ed0909` (البداية من الأول لآخر).
قاعدة بيانات موجودة بـrevision قديم محذوف (مثل `0003_quantity_numeric`)
محتاجة إعادة تهيئة، لأن السلسلة الجديدة مش متسلسلة معاها.

أدوات تشخيص للتهجير:

```bash
python -m tools.migration_report        # يطبع السلسلة
python -m tools.migration_conflicts     # تدوّر على تعارضات تكسر بناء جديد
python -m tools.schema_diff             # يقارن الموديل بالداتابيز
```

## الاختبارات

الاختبارات محتاجة **داتابيز اختبار منفصلة**، وبترفض تشتغل على أي
داتابيز اسمها مش فيه `_test` — عشان ما يمسحش بيانات حقيقية بالغلط.

```bash
copy .env.example .env
python -m tools.ensure_test_db          # ينشئ restaurant_store_test لو مش موجود
```

بعدين شغّل:

```bash
# PowerShell
$env:TEST_DATABASE_URL = "postgresql+psycopg://user:pass@localhost:5432/restaurant_store_test"
.venv\Scripts\python.exe -m pytest -q
```

كل جلسة اختبار بتعمل ترحيل الداتابيز من الصفر (`alembic upgrade head`)
وبتعمل rollback بعد كل test. يعني السرعة بطيئة شوية (بسبب bcrypt)،
بس دي أول مرة بنقدر نتأكد إن السلسلة بتتبني صح من الأول لآخر.

الملف `pytest.ini` بيخلي الـcollection من مجلد `tests/` بس — فيه
سكربتات قديمة في root بتستخدم داتابيز التطوير.

فحوصات النصوص:

```bash
python -m tools.text_hygiene --strict
```
