ALTER TABLE payments
  MODIFY COLUMN method ENUM('cod','vnpay') NOT NULL,
  ADD COLUMN vnpay_ref VARCHAR(64) NULL UNIQUE,
  ADD COLUMN vnpay_transaction_no VARCHAR(32) NULL,
  ADD COLUMN vnpay_created_at DATETIME NULL;
