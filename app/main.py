"""HarborFlow HF-V1 FastAPI application."""
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import JSONResponse
from contextlib import asynccontextmanager
from typing import Any, Dict, List

from app.service import HarborFlowStore, RULE_VERSION

# Module-level store instance
store = HarborFlowStore()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize store on startup."""
    # Reset store to ensure clean state for each test session
    store.reset()
    yield


app = FastAPI(title="HarborFlow API", version="1.0")

# Lifespan context manager
app.router.lifespan_context = lifespan


@app.get("/health")
def health_check():
    """Health check endpoint."""
    return {"status": "ok", "rule_version": RULE_VERSION}


@app.post("/api/v1/import/orders")
def import_orders(body: Dict[str, Any]):
    """Import orders."""
    if not isinstance(body, dict) or not isinstance(body.get("orders"), list):
        raise HTTPException(status_code=422, detail="Missing or invalid orders list")
    return store.import_orders(body["orders"])


@app.post("/api/v1/import/events")
def import_events(body: Dict[str, Any]):
    """Import events."""
    if not isinstance(body, dict) or not isinstance(body.get("events"), list):
        raise HTTPException(status_code=422, detail="Missing or invalid events list")
    return store.import_events(body["events"])


@app.get("/api/v1/orders")
def get_orders(customer_id: str = Query(..., description="Customer ID")):
    """Get orders for a customer."""
    if not customer_id or customer_id.strip() == "":
        raise HTTPException(status_code=422, detail="customer_id is required and cannot be empty")
    return {"customer_id": customer_id, "orders": store.get_orders(customer_id)}


@app.get("/api/v1/exceptions")
def get_exceptions(customer_id: str = Query(..., description="Customer ID")):
    """Get exceptions for a customer."""
    if not customer_id or customer_id.strip() == "":
        raise HTTPException(status_code=422, detail="customer_id is required and cannot be empty")
    return {"customer_id": customer_id, "rule_version": RULE_VERSION, "exceptions": store.get_exceptions(customer_id)}


@app.post("/api/v1/decisions")
def record_decision(body: Dict[str, Any]):
    """Record a human decision."""
    if not isinstance(body, dict):
        raise HTTPException(status_code=422, detail="Invalid request body")
    
    required_fields = ["customer_id", "order_id", "action", "reviewer", "decision", "reason"]
    for field in required_fields:
        if field not in body or not isinstance(body[field], str) or body[field].strip() == "":
            raise HTTPException(status_code=422, detail=f"Missing or invalid field: {field}")
    
    try:
        audit_entry = store.record_decision(
            customer_id=body["customer_id"],
            order_id=body["order_id"],
            action=body["action"],
            reviewer=body["reviewer"],
            decision=body["decision"],
            reason=body["reason"]
        )
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    except LookupError as e:
        raise HTTPException(status_code=409, detail=str(e))
    
    return audit_entry


@app.get("/api/v1/audit")
def get_audit(customer_id: str = Query(..., description="Customer ID")):
    """Get audit entries for a customer."""
    if not customer_id or customer_id.strip() == "":
        raise HTTPException(status_code=422, detail="customer_id is required and cannot be empty")
    return {"customer_id": customer_id, "decisions": store.get_audit(customer_id)}
