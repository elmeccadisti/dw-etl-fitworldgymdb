CREATE TABLE membership (
    mshpid VARCHAR(10) PRIMARY KEY,
    mshpname VARCHAR(50) NOT NULL,
    mshpprice NUMERIC(10,2) NOT NULL
);

CREATE TABLE member (
    membid INTEGER PRIMARY KEY,
    membname VARCHAR(100) NOT NULL,
    membzip VARCHAR(10),
    mshpid VARCHAR(10) NOT NULL,
    msdatepayed DATE,

    CONSTRAINT fk_member_membership
        FOREIGN KEY (mshpid)
        REFERENCES membership(mshpid)
);

CREATE TABLE one_day_pass_category (
    passcatid VARCHAR(10) PRIMARY KEY,
    catname VARCHAR(50) NOT NULL,
    price NUMERIC(10,2) NOT NULL
);

CREATE TABLE merchandise (
    mrchid VARCHAR(10) PRIMARY KEY,
    mrchname VARCHAR(100) NOT NULL,
    mrchprice NUMERIC(10,2) NOT NULL
);

CREATE TABLE sale_transaction (
    strid VARCHAR(20) PRIMARY KEY,
    saledate DATE NOT NULL,
    membid INTEGER NOT NULL,

    CONSTRAINT fk_sale_member
        FOREIGN KEY (membid)
        REFERENCES member(membid)
);

CREATE TABLE one_day_guest_pass (
    passid VARCHAR(20) PRIMARY KEY,
    passdate DATE NOT NULL,
    passcatid VARCHAR(10) NOT NULL,
    membid INTEGER NOT NULL,

    CONSTRAINT fk_guest_pass_category
        FOREIGN KEY (passcatid)
        REFERENCES one_day_pass_category(passcatid),

    CONSTRAINT fk_guest_pass_member
        FOREIGN KEY (membid)
        REFERENCES member(membid)
);

CREATE TABLE sold_via (
    strid VARCHAR(20) NOT NULL,
    mrchid VARCHAR(10) NOT NULL,
    quantity INTEGER NOT NULL,

    CONSTRAINT pk_sold_via
        PRIMARY KEY (strid, mrchid),

    CONSTRAINT fk_sold_via_transaction
        FOREIGN KEY (strid)
        REFERENCES sale_transaction(strid),

    CONSTRAINT fk_sold_via_merchandise
        FOREIGN KEY (mrchid)
        REFERENCES merchandise(mrchid)
);

