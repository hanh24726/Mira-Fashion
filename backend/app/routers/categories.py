from fastapi import APIRouter
from ..database import get_connection

router = APIRouter(
    prefix="/api/categories",
    tags=["Categories"]
)


@router.get("")
def get_categories():
    connection = get_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute("""
            SELECT id, name, path, parent_id
            FROM categories
            ORDER BY id
        """)

        rows = cursor.fetchall()

    finally:
        cursor.close()
        connection.close()

    # Tạo danh sách danh mục dạng cây
    categories = {}

    for row in rows:
        categories[row["id"]] = {
            "id": row["id"],
            "name": row["name"],
            "path": row["path"],
            "parent_id": row["parent_id"],
            "children": []
        }

    roots = []

    for row in rows:
        category = categories[row["id"]]
        parent_id = row["parent_id"]

        if parent_id is None or parent_id not in categories:
            roots.append(category)
        else:
            categories[parent_id]["children"].append(category)

    return roots
