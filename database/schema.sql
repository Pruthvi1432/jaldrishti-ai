-- JalDrishti AI - Production PostgreSQL + PostGIS Schema (All 10 Core Tables)
-- Target Region: Bhoom, Dharashiv, Maharashtra, India

CREATE EXTENSION IF NOT EXISTS postgis;
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- 1. USERS
CREATE TABLE IF NOT EXISTS users (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    email VARCHAR(180) UNIQUE NOT NULL,
    mobile_number VARCHAR(20) UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    role VARCHAR(30) NOT NULL DEFAULT 'customer', -- customer | hydrogeologist | admin
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 2. CUSTOMERS
CREATE TABLE IF NOT EXISTS customers (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID UNIQUE NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    full_name VARCHAR(120) NOT NULL,
    village VARCHAR(120),
    taluka VARCHAR(80) DEFAULT 'Bhoom',
    district VARCHAR(80) DEFAULT 'Dharashiv',
    state VARCHAR(80) DEFAULT 'Maharashtra',
    preferred_language VARCHAR(20) DEFAULT 'mr', -- mr | en | hi
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 3. LOCATIONS (Administrative & Searchable Villages / Talukas)
CREATE TABLE IF NOT EXISTS locations (
    id SERIAL PRIMARY KEY,
    village_name VARCHAR(120) NOT NULL,
    taluka VARCHAR(80) NOT NULL,
    district VARCHAR(80) NOT NULL,
    state VARCHAR(80) NOT NULL DEFAULT 'Maharashtra',
    census_code VARCHAR(32),
    gsda_watershed_category VARCHAR(40), -- Safe | Semi-Critical | Critical | Over-Exploited
    centroid GEOMETRY(Point, 4326),
    boundary GEOMETRY(MultiPolygon, 4326),
    data_source VARCHAR(120) NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_locations_centroid ON locations USING GIST (centroid);
CREATE INDEX IF NOT EXISTS idx_locations_boundary ON locations USING GIST (boundary);

-- 4. PROPERTIES (Customer Homes / Farms / Plots)
CREATE TABLE IF NOT EXISTS properties (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    customer_id UUID NOT NULL REFERENCES customers(id) ON DELETE CASCADE,
    location_id INTEGER REFERENCES locations(id) ON DELETE SET NULL,
    property_name VARCHAR(120) NOT NULL,
    property_type VARCHAR(40) NOT NULL DEFAULT 'Farm', -- Home | Farm | Commercial
    village_name VARCHAR(120) NOT NULL,
    taluka VARCHAR(80) NOT NULL DEFAULT 'Bhoom',
    district VARCHAR(80) NOT NULL DEFAULT 'Dharashiv',
    gut_survey_number VARCHAR(60),
    area_acres NUMERIC(10,2),
    pin_geom GEOMETRY(Point, 4326) NOT NULL,
    boundary_geom GEOMETRY(Polygon, 4326),
    existing_borewell_present BOOLEAN NOT NULL DEFAULT FALSE,
    existing_borewell_depth_m NUMERIC(6,2),
    existing_borewell_status VARCHAR(80),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_properties_pin ON properties USING GIST (pin_geom);
CREATE INDEX IF NOT EXISTS idx_properties_boundary ON properties USING GIST (boundary_geom);

-- 5. GIS DATASETS (Metadata Registry for Official Spatial Layers)
CREATE TABLE IF NOT EXISTS gis_datasets (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    dataset_name VARCHAR(150) NOT NULL,
    layer_type VARCHAR(50) NOT NULL, -- dem | sentinel2 | lineaments | geomorphology | drainage | soil | village_boundary | rainfall
    source_agency VARCHAR(120) NOT NULL, -- USGS, Copernicus, GSI Bhukosh, Bhuvan, MRSAC, GSDA, IMD
    file_path TEXT NOT NULL,
    crs_epsg INTEGER NOT NULL DEFAULT 4326,
    acquisition_date DATE,
    is_verified BOOLEAN NOT NULL DEFAULT FALSE,
    notes TEXT,
    uploaded_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 6. GROUNDWATER OBSERVATIONS (Real CGWB / GSDA / Verified Field Logs ONLY)
CREATE TABLE IF NOT EXISTS groundwater_observations (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    source_agency VARCHAR(80) NOT NULL, -- CGWB | GSDA | FIELD_SURVEY
    station_code VARCHAR(80),
    village_name VARCHAR(120),
    taluka VARCHAR(80) DEFAULT 'Bhoom',
    district VARCHAR(80) DEFAULT 'Dharashiv',
    observation_date DATE,
    pre_monsoon_wl_mbgl NUMERIC(6,2),
    post_monsoon_wl_mbgl NUMERIC(6,2),
    borewell_depth_m NUMERIC(6,2),
    yield_lpm NUMERIC(8,2),
    productive_label SMALLINT, -- 1 = >=30 LPM, 0 = <30 LPM
    aquifer_lithology VARCHAR(120) DEFAULT 'Deccan Trap Basalt',
    geom GEOMETRY(Point, 4326) NOT NULL,
    verified_by_geologist BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_gw_obs_geom ON groundwater_observations USING GIST (geom);

-- 7. ASSESSMENT RESULTS
CREATE TABLE IF NOT EXISTS assessment_results (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    property_id UUID NOT NULL REFERENCES properties(id) ON DELETE CASCADE,
    customer_id UUID NOT NULL REFERENCES customers(id) ON DELETE CASCADE,
    package_tier VARCHAR(30) NOT NULL DEFAULT 'free', -- free | standard_desk | field_ves
    potential_class VARCHAR(40) NOT NULL, -- High | Moderate | Low | Insufficient Data
    gis_score NUMERIC(5,2),
    ml_probability NUMERIC(5,4),
    confidence_level VARCHAR(40) NOT NULL, -- Low | Moderate | High | Uncalibrated
    model_version VARCHAR(50),
    factors_json JSONB NOT NULL,
    candidate_points_json JSONB NOT NULL,
    missing_datasets_json JSONB NOT NULL,
    limitations_json JSONB NOT NULL,
    recommendations_json JSONB NOT NULL,
    review_status VARCHAR(40) NOT NULL DEFAULT 'Preliminary', -- Preliminary | Under_Review | Geologist_Approved
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 8. REPORTS
CREATE TABLE IF NOT EXISTS reports (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    assessment_id UUID UNIQUE NOT NULL REFERENCES assessment_results(id) ON DELETE CASCADE,
    report_number VARCHAR(40) UNIQUE NOT NULL,
    pdf_file_path TEXT NOT NULL,
    generated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 9. PAYMENTS (Indian Gateway - Razorpay)
CREATE TABLE IF NOT EXISTS payments (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    customer_id UUID NOT NULL REFERENCES customers(id) ON DELETE CASCADE,
    assessment_id UUID REFERENCES assessment_results(id) ON DELETE SET NULL,
    package_code VARCHAR(40) NOT NULL, -- free | standard_desk | field_ves
    amount_inr NUMERIC(10,2) NOT NULL,
    currency VARCHAR(10) NOT NULL DEFAULT 'INR',
    gateway VARCHAR(30) NOT NULL DEFAULT 'razorpay',
    gateway_order_id VARCHAR(100) UNIQUE NOT NULL,
    gateway_payment_id VARCHAR(100),
    gateway_signature VARCHAR(255),
    status VARCHAR(30) NOT NULL DEFAULT 'created', -- created | verified | failed
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    verified_at TIMESTAMPTZ
);

-- 10. SURVEY BOOKINGS (On-site Hydrogeologist & VES/ERT Field Validation)
CREATE TABLE IF NOT EXISTS survey_bookings (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    customer_id UUID NOT NULL REFERENCES customers(id) ON DELETE CASCADE,
    property_id UUID NOT NULL REFERENCES properties(id) ON DELETE CASCADE,
    assessment_id UUID REFERENCES assessment_results(id) ON DELETE SET NULL,
    payment_id UUID REFERENCES payments(id) ON DELETE SET NULL,
    survey_type VARCHAR(60) NOT NULL DEFAULT 'Hydrogeological + VES',
    preferred_date DATE NOT NULL,
    assigned_geologist VARCHAR(120),
    booking_status VARCHAR(40) NOT NULL DEFAULT 'Pending', -- Pending | Scheduled | Completed | Cancelled
    field_notes TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
