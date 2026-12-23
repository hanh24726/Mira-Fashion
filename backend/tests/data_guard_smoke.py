"""Verify cleaning on disposable fixture files only."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from crawler.scripts.clean_data import main
from crawler.scripts.data_guard import writer


def run():
    with TemporaryDirectory() as tmp:
        folder = Path(tmp)
        raw = folder / "input.json"
        product = {"Tên sản phẩm":"Sản phẩm thử", "Link sản phẩm":"https://tiki.vn/test-p123.html",
                   "Giá sản phẩm":"120.000 ₫"}
        raw.write_text(json.dumps([{"Tên danh mục lv1":"Đầm nữ", "Danh mục cấp 2":[
            {"Tên danh mục lv2":"Đầm suông","Danh sách sản phẩm":[product]}]}]), encoding="utf-8")
        target = folder / "products_cleaned.json"
        old = [{"tiki_product_id":"123","images":["https://example.org/image.jpg"]}]
        target.write_text(json.dumps(old),encoding="utf-8")
        main(raw,folder)
        assert json.loads(target.read_text())==old and not list(folder.glob("*.bak"))
        with writer(target):
            main(raw,folder,True)
        assert json.loads(target.read_text(encoding="utf-8"))[0]["images"]==old[0]["images"]
        assert json.loads(next(folder.glob("*.bak")).read_text())==old
    print("Fixture only: preview, image retention and backup OK.")


if __name__=="__main__":
    run()
