 pehele #!/usr/bin/env python3
"""
Complete Database Fix Script
"""

from app import app, db, Admin
from werkzeug.security import generate_password_hash
import sqlite3

def fix_database():
    print("🔧 Starting database fix...")
    
    with app.app_context():
        try:
            # Check if admin table has email column
            with db.engine.connect() as conn:
                # Add email column if missing
                try:
                    conn.execute("ALTER TABLE admin ADD COLUMN email VARCHAR(120)")
                    conn.commit()
                    print("✅ Email column added to admin table")
                except Exception as e:
                    print(f"ℹ️ Email column already exists: {e}")
                
                # Check current admin data
                result = conn.execute("SELECT username, email FROM admin WHERE username = 'admin'")
                admin_data = result.fetchone()
                
                if admin_data:
                    print(f"ℹ️ Current admin: {admin_data}")
                    
                    # Update admin email
                    conn.execute("UPDATE admin SET email = 'pvariya807@gmail.com' WHERE username = 'admin'")
                    conn.commit()
                    print("✅ Admin email updated to pvariya807@gmail.com")
                else:
                    print("❌ Admin user not found, creating...")
                    
                    # Create admin user
                    admin = Admin(
                        username='admin',
                        email='pvariya807@gmail.com',
                        password_hash=generate_password_hash('admin123')
                    )
                    db.session.add(admin)
                    db.session.commit()
                    print("✅ Admin user created with email")
                
                # Final verification
                result = conn.execute("SELECT username, email FROM admin WHERE username = 'admin'")
                final_admin = result.fetchone()
                print(f"✅ Final admin status: {final_admin}")
                
        except Exception as e:
            print(f"❌ Database error: {e}")
            
            # Fallback: direct SQLite fix
            print("🔄 Trying direct SQLite fix...")
            try:
                conn = sqlite3.connect('instance/interns.db')
                cursor = conn.cursor()
                
                # Add email column
                try:
                    cursor.execute("ALTER TABLE admin ADD COLUMN email VARCHAR(120)")
                    print("✅ Email column added")
                except:
                    print("ℹ️ Email column exists")
                
                # Check admin
                cursor.execute("SELECT username, email FROM admin WHERE username = 'admin'")
                admin_check = cursor.fetchone()
                
                if admin_check:
                    cursor.execute("UPDATE admin SET email = 'pvariya807@gmail.com' WHERE username = 'admin'")
                    print("✅ Admin email updated")
                else:
                    cursor.execute("INSERT INTO admin (username, email, password_hash) VALUES (?, ?, ?)", 
                                 ('admin', 'pvariya807@gmail.com', generate_password_hash('admin123')))
                    print("✅ Admin user created")
                
                conn.commit()
                conn.close()
                print("✅ Direct SQLite fix completed")
                
            except Exception as e2:
                print(f"❌ Direct fix failed: {e2}")
    
    print("🎉 Database fix completed!")

if __name__ == '__main__':
    fix_database()
