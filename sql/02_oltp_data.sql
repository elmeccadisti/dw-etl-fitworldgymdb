INSERT INTO membership
    (mshpid, mshpname, mshpprice)
VALUES
    ('M1', 'Platinum', 1000),
    ('M2', 'Gold', 800),
    ('M3', 'Value', 300);
---
INSERT INTO member
    (membid, membname, membzip, mshpid, msdatepayed)
VALUES
    (111, 'Joe', '60611', 'M1', '2004-01-01'),
    (222, 'Mary', '60640', 'M3', '2004-01-01'),
    (333, 'Sue', '60611', 'M3', '2004-01-01');

---
INSERT INTO one_day_pass_category
    (passcatid, catname, price)
VALUES
    ('PSA', 'Adult', 20),
    ('PSS', 'Senior', 10),
    ('PSK', 'Kid', 3);
---
INSERT INTO merchandise
    (mrchid, mrchname, mrchprice)
VALUES
    ('AP1', 'T-shirt', 11),
    ('AP2', 'Hat', 9),
    ('EQ1', 'Jump Rope', 12);
---
INSERT INTO sale_transaction
    (strid, saledate, membid)
VALUES
    ('11111', '2004-01-01', 333),
    ('11112', '2004-01-02', 222),
    ('11113', '2004-01-03', 111);
---
INSERT INTO one_day_guest_pass
    (passid, passdate, passcatid, membid)
VALUES
    ('1-001', '2004-01-01', 'PSA', 111),
    ('1-002', '2004-01-01', 'PSA', 333),
    ('1-003', '2004-01-02', 'PSK', 333);

---
INSERT INTO sold_via
    (strid, mrchid, quantity)
VALUES
    ('11111', 'AP1', 1),
    ('11111', 'AP2', 1),
    ('11112', 'AP2', 1),
    ('11113', 'EQ1', 3);
---

SELECT 'membership' AS table_name,
       COUNT(*) AS total_rows
FROM membership

UNION ALL

SELECT 'member', COUNT(*) FROM member

UNION ALL

SELECT 'one_day_pass_category', COUNT(*)
FROM one_day_pass_category

UNION ALL

SELECT 'merchandise', COUNT(*) FROM merchandise

UNION ALL

SELECT 'sale_transaction', COUNT(*)
FROM sale_transaction

UNION ALL

SELECT 'one_day_guest_pass', COUNT(*)
FROM one_day_guest_pass

UNION ALL

SELECT 'sold_via', COUNT(*) FROM sold_via;