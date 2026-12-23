-- Apply once after a backup. Existing reviews remain visible, but have no order item.
ALTER TABLE reviews ADD KEY ix_reviews_user (user_id);
ALTER TABLE reviews DROP INDEX user_id;
ALTER TABLE reviews ADD COLUMN order_item_id BIGINT NULL AFTER product_id;
ALTER TABLE reviews ADD UNIQUE KEY uq_review_order_item (order_item_id);
ALTER TABLE reviews ADD CONSTRAINT fk_reviews_order_item FOREIGN KEY (order_item_id) REFERENCES order_items(id);
