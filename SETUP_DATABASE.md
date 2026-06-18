# Database setup — free PostgreSQL on Neon

The app needs a PostgreSQL database. The free tier of **[Neon](https://neon.tech)**
is the recommended host: no credit card, generous free allowance (~0.5 GB), and a
ready-made connection string. The whole process takes a few minutes.

> Alternatives that also work unchanged: **Supabase** (free Postgres), **Aiven**
> free trial, or any local/remote PostgreSQL 13+. Any of them just needs to give
> you a `postgresql://…` connection string.

---

## 1. Create a Neon account and project

1. Go to **https://neon.tech** and sign up (GitHub/Google login works).
2. Click **Create project**.
3. Choose a name (e.g. `komunikator`), pick the **region closest to you**, and
   leave the PostgreSQL version at the default.
4. Click **Create**.

## 2. Copy the connection string

1. On the project dashboard open **Connect** (or **Connection Details**).
2. Select **Connection string** and, if offered, the **Pooled connection**
   (it scales better and survives the free tier's auto-suspend).
3. Make sure **Show password** is on and copy the full string. It looks like:

   ```
   postgresql://komunikator_owner:AbCdEf123456@ep-cool-name-12345.eu-central-1.aws.neon.tech/komunikator?sslmode=require
   ```

   `sslmode=require` is important — Neon only accepts SSL connections.

## 3. Give the string to the app

Pick **one** of these:

* **`.env` file (recommended for development).** In the project root:

  ```bash
  cp .env .env
  ```

  then edit `.env` and paste your string:

  ```env
  DATABASE_URL=postgresql://USER:PASSWORD@HOST/DBNAME?sslmode=require
  ```

* **First-run dialog (recommended for the built executable).** Just launch the
  app with no `.env`. A dialog asks for the connection string, has a **Test
  connection** button, and saves it to your per-user config
  (`~/.config/komunikator/config.ini`) so you only do it once.

## 4. First run creates everything

On first launch the app automatically:

* creates all tables (from `app/db/schema.sql` — idempotent, safe to re-run), and
* seeds a default Administrator account:

  ```
  e-mail:   admin@komunikator.local
  password: ChangeMe123!
  ```

  (override via `DEFAULT_ADMIN_EMAIL` / `DEFAULT_ADMIN_PASSWORD` in `.env` before
  the first run). **Change this password after logging in.**

You do **not** need to run any SQL by hand. If you prefer to, you can paste the
contents of [`app/db/schema.sql`](app/db/schema.sql) into the Neon **SQL Editor**.

---

## Configuration reference (`.env`)

| Variable | Default | Meaning |
|---|---|---|
| `DATABASE_URL` | — | PostgreSQL connection string (required) |
| `APP_POLL_INTERVAL` | `2.5` | seconds between background message polls |
| `MAX_ATTACHMENT_MB` | `5` | max size of a single attachment |
| `DEFAULT_ADMIN_EMAIL` | `admin@komunikator.local` | seeded admin e-mail |
| `DEFAULT_ADMIN_PASSWORD` | `ChangeMe123!` | seeded admin password |

## Troubleshooting

* **"Could not connect"** — check `sslmode=require` is present and the password is
  correct. Use the dialog's **Test connection** button to see the exact error.
* **First message after idle is slow** — the Neon free tier suspends an idle
  database and wakes it on the next connection (a few seconds). This is normal.
* **Attachments / storage** — files are stored in the database as `BYTEA`, capped
  by `MAX_ATTACHMENT_MB`. Keep them small to stay within the ~0.5 GB free quota.
