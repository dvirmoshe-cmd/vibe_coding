import os
import google.generativeai as genai
from dotenv import load_dotenv

print("--- האפליקציה מתחילה לרוץ ---")

# טעינת המפתח
load_dotenv()
api_key = os.getenv("GEMINI_API_KEY")

if not api_key:
    print("שגיאה: לא נמצא מפתח API בקובץ .env")
else:
    print("המפתח זוהה, מתחבר ל-Gemini...")
    genai.configure(api_key=api_key)
    model = genai.GenerativeModel('gemini-1.5-flash')
    
    try:
        response = model.generate_content("תכתוב בבקשה משפט קצר שבודק שהכל עובד")
        print("\nתשובה מ-Gemini:")
        print(response.text)
    except Exception as e:
        print(f"קרתה שגיאה בתקשורת: {e}")

print("\n--- הריצה הסתיימה ---")