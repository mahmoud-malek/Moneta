# Database migrations

`Base.metadata.create_all()` creates missing tables and indexes, but it does not
change existing tables. On a database created before the unique email index was
added, run this migration once before deploying the updated application.

First check for email addresses that differ only by case or surrounding
whitespace:

```sql
SELECT LOWER(TRIM(email)) AS normalized_email, COUNT(*)
FROM users
GROUP BY LOWER(TRIM(email))
HAVING COUNT(*) > 1;
```

Resolve any duplicates manually so accounts and their financial records are not
discarded. Then normalize existing addresses and add the unique index:

```sql
UPDATE users SET email = LOWER(TRIM(email));
CREATE UNIQUE INDEX ix_users_email ON users (email);
```

Do not run this migration on a fresh database; the model creates the index
automatically. Keep a database backup before applying schema changes.
