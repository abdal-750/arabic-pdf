"""Print known Arabic text to PDF, one file per font. All text is made up. usage: python tests/make_fixtures.py"""
import json
import pathlib
from concurrent.futures import ThreadPoolExecutor

from chrome import print_pdf

HERE = pathlib.Path(__file__).parent
FONTS = ["Segoe UI", "Arial", "Tahoma", "Times New Roman"]
LINES = [  # one printed line each; "ltr:" lines are laid out left to right
    "المكتبة أولاً: نفتح الأبواب للأطفال والكبار، ولا نغلق قبل المساء.",
    "كتب الطالب ملخصاً طويلاً، وكان سعيداً جداً ومستعداً لكل الأسئلة الصعبة.",
    "يُمنع الأكل في القاعة، وقد حدّد المعلّم وقتاً قصيراً ووزّع الأوراق.",
    "كتاباً واحداً أو سجلاً كاملاً، ثم حرفاً حرفاً حتى يُحفظ.",
    "أهم ملاحظة: غرف واسعة (حسب الزائر) تطل على البحر.",
    "بدأ الدرس في آذار 2025، وانتهى في نيسان 2026.",
    "ارتفع عدد الزوار نحو 80% خلال 45 يوماً، ثم وصل 1,250 زائراً.",
    "يستخدم الطلاب برنامج Open Studio في الرسم، ثم Blender للحركة.",
    "مدرسة «النور» (Al Noor) فيها 12 معلماً.",
    "1. الخطوة الأولى: قراءة الملخص",
    "2. الخطوة الثانية: مراجعة الأخطاء",
    "لون السماء #3A7BD5 ولون الليل #1C1C2E فقط.",
    "The school name (Al Noor) means light, and the garden is warm.",
    "مَدْرَسَةٌ جَدِيدَةٌ فِي المَدِينَةِ",
    "ltr:1. Blender يفتح الملف ثم يحفظ النسخة.",
    "ltr:2. يراجع الطلاب كل النسخ القديمة.",
    "الربيع) وقاعة KD Studio (رسم للأطفال",
    "ltr:المصدر الأول: Blender Studio",
    "ltr:Blender أصدر في 2025 نسخة جديدة",
    "المصدر: زيارة في 3 أيار 2026. KD: كتاب فقط. النور: لا كتاب.",
    "الرمادي #333333 والأزرق #3A7BD5.",
    "تعلّم سامر C++ و Python، ثم كتب م² في الجدول.",
    "شرح المعلم (node.js وأدواته) في درس [KD] [AB] القصير.",
    "يبدأ الدرس 12-05-2026 وينتهي ٣٥ يوماً بعده: ١٢٫٥ ساعة.",
    "الهاتف +963 والغرفة #12 والحرارة 5° والخصم 45%؟",
    "الآن للآخرين، والإجابة للأول، والأسئلة للأصدقاء.",
]
RULED = [["الكتاب", "السعر", "المدة"], ["قصص البحر", "200$", "5 أيام"],
         ["رحلات طويلة في الصحراء والجبال العالية", "450$", "شهر"], ["لون الغلاف", "#333333", "5–50"],
         ["النور (Al Noor)", "منذ 2011 (حسب OpenList)، 20 إلى 35 كتاباً في الرف", "كتابة في CMS ونشر المقالات، (RSS)، صور"]]
OPEN = [["القاعة", "صباحاً", "KD", "مساءً"], ["قاعة القراءة الكبيرة", "نعم", "لا", "لا"], ["قاعة الأطفال", "لا", "نعم", "لا"], ["المقهى", "نعم", "نعم", "لا"]]
WRAPPED = [["المادة", "الوصف", "الساعات"], ["العلوم", "تجارب بسيطة في المختبر مع شرح كل خطوة للطلاب الجدد", "4"], ["التاريخ", "قصص المدن القديمة", "2"]]
TWO = ["عن الحديقة: زرع الأهالي أشجار الليمون والزيتون قبل سنوات، واليوم يلعب الأطفال في ظلها كل مساء.",
       "عن النهر: يمر قرب السوق القديم، ويصل عرضه إلى 30 متراً في الربيع، ثم يهدأ في الصيف. يصطاد الناس فيه كل جمعة منذ 1950."]
THREE = ["هنا يبدأ العمود الأول، وهو يتحدث عن تاريخ المكتبة القديمة وعن الكتب النادرة التي جمعها أهل المدينة.",
         "أما العمود الثاني فيصف قاعات القراءة الواسعة، ومواعيد الزيارة، وطريقة استعارة الكتب للأطفال والكبار.",
         "وفي العمود الثالث نصائح للزوار: احضروا باكراً، واتركوا الحقائب عند المدخل، ولا تنسوا بطاقة العضوية."]
WRAP = "وصلت نسبة الحضور في المدرسة إلى نحو 80%، ومتوسط الدرس 45 دقيقة (في آذار 2026). ثم بدأت العطلة."
WIDTHS = range(150, 330, 15)
CSS = """@page{margin:15mm} p{margin:6pt 0} .grid{display:grid;break-inside:avoid} .pad div{padding:5px 0}
table{border-collapse:collapse;width:75%} td{border:1px solid #888;padding:5px;width:33%} .box{border:1px solid #888;break-inside:avoid}"""


def make(font):
    def grid(cells, columns, cls=""):
        return f"<div class='grid {cls}' style='grid-template-columns:{columns}'>" + "".join(f"<div>{c}</div>" for c in cells) + "</div>"
    html = f"<!doctype html><html lang=ar dir=rtl><meta charset=utf-8><style>{CSS} body{{font:12pt '{font}'}}</style>"
    html += "".join(f"<p dir={'ltr' if l.startswith('ltr:') else 'auto'}>{l.removeprefix('ltr:')}</p>" for l in LINES)
    html += grid(["<p>عنوان</p>" + c for c in TWO], "1fr 1fr;gap:30px") + "<p>نص بعد العمودين</p>"
    html += grid(sum(OPEN, []), "2fr 1fr 1fr 1fr") + "<p>نص بين الجدولين</p>"
    html += grid(sum(WRAPPED, []), "1fr 1.2fr 1fr;gap:0 40px", "pad") + "<p>نص قبل الأعمدة</p>"
    html += grid(THREE, "1fr 1fr 1fr;gap:28px") + "<p>نص بعد الأعمدة</p>"
    html += "<div class=box><p>نص قبل الجدول</p><table>" + "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in RULED) + "</table><p>نص بعد الجدول</p></div>"
    # narrow boxes of different widths, so the same sentence wraps at many places
    html += "".join(f"<p>#{w}</p><div style='width:{w}px'>{WRAP}</div>" for w in WIDTHS)
    print_pdf(html, HERE / (font.lower().replace(" ", "-") + ".pdf"))


if __name__ == "__main__":
    with ThreadPoolExecutor(2) as pool: list(pool.map(make, FONTS))
    between = ["نص بعد العمودين", "نص بين الجدولين", "نص قبل الأعمدة", "نص بعد الأعمدة", "نص قبل الجدول", "نص بعد الجدول"]
    expected = {"lines": [l.removeprefix("ltr:") for l in LINES] + between, "tables": OPEN + WRAPPED + RULED,
                "columns": TWO + THREE, "wrap": WRAP, "wraps": len(WIDTHS)}
    (HERE / "expected.json").write_text(json.dumps(expected, ensure_ascii=False, indent=1), encoding="utf8")
    print("made", len(FONTS), "PDFs")
