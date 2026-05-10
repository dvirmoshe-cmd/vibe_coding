@echo off
echo =======================================
echo     UPLOADING TO GITHUB... 
echo =======================================

:: הוספת כל השינויים
git add .

:: בקשה להכנסת הודעת קומיט (או שימוש בברירת מחדל)
set /p commit_msg="Enter commit message (or press Enter for 'Quick Sync'): "
if "%commit_msg%"=="" set commit_msg=Quick Sync

:: ביצוע הקומיט
git commit -m "%commit_msg%"

:: דחיפה לענן
git push origin main

echo =======================================
echo     DONE! YOUR CODE IS SECURE.
echo =======================================
pause