#!/usr/bin/env python3
"""
Quick Database Fix for OTP System
"""

import sqlite3
from werkzeug.security import generate_password_hash

def quick_fix():
    print("🔧 Quick database fix...")
    
    try:
        conn = sqlite3.connect('instance/interns.db')
        cursor = conn.cursor()
        
        # Check admin table structure
        cursor.execute("PRAGMA table_info(admin)")
        columns = cursor.fetchall()
        print("📋 Admin table columns:")
        for col in columns:
            print(f"  {col[1]} ({col[2]})")
        
        # Check current admin
        cursor.execute("SELECT username, email FROM admin WHERE username = 'admin'")
        admin = cursor.fetchone()
        print(f"\n👤 Current admin: {admin}")
        
        if admin and admin[1]:
            print("✅ Admin email already set")
        else:
            print("❌ Fixing admin email...")
            
            # Update admin email
            cursor.execute("UPDATE admin SET email = 'pvariya807@gmail.com' WHERE username = 'admin'")
            print("✅ Admin email updated")
        
        # Final check
        cursor.execute("SELECT username, email FROM admin WHERE username = 'admin'")
        final_admin = cursor.fetchone()
        print(f"✅ Final admin: {final_admin}")
        
        conn.commit()
        conn.close()
        print("🎉 Database fixed!")
        
    except Exception as e:
        print(f"❌ Error: {e}")

if __name__ == '__main__':
    quick_fix()
