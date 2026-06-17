-- +goose Up
INSERT INTO deliveries (id, customer_id, pickup_address, dropoff_address, status, priority, notes)
VALUES
    ('seed-001', 'cust-100', 'Zipline Hub A', '123 Main St', 'pending', 'standard', 'Medical supplies'),
    ('seed-002', 'cust-101', 'Zipline Hub B', '456 Oak Ave', 'assigned', 'express', 'Time-sensitive package'),
    ('seed-003', 'cust-102', 'Zipline Hub A', '789 Pine Rd', 'in_transit', 'critical', 'Emergency blood delivery');

UPDATE deliveries SET operator_id = 'op-001' WHERE id = 'seed-002';
UPDATE deliveries SET operator_id = 'op-002' WHERE id = 'seed-003';

-- +goose Down
DELETE FROM deliveries WHERE id IN ('seed-001', 'seed-002', 'seed-003');
