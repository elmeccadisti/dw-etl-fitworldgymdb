
-- =====================================================
-- STEP 3A: STAGING OLTP SCHEMA
-- Database : staging_db
-- Schema   : oltp
-- =====================================================

CREATE SCHEMA IF NOT EXISTS oltp;

-- 1. MEMBERSHIP
CREATE TABLE IF NOT EXISTS oltp.membership (
    mshpid VARCHAR(10),
    mshpname VARCHAR(50),
    mshpprice NUMERIC(10,2)
);

-- 2. MEMBER
CREATE TABLE IF NOT EXISTS oltp.member (
    membid INTEGER,
    membname VARCHAR(100),
    membzip VARCHAR(10),
    mshpid VARCHAR(10),
    msdatepayed DATE
);

-- 3. ONE DAY PASS CATEGORY
CREATE TABLE IF NOT EXISTS oltp.one_day_pass_category (
    passcatid VARCHAR(10),
    catname VARCHAR(50),
    price NUMERIC(10,2)
);

-- 4. ONE DAY GUEST PASS
CREATE TABLE IF NOT EXISTS oltp.one_day_guest_pass (
    passid VARCHAR(20),
    passdate DATE,
    passcatid VARCHAR(10),
    membid INTEGER
);

-- 5. MERCHANDISE
CREATE TABLE IF NOT EXISTS oltp.merchandise (
    mrchid VARCHAR(10),
    mrchname VARCHAR(100),
    mrchprice NUMERIC(10,2)
);

-- 6. SALE TRANSACTION
CREATE TABLE IF NOT EXISTS oltp.sale_transaction (
    strid VARCHAR(20),
    saledate DATE,
    membid INTEGER
);

-- 7. SOLD VIA
CREATE TABLE IF NOT EXISTS oltp.sold_via (
    strid VARCHAR(20),
    mrchid VARCHAR(10),
    quantity INTEGER
);

-- =====================================================
-- VALIDATION: CHECK STAGING OLTP TABLES
-- =====================================================

SELECT
    table_name
FROM information_schema.tables
WHERE table_schema = 'oltp'
  AND table_type = 'BASE TABLE'
ORDER BY table_name;

-- CHECK COLUMN STRUCTURE
SELECT
    table_name,
    column_name,
    data_type
FROM information_schema.columns
WHERE table_schema = 'oltp'
ORDER BY table_name, ordinal_position;
