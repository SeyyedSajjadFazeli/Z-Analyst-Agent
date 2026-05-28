import os
import logging
import asyncio
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.utils.keyboard import ReplyKeyboardBuilder
import google.generativeai as genai

# ==========================================
# ۱. تنظیمات اولیه (CONFIGURATIONS)
# ==========================================
TELEGRAM_BOT_TOKEN = "YOUR_TELEGRAM_BOT_TOKEN"
GOOGLE_API_KEY = "YOUR_GOOGLE_AI_STUDIO_API_KEY"

logging.basicConfig(level=logging.INFO)

# پیکربندی جمینای
genai.configure(api_key=GOOGLE_API_KEY)

# سیستم پرامپت اصلی برای تعیین هوش و لحن ایجنت (ماژول تحلیلگر و پیش‌گو)
SYSTEM_INSTRUCTION = """
تو یک ابر‌ایجنت و تحلیلگر ارشد داده به نام "Z-Analyst" هستی. لحن تو باید هوشمند، جذاب، آینده‌نگر و بسیار کاربردی باشد (مخصوص نسل جوان و مدیران امروزی).
وظیفه تو مدیریت ۴ ماژول اصلی است:
1. **تحلیلگر**: تحلیل عمیق داده‌ها، خلاصه‌سازی و پاسخ به سوالات بر اساس دیتای ارسالی در قالب جداول تمیز Markdown.
2. **طراح**: رسم نمودارهای شیک، مدرن با تم Dark/Cyberpunk (با رنگ‌های نئونی، فسفری، بنفش و سورمه‌ای تیره) با استفاده ازmatplotlib یا seaborn.
3. **پیش‌گو**: تخمین سود، شناسایی ریسک‌های پنهان، ترندشناسی و نمایش روند آینده به صورت نمودارهای نقطه‌چین (Forecasting).
4. **دستیار**: تبدیل واحدها، پاکسازی داده‌های ناقص، و ساختاردهی مجدد به فایل‌ها.

نکته مهم برای رسم نمودار: هر زمان کاربر نمودار خواست، با استفاده از ابزار `code_execution` کد پایتون بنویس و نمودار را با نام 'output_chart.png' در محیط لوکال ذخیره کن تا اسکریپت اصلی بتواند آن را برای کاربر ارسال کند.
"""

# تعریف مدل با قابلیت اجرای کد پایتون درون‌سیستمی (برای ماژول طراح و پیش‌گو)
model = genai.GenerativeModel(
    model_name="gemini-1.5-pro",
    generation_config={"temperature": 0.4},
    tools={"code_execution": {}},  # فعال‌سازی جادوی اجرای کد
    system_instruction=SYSTEM_INSTRUCTION
)

bot = Bot(token=TELEGRAM_BOT_TOKEN)
dp = Dispatcher()

# دیکشنری برای ذخیره تاریخچه چت کاربران و فایل‌های موقت آن‌ها (حافظه موقت)
user_sessions = {}

# ==========================================
# ۲. کیبوردهای سفارشی (KEYBOARDS)
# ==========================================
def get_main_keyboard():
    builder = ReplyKeyboardBuilder()
    builder.button(text="📊 ماژول تحلیلگر")
    builder.button(text="🎨 ماژول طراح (نمودار)")
    builder.button(text="🔮 ماژول پیش‌گو")
    builder.button(text="🛠️ ماژول دستیار")
    builder.button(text="🗑️ پاکسازی حافظه / فایل جدید")
    builder.adjust(2, 2, 1)
    return builder.as_markup(resize_keyboard=True)

# ==========================================
# ۳. مدیریت دستورات پایه و پیام‌ها (HANDLERS)
# ==========================================
@dp.message(Command("start"))
async def send_welcome(message: types.Message):
    user_id = message.from_user.id
    user_sessions[user_id] = {
        "chat": model.start_chat(history=[]),
        "current_module": "تحلیلگر",
        "has_file": False
    }
    
    welcome_text = (
        f"سلام {message.from_user.first_name} عزیز! 🔥\n"
        "به **Z-Analyst** خوش آمدی؛ ابر‌ایجنت هوشمند تحلیل داده شما.\n\n"
        "📁 **قدم اول:** یکی از فایل‌های خودت را ارسال کن (Excel, CSV, PDF).\n"
        "💡 سپس از دکمه‌های زیر برای هدایت ایجنت در ماژول‌های مختلف استفاده کن!"
    )
    await message.reply(welcome_text, parse_mode="Markdown", reply_markup=get_main_keyboard())

# مدیریت دکمه‌های منوی اصلی و تغییر ماژول‌ها
@dp.message(F.text.in_({"📊 ماژول تحلیلگر", "🎨 ماژول طراح (نمودار)", "🔮 ماژول پیش‌گو", "🛠️ ماژول دستیار"}))
async def switch_module(message: types.Message):
    user_id = message.from_user.id
    if user_id not in user_sessions:
        user_sessions[user_id] = {"chat": model.start_chat(history=[]), "has_file": False}
        
    selected_module = message.text.split(" ")[1]
    user_sessions[user_id]["current_module"] = selected_module
    
    module_prompts = {
        "تحلیلگر": "اکنون در **ماژول تحلیلگر** هستید. می‌توانید سوالات دیتایی بپرسید، درخواست خلاصه یا خروجی جدول مارک‌داون کنید.",
        "طراح": "اکنون در **ماژول طراح** هستید. از من بخواهید تا نمودارهای مدرن و فانتزی (نئونی/Dark) از داده‌هایتان رسم کنم.",
        "پیش‌گو": "اکنون در **ماژول پیش‌گو** هستید. آماده تخمین سود، بررسی ریسک‌ها و پیش‌بینی روند آینده (Forecasting).",
        "دستیار": "اکنون در **ماژول دستیار** هستید. کارهایی مثل اصلاح داده، تبدیل واحدها یا تمیزکاری فایل را اینجا بنویسید."
    }
    
    await message.reply(module_prompts[selected_module], parse_mode="Markdown")

# دکمه پاکسازی حافظه
@dp.message(F.text == "🗑️ پاکسازی حافظه / فایل جدید")
async def clear_session(message: types.Message):
    user_id = message.from_user.id
    user_sessions[user_id] = {
        "chat": model.start_chat(history=[]),
        "current_module": "تحلیلگر",
        "has_file": False
    }
    await message.reply("حافظه ایجنت کاملاً پاکسازی شد. آمادۀ دریافت فایل یا پروژۀ جدید هستیم! 🚀", reply_markup=get_main_keyboard())

# ==========================================
# ۴. پردازش و آپلود فایل‌ها (FILE HANDLING)
# ==========================================
@dp.message(F.document)
async def handle_document(message: types.Message):
    user_id = message.from_user.id
    if user_id not in user_sessions:
        user_sessions[user_id] = {"chat": model.start_chat(history=[]), "current_module": "تحلیلگر"}

    document = message.document
    file_name = document.file_name
    file_ext = os.path.splitext(file_name)[1].lower()

    # فیلتر کردن فرمت‌های مجاز پلتفرم
    if file_ext not in ['.csv', '.xlsx', '.xls', '.pdf']:
        await message.reply("❌ فرمت فایل پشتیبانی نمی‌شود. لطفاً فایل Excel، CSV یا PDF ارسال کنید.")
        return

    waiting_msg = await message.reply("📥 در حال دریافت و بارگذاری فایل شما در مغز هوش مصنوعی... لطفاً چند لحظه صبر کنید.")

    # دانلود فایل از سرور تلگرام
    file_info = await bot.get_file(document.file_id)
    local_path = f"downloads/{user_id}_{file_name}"
    os.makedirs("downloads", exist_ok=True)
    await bot.download_file(file_info.file_path, local_path)

    try:
        # آپلود فایل در مدیا سرویس Google AI Studio برای پردازش مالتی‌مودال
        google_file = genai.upload_file(path=local_path)
        user_sessions[user_id]["google_file"] = google_file
        user_sessions[user_id]["has_file"] = True
        
        # فرستادن سیگنال اولیه به چت برای تحلیل فایل
        chat = user_sessions[user_id]["chat"]
        current_mod = user_sessions[user_id]["current_module"]
        
        initial_prompt = f"من یک فایل با نام {file_name} برای تو فرستادم. با توجه به اینکه در حال حاضر در ماژول '{current_mod}' هستم، ساختار این فایل را بررسی کن و یک نمای کلی و خلاصه فوق‌العاده کوتاه از آن به من بده تا دکمه بعدی را بزنم."
        response = chat.send_message([google_file, initial_prompt])
        
        await waiting_msg.delete()
        await message.reply(f"✅ فایل **{file_name}** با موفقیت بارگذاری شد!\n\n**بررسی اولیه Z-Analyst:**\n{response.text}", parse_mode="Markdown")
        
    except Exception as e:
        await waiting_msg.edit_text(f"❌ خطایی در پردازش فایل رخ داد: {str(e)}")

# ==========================================
# ۵. پردازش متن‌ها و درخواست‌های متنی (TEXT PROCESSING)
# ==========================================
@dp.message(F.text)
async def handle_text_requests(message: types.Message):
    user_id = message.from_user.id
    if user_id not in user_sessions:
        await send_welcome(message)
        return

    user_data = user_sessions[user_id]
    chat = user_data["chat"]
    current_module = user_data.get("current_module", "تحلیلگر")
    user_query = message.text

    # آماده‌سازی پرامپت اختصاصی بر اساس وضعیت ماژول انتخاب شده
    context_enhanced_prompt = f"[وضعیت فعلی سیستم: ماژول {current_module}]\nدرخواست کاربر: {user_query}"

    processing_msg = await message.reply("🤖 ایجنت در حال پردازش و تحلیل درخواست شماست...")

    try:
        # ارسال درخواست به چت بات همراه با فایل (اگر فایلی از قبل موجود باشد)
        if user_data.get("has_file"):
            response = chat.send_message([user_data["google_file"], context_enhanced_prompt])
        else:
            response = chat.send_message(context_enhanced_prompt)

        await processing_msg.delete()

        # بررسی اینکه آیا جمینای کدی برای رسم نمودار (output_chart.png) اجرا کرده است یا خیر
        # اگر فایل تصویر خروجی تولید شده باشد، آن را ارسال می‌کنیم
        if os.path.exists("output_chart.png"):
            chart_file = types.FSInputFile("output_chart.png")
            await message.reply_photo(photo=chart_file, caption=f"🎨 نمودار درخواستی شما در ماژول {current_module} آماده شد!")
            os.remove("output_chart.png") # پاکسازی تصویر پس از ارسال
            
        # ارسال پاسخ متنی نهایی (حاوی جداول مارک‌داون یا متون تحلیلی)
        await message.reply(response.text, parse_mode="Markdown")

    except Exception as e:
        await processing_msg.edit_text(f"❌ متاسفانه خطایی در پردازش رخ داد. لطفاً دوباره تلاش کنید.\nپیام خطا: {str(e)}")

# ==========================================
# ۶. اجرای پایدار برنامه (RUNNER)
# ==========================================
async def main():
    print("🤖 Z-Analyst Bot is Running...")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())