# reset_db.py
import os

if os.path.exists('hostel.db'):
    os.remove('hostel.db')
    print("Database file deleted. Now run: python app.py")
else:
    print("No database file found. You can run: python app.py")