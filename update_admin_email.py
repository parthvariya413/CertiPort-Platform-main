#!/usr/bin/env python3
"""
Script to update admin accounts with email field and update database schema.
Run this after adding the email field to the Admin model.
"""

from app import app, db, Admin
from sqlalchemy import text

def update_database():
    with app.app_context():
        # Add email column if it doesn't exist
        try:
            db.engine.execute(text("ALTER TABLE admin ADD COLUMN email VARCHAR(120)"))
            print("✓ Added email column to admin table")
        except Exception as e:
            print(f"Email column might already exist: {e}")
        
        # Update existing admin with email
        admin = Admin.query.first()
        if admin and not admin.email:
            admin.email = 'admin@example.com'  # Default email for existing admin
            db.session.commit()
            print("✓ Updated existing admin with default email")
        
        print("Database update completed!")

if __name__ == "__main__":
    update_database()
