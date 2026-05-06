import json
from datetime import datetime, date
import os

def calculate_priority(weight, due_date_str):
    today = date(2026, 5, 6) # Using the date from session context
    due_date = datetime.strptime(due_date_str, '%Y-%m-%d').date()
    days_left = (due_date - today).days
    
    if days_left < 0:
        # Task is overdue, give it a high priority base but maybe it's too late?
        # For recovery planning, let's assume overdue tasks are top priority.
        return weight * 2 
    
    # Priority increases as days_left decreases
    # Score = weight / (days_left + 1)
    return round(weight / (days_left + 1), 2)

def generate_planner(course_ids):
    if not os.path.exists('shnaton.json'):
        print("Error: shnaton.json not found.")
        return
    
    with open('shnaton.json', 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    all_tasks = []
    course_map = {course['id']: course for course in data}
    
    for cid in course_ids:
        if cid in course_map:
            course = course_map[cid]
            for req in course['requirements']:
                score = calculate_priority(req['weight'], req['due'])
                all_tasks.append({
                    'course_name': course['name'],
                    'course_id': cid,
                    'task': req['task'],
                    'weight': req['weight'],
                    'due': req['due'],
                    'priority_score': score
                })
        else:
            print(f"Warning: Course ID {cid} not found in shnaton.json")

    # Sort tasks by priority score descending
    sorted_tasks = sorted(all_tasks, key=lambda x: x['priority_score'], reverse=True)
    return sorted_tasks

def generate_html(tasks):
    html_template = """
    <!DOCTYPE html>
    <html lang="he" dir="rtl">
    <head>
        <meta charset="UTF-8">
        <title>תוכנית התאוששות אקדמית</title>
        <style>
            body {{ font-family: sans-serif; background-color: #f4f4f9; color: #333; margin: 20px; }}
            h1 {{ color: #2c3e50; text-align: center; }}
            table {{ width: 100%; border-collapse: collapse; margin-top: 20px; background: white; }}
            th, td {{ border: 1px solid #ddd; padding: 12px; text-align: right; }}
            th {{ background-color: #3498db; color: white; }}
            tr:nth-child(even) {{ background-color: #f2f2f2; }}
            tr:hover {{ background-color: #e1f5fe; }}
            .score {{ font-weight: bold; color: #e74c3c; }}
        </style>
    </head>
    <body>
        <h1>לו"ז התאוששות אקדמית</h1>
        <table>
            <thead>
                <tr>
                    <th>קורס</th>
                    <th>מטלה</th>
                    <th>משקל (%)</th>
                    <th>תאריך הגשה</th>
                    <th>ציון עדיפות</th>
                </tr>
            </thead>
            <tbody>
                {rows}
            </tbody>
        </table>
    </body>
    </html>
    """
    
    rows = ""
    for task in tasks:
        rows += f"""
        <tr>
            <td>{task['course_name']} ({task['course_id']})</td>
            <td>{task['task']}</td>
            <td>{task['weight']}</td>
            <td>{task['due']}</td>
            <td class="score">{task['priority_score']}</td>
        </tr>
        """
    
    with open('recovery_schedule.html', 'w', encoding='utf-8') as f:
        f.write(html_template.format(rows=rows))
    
    print("HTML schedule generated: recovery_schedule.html")

if __name__ == "__main__":
    ids_input = input("Enter course IDs separated by space (e.g., 55110 55701): ")
    course_ids = ids_input.split()
    
    tasks = generate_planner(course_ids)
    if tasks:
        generate_html(tasks)
        for t in tasks:
            print(f"[{t['priority_score']}] {t['course_name']}: {t['task']} (Due: {t['due']})")
    else:
        print("No tasks found for the provided course IDs.")
