import sqlite3
conn = sqlite3.connect(r"C:\Users\mahek\Desktop\updated_final_NeuroCareAI\neurocare.db")
conn.row_factory = sqlite3.Row
cur = conn.cursor()

cur.execute("SELECT * FROM conversations ORDER BY message_id DESC LIMIT 10")
for row in cur.fetchall():
    print(dict(row))

conn.close()