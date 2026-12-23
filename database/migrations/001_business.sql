-- Apply once to a reviewed schema after verified backup and approval.
-- All tables below are new. Existing catalog rows are never updated.
CREATE TABLE users (
 id BIGINT PRIMARY KEY AUTO_INCREMENT,
 email VARCHAR(254) NOT NULL UNIQUE,
 password_hash VARCHAR(255) NOT NULL,
 name VARCHAR(120) NOT NULL,
 phone VARCHAR(25) NOT NULL DEFAULT '',
 role ENUM('customer','admin') NOT NULL DEFAULT 'customer',
 locked BOOLEAN NOT NULL DEFAULT FALSE,
 created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;
CREATE TABLE sessions (
 token_hash BINARY(32) PRIMARY KEY,
 user_id BIGINT NOT NULL,
 expires_at DATETIME NOT NULL,
 INDEX (expires_at), FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB;
CREATE TABLE login_limits (
 email VARCHAR(254) PRIMARY KEY,
 failures INT UNSIGNED NOT NULL,
 window_start DATETIME NOT NULL
) ENGINE=InnoDB;
CREATE TABLE account_status_history (
 id BIGINT PRIMARY KEY AUTO_INCREMENT, user_id BIGINT NOT NULL, actor_id BIGINT NOT NULL,
 locked BOOLEAN NOT NULL, created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
 FOREIGN KEY (user_id) REFERENCES users(id), FOREIGN KEY (actor_id) REFERENCES users(id)
) ENGINE=InnoDB;
CREATE TABLE product_variants (
 id BIGINT PRIMARY KEY AUTO_INCREMENT, product_id INT NOT NULL,
 color VARCHAR(180) NOT NULL, size VARCHAR(180) NOT NULL, stock INT UNSIGNED NOT NULL,
 UNIQUE (product_id,color,size), FOREIGN KEY (product_id) REFERENCES products(id)
) ENGINE=InnoDB;
CREATE TABLE product_sales_status (
 product_id INT PRIMARY KEY, active BOOLEAN NOT NULL,
 FOREIGN KEY (product_id) REFERENCES products(id)
) ENGINE=InnoDB;
CREATE TABLE carts (
 id BIGINT PRIMARY KEY AUTO_INCREMENT, user_id BIGINT NOT NULL UNIQUE,
 FOREIGN KEY (user_id) REFERENCES users(id)
) ENGINE=InnoDB;
CREATE TABLE cart_items (
 cart_id BIGINT NOT NULL, variant_id BIGINT NOT NULL, quantity INT UNSIGNED NOT NULL,
 PRIMARY KEY(cart_id,variant_id), CHECK(quantity > 0),
 FOREIGN KEY (cart_id) REFERENCES carts(id), FOREIGN KEY (variant_id) REFERENCES product_variants(id)
) ENGINE=InnoDB;
CREATE TABLE promotions (
 id BIGINT PRIMARY KEY AUTO_INCREMENT, code VARCHAR(64) NOT NULL UNIQUE,
 kind ENUM('fixed','percent') NOT NULL, amount DECIMAL(15,0) NOT NULL,
 minimum DECIMAL(15,0) NOT NULL DEFAULT 0, starts_at DATETIME NOT NULL, ends_at DATETIME NOT NULL,
 usage_limit INT UNSIGNED NOT NULL, active BOOLEAN NOT NULL DEFAULT TRUE,
 CHECK(amount > 0 AND (kind <> 'percent' OR amount <= 100)), CHECK(minimum >= 0),
 CHECK(ends_at > starts_at), CHECK(usage_limit > 0)
) ENGINE=InnoDB;
CREATE TABLE orders (
 id BIGINT PRIMARY KEY AUTO_INCREMENT, user_id BIGINT NOT NULL,
 request_key VARCHAR(64) NOT NULL, status ENUM('pending','approved','shipping','completed','cancelled') NOT NULL,
 recipient VARCHAR(120) NOT NULL, phone VARCHAR(25) NOT NULL, address VARCHAR(500) NOT NULL,
 subtotal DECIMAL(15,0) NOT NULL, discount DECIMAL(15,0) NOT NULL, total DECIMAL(15,0) NOT NULL,
 promotion_id BIGINT, created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP, completed_at DATETIME,
 UNIQUE(user_id,request_key), INDEX(status,completed_at), CHECK(total = subtotal-discount AND total >= 0),
 FOREIGN KEY (user_id) REFERENCES users(id), FOREIGN KEY(promotion_id) REFERENCES promotions(id)
) ENGINE=InnoDB;
CREATE TABLE order_items (
 id BIGINT PRIMARY KEY AUTO_INCREMENT, order_id BIGINT NOT NULL, variant_id BIGINT NOT NULL,
 name VARCHAR(1000) NOT NULL, color VARCHAR(180) NOT NULL, size VARCHAR(180) NOT NULL,
 unit_price DECIMAL(15,0) NOT NULL, quantity INT UNSIGNED NOT NULL, CHECK(quantity > 0),
 FOREIGN KEY(order_id) REFERENCES orders(id), FOREIGN KEY(variant_id) REFERENCES product_variants(id)
) ENGINE=InnoDB;
CREATE TABLE order_status_history (
 id BIGINT PRIMARY KEY AUTO_INCREMENT, order_id BIGINT NOT NULL, actor_id BIGINT NOT NULL,
 status ENUM('pending','approved','shipping','completed','cancelled') NOT NULL, reason VARCHAR(500),
 created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
 FOREIGN KEY(order_id) REFERENCES orders(id), FOREIGN KEY(actor_id) REFERENCES users(id)
) ENGINE=InnoDB;
CREATE TABLE payments (
 id BIGINT PRIMARY KEY AUTO_INCREMENT, order_id BIGINT NOT NULL UNIQUE, method ENUM('cod') NOT NULL,
 status ENUM('unpaid','paid') NOT NULL DEFAULT 'unpaid', paid_at DATETIME,
 FOREIGN KEY(order_id) REFERENCES orders(id)
) ENGINE=InnoDB;
CREATE TABLE reviews (
 id BIGINT PRIMARY KEY AUTO_INCREMENT, user_id BIGINT NOT NULL, product_id INT NOT NULL,
 rating TINYINT NOT NULL, comment VARCHAR(2000) NOT NULL, created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
 UNIQUE(user_id,product_id), CHECK(rating BETWEEN 1 AND 5),
 FOREIGN KEY(user_id) REFERENCES users(id), FOREIGN KEY(product_id) REFERENCES products(id)
) ENGINE=InnoDB;
