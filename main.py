from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from datetime import datetime
import asyncpg
import os
from dotenv import load_dotenv

load_dotenv()

app = FastAPI()

# Allow your frontend to access this API (CORS)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, replace with your Vercel URL
    allow_methods=["*"],
    allow_headers=["*"],
)

DATABASE_URL = os.getenv("DATABASE_URL")

# Define the data format expected from ESP32
class TransactionData(BaseModel):
    user_id: int
    volume_liters: float
    auth_method: str = "fingerprint"

@app.post("/api/transaction")
async def record_transaction(data: TransactionData):
    """ESP32 calls this endpoint after every successful water dispense."""
    try:
        conn = await asyncpg.connect(DATABASE_URL)
        await conn.execute(
            "INSERT INTO transactions (user_id, volume_liters, auth_method) VALUES ($1, $2, $3)",
            data.user_id, data.volume_liters, data.auth_method
        )
        await conn.close()
        return {"status": "success", "message": "Transaction recorded"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/transactions")
async def get_transactions(limit: int = 100):
    """Fetch recent transactions for the dashboard."""
    conn = await asyncpg.connect(DATABASE_URL)
    rows = await conn.fetch(
        "SELECT t.*, u.name FROM transactions t JOIN users u ON t.user_id = u.id ORDER BY t.timestamp DESC LIMIT $1",
        limit
    )
    await conn.close()
    return [dict(row) for row in rows]

@app.get("/api/stats")
async def get_stats():
    """Fetch summary statistics for the dashboard cards."""
    conn = await asyncpg.connect(DATABASE_URL)
    total_volume = await conn.fetchval("SELECT COALESCE(SUM(volume_liters), 0) FROM transactions")
    total_users = await conn.fetchval("SELECT COUNT(*) FROM users")
    today_volume = await conn.fetchval(
        "SELECT COALESCE(SUM(volume_liters), 0) FROM transactions WHERE DATE(timestamp) = CURRENT_DATE"
    )
    await conn.close()
    return {
        "total_volume": float(total_volume),
        "total_users": total_users,
        "today_volume": float(today_volume)
    }