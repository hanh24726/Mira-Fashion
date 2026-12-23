CREATE DATABASE IF NOT EXISTS clothes_store
CHARACTER SET utf8mb4
COLLATE utf8mb4_unicode_ci;

USE clothes_store;

-- Bảng danh mục sản phẩm
CREATE TABLE IF NOT EXISTS categories (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    path VARCHAR(1000) NOT NULL,
    parent_id INT NULL,

    UNIQUE KEY uq_category_path (path(255)),

    FOREIGN KEY (parent_id)
        REFERENCES categories(id)
);

-- Bảng sản phẩm
CREATE TABLE IF NOT EXISTS products (
    id INT AUTO_INCREMENT PRIMARY KEY,
    tiki_product_id VARCHAR(50) NOT NULL UNIQUE,
    tiki_spid VARCHAR(50),
    category_id INT NOT NULL,

    name VARCHAR(1000) NOT NULL,
    price DECIMAL(15,0) NOT NULL,
    brand VARCHAR(255),

    colors JSON,
    sizes JSON,

    image_url TEXT,
    source_url TEXT,

    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (category_id)
        REFERENCES categories(id)
);
