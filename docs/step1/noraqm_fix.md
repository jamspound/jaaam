# إصلاح العربية في Pillow عند غياب RAQM

## التغيير

- في `app/pipeline/thumbnail.py`، تستخدم `_thumbnail_font()` خط **Aref Ruqaa Bold** فقط عندما يكون `HAS_RAQM` مفعّلًا. عند غياب RAQM، تعود إلى `pil_font()` الموجودة؛ وهذه تختار `NotoSansArabic.ttf` للنص العربي قبل الرسم عبر `draw_text()`.
- في `app/core/text.py`، أضيف تحذير `logging` مرة واحدة إذا تعذر استيراد `arabic_reshaper` أو `bidi` في مسار العربية مع غياب RAQM.
- لم أغيّر `app/pipeline/captions.py`: استعمال Aref هناك مخصص لقياسات نصوص ASS/libass، وليس لمسار Pillow الذي يرسم الحروف. ومسارات Pillow الأخرى تستخدم `pil_font()` بالفعل.

## التحقق الفعلي

شغّلت `make_thumbnails()` نفسها على مصدر فيديو اختبار، مع فرض:

```python
app.core.text.HAS_RAQM = False
app.pipeline.thumbnail.HAS_RAQM = False
```

والنصوص كانت:

- [لحظة جامدة](noraqm_after_0.png)
- [ماتتوقعش اللي حصل](noraqm_after_1.png)
- [حياة واعمال](noraqm_after_2.png)
- [jamrig - العاب لايف](noraqm_after_3.png)

راجعت الصور الناتجة بصريًا. الكلمات العربية ظاهرة بحروف متصلة ومقروءة، ولا توجد مربعات `.notdef`. في الصورة المختلطة بقي `jamrig -` لاتينيًا من اليسار إلى اليمين، وظهرت العربية متصلة باتجاه RTL.

اختبار popup: `_popup_text()` و`_popup_metrics()` يعملان، و`build_ass()` يولّد مسار `CalloutAR` في ASS. هذا المسار يُرسم لاحقًا بواسطة libass، لذلك لم أطبّق عليه قاعدة خط Pillow.

مع RAQM مفعّل، أعاد `_thumbnail_font()` خط `('Aref Ruqaa', 'Bold')` مع `layout_engine=RAQM`؛ أي إن مظهر Aref الأصلي بقي كما هو.

### ثبات Latin

شغّلت نفس `make_thumbnails()`، بنفس مصدر الفيديو والإعدادات، من رأس GitHub السابق ومن الكود المعدّل مع نص `LATIN ONLY`:

- SHA-256 السابق: `94d37da563cb0a37c73b6b667519b2e5bd7a172811b9e2442c8803ad44d3c70f`
- SHA-256 بعد التعديل: `94d37da563cb0a37c73b6b667519b2e5bd7a172811b9e2442c8803ad44d3c70f`
- المقارنة الثنائية: مطابقة (`cmp` exit 0).

### وصفة الانحدار

شغّلت `docs/step1/regress_recipe.py`، وكانت مطابقة تمامًا لـ `docs/step1/regress_final.md`:

- الفيديو: `5a44d321df4c321240ec5404fa5496133212aef563781d2fa9a2c1100d1b03d1`
- `t0_5`: `e4f266fef6bc558ff4bfab4e88df76dc1be1ac42ad0625624864135bd99177e0`
- `t5_0`: `0fc7c2b775b07dc63e55032971c58761a4e42d3e646b87f76b0b61d321848e94`
- `t9_5`: `e1d1f626cb4f1ec73997c57a1d3d581490e712e7210588fb730ecb8382bdb31d`
- بيانات ffprobe: فيديو 1920×1080، `30/1`، 10 ثوانٍ؛ صوت 10 ثوانٍ؛ الحاوية 10 ثوانٍ.

## ما لم أتحقق منه

لم أشغّل تطبيق Windows أو واجهة Qt نفسها، ولم أتحقق من فيديو مستخدم حقيقي أو بيئة Windows التي لا تحتوي RAQM؛ الاختبار المحلي استخدم مسار الإنتاج الحقيقي ومصدر فيديو اختبار اصطناعيًا. كما لم أعدّل أو أختبر مسارات ASS/libass بصريًا لأن المشكلة تخص رسم Pillow فقط.
