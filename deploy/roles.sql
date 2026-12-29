-- Runs once, when the database is new. The tables belong to postgres, and the program signs in as
-- crolab, which may read and write rows but not change a table.
\getenv password CROLAB_DATABASE_PASSWORD
CREATE ROLE crolab LOGIN PASSWORD :'password';
