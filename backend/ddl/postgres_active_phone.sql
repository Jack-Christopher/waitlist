-- Same rule as the SQLAlchemy model: one active E.164 per restaurant.
-- active_phone equals phone_e164 while status is waiting, called, or on_the_way,
-- and NULL otherwise. PostgreSQL unique indexes treat NULL as distinct, so
-- cancelled, no_show, and seated rows do not block a new join.
-- This is not a partial index: partial unique indexes are not the portable rule.

ALTER TABLE wait_tickets
    ADD COLUMN IF NOT EXISTS active_phone VARCHAR(20);

UPDATE wait_tickets
SET active_phone = phone_e164
WHERE status IN ('waiting', 'called', 'on_the_way')
  AND active_phone IS NULL;

CREATE UNIQUE INDEX IF NOT EXISTS uq_wait_tickets_restaurant_active_phone
    ON wait_tickets (restaurant_id, active_phone);
