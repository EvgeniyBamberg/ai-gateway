-- Separate database for integration tests, so tests never touch dev data.
CREATE DATABASE IF NOT EXISTS gateway_test;
GRANT ALL PRIVILEGES ON gateway_test.* TO 'gateway'@'%';
