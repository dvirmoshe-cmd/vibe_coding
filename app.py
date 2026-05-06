from fastapi import FastAPI, Query
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
import requests
from bs4 import BeautifulSoup
import json
import re
from typing import List, Optional

app = FastAPI()

# Sample data for fallback/demo
MOCK_DATA = {
    "55110": {
        "name": "מבוא לכלכלה א",
        "credits": 4,
        "attendance": "חובה (80%)",
        "grade_composition": [
            {"task": "תרגילים שבועיים", "weight": 10},
            {"task": "מבחן אמצע", "weight": 20},
            {"task": "מבחן סופי", "weight": 70}
        ]
    },
    "55701": {
        "name": "ניהול סיכונים",
        "credits": 3,
        "attendance": "אין",
        "grade_composition": [
            {"task": "ניתוח אירוע", "weight": 30},
            {"task": "פרויקט גמר", "weight": 70}
        ]
    }
}

def scrape_huji(course_id: str):
    url = f"https://shnaton.huji.ac.il/index.php/NewSyl/{course_id}/1/2026/"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/114.0.0.0 Safari/537.36",
        "Accept-Language": "he,en-US;q=0.9,en;q=0.8"
    }
    
    try:
        response = requests.get(url, headers=headers, timeout=15)
        if response.status_code == 200:
            soup = BeautifulSoup(response.text, 'html.parser')
            
            # Extract Course Name
            name_tag = soup.find(['h1', 'h2'], class_=re.compile(r'.*')) or soup.find('title')
            course_name = name_tag.text.split('|')[0].strip() if name_tag else f"קורס {course_id}"
            
            # Extract Attendance
            attendance = "לא צוין"
            attendance_header = soup.find(lambda tag: tag.name in ["td", "th", "div"] and "דרישות נוכחות" in tag.text)
            if attendance_header:
                attendance_val = attendance_header.find_next(['td', 'div'])
                if attendance_val:
                    attendance = attendance_val.text.strip()

            # Extract Grade Composition
            grade_comp = []
            grade_header = soup.find(lambda tag: tag.name in ["td", "th", "div"] and "מרכיבי הציון" in tag.text)
            if grade_header:
                # Typically the composition is in a table following the header
                parent_table = grade_header.find_parent('table') or grade_header.find_next('table')
                if parent_table:
                    for row in parent_table.find_all('tr')[1:]: # Skip header row
                        cols = row.find_all('td')
                        if len(cols) >= 2:
                            task_name = cols[0].text.strip()
                            weight_str = re.search(r'(\d+)%', cols[1].text)
                            if weight_str:
                                weight = int(weight_str.group(1))
                                grade_comp.append({"task": task_name, "weight": weight})

            # If scraping failed to find anything substantial, use mock for the specific IDs
            if not grade_comp and course_id in MOCK_DATA:
                return MOCK_DATA[course_id]

            return {
                "name": course_name,
                "credits": "נלמד מהסילבוס", # Credits usually require a different detail page but can be found in some views
                "attendance": attendance,
                "grade_composition": grade_comp
            }
    except Exception as e:
        print(f"Scrape error for {course_id}: {e}")
    
    return MOCK_DATA.get(course_id, {"name": f"Unknown {course_id}", "credits": 0, "attendance": "N/A", "grade_composition": []})

@app.get("/api/plan")
async def get_plan(ids: str):
    course_ids = [id.strip() for id in ids.split(",") if id.strip()]
    results = []
    
    for cid in course_ids:
        data = scrape_huji(cid)
        # Calculate Priority Score (higher weight = higher priority)
        for task in data['grade_composition']:
            task['priority_score'] = round(task['weight'] * 1.5, 1) # Simple weighted score
            
        results.append({
            "id": cid,
            **data
        })
    
    return results

@app.get("/", response_class=HTMLResponse)
async def get_index():
    with open("index.html", "r", encoding="utf-8") as f:
        return f.read()

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
