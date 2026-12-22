INSERT INTO suppliers (id, sap_vendor_id, name, tier, country_code, contact_email, sla_compliance_rate)
VALUES
    ('10000000-0000-4000-8000-000000000001', 'VEND-10045', 'Bosch Sistemas Automotrices Puebla', 1, 'MX', 'logistics.pue@bosch-tier1.example', 98.40),
    ('10000000-0000-4000-8000-000000000002', 'VEND-10089', 'ZF Chassis Components Mexico', 1, 'MX', 'dispatch@zf-tier1.example', 94.15),
    ('10000000-0000-4000-8000-000000000003', 'VEND-10112', 'Schaeffler Transmisiones Industriales', 1, 'DE', 'jit.orders@schaeffler-tier1.example', 96.80),
    ('10000000-0000-4000-8000-000000000004', 'VEND-10204', 'Nemak Estructuras de Aluminio', 2, 'MX', 'supply@nemak-tier2.example', 91.50)
ON CONFLICT (sap_vendor_id) DO NOTHING;

INSERT INTO users (id, email, password_hash, full_name, role, supplier_id)
VALUES
    ('20000000-0000-4000-8000-000000000001', 'auditor@autopulse.local', crypt('Auditor2027!', gen_salt('bf')), 'Laura Mendoza', 'admin_auditor', NULL),
    ('20000000-0000-4000-8000-000000000002', 'operator@autopulse.local', crypt('Operator2027!', gen_salt('bf')), 'Carlos Ramirez', 'plant_operator', NULL),
    ('20000000-0000-4000-8000-000000000003', 'supplier@bosch-tier1.example', crypt('Supplier2027!', gen_salt('bf')), 'Stefan Weber', 'tier1_supplier', '10000000-0000-4000-8000-000000000001')
ON CONFLICT (email) DO NOTHING;

INSERT INTO production_lines (id, plant_code, line_code, name, area, status)
VALUES
    ('30000000-0000-4000-8000-000000000001', 'PUE1', 'PUE1-BODY-01', 'Body Shop Welding Cell A', 'body_shop', 'operational'),
    ('30000000-0000-4000-8000-000000000002', 'PUE1', 'PUE1-ASSY-02', 'Final Assembly Chassis Line 2', 'final_assembly', 'degraded'),
    ('30000000-0000-4000-8000-000000000003', 'PUE1', 'PUE1-PAINT-01', 'Electrocoat & Clearcoat Line 1', 'paint_shop', 'operational'),
    ('30000000-0000-4000-8000-000000000004', 'PUE1', 'PUE1-LOG-01', 'JIT Dock Gate 4 Receiving', 'logistics', 'stopped')
ON CONFLICT (line_code) DO NOTHING;

INSERT INTO purchase_orders (id, sap_po_number, supplier_id, line_id, material_sku, material_desc, quantity, expected_delivery_at, actual_delivery_at, status)
VALUES
    ('40000000-0000-4000-8000-000000000001', '4500091821', '10000000-0000-4000-8000-000000000001', '30000000-0000-4000-8000-000000000002', 'MAT-ABS-9920', 'ABS Control Module Gen-9', 240, NOW() - INTERVAL '2 hours', NULL, 'delayed'),
    ('40000000-0000-4000-8000-000000000002', '4500091822', '10000000-0000-4000-8000-000000000002', '30000000-0000-4000-8000-000000000002', 'MAT-SUS-4410', 'Front Axle Subframe Assembly', 120, NOW() + INTERVAL '3 hours', NULL, 'in_transit'),
    ('40000000-0000-4000-8000-000000000003', '4500091823', '10000000-0000-4000-8000-000000000003', '30000000-0000-4000-8000-000000000001', 'MAT-BRG-7701', 'Precision Hub Bearing Kit', 500, NOW() - INTERVAL '6 hours', NOW() - INTERVAL '5 hours', 'delivered'),
    ('40000000-0000-4000-8000-000000000004', '4500091824', '10000000-0000-4000-8000-000000000004', '30000000-0000-4000-8000-000000000004', 'MAT-ALU-3308', 'Battery Tray Cast Housing', 80, NOW() - INTERVAL '90 minutes', NULL, 'delayed')
ON CONFLICT (sap_po_number) DO NOTHING;

INSERT INTO incidents (id, ticket_code, line_id, po_id, reported_by, assigned_to, title, description, severity, status, ai_suggested_severity, ai_root_cause, ai_escalation_summary, sla_due_at)
VALUES
    (
        '50000000-0000-4000-8000-000000000001',
        'INC-2026-0001',
        '30000000-0000-4000-8000-000000000002',
        '40000000-0000-4000-8000-000000000001',
        '20000000-0000-4000-8000-000000000002',
        '20000000-0000-4000-8000-000000000001',
        'JIT delivery delay on ABS modules blocking Assembly Line 2',
        'SAP PO 4500091821 missed the 120-minute JIT buffer window. Line 2 buffer stock remaining is 18 units before full line stoppage.',
        'P1',
        'escalated',
        'P1',
        'Tier-1 carrier delay combined with low line-side safety buffer on MAT-ABS-9920.',
        'Critical P1 impact on PUE1-ASSY-02. Expedite alternate stock transfer from Warehouse B and notify Bosch logistics desk immediately.',
        NOW() + INTERVAL '45 minutes'
    ),
    (
        '50000000-0000-4000-8000-000000000002',
        'INC-2026-0002',
        '30000000-0000-4000-8000-000000000004',
        '40000000-0000-4000-8000-000000000004',
        '20000000-0000-4000-8000-000000000002',
        NULL,
        'Dock Gate 4 ASN barcode scanner sync failure',
        'Inbound shipment for PO 4500091824 cannot post goods receipt against SAP OData endpoint due to timeout on Gate 4 terminal.',
        'P2',
        'open',
        'P2',
        'Middleware timeout between Gate 4 receiving terminal and ERP goods-receipt service.',
        'High P2 logistics bottleneck at PUE1-LOG-01. Reroute receiving to Gate 3 and inspect SAP mock endpoint latency.',
        NOW() + INTERVAL '3 hours'
    )
ON CONFLICT (ticket_code) DO NOTHING;

INSERT INTO audit_logs (actor_id, action, entity_type, entity_id, payload, ip_address)
VALUES
    ('20000000-0000-4000-8000-000000000002', 'INCIDENT_CREATED', 'incident', 'INC-2026-0001', '{"severity":"P1","sap_po":"4500091821"}'::jsonb, '10.24.18.14'),
    ('20000000-0000-4000-8000-000000000001', 'INCIDENT_ESCALATED', 'incident', 'INC-2026-0001', '{"previous_status":"open","new_status":"escalated"}'::jsonb, '10.24.18.20');