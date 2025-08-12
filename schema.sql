CREATE TABLE IF NOT EXISTS invoices (
  invoice_id TEXT PRIMARY KEY,
  invoice_date TEXT,
  net_terms TEXT,
  due_date TEXT,
  client_name TEXT,
  invoice_amount REAL,
  defect_credit_amount REAL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS payments (
  payment_id TEXT PRIMARY KEY,
  payment_date TEXT,
  client_name TEXT,
  payment_amount REAL
);
CREATE TABLE IF NOT EXISTS credit_notes (
  credit_note_id TEXT PRIMARY KEY,
  credit_date TEXT,
  client_name TEXT,
  credit_amount REAL,
  reason TEXT
);
CREATE TABLE IF NOT EXISTS applications (
  application_id INTEGER PRIMARY KEY AUTOINCREMENT,
  application_date TEXT,
  client_name TEXT,
  type TEXT CHECK(type IN ('Payment','Credit')),
  source_id TEXT,
  invoice_id TEXT,
  amount_applied REAL,
  notes TEXT,
  FOREIGN KEY(invoice_id) REFERENCES invoices(invoice_id) ON DELETE CASCADE
);
INSERT OR IGNORE INTO invoices(invoice_id, invoice_date, net_terms, due_date, client_name, invoice_amount, defect_credit_amount)
VALUES ('INV-1001','2025-07-01','Net 30','2025-07-31','ACME Corp',1200,0),
       ('INV-1002','2025-07-10','Net 30','2025-08-09','ACME Corp',800,0),
       ('INV-2001','2025-06-15','Net 60','2025-08-14','Globex',2000,100);
INSERT OR IGNORE INTO payments(payment_id, payment_date, client_name, payment_amount)
VALUES ('PAY-9001','2025-07-20','ACME Corp',1000),
       ('PAY-9002','2025-07-25','Globex',500);
INSERT OR IGNORE INTO credit_notes(credit_note_id, credit_date, client_name, credit_amount, reason)
VALUES ('CR-7001','2025-07-05','Globex',150,'Defective Merchandise');
INSERT OR IGNORE INTO applications(application_date, client_name, type, source_id, invoice_id, amount_applied, notes)
VALUES ('2025-07-21','ACME Corp','Payment','PAY-9001','INV-1001',1000,'partial'),
       ('2025-07-26','Globex','Payment','PAY-9002','INV-2001',500,'partial'),
       ('2025-07-07','Globex','Credit','CR-7001','INV-2001',150,'defect credit');
