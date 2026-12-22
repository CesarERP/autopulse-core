CREATE EXTENSION IF NOT EXISTS pgcrypto;

CREATE TABLE suppliers (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    sap_vendor_id VARCHAR(20) UNIQUE NOT NULL,
    name VARCHAR(150) NOT NULL,
    tier SMALLINT NOT NULL DEFAULT 1 CHECK (tier IN (1, 2, 3)),
    country_code CHAR(2) NOT NULL,
    contact_email VARCHAR(255) NOT NULL,
    sla_compliance_rate NUMERIC(5,2) NOT NULL DEFAULT 100.00,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE users (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email VARCHAR(255) UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    full_name VARCHAR(150) NOT NULL,
    role VARCHAR(32) NOT NULL CHECK (role IN ('plant_operator', 'tier1_supplier', 'admin_auditor')),
    supplier_id UUID REFERENCES suppliers(id) ON DELETE SET NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_supplier_role_binding CHECK (
        (role = 'tier1_supplier' AND supplier_id IS NOT NULL) OR
        (role <> 'tier1_supplier')
    )
);

CREATE TABLE production_lines (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    plant_code VARCHAR(16) NOT NULL DEFAULT 'PUE1',
    line_code VARCHAR(32) UNIQUE NOT NULL,
    name VARCHAR(100) NOT NULL,
    area VARCHAR(50) NOT NULL CHECK (area IN ('press_shop', 'body_shop', 'paint_shop', 'final_assembly', 'logistics')),
    status VARCHAR(24) NOT NULL DEFAULT 'operational' CHECK (status IN ('operational', 'degraded', 'stopped', 'maintenance')),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE purchase_orders (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    sap_po_number VARCHAR(20) UNIQUE NOT NULL,
    supplier_id UUID NOT NULL REFERENCES suppliers(id) ON DELETE RESTRICT,
    line_id UUID NOT NULL REFERENCES production_lines(id) ON DELETE RESTRICT,
    material_sku VARCHAR(40) NOT NULL,
    material_desc VARCHAR(200) NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    expected_delivery_at TIMESTAMPTZ NOT NULL,
    actual_delivery_at TIMESTAMPTZ,
    status VARCHAR(24) NOT NULL DEFAULT 'scheduled' CHECK (status IN ('scheduled', 'in_transit', 'delayed', 'delivered', 'cancelled')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE incidents (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    ticket_code VARCHAR(24) UNIQUE NOT NULL,
    line_id UUID REFERENCES production_lines(id) ON DELETE SET NULL,
    po_id UUID REFERENCES purchase_orders(id) ON DELETE SET NULL,
    reported_by UUID NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    assigned_to UUID REFERENCES users(id) ON DELETE SET NULL,
    title VARCHAR(180) NOT NULL,
    description TEXT NOT NULL,
    severity VARCHAR(4) NOT NULL CHECK (severity IN ('P1', 'P2', 'P3', 'P4')),
    status VARCHAR(24) NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'in_progress', 'escalated', 'resolved', 'closed')),
    ai_suggested_severity VARCHAR(4) CHECK (ai_suggested_severity IN ('P1', 'P2', 'P3', 'P4')),
    ai_root_cause TEXT,
    ai_escalation_summary TEXT,
    sla_due_at TIMESTAMPTZ NOT NULL,
    resolved_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE audit_logs (
    id BIGSERIAL PRIMARY KEY,
    actor_id UUID REFERENCES users(id) ON DELETE SET NULL,
    action VARCHAR(64) NOT NULL,
    entity_type VARCHAR(48) NOT NULL,
    entity_id VARCHAR(64) NOT NULL,
    payload JSONB NOT NULL DEFAULT '{}'::jsonb,
    ip_address INET,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_po_supplier_status ON purchase_orders(supplier_id, status);
CREATE INDEX idx_po_expected_delivery ON purchase_orders(expected_delivery_at)
    WHERE status IN ('scheduled', 'in_transit', 'delayed');
CREATE INDEX idx_incidents_status_severity ON incidents(status, severity);
CREATE INDEX idx_incidents_sla_due ON incidents(sla_due_at)
    WHERE status NOT IN ('resolved', 'closed');
CREATE INDEX idx_audit_entity ON audit_logs(entity_type, entity_id, created_at DESC);