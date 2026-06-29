import sqlite3
import json
import uuid
from datetime import datetime, timezone

DB_NAME = "provenance.db"

def init_db():
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute('''
        CREATE TABLE IF NOT EXISTS submissions (
            content_id TEXT PRIMARY KEY,
            creator_id TEXT,
            timestamp TEXT,
            attribution TEXT,
            confidence REAL,
            llm_score REAL,
            stylometric_score REAL,
            status TEXT,
            appeal_reasoning TEXT,
            label TEXT
        )
    ''')
    conn.commit()
    conn.close()

def log_submission(creator_id, attribution, confidence, llm_score, stylometric_score, label, status="classified"):
    content_id = str(uuid.uuid4())
    timestamp = datetime.now(timezone.utc).isoformat()
    
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute('''
        INSERT INTO submissions (content_id, creator_id, timestamp, attribution, confidence, llm_score, stylometric_score, status, appeal_reasoning, label)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    ''', (content_id, creator_id, timestamp, attribution, confidence, llm_score, stylometric_score, status, None, label))
    conn.commit()
    conn.close()
    
    return {
        "content_id": content_id,
        "creator_id": creator_id,
        "timestamp": timestamp,
        "attribution": attribution,
        "confidence": confidence,
        "llm_score": llm_score,
        "stylometric_score": stylometric_score,
        "status": status,
        "label": label
    }

def get_log_entries(limit=10):
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    c.execute('SELECT * FROM submissions ORDER BY timestamp DESC LIMIT ?', (limit,))
    rows = c.fetchall()
    conn.close()
    return [dict(row) for row in rows]

def appeal_submission(content_id, reasoning):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute('SELECT content_id FROM submissions WHERE content_id = ?', (content_id,))
    if not c.fetchone():
        conn.close()
        return False
        
    c.execute('''
        UPDATE submissions 
        SET status = 'under_review', appeal_reasoning = ? 
        WHERE content_id = ?
    ''', (reasoning, content_id))
    conn.commit()
    conn.close()
    return True
