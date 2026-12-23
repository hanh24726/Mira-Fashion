CREATE TABLE IF NOT EXISTS promotion_claims (
 id BIGINT PRIMARY KEY AUTO_INCREMENT,
 promotion_id BIGINT NOT NULL,
 user_id BIGINT NOT NULL,
 used_order_id BIGINT NULL,
 claimed_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
 UNIQUE KEY one_claim_per_user (promotion_id,user_id),
 UNIQUE KEY one_order_per_claim (used_order_id),
 KEY claims_by_user (user_id),
 FOREIGN KEY (promotion_id) REFERENCES promotions(id),
 FOREIGN KEY (user_id) REFERENCES users(id),
 FOREIGN KEY (used_order_id) REFERENCES orders(id) ON DELETE SET NULL
) ENGINE=InnoDB;
