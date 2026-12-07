BEGIN;
CREATE TABLE silver.products (
    product_code text PRIMARY KEY CHECK (btrim(product_code) <> ''),
    description text NOT NULL CHECK (btrim(description) <> ''),
    brand text,
    model text,
    unit text,
    supplier text,
    data_origin text NOT NULL CHECK (data_origin IN ('historical_prepared','synthetic')),
    source_raw_id bigint NOT NULL REFERENCES bronze.catalog_raw(raw_id)
);
CREATE TABLE silver.inventory_snapshots (
    snapshot_date date NOT NULL,
    branch_id smallint NOT NULL CHECK (branch_id BETWEEN 1 AND 7),
    product_code text NOT NULL REFERENCES silver.products(product_code),
    stock_quantity bigint NOT NULL CHECK (stock_quantity >= 0),
    last_purchase_date date CHECK (last_purchase_date <= snapshot_date),
    last_sale_date date CHECK (last_sale_date <= snapshot_date),
    last_unit_cost_mxn numeric(20,2) CHECK (last_unit_cost_mxn > 0),
    currency text NOT NULL CHECK (currency = 'MXN'),
    department text NOT NULL CHECK (btrim(department) <> ''),
    data_origin text NOT NULL CHECK (data_origin IN ('historical_prepared','synthetic')),
    cost_estimated boolean NOT NULL,
    source_raw_id bigint NOT NULL REFERENCES bronze.inventory_raw(raw_id),
    PRIMARY KEY (snapshot_date, branch_id, product_code)
);
CREATE TABLE silver.sales_lines (
    event_id uuid PRIMARY KEY,
    schema_version integer NOT NULL CHECK (schema_version = 1),
    document_number text NOT NULL CHECK (btrim(document_number) <> ''),
    document_type text NOT NULL CHECK (document_type IN ('F','N','DV')),
    branch_id smallint NOT NULL CHECK (branch_id BETWEEN 1 AND 7),
    product_code text NOT NULL REFERENCES silver.products(product_code),
    customer_id text,
    seller_id text,
    payment_type text NOT NULL CHECK (payment_type IN ('CONTADO','CREDITO')),
    sale_date date NOT NULL,
    quantity bigint NOT NULL CHECK (quantity > 0),
    net_quantity bigint GENERATED ALWAYS AS (CASE WHEN document_type = 'DV' THEN -quantity ELSE quantity END) STORED,
    sales_amount_mxn numeric(20,2) NOT NULL,
    total_cost_mxn numeric(20,2) NOT NULL,
    gross_profit_mxn numeric(20,2) NOT NULL,
    data_origin text NOT NULL CHECK (data_origin IN ('historical_prepared','synthetic')),
    cost_estimated boolean NOT NULL,
    source_raw_id bigint NOT NULL REFERENCES bronze.sales_events_raw(raw_id),
    UNIQUE (document_number, product_code),
    CHECK (sales_amount_mxn - total_cost_mxn = gross_profit_mxn),
    CHECK ((document_type = 'DV' AND sales_amount_mxn <= 0 AND total_cost_mxn < 0)
        OR (document_type IN ('F','N') AND sales_amount_mxn >= 0 AND total_cost_mxn > 0))
);
CREATE INDEX silver_sales_date_idx ON silver.sales_lines(sale_date);
COMMIT;
