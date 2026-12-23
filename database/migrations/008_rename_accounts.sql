-- Run once after migrations 001–007. Back up the database before deployment.
-- InnoDB updates foreign-key references when the table is renamed.
RENAME TABLE users TO accounts;
