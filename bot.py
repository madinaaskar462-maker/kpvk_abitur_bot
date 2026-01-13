import os
import csv
import io
import asyncio
import aiosqlite
import requests

from aiogram import Bot, Dispatcher, F
from aiogram.types import Message, CallbackQuery
from aiogram.utils.keyboard import InlineKeyboardBuilder

# ===================== ENV =====================
BOT_TOKEN = os.getenv("BOT_TOKEN")
ADMIN_IDS = {int(x) for x in os.getenv("ADMIN_IDS", "").split(",") if x.strip().isdigit()}
if not BOT_TOKEN:
    raise RuntimeError("BOT_TOKEN is not set. Add it in Render -> Environment variables.")

DB_PATH = "bot.db"

# Google Sheets CSV URL (Render -> Environment variable):
# GOOGLE_SHEET_CSV_URL = https://docs.google.com/spreadsheets/d/<ID>/export?format=csv&gid=0
GOOGLE_SHEET_CSV_URL = os.getenv("GOOGLE_SHEET_CSV_URL", "").strip()


# ===================== GOOGLE SHEETS ANNOUNCEMENTS =====================
# Таблица должна иметь заголовки:
# active | text_ru | text_kz | date
def fetch_announcements_from_sheets() -> list[dict]:
    if not GOOGLE_SHEET_CSV_URL:
        return []
    try:
        r = requests.get(GOOGLE_SHEET_CSV_URL, timeout=12)
        r.raise_for_status()
        content = r.content.decode("utf-8", errors="replace")
        reader = csv.DictReader(io.StringIO(content))
        items = []
        for row in reader:
            active = (row.get("active") or "").strip().upper()
            if active != "TRUE":
                continue
            text_ru = (row.get("text_ru") or "").strip()
            text_kz = (row.get("text_kz") or "").strip()
            date = (row.get("date") or "").strip()
            if text_ru or text_kz:
                items.append({"ru": text_ru, "kz": text_kz, "date": date})
        return items[:30]
    except Exception:
        return []


# ===================== TEXTS =====================
TEXTS = {
    "ru": {
        "choose_lang": "🌐 Выберите язык / Тілді таңдаңыз:",
        "menu": "Выберите раздел:",
        "start_welcome": "👋 Добро пожаловать в бот приёмной комиссии KPVK!",

        "docs_btn": "📄 Документы",
        "specs_btn": "🎓 Специальности",
        "ann_btn": "📢 Объявления",
        "contacts_btn": "☎️ Контакты",
        "stats_btn": "📊 Статистика",
        "change_lang": "🌐 Сменить язык",

        "back": "⬅️ Назад",
        "home": "🏠 Главное меню",

        "docs_title": "📄 Перечень документов для поступления:",
        "docs_text": (
            "1) Подлинник документа об образовании;\n"
            "2) Фотографии 3×4 см — 4 шт.;\n"
            "3) Медицинская справка форма № 075-У;\n"
            "4) Документ, удостоверяющий личность (для идентификации личности)."
        ),

        "ann_need_url": "⚠️ Объявления из Google Sheets не подключены (нет GOOGLE_SHEET_CSV_URL).",
        "ann_empty": "📢 Объявлений пока нет.",
        "ann_title": "📢 Объявления:",

        "specs_choose": "🎓 Выберите специальность:",
        "spec_duration": "⏳ Срок обучения:",
        "spec_subjects": "📌 Профильные предметы:",
        "spec_more": "ℹ️ Подробнее:",

        "contacts_title": "☎️ Контакты приёмной комиссии",
        "contacts_text": (
            "📍 Адрес: г.Костанай, проспект Кобланды батыра,3\n"
            "📞 Телефон: 8 (7142) 56-29-28\n"
            "✉️ Email: official@kpvk.edu.kz\n"
            "🕘 График: Пн–Сб 09:00–18:00 (перерыв 13:00–14:00)\n"
        ),

        "stats_title": "📊 Статистика",
        "no_rights": "⛔ Нет прав.",
        "notify_help": "Команда для рассылки (только админ):\n/notify Текст сообщения",
    },
    "kz": {
        "choose_lang": "🌐 Тілді таңдаңыз / Выберите язык:",
        "menu": "Бөлімді таңдаңыз:",
        "start_welcome": "👋 KPVK қабылдау комиссиясы ботына қош келдіңіз!",

        "docs_btn": "📄 Құжаттар",
        "specs_btn": "🎓 Мамандықтар",
        "ann_btn": "📢 Хабарландырулар",
        "contacts_btn": "☎️ Байланыс",
        "stats_btn": "📊 Статистика",
        "change_lang": "🌐 Тілді өзгерту",

        "back": "⬅️ Артқа",
        "home": "🏠 Басты мәзір",

        "docs_title": "📄 Құжаттар тізімі:",
        "docs_text": (
            "1) Білім туралы құжаттың түпнұсқасы;\n"
            "2) 3×4 өлшемді фотосурет — 4 дана;\n"
            "3) №075-У медициналық анықтама;\n"
            "4) Жеке басын куәландыратын құжат."
        ),

        "ann_need_url": "⚠️ Google Sheets қосылмаған (GOOGLE_SHEET_CSV_URL жоқ).",
        "ann_empty": "📢 Хабарландырулар әзірге жоқ.",
        "ann_title": "📢 Хабарландырулар:",

        "specs_choose": "🎓 Мамандықты таңдаңыз:",
        "spec_duration": "⏳ Оқу мерзімі:",
        "spec_subjects": "📌 Бейіндік пәндер:",
        "spec_more": "ℹ️ Толығырақ:",

        "contacts_title": "☎️ Қабылдау комиссиясының байланысы",
        "contacts_text": (
            "📍 Мекенжай: Қостанай қаласы,даңғылы Қобыланды батыр, 3 \n"
            "📞 Телефон: 8 (7142) 56-29-28\n"
            "✉️ Email: official@kpvk.edu.kz\n"
            "🕘 Кесте: Дс–Сб 09:00–18:00 (үзіліс 13:00–14:00)\n"
        ),

        "stats_title": "📊 Статистика",
        "no_rights": "⛔ Құқығыңыз жоқ.",
        "notify_help": "Барлығына жіберу (тек админ):\n/notify Хабарлама мәтіні",
    }
}


# ===================== 11 SPECIALTIES (RU + KZ) =====================
SPECIALTIES = {
    "07880100": {
        "ru_name": "Стандартизация, метрология и сертификация (по отраслям)",
        "kz_name": "Стандарттау, метрология және сертификаттау (салалар бойынша)",
        "ru_desc": "Контроль качества, нормативные документы, измерения и сертификация продукции/услуг.",
        "kz_desc": "Сапаны бақылау, нормативтік құжаттар, өлшеу және өнім/қызметті сертификаттау.",
        "duration_ru": "2 года 10 месяцев",
        "duration_kz": "2 жыл 10 ай",
        "subjects_osn": "Алгебра, Физика",
        "subjects_soo": "Алгебра и начала анализа, Физика",
    },
    "07210300": {
        "ru_name": "Хлебопекарное, макаронное и кондитерское производство",
        "kz_name": "Нан-тоқаш, макарон және кондитерлік өндіріс",
        "ru_desc": "Технология производства хлеба и кондитерских изделий, контроль сырья и качества.",
        "kz_desc": "Нан және кондитер өнімдерін өндіру технологиясы, шикізат пен сапаны бақылау.",
        "duration_ru": "3 года 10 месяцев",
        "duration_kz": "3 жыл 10 ай",
        "subjects_osn": "Химия, Биология",
        "subjects_soo": "Химия, Биология",
    },
    "06130100": {
        "ru_name": "Программное обеспечение (по видам)",
        "kz_name": "Бағдарламалық қамтамасыз ету (түрлері бойынша)",
        "ru_desc": "Разработка программ, баз данных и веб-решений, тестирование и сопровождение.",
        "kz_desc": "Бағдарламалар, дерекқор және веб-шешімдер әзірлеу, тестілеу және сүйемелдеу.",
        "duration_ru": "3 года 10 месяцев",
        "duration_kz": "3 жыл 10 ай",
        "subjects_osn": "Алгебра, Информатика",
        "subjects_soo": "Алгебра и начала анализа, Информатика",
    },
    "06120200": {
        "ru_name": "Системы информационной безопасности",
        "kz_name": "Ақпараттық қауіпсіздік жүйелері",
        "ru_desc": "Защита информации, настройка средств безопасности, анализ уязвимостей.",
        "kz_desc": "Ақпаратты қорғау, қауіпсіздік құралдарын баптау, осалдықтарды талдау.",
        "duration_ru": "3 года 10 месяцев",
        "duration_kz": "3 жыл 10 ай",
        "subjects_osn": "Алгебра, Информатика",
        "subjects_soo": "Алгебра и начала анализа, Информатика",
    },
    "07130200": {
        "ru_name": "Электроснабжение (по отраслям)",
        "kz_name": "Электрмен жабдықтау (салалар бойынша)",
        "ru_desc": "Монтаж и эксплуатация электрических сетей и оборудования, расчёты нагрузок.",
        "kz_desc": "Электр желілері мен жабдықтарын монтаждау және пайдалану, жүктемелерді есептеу.",
        "duration_ru": "2 года 10 месяцев",
        "duration_kz": "2 жыл 10 ай",
        "subjects_osn": "Алгебра, Физика",
        "subjects_soo": "Алгебра и начала анализа, Физика",
    },
    "07130700": {
        "ru_name": "ТО, ремонт и эксплуатация электромеханического оборудования",
        "kz_name": "Электромеханикалық жабдыққа қызмет көрсету, жөндеу және пайдалану",
        "ru_desc": "Диагностика и ремонт электромеханических систем, профилактика и обслуживание.",
        "kz_desc": "Электромеханикалық жүйелерді диагностикалау және жөндеу, профилактика және қызмет көрсету.",
        "duration_ru": "3 года 10 месяцев",
        "duration_kz": "3 жыл 10 ай",
        "subjects_osn": "Алгебра, Физика",
        "subjects_soo": "Алгебра и начала анализа, Информатика",
    },
    "07140100": {
        "ru_name": "Автоматизация и управление технологическими процессами (по профилю)",
        "kz_name": "Технологиялық процестерді автоматтандыру және басқару (бейін бойынша)",
        "ru_desc": "АСУ ТП, датчики, ПЛК, настройка и обслуживание систем автоматизации.",
        "kz_desc": "АСУ ТП, датчиктер, ПЛК, автоматтандыру жүйелерін баптау және қызмет көрсету.",
        "duration_ru": "3 года 10 месяцев",
        "duration_kz": "3 жыл 10 ай",
        "subjects_osn": "Алгебра, Физика",
        "subjects_soo": "Алгебра и начала анализа, Физика",
    },
    "04110100": {
        "ru_name": "Учет и аудит",
        "kz_name": "Есеп және аудит",
        "ru_desc": "Бухгалтерский учет, налоги, анализ, планирование, основы аудита.",
        "kz_desc": "Бухгалтерлік есеп, салық, талдау, жоспарлау, аудит негіздері.",
        "duration_ru": "2 года 10 месяцев",
        "duration_kz": "2 жыл 10 ай",
        "subjects_osn": "Алгебра, Информатика",
        "subjects_soo": "Алгебра и начала анализа, Информатика",
    },
    "07211200": {
        "ru_name": "Элеваторное, мукомольное, крупяное и комбикормовое производство",
        "kz_name": "Элеватор, ұн, жарма және құрамажем өндірісі",
        "ru_desc": "Организация зернопереработки, технологии хранения и переработки, контроль качества.",
        "kz_desc": "Астық өңдеу, сақтау/өңдеу технологиялары, сапаны бақылау.",
        "duration_ru": "3 года 10 месяцев",
        "duration_kz": "3 жыл 10 ай",
        "subjects_osn": "Биология, Химия",
        "subjects_soo": "Химия, Биология",
    },
    "07150100": {
        "ru_name": "Технология машиностроения (по видам)",
        "kz_name": "Машина жасау технологиясы (түрлері бойынша)",
        "ru_desc": "Техпроцессы, обработка деталей, сборка, контроль качества в машиностроении.",
        "kz_desc": "Техпроцестер, бөлшектерді өңдеу, құрастыру, сапаны бақылау.",
        "duration_ru": "3 года 10 месяцев",
        "duration_kz": "3 жыл 10 ай",
        "subjects_osn": "Алгебра, Физика",
        "subjects_soo": "Алгебра и начала анализа, Информатика",
    },
    "BAV011001": {
        "ru_name": "Прикладной бакалавр учета и аудита",
        "kz_name": "Есеп және аудит қолданбалы бакалавры",
        "ru_desc": "Углублённая подготовка по учёту и финансовому контролю (уточните детали в приёмной).",
        "kz_desc": "Есеп және қаржылық бақылау бойынша тереңдетілген дайындық (нақтылау үшін қабылдауға жүгініңіз).",
        "duration_ru": "10 месяцев (уточните)",
        "duration_kz": "10 ай (нақтылаңыз)",
        "subjects_osn": "Уточняется",
        "subjects_soo": "Уточняется",
    },
}

SPECIALTIES_ORDER = [
    "07880100",
    "07210300",
    "06130100",
    "06120200",
    "07130200",
    "07130700",
    "07140100",
    "04110100",
    "07211200",
    "07150100",
    "BAV011001",
]


# ===================== FAQ (free-text questions) =====================
def norm(s: str) -> str:
    s = (s or "").lower().strip()
    for ch in ["?", "!", ".", ",", ":", ";", "—", "-", "(", ")", "[", "]", "{", "}", "\"", "'"]:
        s = s.replace(ch, " ")
    while "  " in s:
        s = s.replace("  ", " ")
    return s

FAQ = [
    {
        "keys": ["как поступить", "как к вам поступить", "как поступить в kpvk", "поступление", "поступить"],
        "ru": (
            "📌 *Как поступить в KPVK*\n\n"
            "1️⃣ Выберите специальность (меню «Специальности»)\n"
            "2️⃣ Подготовьте документы (меню «Документы»)\n"
            "3️⃣ Подайте документы в приёмную комиссию\n\n"
            "Если нужно — откройте «Контакты» и уточните детали."
        ),
        "kz": (
            "📌 *KPVK-ке қалай түсуге болады*\n\n"
            "1️⃣ Мамандықты таңдаңыз («Мамандықтар»)\n"
            "2️⃣ Құжаттарды дайындаңыз («Құжаттар»)\n"
            "3️⃣ Құжаттарды қабылдау комиссиясына тапсырыңыз\n\n"
            "Қажет болса «Байланыс» бөлімінен нақтылаңыз."
        )
    },
    {
        "keys": ["какие документы", "документы", "что нужно для поступления", "құжат", "құжаттар"],
        "ru": "📄 Список документов есть в меню: *«Документы»*.",
        "kz": "📄 Құжаттар тізімі мәзірде: *«Құжаттар»*."
    },
    {
        "keys": ["специальности", "какие специальности", "мамандық", "мамандықтар", "на какие специальности"],
        "ru": "🎓 Список специальностей — в меню: *«Специальности»*.",
        "kz": "🎓 Мамандықтар тізімі — мәзірде: *«Мамандықтар»*."
    },
    {
        "keys": ["контакты", "телефон", "адрес", "почта", "байланыс", "мекенжай", "тел"],
        "ru": "☎️ Контакты — в меню: *«Контакты»*.",
        "kz": "☎️ Байланыс — мәзірде: *«Байланыс»*."
    },
    {
        "keys": ["график", "время работы", "когда работает", "жұмыс уақыты", "кесте"],
        "ru": "🕘 График работы указан в разделе *«Контакты»*.",
        "kz": "🕘 Жұмыс кестесі *«Байланыс»* бөлімінде көрсетілген."
    },
    {
        "keys": ["общежитие", "жатақхана", "есть ли общежитие", "жатақхана бар ма"],
        "ru": "🏠 Вопрос по общежитию уточняйте в приёмной комиссии. Откройте *«Контакты»* для связи.",
        "kz": "🏠 Жатақхана бойынша ақпаратты қабылдау комиссиясынан нақтылаңыз. *«Байланыс»* бөлімін ашыңыз."
    },
    {
        "keys": ["стоимость", "оплата", "платно", "ақы", "төлем", "бағасы"],
        "ru": "💳 По стоимости/оплате лучше уточнить в приёмной комиссии. Раздел *«Контакты»*.",
        "kz": "💳 Ақылы/төлем туралы қабылдау комиссиясынан нақтылаңыз. *«Байланыс»* бөлімі."
    },
]


# ===================== DB =====================
async def init_db():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            lang TEXT NOT NULL DEFAULT 'ru'
        )
        """)
        await db.commit()

async def ensure_user(user_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("INSERT OR IGNORE INTO users(user_id, lang) VALUES (?, 'ru')", (user_id,))
        await db.commit()

async def set_lang(user_id: int, lang: str):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("INSERT OR REPLACE INTO users (user_id, lang) VALUES (?, ?)", (user_id, lang))
        await db.commit()

async def get_lang(user_id: int) -> str:
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute("SELECT lang FROM users WHERE user_id = ?", (user_id,))
        row = await cur.fetchone()
        return row[0] if row else "ru"

async def get_stats():
    async with aiosqlite.connect(DB_PATH) as db:
        total = await (await db.execute("SELECT COUNT(*) FROM users")).fetchone()
        ru = await (await db.execute("SELECT COUNT(*) FROM users WHERE lang='ru'")).fetchone()
        kz = await (await db.execute("SELECT COUNT(*) FROM users WHERE lang='kz'")).fetchone()
        return total[0], ru[0], kz[0]

async def get_all_user_ids() -> list[int]:
    async with aiosqlite.connect(DB_PATH) as db:
        rows = await (await db.execute("SELECT user_id FROM users")).fetchall()
        return [r[0] for r in rows]


# ===================== Keyboards =====================
def lang_kb():
    kb = InlineKeyboardBuilder()
    kb.button(text="🇰🇿 Қазақша", callback_data="lang:kz")
    kb.button(text="🇷🇺 Русский", callback_data="lang:ru")
    kb.adjust(2)
    return kb.as_markup()

def main_kb(lang: str):
    t = TEXTS[lang]
    kb = InlineKeyboardBuilder()
    kb.button(text=t["docs_btn"], callback_data="docs")
    kb.button(text=t["specs_btn"], callback_data="specs")
    kb.button(text=t["ann_btn"], callback_data="ann")
    kb.button(text=t["contacts_btn"], callback_data="contacts")
    kb.button(text=t["stats_btn"], callback_data="stats")
    kb.button(text=t["change_lang"], callback_data="change_lang")
    kb.adjust(1)
    return kb.as_markup()

def back_home_kb(lang: str):
    t = TEXTS[lang]
    kb = InlineKeyboardBuilder()
    kb.button(text=t["back"], callback_data="home")
    kb.adjust(1)
    return kb.as_markup()

def specs_kb(lang: str):
    t = TEXTS[lang]
    kb = InlineKeyboardBuilder()
    for code in SPECIALTIES_ORDER:
        data = SPECIALTIES.get(code)
        if not data:
            continue
        name = data["kz_name"] if lang == "kz" else data["ru_name"]
        kb.button(text=f"{code} — {name}", callback_data=f"spec:{code}")
    kb.button(text=t["back"], callback_data="home")
    kb.adjust(1)
    return kb.as_markup()

def ann_kb(lang: str):
    t = TEXTS[lang]
    kb = InlineKeyboardBuilder()
    kb.button(text="🔄", callback_data="ann")
    kb.button(text=t["back"], callback_data="home")
    kb.adjust(2)
    return kb.as_markup()


# ===================== Bot =====================
dp = Dispatcher()

@dp.message(F.text.in_({"/start", "/menu"}))
async def start(message: Message):
    await ensure_user(message.from_user.id)
    await message.answer(TEXTS["ru"]["choose_lang"], reply_markup=lang_kb())

@dp.callback_query(F.data.startswith("lang:"))
async def choose_lang(call: CallbackQuery):
    lang = call.data.split(":")[1]
    await ensure_user(call.from_user.id)
    await set_lang(call.from_user.id, lang)
    await call.message.edit_text(
        f"{TEXTS[lang]['start_welcome']}\n\n{TEXTS[lang]['menu']}",
        reply_markup=main_kb(lang)
    )
    await call.answer()

@dp.callback_query(F.data == "change_lang")
async def change_lang(call: CallbackQuery):
    await call.message.edit_text(TEXTS["ru"]["choose_lang"], reply_markup=lang_kb())
    await call.answer()

@dp.callback_query(F.data == "home")
async def home(call: CallbackQuery):
    lang = await get_lang(call.from_user.id)
    await call.message.edit_text(TEXTS[lang]["menu"], reply_markup=main_kb(lang))
    await call.answer()

@dp.callback_query(F.data == "docs")
async def docs(call: CallbackQuery):
    lang = await get_lang(call.from_user.id)
    t = TEXTS[lang]
    text = f"*{t['docs_title']}*\n{t['docs_text']}"
    await call.message.edit_text(text, reply_markup=back_home_kb(lang), parse_mode="Markdown")
    await call.answer()

@dp.callback_query(F.data == "contacts")
async def contacts(call: CallbackQuery):
    lang = await get_lang(call.from_user.id)
    t = TEXTS[lang]
    text = f"*{t['contacts_title']}*\n\n{t['contacts_text']}"
    await call.message.edit_text(text, reply_markup=back_home_kb(lang), parse_mode="Markdown")
    await call.answer()

@dp.callback_query(F.data == "specs")
async def specs(call: CallbackQuery):
    lang = await get_lang(call.from_user.id)
    await call.message.edit_text(TEXTS[lang]["specs_choose"], reply_markup=specs_kb(lang))
    await call.answer()

@dp.callback_query(F.data.startswith("spec:"))
async def spec_detail(call: CallbackQuery):
    lang = await get_lang(call.from_user.id)
    t = TEXTS[lang]
    code = call.data.split(":", 1)[1]
    data = SPECIALTIES.get(code)

    if not data:
        await call.message.edit_text("Информация пока не добавлена.", reply_markup=back_home_kb(lang))
        await call.answer()
        return

    name = data["kz_name"] if lang == "kz" else data["ru_name"]
    desc = data["kz_desc"] if lang == "kz" else data["ru_desc"]
    duration = data["duration_kz"] if lang == "kz" else data["duration_ru"]

    text = (
        f"🎓 *{code} — {name}*\n\n"
        f"{t['spec_more']} {desc}\n\n"
        f"{t['spec_duration']} {duration}\n\n"
        f"{t['spec_subjects']}\n"
        f"• {'Негізгі орта' if lang=='kz' else 'Основное среднее'}: {data['subjects_osn']}\n"
        f"• {'Жалпы орта' if lang=='kz' else 'Среднее общее'}: {data['subjects_soo']}\n"
    )

    kb = InlineKeyboardBuilder()
    kb.button(text=TEXTS[lang]["specs_btn"], callback_data="specs")
    kb.button(text=TEXTS[lang]["home"], callback_data="home")
    kb.adjust(1)

    await call.message.edit_text(text, reply_markup=kb.as_markup(), parse_mode="Markdown")
    await call.answer()

@dp.callback_query(F.data == "ann")
async def announcements(call: CallbackQuery):
    lang = await get_lang(call.from_user.id)
    t = TEXTS[lang]

    if not GOOGLE_SHEET_CSV_URL:
        await call.message.edit_text(t["ann_need_url"], reply_markup=ann_kb(lang))
        await call.answer()
        return

    items = fetch_announcements_from_sheets()
    if not items:
        text = t["ann_empty"]
    else:
        parts = [t["ann_title"]]
        for it in items:
            msg = it.get(lang) or it.get("ru") or it.get("kz") or ""
            date = it.get("date", "")
            if date:
                parts.append(f"\n• {msg}\n  📅 {date}")
            else:
                parts.append(f"\n• {msg}")
        text = "\n".join(parts)

    await call.message.edit_text(text, reply_markup=ann_kb(lang))
    await call.answer()

@dp.callback_query(F.data == "stats")
async def stats(call: CallbackQuery):
    lang = await get_lang(call.from_user.id)
    t = TEXTS[lang]
    total, ru, kz = await get_stats()
    text = (
        f"*{t['stats_title']}*\n\n"
        f"👥 Всего пользователей: {total}\n"
        f"🇷🇺 RU: {ru}\n"
        f"🇰🇿 KZ: {kz}"
    )
    await call.message.edit_text(text, reply_markup=back_home_kb(lang), parse_mode="Markdown")
    await call.answer()

# ===================== Admin: notify all =====================
@dp.message(F.text.startswith("/notify"))
async def notify_all(message: Message):
    if message.from_user.id not in ADMIN_IDS:
        await message.answer(TEXTS["ru"]["no_rights"])
        return

    text = message.text.replace("/notify", "", 1).strip()
    if not text:
        await message.answer(TEXTS["ru"]["notify_help"])
        return

    user_ids = await get_all_user_ids()
    bot = message.bot
    sent = 0
    for uid in user_ids:
        try:
            await bot.send_message(uid, f"🔔 {text}")
            sent += 1
            await asyncio.sleep(0.03)
        except Exception:
            pass

    await message.answer(f"✅ Отправлено: {sent}")

# ===================== Free-text Q&A =====================
@dp.message(F.text)
async def handle_questions(message: Message):
    await ensure_user(message.from_user.id)
    lang = await get_lang(message.from_user.id)
    t = TEXTS[lang]
    txt = norm(message.text)

    # быстрые слова
    if txt in {"menu", "меню", "басты мәзір", "мәзір"}:
        await message.answer(t["menu"], reply_markup=main_kb(lang))
        return

    for item in FAQ:
        for k in item["keys"]:
            if norm(k) in txt:
                await message.answer(item[lang], parse_mode="Markdown")
                return

    fallback = (
        "❓ Я не совсем понял вопрос.\n\n"
        "Напишите, например: «как поступить», «какие документы», «специальности», «контакты».\n"
        "Или используйте кнопки меню ниже 👇"
        if lang == "ru" else
        "❓ Сұрағыңызды толық түсінбедім.\n\n"
        "Мысалы: «қалай түсуге болады», «құжаттар», «мамандықтар», «байланыс».\n"
        "Немесе төмендегі мәзір батырмаларын пайдаланыңыз 👇"
    )
    await message.answer(fallback, reply_markup=main_kb(lang))

# ===================== main =====================
async def main():
    await init_db()
    bot = Bot(BOT_TOKEN)
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
