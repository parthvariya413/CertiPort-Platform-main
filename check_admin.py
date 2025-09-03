#!/usr/bin/env python3
"""
Quick script to check and create admin account
"""

from app import app, db, Admin
from werkzeug.security import generate_password_hash

def setup_admin():
    with app.app_context():
        # Check if any admin exists
        admin = Admin.query.first()
        
        if admin:
            print(f"✓ Admin found: {admin.username}")
            if admin.email:
                print(f"  Email: {admin.email}")
            else:
                print("  No email set")
        else:
            print("✗ No admin found! Creating default admin...")
            
            # Create default admin
            admin = Admin(
                username='admin',
                email='admin@example.com',
                password_hash=generate_password_hash('admin123')
            )
            db.session.add(admin)
            db.session.commit()
            print("✓ Created default admin:")
            print("  Username: admin")
            print("  Password: admin123")
            print("  Email: admin@example.com")

if __name__ == "__main__":
    setup_admin()
