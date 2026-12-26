CREATE TABLE IF NOT EXISTS raw.currencyexchange (
    date TEXT,
    fromcurrency TEXT,
    tocurrency TEXT,
    exchange TEXT,

    _batch_id UUID NOT NULL,
    _loaded_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS raw.product (
    productkey TEXT,
    productcode TEXT,
    productname TEXT,
    manufacturer TEXT,
    brand TEXT,
    color TEXT,
    weightunit TEXT,
    weight TEXT,
    cost TEXT,
    price TEXT,
    categorykey TEXT,
    categoryname TEXT,
    subcategorykey TEXT,
    subcategoryname TEXT,

    _batch_id UUID NOT NULL,
    _loaded_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS raw.store (
    storekey TEXT,
    storecode TEXT,
    geoareakey TEXT,
    countrycode TEXT,
    countryname TEXT,
    state TEXT,
    opendate TEXT,
    closedate TEXT,
    description TEXT,
    squaremeters TEXT,
    status TEXT,

    _batch_id UUID NOT NULL,
    _loaded_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS raw.date (
    date TEXT,
    datekey TEXT,
    year TEXT,
    yearquarter TEXT,
    yearquarternumber TEXT,
    quarter TEXT,
    yearmonth TEXT,
    yearmonthshort TEXT,
    yearmonthnumber TEXT,
    month TEXT,
    monthshort TEXT,
    monthnumber TEXT,
    dayofweek TEXT,
    dayofweekshort TEXT,
    dayofweeknumber TEXT,
    workingday TEXT,
    workingdaynumber TEXT,

    _batch_id UUID NOT NULL,
    _loaded_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS raw.customer (
    customerkey TEXT,
    geoareakey TEXT,
    startdt TEXT,
    enddt TEXT,
    continent TEXT,
    gender TEXT,
    title TEXT,
    givenname TEXT,
    middleinitial TEXT,
    surname TEXT,
    streetaddress TEXT,
    city TEXT,
    state TEXT,
    statefull TEXT,
    zipcode TEXT,
    country TEXT,
    countryfull TEXT,
    birthday TEXT,
    age TEXT,
    occupation TEXT,
    company TEXT,
    vehicle TEXT,
    latitude TEXT,
    longitude TEXT,

    _batch_id UUID NOT NULL,
    _loaded_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS raw.orders(
    orderkey TEXT,
    customerkey TEXT,
    storekey TEXT,
    orderdate TEXT,
    deliverydate TEXT,
    currencycode TEXT,

    _batch_id UUID NOT NULL,
    _loaded_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS raw.orderrows(
    orderkey TEXT,
    linenumber TEXT,
    productkey TEXT,
    quantity TEXT,
    unitprice TEXT,
    netprice TEXT,
    unitcost TEXT,

    _batch_id UUID NOT NULL,
    _loaded_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS raw.order_ingestion_batches (

    batch_number INTEGER PRIMARY KEY
        CHECK (batch_number > 0),

    batch_id UUID NOT NULL UNIQUE,

    start_after_order_key BIGINT NOT NULL UNIQUE,
    first_order_key BIGINT NOT NULL,
    last_order_key BIGINT NOT NULL UNIQUE,

    requested_orders INTEGER NOT NULL
        CHECK (requested_orders > 0),

    order_count INTEGER NOT NULL,
    item_count BIGINT NOT NULL,

    orders_sha256 TEXT NOT NULL,
    orderrows_sha256 TEXT NOT NULL,

    loaded_at TIMESTAMPTZ NOT NULL
        DEFAULT CURRENT_TIMESTAMP,

    CHECK (first_order_key > start_after_order_key),
    CHECK (last_order_key >= first_order_key),

    CHECK (
        order_count > 0
        AND order_count <= requested_orders
    ),

    CHECK (item_count >= order_count)
);

CREATE TABLE IF NOT EXISTS raw.payment_installments (
    order_key TEXT,
    installment_number TEXT,
    expected_amount TEXT,
    discount_amount TEXT,
    due_date TEXT,
    currency_code TEXT,

    _batch_id UUID NOT NULL,
    _loaded_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS raw.payments (
    payment_id TEXT,
    order_key TEXT,
    installment_number TEXT,
    payment_type TEXT,
    payment_amount TEXT,
    payment_date TEXT,
    payment_method TEXT,
    currency_code TEXT,

    _batch_id UUID NOT NULL,
    _loaded_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS raw.payment_ingestion_batches (

    source_batch_number INTEGER PRIMARY KEY,
    source_batch_id UUID NOT NULL UNIQUE,
    payment_batch_id UUID NOT NULL UNIQUE,

    as_of DATE NOT NULL,

    order_count INTEGER NOT NULL,
    installment_count BIGINT NOT NULL,
    payment_count BIGINT NOT NULL,

    loaded_at TIMESTAMPTZ NOT NULL
        DEFAULT CURRENT_TIMESTAMP,

    CHECK (source_batch_number > 0),
    CHECK (order_count > 0),
    CHECK (installment_count >= order_count),
    CHECK (payment_count >= 0)

);