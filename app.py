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

from pydantic import BaseModel
from datetime import datetime, date, timedelta

class ScheduleRequest(BaseModel):
    ids: str
    work_hours: dict # e.g. {"0": [8, 17], "1": [8, 17]} where 0 is Sunday
    absence_dates: List[str] # ["2026-05-06", "2026-05-07"]

@app.post("/api/optimize")
async def optimize_schedule(req: ScheduleRequest):
    course_ids = [id.strip() for id in req.ids.split(",") if id.strip()]
    all_courses_data = []
    for cid in course_ids:
        all_courses_data.append(scrape_huji(cid))
    
    # Flatten tasks and sort by weight (Priority)
    all_tasks = []
    for course in all_courses_data:
        for task in course['grade_composition']:
            all_tasks.append({
                "course_name": course['name'],
                "task_name": task['task'],
                "weight": task['weight'],
                "is_anchor": "חובה" in course['attendance'] or "80%" in course['attendance']
            })
    
    # Sort tasks by weight descending
    all_tasks.sort(key=lambda x: x['weight'], reverse=True)
    
    # Simple 14-day Scheduler
    start_date = date(2026, 5, 6)
    schedule = []
    current_task_idx = 0
    
    for i in range(14):
        current_date = start_date + timedelta(days=i)
        date_str = current_date.strftime("%Y-%m-%d")
        
        # Check if user is absent
        if date_str in req.absence_dates:
            schedule.append({"date": date_str, "status": "Absence", "tasks": []})
            continue
            
        # Check day of week (Sunday=0 in HUJI/Israel context usually, but Python is 0=Monday)
        # Python: 0=Mon, 1=Tue, 2=Wed, 3=Thu, 4=Fri, 5=Sat, 6=Sun
        # We need to map it or just use weekday()
        # Let's assume req.work_hours keys are "0" for Monday... "6" for Sunday
        day_of_week = str(current_date.weekday())
        
        daily_tasks = []
        if day_of_week in req.work_hours:
            work_start, work_end = req.work_hours[day_of_week]
            # Assume 8 hours of work/sleep/other, rest is "Free Time"
            # For simplicity, if they work, they can fit 1 task. If not, 3 tasks.
            max_tasks = 1
        else:
            max_tasks = 3
            
        for _ in range(max_tasks):
            if current_task_idx < len(all_tasks):
                daily_tasks.append(all_tasks[current_task_idx])
                current_task_idx += 1
        
        schedule.append({
            "date": date_str,
            "day_name": current_date.strftime("%A"),
            "status": "Available",
            "tasks": daily_tasks
        })
        
    return schedule

@app.get("/", response_class=HTMLResponse)
async def get_index():
    with open("index.html", "r", encoding="utf-8") as f:
        return f.read()

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
