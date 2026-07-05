from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, EmailStr, Field
from typing import List, Optional
import re

app = FastAPI()

assets = [
    {"id": 1, "serial_number": "SN-MAC-01", "model": "MacBook Pro M3", "stock_available": 5, "status": "READY"},
    {"id": 2, "serial_number": "SN-DELL-02", "model": "Dell UltraSharp 27", "stock_available": 10, "status": "READY"},
    {"id": 3, "serial_number": "SN-THINK-03", "model": "ThinkPad X1 Carbon", "stock_available": 0, "status": "REPAIRING"}
]

allocations = []

VALID_STATUSES = {"READY", "ALLOCATED", "REPAIRING", "SCRAPPED"}
EMAIL_REGEX = r"^[\w\.-]+@[\w\.-]+\.\w+$"


class Asset(BaseModel):
    serial_number: str
    model: str = Field(..., min_length=2, max_length=255)
    stock_available: int = Field(..., ge=0)
    status: str


class AssetUpdate(BaseModel):
    serial_number: Optional[str] = None
    model: Optional[str] = Field(None, min_length=2, max_length=255)
    stock_available: Optional[int] = Field(None, ge=0)
    status: Optional[str] = None


class Allocation(BaseModel):
    asset_id: int
    employee_email: str
    allocated_quantity: int
    start_date: str
    duration_months: int


@app.post("/assets")
def create_asset(asset: Asset):
    if asset.status not in VALID_STATUSES:
        raise HTTPException(status_code=400, detail="Invalid status")

    for a in assets:
        if a["serial_number"] == asset.serial_number:
            raise HTTPException(status_code=400, detail="Duplicate serial_number")

    new_id = max([a["id"] for a in assets], default=0) + 1
    new_asset = asset.model_dump()
    new_asset["id"] = new_id
    assets.append(new_asset)
    return new_asset


@app.get("/assets")
def get_assets(
    keyword: Optional[str] = None,
    status: Optional[str] = None,
    min_stock: Optional[int] = None
):
    result = assets

    if keyword:
        pattern = re.compile(keyword, re.IGNORECASE)
        result = [
            a for a in result
            if pattern.search(a["serial_number"]) or pattern.search(a["model"])
        ]

    if status:
        result = [a for a in result if a["status"] == status]

    if min_stock is not None:
        result = [a for a in result if a["stock_available"] >= min_stock]

    return result


@app.get("/assets/{asset_id}")
def get_asset(asset_id: int):
    for a in assets:
        if a["id"] == asset_id:
            return a
    raise HTTPException(status_code=404, detail="Asset not found")


@app.put("/assets/{asset_id}")
def update_asset(asset_id: int, update: AssetUpdate):
    for a in assets:
        if a["id"] == asset_id:

            if update.serial_number:
                for x in assets:
                    if x["serial_number"] == update.serial_number and x["id"] != asset_id:
                        raise HTTPException(status_code=400, detail="Duplicate serial_number")
                a["serial_number"] = update.serial_number

            if update.model is not None:
                a["model"] = update.model

            if update.stock_available is not None:
                a["stock_available"] = update.stock_available

            if update.status is not None:
                if update.status not in VALID_STATUSES:
                    raise HTTPException(status_code=400, detail="Invalid status")
                a["status"] = update.status

            return a

    raise HTTPException(status_code=404, detail="Asset not found")


@app.delete("/assets/{asset_id}")
def delete_asset(asset_id: int):
    for i, a in enumerate(assets):
        if a["id"] == asset_id:
            return assets.pop(i)
    raise HTTPException(status_code=404, detail="Asset not found")


@app.post("/allocations")
def create_allocation(allocation: Allocation):
    if not re.match(EMAIL_REGEX, allocation.employee_email):
        raise HTTPException(status_code=400, detail="Invalid email format")

    if allocation.allocated_quantity <= 0:
        raise HTTPException(status_code=400, detail="allocated_quantity must be > 0")

    if allocation.duration_months < 1 or allocation.duration_months > 12:
        raise HTTPException(status_code=400, detail="duration_months must be 1-12")

    asset = next((a for a in assets if a["id"] == allocation.asset_id), None)
    if not asset:
        raise HTTPException(status_code=404, detail="Asset not found")

    if asset["status"] != "READY":
        raise HTTPException(status_code=400, detail="Asset not available for allocation")

    if allocation.allocated_quantity > asset["stock_available"]:
        raise HTTPException(status_code=400, detail="Not enough stock available")

    asset["stock_available"] -= allocation.allocated_quantity

    new_id = max([x["id"] for x in allocations], default=0) + 1
    new_allocation = allocation.model_dump()
    new_allocation["id"] = new_id
    allocations.append(new_allocation)

    return new_allocation


@app.get("/allocations")
def get_allocations():
    return allocations