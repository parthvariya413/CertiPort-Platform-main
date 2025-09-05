#!/usr/bin/env python3
"""
Script to add email column to admin table
"""

from app import app, db
from sqlalchemy import text

def update_database():
    with app.app_context():
        try:
            # Add email column to admin table
            with db.engine.connect() as conn:
                conn.execute(text("ALTER TABLE admin ADD COLUMN email VARCHAR(120)"))
                conn.commit()
            print("✅ Added email column to admin table")
        except Exception as e:
            print(f"ℹ️ Email column might already exist: {e}")
        
        try:
            # Update admin user with company email
            with db.engine.connect() as conn:
                conn.execute(text("UPDATE admin SET email = 'pvariya807@gmail.com' WHERE username = 'admin'"))
                conn.commit()
            print("✅ Updated admin with company email")
        except Exception as e:
            print(f"ℹ️ Admin email update: {e}")
        
        print("Database update completed!")

if __name__ == '__main__':
    update_database()
