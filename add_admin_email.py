#!/usr/bin/env python3
"""
Quick script to add email to existing admin account
"""

from app import app, db, Admin

def add_email_to_admin():
    with app.app_context():
        # Get the first admin
        admin = Admin.query.first()
        if admin:
            if not admin.email:
                admin.email = 'admin@example.com'  # You can change this to your email
                db.session.commit()
                print(f"✓ Added email to admin '{admin.username}': {admin.email}")
            else:
                print(f"Admin '{admin.username}' already has email: {admin.email}")
        else:
            print("No admin found!")

if __name__ == "__main__":
    add_email_to_admin()
