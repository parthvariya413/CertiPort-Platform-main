#!/usr/bin/env python3
"""
Database migration script to add gender column to Trainee and Intern tables.
Run this script to update existing database with gender fields if missing.
"""

import sqlite3
import os

def update_database():
    db_path = 'instance/interns.db'
    
    if not os.path.exists(db_path):
        print(f"Database not found at {db_path}")
        return
    
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    try:
        # Check if gender column already exists on trainee
        cursor.execute("PRAGMA table_info(trainee)")
        columns = [column[1] for column in cursor.fetchall()]
        
        if 'gender' not in columns:
            print("Adding gender column to trainee table...")
            cursor.execute("ALTER TABLE trainee ADD COLUMN gender TEXT DEFAULT 'Male'")
            
            # Update existing records to have a default gender
            cursor.execute("UPDATE trainee SET gender = 'Male' WHERE gender IS NULL")
            
            print("Gender column added successfully!")
            print("All existing trainees have been set to 'Male' by default.")
            print("You can manually update specific records if needed.")
        else:
            print("Gender column already exists in trainee table.")

        # Check if gender column exists on intern
        cursor.execute("PRAGMA table_info(intern)")
        intern_columns = [column[1] for column in cursor.fetchall()]
        if 'gender' not in intern_columns:
            print("Adding gender column to intern table...")
            cursor.execute("ALTER TABLE intern ADD COLUMN gender TEXT DEFAULT 'Male'")
            cursor.execute("UPDATE intern SET gender = 'Male' WHERE gender IS NULL")
            print("Gender column added to intern table!")
        else:
            print("Gender column already exists in intern table.")
        
        conn.commit()
        
    except Exception as e:
        print(f"Error updating database: {e}")
        conn.rollback()
    finally:
        conn.close()

if __name__ == "__main__":
    print("Starting database migration...")
    update_database()
    print("Migration completed!")
