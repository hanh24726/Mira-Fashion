from fastapi import APIRouter, HTTPException, Query

from ..services.product_service import get_product, list_products, product_filter_options

router = APIRouter(prefix="/api/products", tags=["Products"])


@router.get("")
def products(
    page: int = Query(1, ge=1),
    limit: int = Query(12, ge=1, le=100),
    search: str | None = Query(None, max_length=200),
    category_id: int | None = Query(None, ge=1),
    min_price: int | None = Query(None, ge=0),
    max_price: int | None = Query(None, ge=0),
    sort: str = Query("newest", pattern="^(newest|oldest|price_asc|price_desc|name_asc)$"),
    size: str | None = Query(None, max_length=180),
    color: str | None = Query(None, max_length=180),
    brand: str | None = Query(None, max_length=255),
):
    if min_price is not None and max_price is not None and min_price > max_price:
        raise HTTPException(status_code=422, detail="min_price phai <= max_price")
    return list_products(page, limit, search, category_id, min_price, max_price, sort, size, color, brand)


@router.get("/filters")
def filter_options():
    return product_filter_options()


@router.get("/{product_id}")
def product_detail(product_id: int):
    if product_id < 1:
        raise HTTPException(status_code=404, detail="Khong tim thay san pham")
    product = get_product(product_id)
    if product is None:
        raise HTTPException(status_code=404, detail="Khong tim thay san pham")
    return product
