#!/usr/bin/env python3
"""
Script to update admin user with email address
"""

from app import app, db, Admin

def update_admin_email():
    with app.app_context():
        # Get admin user
        admin = Admin.query.filter_by(username='admin').first()
        
        if admin:
            # Add email if not exists
            if not hasattr(admin, 'email') or not admin.email:
                admin.email = 'pvariya807@gmail.com'  # Company email
                db.session.commit()
                print(f"✅ Admin email updated: {admin.email}")
            else:
                print(f"ℹ️ Admin already has email: {admin.email}")
        else:
            print("❌ Admin user not found")

if __name__ == '__main__':
    update_admin_email()
