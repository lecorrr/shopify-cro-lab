-- Runs once, when the database is new. The tables belong to postgres, and nobody else can change one.
-- What faces the internet signs in as crolab_desk: it reads, and adds hits.
-- The commands sign in as crolab: they read, write the orders, and build the visits.
\getenv password CROLAB_DATABASE_PASSWORD
CREATE ROLE crolab LOGIN PASSWORD :'password';
\getenv password CROLAB_DESK_PASSWORD
CREATE ROLE crolab_desk LOGIN PASSWORD :'password';
