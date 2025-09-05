#!/usr/bin/env python3
"""
Fix Admin Email Script
"""

import sqlite3
from werkzeug.security import generate_password_hash

def fix_admin_email():
    print("🔧 Fixing admin email...")
    
    try:
        conn = sqlite3.connect('instance/interns.db')
        cursor = conn.cursor()
        
        # Check if admin exists
        cursor.execute("SELECT username, email FROM admin WHERE username = 'admin'")
        admin = cursor.fetchone()
        
        if admin:
            print(f"ℹ️ Current admin: {admin}")
            
            # Update admin email
            cursor.execute("UPDATE admin SET email = 'pvariya807@gmail.com' WHERE username = 'admin'")
            print("✅ Admin email updated to pvariya807@gmail.com")
        else:
            print("❌ Admin not found, creating...")
            
            # Create admin user
            cursor.execute("INSERT INTO admin (username, email, password_hash) VALUES (?, ?, ?)", 
                         ('admin', 'pvariya807@gmail.com', generate_password_hash('admin123')))
            print("✅ Admin user created with email pvariya807@gmail.com")
        
        # Verify
        cursor.execute("SELECT username, email FROM admin WHERE username = 'admin'")
        final_admin = cursor.fetchone()
        print(f"✅ Final admin: {final_admin}")
        
        conn.commit()
        conn.close()
        print("🎉 Admin email fixed!")
        
    except Exception as e:
        print(f"❌ Error: {e}")

if __name__ == '__main__':
    fix_admin_email()
