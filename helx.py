import os
import json
import re
import io
import time
import threading
from datetime import datetime
from pyrogram import Client, filters
from pyrogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from pyrogram.errors import UserNotParticipant, ChannelPrivate, UsernameNotOccupied, PeerIdInvalid

try:
    from selenium import webdriver
    from selenium.webdriver.remote.webdriver import WebDriver
    from selenium.webdriver.common.by import By
    from selenium.webdriver.common.keys import Keys
    from selenium.webdriver.chrome.service import Service
    from selenium.webdriver.support.ui import WebDriverWait
    from selenium.webdriver.support import expected_conditions as EC
    from selenium.webdriver.common.action_chains import ActionChains
    from webdriver_manager.chrome import ChromeDriverManager
    SELENIUM_AVAILABLE = True
except ImportError:
    SELENIUM_AVAILABLE = False

API_ID = 21936682
API_HASH = "4f87480c3bb86f2ef68051a553fc538f"
BOT_TOKEN = "8105099437:AAG9rqyC1JcudERa7XOQBeVr7YnkCP1u3Sk"
ADMIN_ID = 6758828917
ADMIN_LINK = "https://t.me/ATYTV"

IVASMS_EMAIL = "paypal775480@gmail.com"
IVASMS_PASS = "Abdu775@@@"
IVASMS_ACCOUNT_NO = "9797000602"
PROCESSED_FILE = "processed_numbers.json"

bot = Client("forward_bot", api_id=API_ID, api_hash=API_HASH, bot_token=BOT_TOKEN)
user_client = None
SOURCE_FILE = "sources.json"
TARGET_FILE = "targets.json"
PHONE_SESSION_FILE = "phone_session.txt"
forwarding = False
user_states = {}
forward_thread = None
login_details = {}

def is_admin(user_id):
    return user_id == ADMIN_ID

def init_files():
    if not os.path.exists(SOURCE_FILE):
        with open(SOURCE_FILE, "w") as f:
            json.dump([], f)
    if not os.path.exists(TARGET_FILE):
        with open(TARGET_FILE, "w") as f:
            json.dump([], f)

def save_sources(sources):
    with open(SOURCE_FILE, "w") as f:
        json.dump(sources, f, indent=2)

def save_targets(targets):
    with open(TARGET_FILE, "w") as f:
        json.dump(targets, f, indent=2)

def load_sources():
    try:
        with open(SOURCE_FILE, "r") as f:
            return json.load(f)
    except:
        return []

def load_targets():
    try:
        with open(TARGET_FILE, "r") as f:
            return json.load(f)
    except:
        return []

def init_user_client():
    global user_client
    try:
        if os.path.exists("user_session.txt"):
            with open("user_session.txt", "r") as f:
                session_string = f.read().strip()
            if session_string:
                user_client = Client("user_account", session_string=session_string, api_id=API_ID, api_hash=API_HASH)
                user_client.start()
                return True
        elif os.path.exists(PHONE_SESSION_FILE):
            return load_phone_session()
        return False
    except Exception as e:
        print(f"Error loading user client: {e}")
        return False

def save_phone_session():
    try:
        if user_client and user_client.is_connected:
            session_string = user_client.export_session_string()
            with open("user_session.txt", "w") as f:
                f.write(session_string)
            if os.path.exists(PHONE_SESSION_FILE):
                os.remove(PHONE_SESSION_FILE)
            return True
    except Exception as e:
        print(f"Error saving session: {e}")
    return False

def load_phone_session():
    global user_client
    try:
        if os.path.exists(PHONE_SESSION_FILE):
            with open(PHONE_SESSION_FILE, "r") as f:
                data = json.load(f)
            phone_number = data.get("phone_number")
            if phone_number:
                user_client = Client(f"user_{phone_number}", api_id=API_ID, api_hash=API_HASH)
                user_client.start()
                return True
        return False
    except:
        return False

def disconnect_user_client():
    global user_client
    try:
        if user_client and user_client.is_connected:
            user_client.stop()
        for session_file in ["user_session.txt", PHONE_SESSION_FILE]:
            if os.path.exists(session_file):
                os.remove(session_file)
        user_client = None
        return True, "✅ تم قطع الاتصال"
    except Exception as e:
        return False, f"❌ خطأ: {e}"

def save_screenshot(driver: WebDriver, filename="screenshot.png"):
    """
    Saves a screenshot of the current browser window.
    """
    try:
        # Capture the screenshot as bytes
        screenshot_bytes = driver.get_screenshot_as_png()
        # Save the screenshot to a file
        with open(filename, "wb") as f:
            f.write(screenshot_bytes)
        print(f"✅ تم حفظ لقطة الشاشة باسم: {filename}")
    except Exception as e:
        print(f"❌ فشل حفظ لقطة الشاشة: {e}")

def load_processed_numbers():
    try:
        if os.path.exists(PROCESSED_FILE):
            with open(PROCESSED_FILE, "r") as f:
                return set(json.load(f))
    except:
        pass
    return set()

def save_processed_number(phone):
    try:
        processed = load_processed_numbers()
        processed.add(phone)
        with open(PROCESSED_FILE, "w") as f:
            json.dump(list(processed), f)
    except Exception as e:
        print(f"❌ خطأ في حفظ الرقم: {e}")

def open_ivasms_browser():
    print("🚀 جاري تشغيل الأداة...")
    if not SELENIUM_AVAILABLE:
        print("❌ يجب تثبيت selenium و webdriver-manager")
        return False, "❌ يجب تثبيت selenium و webdriver-manager"
    
    try:
        print("⚙️ إعداد المتصفح...")
        options = webdriver.ChromeOptions()
        options.add_experimental_option("detach", True)
        options.add_argument("--start-maximized")
        
        # إخفاء أن المتصفح يدار بواسطة روبوت لتجاوز الحماية
        options.add_argument("--disable-blink-features=AutomationControlled")
        options.add_experimental_option("excludeSwitches", ["enable-automation"])
        options.add_experimental_option("useAutomationExtension", False)
        
        # تعطيل حفظ كلمات المرور والنوافذ المنبثقة
        prefs = {
            "credentials_enable_service": False,
            "profile.password_manager_enabled": False
        }
        options.add_experimental_option("prefs", prefs)
        
        try:
            service = Service(ChromeDriverManager().install())
            driver = webdriver.Chrome(service=service, options=options)
        except:
            print("⚠️ تشغيل بدون مدير التعريفات...")
            driver = webdriver.Chrome(options=options)
            
        # تعديل خصائص المتصفح داخلياً
        driver.execute_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
        
        print("🍪 إضافة الكوكيز لتجاوز التحقق...")
        # أضف الكوكيز قبل تحميل الموقع
        driver.get("https://www.ivasms.com")
        
        # الكوكيز المقدمة
        cookies = [
            {
                "name": "cf_clearance",
                "value": "cWxdA7xAY0Od6XnBJc_rpn4taPst5hciUtl7NfgWYSY-1767141470-1.2.1.1-RiomXkcQXq28k8wGHAyFQeTU1zXhSOMh0Q8Tck4ZEeTwQdYEPUCEEf7qr6tndW_hy3RpD8xmSdHd7RlgkeZx4Zwm.VBURXBZChaAxGBBKVHZDeCVpOCH1QFdlAjPdZ..NfV6_ypI12ZLL1wP_lQJiyt6syZQmYXG2RFwbq4N2WWlf8NzNoHkr1cmB2GkVJTGk.Lgw.PD.xN5oo09V36HpKTW44lDEk2_q4P5XBawYtk",
                "domain": ".ivasms.com"
            },
            {
                "name": "_fbp",
                "value": "fb.1.1767141669405.972319307292766585",
                "domain": ".ivasms.com"
            },
            {
                "name": "XSRF-TOKEN",
                "value": "eyJpdiI6IlVnWGdTRXRoM29OSFZtTUFmaEE2WWc9PSIsInZhbHVlIjoiRTFjRjdVSVRHbXR5ejFxWERUU2d2cjRWT1hwTlBGSEVCTGhJMkUrb1czSGdEazFDY2hGNTJCS2VYVkJvbDVPdFRZdWlmR3BzVmxYbEFoTGtTN1JaRmRBa093aVRvNldqc3hlMjA2UDJ1MkFSQnhPc3g1M0RES2lwMGVUS2U0Zm4iLCJtYWMiOiJkZWUzMDI3ZjAyODllYjRjNzE0Y2Y0NjI0NDg2ZTgwMjQ1ZjdmMDA1YWViOThlYTExYTA5Mjk3ZWQ5NzJkNTI1IiwidGFnIjoiIn0%3D",
                "domain": "www.ivasms.com"
            },
            {
                "name": "ivas_sms_session",
                "value": "eyJpdiI6IjlLRDZtbUZ1RytXVTRrRUZNeWRXdGc9PSIsInZhbHVlIjoiS2RUb3BvZlNxVDhrL09VK0dVVzNId1lDbXVld0tqRlhOWlRyRHJwNDNJSTBsditBYVNIaC84eWkybWZNQlI2YWl5c2tIU1dkbm9XWUtpeGovaWlVYzNHNjFISVc2bVEvOU1ISTlXOGg5UER5Qk9aU3g3K2d6am95WVV5ZjhvZlIiLCJtYWMiOiJiM2U5ZWIzM2VkZDY5OTRkMzY3NjkxNzE4ODVlZTQ4MjU2NGIyZjI2ZjdkZWM5ZTk4MjU2MjdkMDU3YTkwOGIzIiwidGFnIjoiIn0%3D",
                "domain": "www.ivasms.com"
            }
        ]
        
        # إضافة جميع الكوكيز
        for cookie in cookies:
            try:
                driver.add_cookie(cookie)
                print(f"✅ تمت إضافة كوكي: {cookie['name']}")
            except Exception as e:
                print(f"⚠️ خطأ في إضافة كوكي {cookie['name']}: {e}")
        
        # إعادة تحميل الصفحة مع الكوكيز
        print("🔄 إعادة تحميل الصفحة مع الكوكيز...")
        driver.refresh()
        time.sleep(5)
        
        # التحقق من تحميل الصفحة بنجاح
        try:
            WebDriverWait(driver, 15).until(
                EC.presence_of_element_located((By.TAG_NAME, "body"))
            )
            print("✅ تم تحميل الصفحة بنجاح")
        except:
            print("⚠️ قد تكون هناك حاجة لحل التحقق يدوياً")
            save_screenshot(driver, "cloudflare_check.png")
        
        # محاولة الدخول إلى لوحة التحكم مباشرة
        try:
            print("🔍 البحث عن حقول تسجيل الدخول...")
            
            # إذا كنا في صفحة تسجيل الدخول، قم بالتسجيل
            if len(driver.find_elements(By.XPATH, "//input[@type='password']")) > 0 or len(driver.find_elements(By.TAG_NAME, "input")) > 2:
                print("📝 صفحة تسجيل الدخول، جاري التعبئة...")
                
                inputs = driver.find_elements(By.TAG_NAME, "input")
                email_input = None
                pass_input = None
                
                print(f"ℹ️ تم العثور على {len(inputs)} حقل إدخال.")
                
                for inp in inputs:
                    inp_type = inp.get_attribute("type")
                    inp_name = inp.get_attribute("name")
                    
                    if not email_input:
                        if inp_type == "email":
                            email_input = inp
                        elif inp_type == "text" and (inp_name and any(k in inp_name.lower() for k in ['user', 'email', 'login', 'mail'])):
                            email_input = inp
                    
                    if not pass_input:
                        if inp_type == "password":
                            pass_input = inp
                
                if email_input:
                    print(f"✍️ كتابة البريد: {IVASMS_EMAIL}")
                    email_input.clear()
                    email_input.send_keys(IVASMS_EMAIL)
                else:
                    print("⚠️ لم يتم العثور على حقل البريد، جاري البحث بالبديل...")
                    # محاولة بديلة
                    try:
                        email_input = driver.find_element(By.XPATH, "//input[@placeholder='Email' or @placeholder='البريد الإلكتروني' or contains(@id, 'email')]")
                        email_input.clear()
                        email_input.send_keys(IVASMS_EMAIL)
                        print("✅ تم إدخال البريد بالطريقة البديلة")
                    except:
                        error_message = "❌ لم يتم العثور على حقل البريد"
                        print(error_message)
                
                if pass_input:
                    print("✍️ كتابة كلمة المرور...")
                    pass_input.clear()
                    pass_input.send_keys(IVASMS_PASS)
                    
                    print("✅ تسجيل الدخول...")
                    pass_input.send_keys(Keys.RETURN)
                    
                    print("⏳ جاري الانتظار لتحميل لوحة التحكم...")
                    time.sleep(5)
                else:
                    print("⚠️ لم يتم العثور على حقل كلمة المرور، جاري البحث بالبديل...")
                    try:
                        pass_input = driver.find_element(By.XPATH, "//input[@placeholder='Password' or @placeholder='كلمة المرور' or contains(@id, 'password')]")
                        pass_input.clear()
                        pass_input.send_keys(IVASMS_PASS)
                        pass_input.send_keys(Keys.RETURN)
                        print("✅ تم إدخال كلمة المرور بالطريقة البديلة")
                        time.sleep(5)
                    except:
                        error_message = "❌ لم يتم العثور على حقل كلمة المرور"
                        print(error_message)
            
            # معالجة النافذة المنبثقة (إذا وجدت)
            try:
                print("🔍 معالجة النافذة المنبثقة (Next -> Done)...")
                # البحث عن زر Next
                next_btns = driver.find_elements(By.XPATH, "//*[contains(text(), 'Next') or contains(text(), 'التالي')]")
                if next_btns:
                    print("➡️ تم العثور على Next، جاري الضغط...")
                    next_btns[0].click()
                    time.sleep(2)
                
                # البحث عن زر Done
                done_btns = driver.find_elements(By.XPATH, "//*[contains(text(), 'Done') or contains(text(), 'تم')]")
                if done_btns:
                    print("✅ تم العثور على Done، جاري الضغط...")
                    done_btns[0].click()
                    time.sleep(2)
            except Exception as e:
                print(f"⚠️ تجاوز النافذة المنبثقة: {e}")
            
            # الانتقال إلى Client System
            try:
                print("🔍 البحث عن قائمة أو روابط...")
                
                # محاولة البحث عن Client System
                client_system_links = driver.find_elements(By.XPATH, "//*[contains(text(), 'Client System') or contains(text(), 'نظام العميل') or contains(@href, 'client')]")
                if client_system_links:
                    print("✅ تم العثور على Client System، جاري الضغط...")
                    client_system_links[0].click()
                    time.sleep(2)
                else:
                    print("⚠️ لم يتم العثور على Client System مباشرة، جاري البحث عن القائمة...")
                    
                    # محاولة البحث عن أي قائمة أو زر قائمة
                    menu_btns = driver.find_elements(By.XPATH, "//button[contains(@class, 'menu') or contains(@class, 'dropdown') or @data-toggle='dropdown']")
                    if menu_btns:
                        print("📋 تم العثور على قائمة، جاري فتحها...")
                        menu_btns[0].click()
                        time.sleep(2)
                        
                        # البحث عن Client System في القائمة
                        client_items = driver.find_elements(By.XPATH, "//*[contains(text(), 'Client System') or contains(text(), 'نظام العميل')]")
                        if client_items:
                            client_items[0].click()
                            print("✅ تم اختيار Client System")
                            time.sleep(2)
                
                # البحث عن My SMS Statistics
                print("🔍 البحث عن خيار 'My SMS Statistics'...")
                stats_links = driver.find_elements(By.XPATH, "//*[contains(text(), 'My SMS Statistics') or contains(text(), 'إحصائيات الرسائل') or contains(@href, 'statistics')]")
                if stats_links:
                    print("✅ تم العثور على My SMS Statistics، جاري الضغط...")
                    stats_links[0].click()
                    time.sleep(2)
                else:
                    # البحث في القائمة الفرعية
                    submenu_items = driver.find_elements(By.XPATH, "//a[contains(text(), 'SMS') or contains(text(), 'رسائل')]")
                    if submenu_items:
                        print("📱 تم العثور على خيار SMS، جاري الضغط...")
                        submenu_items[0].click()
                        time.sleep(2)
                        
            except Exception as e:
                print(f"⚠️ خطأ في التنقل: {e}")
                save_screenshot(driver, "navigation_error.png")
            
            # الوضع التلقائي
            print("\n" + "="*50)
            print("🕹️  لوحة التحكم جاهزة!")
            print("1️⃣   اضغط 1 ثم Enter: لتشغيل الوضع التلقائي (تكرار مستمر)")
            print("q   اضغط q ثم Enter: للخروج")
            print("="*50)
            
            cmd = input("👉 أدخل الأمر: ").strip().lower()
            
            if cmd == 'q':
                driver.quit()
                return True, "✅ تم الخروج"
            
            if cmd == '1':
                print("🔄 تم تفعيل الوضع التلقائي. سيتم تكرار العملية باستمرار.")
                print("⚠️ لإيقاف التكرار، اضغط Ctrl+C في نافذة الأوامر.")
                try:
                    while True:
                        print("\n⏳ بدء دورة فحص جديدة...")
                        
                        # 1. Click Get SMS
                        print("🔍 البحث عن زر 'Get SMS'...")
                        try:
                            get_sms_btns = driver.find_elements(By.XPATH, "//*[contains(text(), 'Get SMS') or contains(text(), 'احصل على رسائل') or @value='Get SMS' or contains(@onclick, 'getSMS')]")
                            if get_sms_btns:
                                get_sms_btn = get_sms_btns[0]
                                driver.execute_script("arguments[0].click();", get_sms_btn)
                                print("✅ تم الضغط على 'Get SMS'")
                            else:
                                print("⚠️ لم يتم العثور على زر Get SMS")
                        except Exception as e:
                            print(f"⚠️ خطأ في زر Get SMS: {e}")
                        
                        time.sleep(3)
                        
                        # 2. Click EGYPT
                        print("🔍 البحث عن زر 'EGYPT'...")
                        try:
                            egypt_btns = driver.find_elements(By.XPATH, "//*[contains(text(), 'EGYPT') or contains(text(), 'مصر') or @value='EGYPT' or contains(@onclick, 'EGYPT')]")
                            if egypt_btns:
                                egypt_btn = egypt_btns[0]
                                driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", egypt_btn)
                                time.sleep(1)
                                driver.execute_script("arguments[0].click();", egypt_btn)
                                print("✅ تم الضغط على 'EGYPT'")
                            else:
                                print("⚠️ لم يتم العثور على زر EGYPT")
                        except Exception as e:
                            print(f"⚠️ خطأ في زر EGYPT: {e}")
                        
                        time.sleep(3)
                        
                        # 3. Extract Numbers
                        print("🔢 جاري استخراج الأرقام...")
                        try:
                            number_elements = driver.find_elements(By.XPATH, "//div[contains(@onclick, 'getDetialsNumber') or contains(@onclick, 'getNumber') or contains(@class, 'number-item')]")
                            print(f"ℹ️ تم العثور على {len(number_elements)} رقم.")
                            
                            processed_numbers = load_processed_numbers()
                            
                            if len(number_elements) == 0:
                                # محاولة البحث بأسلوب مختلف
                                number_elements = driver.find_elements(By.XPATH, "//div[contains(text(), '+') or contains(text(), '01') or contains(@class, 'phone')]")
                                print(f"ℹ️ محاولة بديلة: تم العثور على {len(number_elements)} رقم.")
                            
                            if len(number_elements) == 0:
                                save_screenshot(driver, "debug_no_numbers.png")
                                with open("debug_no_numbers.html", "w", encoding="utf-8") as f:
                                    f.write(driver.page_source)
                                print("📝 تم حفظ ملفات التشخيص (debug_no_numbers).")

                            for i, num_elem in enumerate(number_elements[:10]):  # معالجة أول 10 أرقام فقط
                                try:
                                    phone_number = num_elem.text.strip()
                                    
                                    if not phone_number or len(phone_number) < 5:
                                        continue
                                        
                                    if phone_number in processed_numbers:
                                        print(f"⏩ تخطي الرقم {phone_number} (تمت معالجته سابقاً)")
                                        continue
                                        
                                    print(f"\n🔹 [{i+1}/{min(len(number_elements), 10)}] جاري فحص الرقم الجديد: {phone_number}")
                                    
                                    driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", num_elem)
                                    time.sleep(1)
                                    
                                    # استخدام ActionChains للنقر بدقة على العنصر (محاكاة الماوس الحقيقي)
                                    try:
                                        actions = ActionChains(driver)
                                        actions.move_to_element(num_elem).click().perform()
                                        print("   🖱️ تم النقر على الرقم")
                                    except Exception as e:
                                        print(f"   ⚠️ فشل النقر بالماوس، جاري استخدام النقر المباشر... {e}")
                                        try:
                                            driver.execute_script("arguments[0].click();", num_elem)
                                        except:
                                            print("   ❌ فشل النقر بالكامل")
                                    
                                    time.sleep(2) # Wait for message load
                                    
                                    sms_text = "⚠️ لا توجد رسالة"
                                    try:
                                        # محاولة استخراج نص الرسالة
                                        message_divs = driver.find_elements(By.XPATH, "//div[contains(@class, 'message') or contains(@class, 'sms') or contains(@class, 'text')]")
                                        if message_divs:
                                            content = message_divs[0].text.strip()
                                            if content:
                                                sms_text = content[:50] + "..." if len(content) > 50 else content
                                        
                                        # محاولة بديلة
                                        if sms_text == "⚠️ لا توجد رسالة":
                                            onclick_attr = num_elem.get_attribute("onclick")
                                            if onclick_attr:
                                                ids = re.findall(r"'([^']*)'", onclick_attr)
                                                if len(ids) >= 2:
                                                    sms_div_class = f"open_{ids[0]}_{ids[1]}"
                                                    sms_content_div = driver.find_element(By.CLASS_NAME, sms_div_class)
                                                    content = sms_content_div.text.strip()
                                                    if content:
                                                        sms_text = content[:50] + "..." if len(content) > 50 else content
                                    except:
                                        pass
                                        
                                    print(f"   📱 الرقم: {phone_number}")
                                    print(f"   📩 الكود: {sms_text}")
                                    
                                    # حفظ الرقم في قاعدة البيانات
                                    save_processed_number(phone_number)
                                    
                                except Exception as e:
                                    print(f"⚠️ خطأ في معالجة الرقم: {e}")
                                    
                        except Exception as e:
                            print(f"⚠️ خطأ في استخراج الأرقام: {e}")
                            
                        print("\n✅ انتهت الدورة الحالية.")
                        print("⏳ انتظار 10 ثوانٍ قبل التحديث...")
                        time.sleep(10)
                    
                except KeyboardInterrupt:
                    print("\n⏹️ تم إيقاف الوضع التلقائي")
                    driver.quit()
                    return True, "✅ تم إيقاف الوضع التلقائي"
                except Exception as e:
                    print(f"❌ حدث خطأ أثناء التنفيذ: {e}")
                    save_screenshot(driver, "task_error.png")
                    driver.quit()
                    return False, f"❌ خطأ: {e}"
            
        except Exception as e:
            print(f"❌ خطأ عام: {e}")
            save_screenshot(driver, "general_error.png")
            driver.quit()
            return False, f"❌ خطأ: {e}"
        
        driver.quit()
        return True, "✅ تم إكمال المهمة"
        
    except Exception as e:
        msg = f"❌ خطأ: {str(e)}"
        print(msg)
        return False, msg

def extract_channel_info(link):
    link = str(link).strip()
    
    if link.startswith("-100") and link[4:].isdigit():
        try:
            return int(link)
        except:
            return link
    
    elif link.replace('-', '').isdigit():
        try:
            return int(link)
        except:
            return link
    
    elif link.startswith("@"):
        return link[1:]
    
    elif "t.me/" in link:
        link = link.replace("https://", "").replace("http://", "")
        parts = link.split("/")
        
        for i, part in enumerate(parts):
            if part == "t.me" and i + 1 < len(parts):
                username = parts[i + 1]
                username = username.split('?')[0].split('#')[0]
                return username
    
    elif "joinchat/" in link:
        if "t.me/joinchat/" in link:
            parts = link.split("/")
            for i, part in enumerate(parts):
                if part == "joinchat" and i + 1 < len(parts):
                    return parts[i + 1]
    
    return link

def get_chat_type(chat):
    if hasattr(chat, 'type'):
        if chat.type == "channel":
            return "قناة"
        elif chat.type == "group" or chat.type == "supergroup":
            return "مجموعة"
        elif chat.type == "private":
            return "خاص"
    return "غير معروف"

def add_source_channel(link, added_by=0):
    try:
        info = extract_channel_info(link)
        if not info:
            return False, "❌ رابط غير صالح"
        
        if not user_client or not user_client.is_connected:
            return False, "❌ الحساب المساعد غير متصل"
        
        chat = None
        chat_type = "غير معروف"
        
        try:
            chat = user_client.get_chat(info)
            chat_type = get_chat_type(chat)
            
            try:
                user_client.get_chat_member(chat.id, "me")
            except UserNotParticipant:
                return False, f"❌ ليس عضوًا في {chat_type}. أضفه أولاً."
            except ChannelPrivate:
                return False, f"❌ {chat_type} خاصة. تأكد من إضافة الحساب المساعد."
            except PeerIdInvalid:
                pass
            
        except UsernameNotOccupied:
            return False, "❌ المعرف غير موجود"
        except ChannelPrivate:
            if "joinchat/" in link or "joinchat/" in str(info):
                if isinstance(info, str) and len(info) > 10:
                    try:
                        user_client.join_chat(f"https://t.me/joinchat/{info}")
                        time.sleep(2)
                        chat = user_client.get_chat(info)
                        chat_type = get_chat_type(chat)
                    except Exception as join_error:
                        return False, f"❌ لا يمكن الانضمام: {join_error}"
            else:
                return False, "❌ خاصة جدًا. استخدم المعرف (مثل -100xxxxxxxxxx)"
        except Exception as e:
            error_msg = str(e)
            if "USERNAME_INVALID" in error_msg or "PEER_ID_INVALID" in error_msg:
                try:
                    if isinstance(info, int) or (isinstance(info, str) and info.replace('-', '').isdigit()):
                        chat_id = int(info)
                        chat = user_client.get_chat(chat_id)
                        chat_type = get_chat_type(chat)
                    else:
                        return False, f"❌ معرف غير صالح"
                except Exception as id_error:
                    return False, f"❌ لا يمكن الوصول: {id_error}"
            else:
                return False, f"❌ لا يمكن الوصول: {error_msg}"
        
        if not chat:
            return False, "❌ فشل في الحصول على المعلومات"
        
        sources = load_sources()
        for src in sources:
            if str(src.get("id")) == str(chat.id):
                return False, f"⚠️ {chat_type} مضافة"
        
        last_message_id = 0
        try:
            for msg in user_client.get_chat_history(chat.id, limit=1):
                last_message_id = msg.id
                break
        except:
            last_message_id = 0
        
        sources.append({
            "id": str(chat.id),
            "name": chat.title,
            "username": getattr(chat, 'username', ''),
            "type": chat_type,
            "link": link,
            "last_msg": last_message_id,
            "added_by": added_by,
            "added_at": datetime.now().isoformat()
        })
        
        save_sources(sources)
        return True, f"✅ تمت إضافة {chat_type} مصدر: {chat.title}"
        
    except Exception as e:
        return False, f"❌ خطأ: {str(e)}"

def add_target_channel(link, added_by=0):
    try:
        info = extract_channel_info(link)
        if not info:
            return False, "❌ رابط غير صالح"
        
        if not user_client or not user_client.is_connected:
            return False, "❌ الحساب المساعد غير متصل"
        
        chat = None
        chat_type = "غير معروف"
        
        try:
            chat = user_client.get_chat(info)
            chat_type = get_chat_type(chat)
            
            try:
                user_client.get_chat_member(chat.id, "me")
            except:
                pass
                
        except UsernameNotOccupied:
            return False, "❌ المعرف غير موجود"
        except ChannelPrivate:
            if "joinchat/" in link or "joinchat/" in str(info):
                try:
                    if isinstance(info, str) and len(info) > 10:
                        user_client.join_chat(f"https://t.me/joinchat/{info}")
                        time.sleep(2)
                        chat = user_client.get_chat(info)
                        chat_type = get_chat_type(chat)
                except Exception as join_error:
                    return False, f"❌ لا يمكن الانضمام: {join_error}"
            else:
                return False, "❌ خاصة جدًا. استخدم المعرف (مثل -100xxxxxxxxxx)"
        except Exception as e:
            error_msg = str(e)
            if "USERNAME_INVALID" in error_msg or "PEER_ID_INVALID" in error_msg:
                try:
                    if isinstance(info, int) or (isinstance(info, str) and info.replace('-', '').isdigit()):
                        chat_id = int(info)
                        chat = user_client.get_chat(chat_id)
                        chat_type = get_chat_type(chat)
                    else:
                        return False, f"❌ معرف غير صالح"
                except Exception as id_error:
                    return False, f"❌ لا يمكن الوصول: {id_error}"
            else:
                return False, f"❌ لا يمكن الوصول: {error_msg}"
        
        if not chat:
            return False, "❌ فشل في الحصول على المعلومات"
        
        targets = load_targets()
        for tgt in targets:
            if str(tgt.get("id")) == str(chat.id):
                return False, f"⚠️ {chat_type} مضافة"
        
        targets.append({
            "id": str(chat.id),
            "name": chat.title,
            "username": getattr(chat, 'username', ''),
            "type": chat_type,
            "link": link,
            "added_by": added_by,
            "added_at": datetime.now().isoformat()
        })
        
        save_targets(targets)
        return True, f"✅ تمت إضافة {chat_type} نشر: {chat.title}"
        
    except Exception as e:
        return False, f"❌ خطأ: {str(e)}"

def remove_all_links_and_clickable_text(text, entities=None):
    if not text:
        return text, []
    
    if not entities:
        entities = []
    
    clickable_positions = []
    
    for entity in entities:
        if hasattr(entity, 'type'):
            entity_type = entity.type
            offset = entity.offset
            length = entity.length
            clickable_types = ["text_link", "url", "mention", "email", "phone_number", "hashtag", "bot_command"]
            if entity_type in clickable_types:
                clickable_positions.append((offset, offset + length, entity_type))
    
    link_patterns = [
        r'(https?://\S+)',
        r'(www\.\S+\.\S+)',
        r'(t\.me/\S+)',
        r'(@\S+)',
        r'(\S+\.com/\S+)',
        r'(\S+\.org/\S+)',
        r'(\S+\.net/\S+)',
        r'(\S+\.io/\S+)',
        r'(\S+\.xyz/\S+)',
        r'(bit\.ly/\S+)',
        r'(t\.co/\S+)',
        r'(x\.com/\S+)',
        r'(twitter\.com/\S+)',
        r'(facebook\.com/\S+)',
        r'(instagram\.com/\S+)',
        r'(telegram\.me/\S+)',
        r'(telegram\.dog/\S+)',
    ]
    
    for pattern in link_patterns:
        matches = list(re.finditer(pattern, text, re.IGNORECASE))
        for match in reversed(matches):
            start = match.start()
            end = match.end()
            already_found = False
            for pos_start, pos_end, _ in clickable_positions:
                if start >= pos_start and end <= pos_end:
                    already_found = True
                    break
            if not already_found:
                clickable_positions.append((start, end, "explicit_link"))
    
    suspicious_keywords = [
        r'(\bاضغط هنا\b)',
        r'(\bانقر هنا\b)',
        r'(\bاضغط هنا للمزيد\b)',
        r'(\bانقر للمزيد\b)',
        r'(\bاضغط للاشتراك\b)',
        r'(\bاشترك هنا\b)',
        r'(\bالرابط في الوصف\b)',
        r'(\bرابط التحميل\b)',
        r'(\bتحميل من هنا\b)',
        r'(\bشاهد الفيديو\b)',
        r'(\bمشاهدة مباشرة\b)',
        r'(\bتابعنا على\b)',
        r'(\bزور موقعنا\b)',
        r'(\bزيارة الموقع\b)',
    ]
    
    for pattern in suspicious_keywords:
        matches = list(re.finditer(pattern, text, re.IGNORECASE))
        for match in reversed(matches):
            start = match.start()
            end = match.end()
            already_found = False
            for pos_start, pos_end, _ in clickable_positions:
                if start >= pos_start and end <= pos_end:
                    already_found = True
                    break
            if not already_found:
                clickable_positions.append((start, end, "suspicious_keyword"))
    
    clean_text = text
    removed_positions = []
    
    clickable_positions.sort(key=lambda x: x[0], reverse=True)
    
    for start, end, link_type in clickable_positions:
        adjusted_start = start
        for removed_start, removed_end in removed_positions:
            if removed_start <= start:
                removed_length = removed_end - removed_start
                adjusted_start -= removed_length
        
        adjusted_end = adjusted_start + (end - start)
        clean_text = clean_text[:adjusted_start] + clean_text[adjusted_end:]
        removed_positions.append((start, end))
    
    clean_text = re.sub(r'\n\s*\n\s*\n+', '\n\n', clean_text)
    clean_text = re.sub(r'[ \t]+', ' ', clean_text)
    clean_text = clean_text.strip()
    
    if not clean_text or len(clean_text.strip()) < 3:
        clean_text = "🚫 تمت إزالة النصوص القابلة للنقر"
    
    clean_entities = []
    return clean_text, clean_entities

def send_message_directly(target_id, message):
    try:
        caption = message.caption if message.caption else message.text
        entities = message.caption_entities if message.caption_entities else message.entities
        clean_caption, clean_entities = remove_all_links_and_clickable_text(caption, entities)
        
        if message.photo:
            if clean_caption or message.photo:
                return user_client.send_photo(
                    chat_id=target_id,
                    photo=message.photo.file_id,
                    caption=clean_caption if clean_caption else None,
                    caption_entities=clean_entities if clean_entities else None
                )
        elif message.video:
            if clean_caption or message.video:
                return user_client.send_video(
                    chat_id=target_id,
                    video=message.video.file_id,
                    caption=clean_caption if clean_caption else None,
                    caption_entities=clean_entities if clean_entities else None
                )
        elif message.document:
            if clean_caption or message.document:
                return user_client.send_document(
                    chat_id=target_id,
                    document=message.document.file_id,
                    caption=clean_caption if clean_caption else None,
                    caption_entities=clean_entities if clean_entities else None
                )
        elif message.audio:
            if clean_caption or message.audio:
                return user_client.send_audio(
                    chat_id=target_id,
                    audio=message.audio.file_id,
                    caption=clean_caption if clean_caption else None,
                    caption_entities=clean_entities if clean_entities else None
                )
        elif message.voice:
            if message.voice:
                return user_client.send_voice(
                    chat_id=target_id,
                    voice=message.voice.file_id
                )
        elif message.sticker:
            if message.sticker:
                return user_client.send_sticker(
                    chat_id=target_id,
                    sticker=message.sticker.file_id
                )
        elif message.animation:
            if clean_caption or message.animation:
                return user_client.send_animation(
                    chat_id=target_id,
                    animation=message.animation.file_id,
                    caption=clean_caption if clean_caption else None,
                    caption_entities=clean_entities if clean_entities else None
                )
        else:
            if clean_caption:
                return user_client.send_message(
                    chat_id=target_id,
                    text=clean_caption,
                    entities=clean_entities if clean_entities else None
                )
            else:
                return None
                
    except Exception as e:
        print(f"Error sending message: {e}")
        return None

def forward_messages():
    while forwarding:
        try:
            sources = load_sources()
            targets = load_targets()
            
            if not sources or not targets:
                time.sleep(30)
                continue
            
            accessible_sources = []
            for source in sources:
                try:
                    if user_client and user_client.is_connected:
                        user_client.get_chat(int(source["id"]))
                        accessible_sources.append(source)
                except:
                    pass
            
            accessible_targets = []
            for target in targets:
                try:
                    if user_client and user_client.is_connected:
                        user_client.get_chat(int(target["id"]))
                        accessible_targets.append(target)
                except:
                    pass
            
            if not accessible_sources or not accessible_targets:
                time.sleep(60)
                continue
            
            for source in accessible_sources:
                try:
                    source_id = int(source["id"])
                    last_msg = source.get("last_msg", 0)
                    
                    if not user_client or not user_client.is_connected:
                        time.sleep(10)
                        continue
                    
                    messages = []
                    try:
                        for msg in user_client.get_chat_history(source_id, limit=50):
                            if msg.id > last_msg:
                                messages.append(msg)
                            else:
                                break
                    except:
                        continue
                    
                    messages.reverse()
                    
                    if messages:
                        sent_count = 0
                        
                        for msg in messages:
                            try:
                                if not msg.text and not msg.caption and not (msg.photo or msg.video or msg.document or msg.audio or msg.voice or msg.sticker or msg.animation):
                                    continue
                                
                                for target in accessible_targets:
                                    try:
                                        target_id = int(target["id"])
                                        result = send_message_directly(target_id, msg)
                                        if result:
                                            sent_count += 1
                                        time.sleep(2)
                                    except:
                                        continue
                                
                                time.sleep(1)
                            except:
                                continue
                        
                        if messages:
                            source["last_msg"] = messages[-1].id
                            save_sources(sources)
                            
                except:
                    continue
            
            time.sleep(60)
            
        except:
            time.sleep(60)

def start_forwarding():
    global forwarding, forward_thread
    
    if forwarding:
        return False, "⚠️ يعمل بالفعل"
    
    sources = load_sources()
    targets = load_targets()
    
    if not sources:
        return False, "❌ لا توجد مصادر"
    if not targets:
        return False, "❌ لا توجد أهداف"
    
    if not user_client or not user_client.is_connected:
        return False, "❌ الحساب المساعد غير متصل"
    
    accessible_sources = []
    for source in sources:
        try:
            user_client.get_chat(int(source["id"]))
            accessible_sources.append(source)
        except:
            pass
    
    accessible_targets = []
    for target in targets:
        try:
            user_client.get_chat(int(target["id"]))
            accessible_targets.append(target)
        except:
            pass
    
    if not accessible_sources:
        return False, "❌ لا يمكن الوصول إلى مصادر"
    
    if not accessible_targets:
        return False, "❌ لا يمكن الوصول إلى أهداف"
    
    forwarding = True
    forward_thread = threading.Thread(target=forward_messages, daemon=True)
    forward_thread.start()
    
    return True, f"✅ **تم التشغيل**\n\n• {len(accessible_sources)} مصدر\n• {len(accessible_targets)} هدف"

def stop_forwarding():
    global forwarding
    
    if not forwarding:
        return False, "⚠️ غير مفعل"
    
    forwarding = False
    
    if forward_thread and forward_thread.is_alive():
        forward_thread.join(timeout=5)
    
    return True, "✅ **تم الإيقاف**"

@bot.on_message(filters.command("start"))
def start_cmd(client, message):
    user_id = message.from_user.id
    
    if not is_admin(user_id):
        keyboard = InlineKeyboardMarkup([
            [InlineKeyboardButton("📞 تواصل مع المسؤول", url=ADMIN_LINK)]
        ])
        message.reply_text("⛔ **عذرا البوت ليس مخصص لك**\n\n📞 **لطلب تنصيب بوت تواصل مع المسؤول:**", reply_markup=keyboard)
        return
    
    show_main_menu(client, message)

def show_main_menu(client, message=None, callback=None):
    user_connected = "✅ متصل" if user_client and user_client.is_connected else "❌ غير متصل"
    forward_status = "▶️ نشط" if forwarding else "⏸️ متوقف"
    
    keyboard = [
        [InlineKeyboardButton("اضف➕ مصدر", callback_data="add_source"),
         InlineKeyboardButton("اضف➕ هدف", callback_data="add_target")],
        [InlineKeyboardButton("📋 المصادر", callback_data="list_sources"),
         InlineKeyboardButton("📋 الأهداف", callback_data="list_targets")],
        [InlineKeyboardButton("🗑️ مصادر", callback_data="del_source"),
         InlineKeyboardButton("🗑️ أهداف", callback_data="del_target")],
        [InlineKeyboardButton("👤 حساب مساعد", callback_data="user_account")],
        [InlineKeyboardButton("▶️ تشغيل" if not forwarding else "⏸️ إيقاف", callback_data="toggle_forward"),
         InlineKeyboardButton("📊 حالة", callback_data="status")]
    ]
    
    text = f"""👋 **مرحباً**

🔧 **حالة البوت:**
• النظام: {forward_status}
• الحساب المساعد: {user_connected}
• المصادر: {len(load_sources())}
• الأهداف: {len(load_targets())}
    """
    
    if callback:
        callback.message.edit_text(text, reply_markup=InlineKeyboardMarkup(keyboard))
    elif message:
        message.reply_text(text, reply_markup=InlineKeyboardMarkup(keyboard))

@bot.on_callback_query()
def callback_handler(client, callback):
    user_id = callback.from_user.id
    
    if not is_admin(user_id):
        callback.answer("⛔ مخصص للمسؤول فقط", show_alert=True)
        return
    
    data = callback.data
    
    try:
        if data == "add_source":
            set_user_state(user_id, "wait_source")
            callback.message.edit_text(
                "📥 **إضافة مصدر**\n\nأرسل رابط/معرف القناة/المجموعة:",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 رجوع", callback_data="back_main")]])
            )
        elif data == "add_target":
            set_user_state(user_id, "wait_target")
            callback.message.edit_text(
                "📤 **إضافة هدف**\n\nأرسل رابط/معرف القناة/المجموعة:",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 رجوع", callback_data="back_main")]])
            )
        elif data == "toggle_forward":
            if forwarding:
                success, msg = stop_forwarding()
            else:
                success, msg = start_forwarding()
            
            keyboard = InlineKeyboardMarkup([
                [InlineKeyboardButton("🔙 رجوع", callback_data="back_main")]
            ])
            callback.message.edit_text(msg, reply_markup=keyboard)
        elif data == "list_sources":
            sources = load_sources()
            if not sources:
                text = "📋 **المصادر:**\n\n❌ لا توجد."
            else:
                text = "📋 **المصادر:**\n\n"
                for i, src in enumerate(sources, 1):
                    accessible = "✅"
                    if user_client and user_client.is_connected:
                        try:
                            user_client.get_chat(int(src["id"]))
                        except:
                            accessible = "❌"
                    text += f"{i}. **{src.get('name', 'غير معروف')}** ({src.get('type', '')}) {accessible}\n"
            callback.message.edit_text(
                text,
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 رجوع", callback_data="back_main")]])
            )
        elif data == "list_targets":
            targets = load_targets()
            if not targets:
                text = "📋 **الأهداف:**\n\n❌ لا توجد."
            else:
                text = "📋 **الأهداف:**\n\n"
                for i, tgt in enumerate(targets, 1):
                    accessible = "✅"
                    if user_client and user_client.is_connected:
                        try:
                            user_client.get_chat(int(tgt["id"]))
                        except:
                            accessible = "❌"
                    text += f"{i}. **{tgt.get('name', 'غير معروف')}** ({tgt.get('type', '')}) {accessible}\n"
            callback.message.edit_text(
                text,
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 رجوع", callback_data="back_main")]])
            )
        elif data == "del_source":
            sources = load_sources()
            if not sources:
                callback.answer("❌ لا توجد مصادر", show_alert=True)
                return
            buttons = []
            for src in sources:
                name = src.get('name', 'غير معروف')[:20]
                buttons.append([InlineKeyboardButton(f"🗑️ {name}", callback_data=f"del_src_{src['id']}")])
            buttons.append([InlineKeyboardButton("🔙 رجوع", callback_data="back_main")])
            callback.message.edit_text("🗑️ **اختر مصدر لحذفه:**", reply_markup=InlineKeyboardMarkup(buttons))
        elif data == "del_target":
            targets = load_targets()
            if not targets:
                callback.answer("❌ لا توجد أهداف", show_alert=True)
                return
            buttons = []
            for tgt in targets:
                name = tgt.get('name', 'غير معروف')[:20]
                buttons.append([InlineKeyboardButton(f"🗑️ {name}", callback_data=f"del_tgt_{tgt['id']}")])
            buttons.append([InlineKeyboardButton("🔙 رجوع", callback_data="back_main")])
            callback.message.edit_text("🗑️ **اختر هدف لحذفه:**", reply_markup=InlineKeyboardMarkup(buttons))
        elif data == "user_account":
            user_status = "✅ متصل" if user_client and user_client.is_connected else "❌ غير متصل"
            text = f"👤 **إدارة الحساب المساعد**\n\n🔧 **الحالة:** {user_status}"
            keyboard = []
            if user_client and user_client.is_connected:
                keyboard.append([InlineKeyboardButton("📊 معلومات", callback_data="user_info")])
                keyboard.append([InlineKeyboardButton("🔌 قطع الاتصال", callback_data="user_disconnect")])
            keyboard.append([InlineKeyboardButton("📱 تسجيل دخول", callback_data="login_phone")])
            keyboard.append([InlineKeyboardButton("🌐 فتح IVASMS", callback_data="open_ivasms")])
            keyboard.append([InlineKeyboardButton("🔑 جلسة جاهزة", callback_data="add_user_session")])
            keyboard.append([InlineKeyboardButton("🔙 رجوع", callback_data="back_main")])
            callback.message.edit_text(text, reply_markup=InlineKeyboardMarkup(keyboard))
        elif data == "login_phone":
            set_user_state(user_id, "wait_phone")
            callback.message.edit_text(
                "📱 **تسجيل الدخول**\n\nأرسل رقم الهاتف:",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 رجوع", callback_data="user_account")]])
            )
        elif data == "open_ivasms":
            success, msg = open_ivasms_browser()
            callback.answer(msg, show_alert=True)
        elif data == "add_user_session":
            set_user_state(user_id, "wait_user_session")
            callback.message.edit_text(
                "🔑 **جلسة جاهزة**\n\nأرسل كود الجلسة:",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 رجوع", callback_data="user_account")]])
            )
        elif data == "user_disconnect":
            if forwarding:
                callback.answer("⚠️ أوقف النظام أولاً", show_alert=True)
                return
            success, msg = disconnect_user_client()
            callback.answer(msg)
            show_main_menu(client, callback=callback)
        elif data == "user_info":
            if user_client and user_client.is_connected:
                try:
                    me = user_client.get_me()
                    text = f"""👤 **معلومات الحساب:**
• **الاسم:** {me.first_name}
• **المعرف:** @{me.username if me.username else 'لا يوجد'}
• **رقم الهاتف:** {me.phone_number if me.phone_number else 'غير معروف'}
• **الحالة:** ✅ متصل"""
                except Exception as e:
                    text = f"❌ خطأ: {str(e)}"
            else:
                text = "❌ غير متصل"
            keyboard = InlineKeyboardMarkup([
                [InlineKeyboardButton("🔙 رجوع", callback_data="user_account")]
            ])
            callback.message.edit_text(text, reply_markup=keyboard)
        elif data.startswith("del_src_"):
            channel_id = data.replace("del_src_", "")
            sources = load_sources()
            sources = [s for s in sources if s['id'] != channel_id]
            save_sources(sources)
            callback.answer("✅ تم الحذف")
            show_main_menu(client, callback=callback)
        elif data.startswith("del_tgt_"):
            channel_id = data.replace("del_tgt_", "")
            targets = load_targets()
            targets = [t for t in targets if t['id'] != channel_id]
            save_targets(targets)
            callback.answer("✅ تم الحذف")
            show_main_menu(client, callback=callback)
        elif data == "status":
            sources = load_sources()
            targets = load_targets()
            user_connected = "✅ متصل" if user_client and user_client.is_connected else "❌ غير متصل"
            forward_status = "▶️ نشط" if forwarding else "⏸️ متوقف"
            
            accessible_sources = 0
            if user_client and user_client.is_connected:
                for source in sources:
                    try:
                        user_client.get_chat(int(source["id"]))
                        accessible_sources += 1
                    except:
                        pass
            
            accessible_targets = 0
            if user_client and user_client.is_connected:
                for target in targets:
                    try:
                        user_client.get_chat(int(target["id"]))
                        accessible_targets += 1
                    except:
                        pass
            
            text = f"""📊 **حالة النظام:**
• النظام: {forward_status}
• الحساب المساعد: {user_connected}
• المصادر: {len(sources)} (✅ {accessible_sources})
• الأهداف: {len(targets)} (✅ {accessible_targets})
• الوقت: {datetime.now().strftime('%H:%M:%S')}"""
            
            callback.message.edit_text(
                text,
                reply_markup=InlineKeyboardMarkup([
                    [InlineKeyboardButton("🔄 تحديث", callback_data="status"),
                     InlineKeyboardButton("🔙 رجوع", callback_data="back_main")]
                ])
            )
        elif data == "back_main":
            show_main_menu(client, callback=callback)
        
        callback.answer()
    except Exception as e:
        print(f"Callback error: {e}")
        show_main_menu(client, callback=callback)

@bot.on_message(filters.text & ~filters.command("start"))
def handle_text(client, message):
    global user_client
    user_id = message.from_user.id
    
    if not is_admin(user_id):
        return
    
    state = get_user_state(user_id)
    text = message.text.strip()
    
    if not state:
        return
    
    if state == "wait_source":
        success, msg = add_source_channel(text, user_id)
        keyboard = InlineKeyboardMarkup([
            [InlineKeyboardButton("🔙 رجوع", callback_data="back_main")]
        ])
        message.reply_text(msg, reply_markup=keyboard)
        clear_user_state(user_id)
    elif state == "wait_target":
        success, msg = add_target_channel(text, user_id)
        keyboard = InlineKeyboardMarkup([
            [InlineKeyboardButton("🔙 رجوع", callback_data="back_main")]
        ])
        message.reply_text(msg, reply_markup=keyboard)
        clear_user_state(user_id)
    elif state == "wait_user_session":
        success = add_user_session_from_string(text)
        if success:
            msg = "✅ **تم الإضافة**"
        else:
            msg = "❌ **فشل الإضافة**"
        keyboard = InlineKeyboardMarkup([
            [InlineKeyboardButton("🔙 رجوع", callback_data="back_main")]
        ])
        message.reply_text(msg, reply_markup=keyboard)
        clear_user_state(user_id)
    elif state == "wait_phone":
        phone_number = text
        login_details[user_id] = {"phone_number": phone_number, "step": "phone"}
        set_user_state(user_id, "wait_code")
        try:
            if user_client and user_client.is_connected:
                user_client.stop()
            user_client = Client(f"user_{phone_number}", api_id=API_ID, api_hash=API_HASH)
            user_client.connect()
            sent_code = user_client.send_code(phone_number)
            login_details[user_id]["phone_code_hash"] = sent_code.phone_code_hash
            msg = f"📱 **تم الإرسال إلى {phone_number}**\n\n🔢 **أرسل الكود:**"
            keyboard = InlineKeyboardMarkup([
                [InlineKeyboardButton("🔄 إعادة إرسال", callback_data="login_phone")],
                [InlineKeyboardButton("🔙 رجوع", callback_data="user_account")]
            ])
            message.reply_text(msg, reply_markup=keyboard)
        except Exception as e:
            error_msg = str(e)
            if "PHONE_NUMBER_INVALID" in error_msg:
                msg = "❌ **رقم غير صحيح**"
            elif "PHONE_NUMBER_BANNED" in error_msg:
                msg = "❌ **رقم محظور**"
            else:
                msg = f"❌ **خطأ:** {error_msg}"
            keyboard = InlineKeyboardMarkup([
                [InlineKeyboardButton("🔄 محاولة", callback_data="login_phone")],
                [InlineKeyboardButton("🔙 رجوع", callback_data="user_account")]
            ])
            message.reply_text(msg, reply_markup=keyboard)
            clear_user_state(user_id)
            if user_id in login_details:
                del login_details[user_id]
    elif state == "wait_code":
        code = text
        if user_id not in login_details:
            message.reply_text("❌ انتهت الجلسة")
            clear_user_state(user_id)
            return
        phone_number = login_details[user_id]["phone_number"]
        phone_code_hash = login_details[user_id]["phone_code_hash"]
        try:
            user_client.sign_in(phone_number=phone_number, phone_code_hash=phone_code_hash, phone_code=code)
            save_phone_session()
            me = user_client.get_me()
            msg = f"✅ **تم التسجيل**\n\n👤 **الاسم:** {me.first_name}"
            if user_id in login_details:
                del login_details[user_id]
            clear_user_state(user_id)
            keyboard = InlineKeyboardMarkup([
                [InlineKeyboardButton("🔙 رجوع", callback_data="back_main")]
            ])
            message.reply_text(msg, reply_markup=keyboard)
        except Exception as e:
            error_msg = str(e)
            if "PHONE_CODE_INVALID" in error_msg:
                msg = "❌ **كود غير صحيح**"
            elif "PHONE_CODE_EXPIRED" in error_msg:
                msg = "❌ **كود منتهي**"
            elif "SESSION_PASSWORD_NEEDED" in error_msg:
                msg = "🔐 **أرسل كلمة المرور:**"
                login_details[user_id]["step"] = "password"
                set_user_state(user_id, "wait_password")
                keyboard = InlineKeyboardMarkup([
                    [InlineKeyboardButton("🔙 رجوع", callback_data="user_account")]
                ])
                message.reply_text(msg, reply_markup=keyboard)
                return
            else:
                msg = f"❌ **خطأ:** {error_msg}"
            keyboard = InlineKeyboardMarkup([
                [InlineKeyboardButton("🔄 محاولة", callback_data="login_phone")],
                [InlineKeyboardButton("🔙 رجوع", callback_data="user_account")]
            ])
            message.reply_text(msg, reply_markup=keyboard)
            clear_user_state(user_id)
            if user_id in login_details:
                del login_details[user_id]
    elif state == "wait_password":
        password = text
        if user_id not in login_details:
            message.reply_text("❌ انتهت الجلسة")
            clear_user_state(user_id)
            return
        try:
            user_client.check_password(password=password)
            save_phone_session()
            me = user_client.get_me()
            msg = f"✅ **تم التسجيل**\n\n👤 **الاسم:** {me.first_name}"
            if user_id in login_details:
                del login_details[user_id]
            clear_user_state(user_id)
            keyboard = InlineKeyboardMarkup([
                [InlineKeyboardButton("🔙 رجوع", callback_data="back_main")]
            ])
            message.reply_text(msg, reply_markup=keyboard)
        except Exception as e:
            error_msg = str(e)
            if "PASSWORD_HASH_INVALID" in error_msg:
                msg = "❌ **كلمة مرور خاطئة**"
            else:
                msg = f"❌ **خطأ:** {error_msg}"
            keyboard = InlineKeyboardMarkup([
                [InlineKeyboardButton("🔄 محاولة", callback_data="login_phone")],
                [InlineKeyboardButton("🔙 رجوع", callback_data="user_account")]
            ])
            message.reply_text(msg, reply_markup=keyboard)
            clear_user_state(user_id)
            if user_id in login_details:
                del login_details[user_id]

def add_user_session_from_string(session_string):
    global user_client
    try:
        if user_client and user_client.is_connected:
            user_client.stop()
        for session_file in ["user_session.txt", PHONE_SESSION_FILE]:
            if os.path.exists(session_file):
                os.remove(session_file)
        with open("user_session.txt", "w") as f:
            f.write(session_string.strip())
        user_client = Client("user_account", session_string=session_string.strip(), api_id=API_ID, api_hash=API_HASH)
        user_client.start()
        return True
    except Exception as e:
        print(f"Session error: {e}")
        return False

def set_user_state(user_id, state):
    user_states[user_id] = state

def get_user_state(user_id):
    return user_states.get(user_id)

def clear_user_state(user_id):
    if user_id in user_states:
        del user_states[user_id]

def main():
    print("\n" + "="*50)
    print("🛠️ أداة IVASMS")
    print("="*50)
    
    # تشغيل الأداة مباشرة بدلاً من البوت
    open_ivasms_browser()
    
    print("\n✅ تم تنفيذ المهمة.")
    input("اضغط Enter للخروج...")

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n⏹️ تم الإيقاف")
    except Exception as e:
        print(f"\n❌ خطأ: {e}")