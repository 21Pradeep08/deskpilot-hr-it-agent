CREATE EXTENSION IF NOT EXISTS vector;
DO $$ BEGIN
 IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname='reader') THEN
   CREATE ROLE reader LOGIN;
 END IF;
 IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname='desk') THEN
   CREATE ROLE desk LOGIN;
 END IF;
END $$;
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
CREATE TABLE IF NOT EXISTS policies(id text PRIMARY KEY, title text, body text, embedding vector(384));
CREATE TABLE IF NOT EXISTS employees(id text PRIMARY KEY, balance int CHECK(balance>=0), asset text, request text);
INSERT INTO employees
 SELECT 'E'||n, (n*7+12)%21, 'Laptop LT-'||n, CASE WHEN n=102 THEN 'Pending manager review' ELSE 'No pending request' END
 FROM generate_series(101,120) n ON CONFLICT DO NOTHING;
CREATE TABLE IF NOT EXISTS tickets(
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, employee text REFERENCES employees,
 request_id uuid UNIQUE NOT NULL, issue text NOT NULL, status text DEFAULT 'Open');
GRANT SELECT ON policies TO reader;
GRANT SELECT ON employees,tickets TO desk;
GRANT INSERT(employee,request_id,issue) ON tickets TO desk;


ALTER TABLE employees ENABLE ROW LEVEL SECURITY;
ALTER TABLE tickets ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS own_employee ON employees;
DROP POLICY IF EXISTS own_tickets ON tickets;
CREATE POLICY own_employee ON employees FOR SELECT TO desk USING (id='E102');
CREATE POLICY own_tickets ON tickets TO desk USING (employee='E102') WITH CHECK (employee='E102');
