#!/usr/bin/env python3
"""
Simple Database Check Script
"""

import sqlite3

def check_database():
    try:
        conn = sqlite3.connect('instance/interns.db')
        cursor = conn.cursor()
        
        # Check admin table structure
        cursor.execute("PRAGMA table_info(admin)")
        columns = cursor.fetchall()
        print("📋 Admin table columns:")
        for col in columns:
            print(f"  {col[1]} ({col[2]})")
        
        # Check admin user
        cursor.execute("SELECT username, email FROM admin WHERE username = 'admin'")
        admin = cursor.fetchone()
        print(f"\n👤 Admin user: {admin}")
        
        conn.close()
        
        if admin and admin[1]:
            print("✅ Database is ready for OTP system!")
        else:
            print("❌ Database needs fixing!")
            
    except Exception as e:
        print(f"❌ Error: {e}")

if __name__ == '__main__':
    check_database()
